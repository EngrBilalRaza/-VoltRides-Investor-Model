from __future__ import annotations

import math
from copy import deepcopy
from typing import Any, Iterable


def safe_div(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator else default


def capital_recovery_factor(rate: float, years: int) -> float:
    if years <= 0:
        return 0.0
    if abs(rate) < 1e-12:
        return 1.0 / years
    return rate * (1 + rate) ** years / ((1 + rate) ** years - 1)


def npv(rate: float, cash_flows: Iterable[float]) -> float:
    return sum(cf / ((1 + rate) ** index) for index, cf in enumerate(cash_flows))


def irr(cash_flows: list[float]) -> float | None:
    """IRR using a grid search plus bisection; suitable for normal investment cash flows."""
    if not any(cf < 0 for cf in cash_flows) or not any(cf > 0 for cf in cash_flows):
        return None

    def f(rate: float) -> float:
        return npv(rate, cash_flows)

    grid = [-0.999 + i * 0.01 for i in range(100)]
    grid += [i / 10 for i in range(0, 101)]
    previous_rate = grid[0]
    previous_value = f(previous_rate)
    bracket: tuple[float, float] | None = None
    for rate in grid[1:]:
        value = f(rate)
        if value == 0 or previous_value == 0 or value * previous_value < 0:
            bracket = (previous_rate, rate)
            break
        previous_rate, previous_value = rate, value
    if bracket is None:
        return None

    low, high = bracket
    low_value = f(low)
    for _ in range(200):
        mid = (low + high) / 2
        mid_value = f(mid)
        if abs(mid_value) < 1e-7:
            return mid
        if low_value * mid_value <= 0:
            high = mid
        else:
            low = mid
            low_value = mid_value
    return (low + high) / 2


def payback_period(cash_flows: list[float]) -> float | None:
    cumulative = cash_flows[0]
    if cumulative >= 0:
        return 0.0
    for year in range(1, len(cash_flows)):
        previous = cumulative
        cumulative += cash_flows[year]
        if cumulative >= 0 and cash_flows[year] > 0:
            fraction = abs(previous) / cash_flows[year]
            return year - 1 + fraction
    return None


def scenario_volume_plan(base: dict[str, Any], assumptions: dict[str, Any]) -> list[int]:
    years = int(assumptions.get("years", 5))
    start = float(base["global"]["annual_build_volume"])
    design = float(base["global"]["design_capacity"])
    scenario = assumptions.get("scenario", "Base")

    if scenario == "Custom":
        raw = assumptions.get("volume_plan", [start] * years)
        return [max(0, round(float(v))) for v in raw[:years]]

    if years == 1:
        return [round(start)]

    if scenario == "Downside":
        end = design * 0.60
        curve = 1.20
    elif scenario == "Upside":
        end = design
        curve = 0.70
    else:
        end = design
        curve = 1.00

    values = []
    for i in range(years):
        progress = i / (years - 1)
        scaled = progress ** curve
        values.append(round(start + (end - start) * scaled))
    return values


def _role_index(roles: list[dict[str, Any]], text: str) -> int | None:
    text_l = text.lower().strip()
    for index, role in enumerate(roles):
        if str(role["role"]).lower().strip() == text_l:
            return index
    for index, role in enumerate(roles):
        if text_l in str(role["role"]).lower():
            return index
    return None


def _set_role_count(roles: list[dict[str, Any]], contains: str, count: int) -> None:
    index = _role_index(roles, contains)
    if index is not None:
        roles[index]["required_count"] = max(0, int(count))


def _get_role_count(roles: list[dict[str, Any]], contains: str) -> int:
    index = _role_index(roles, contains)
    if index is None:
        return 0
    return int(roles[index].get("required_count", roles[index].get("base_count", 0)))


def _operation_content(base: dict[str, Any]) -> dict[str, float]:
    sub_total = sum(float(row["minutes"]) for row in base["operations"]["subassembly"])
    worker_content: dict[str, float] = {}
    for row in base["operations"]["mainline"]:
        worker = str(row.get("worker") or "Unassigned")
        worker_content[worker] = worker_content.get(worker, 0.0) + float(row["minutes"])
    return {
        "subassembly_total": sub_total,
        "worker_a": worker_content.get("Worker A", 0.0),
        "worker_c": worker_content.get("Worker C", 0.0),
        "qc": worker_content.get("QC Inspector", 0.0),
    }


def calculate_capacity_and_labour(
    base: dict[str, Any], assumptions: dict[str, Any], build_units: float, year_index: int
) -> dict[str, Any]:
    roles = deepcopy(base["labour"]["roles"])
    for role in roles:
        role["required_count"] = int(round(float(role.get("base_count", 0))))

    g = base["global"]
    shifts = max(1, int(assumptions.get("shifts", 1)))
    uptime = float(assumptions.get("uptime", 1.0))
    efficiency = float(assumptions.get("labour_efficiency", 1.0))
    days = float(g["working_days_per_month"]) * 12
    shift_minutes = float(g["shift_minutes"])
    available_minutes = shift_minutes * days * shifts * uptime * efficiency
    content = _operation_content(base)

    base_sub_semi = _get_role_count(roles, "Sub-Assembly — Semi-skilled")
    base_sub_skilled = _get_role_count(roles, "Sub-Assembly — Skilled (SA-04)")
    base_sub_total = max(1, base_sub_semi + base_sub_skilled)
    skilled_ratio = safe_div(base_sub_skilled, base_sub_total, 0.25)

    required_sub_total = max(base_sub_total, math.ceil(safe_div(build_units * content["subassembly_total"], available_minutes)))
    required_sub_skilled = max(base_sub_skilled, math.ceil(required_sub_total * skilled_ratio))
    required_sub_semi = max(base_sub_semi, required_sub_total - required_sub_skilled)
    if required_sub_semi + required_sub_skilled < required_sub_total:
        required_sub_semi += required_sub_total - (required_sub_semi + required_sub_skilled)

    required_worker_a = max(1, math.ceil(safe_div(build_units * content["worker_a"], available_minutes)))
    required_worker_c = max(1, math.ceil(safe_div(build_units * content["worker_c"], available_minutes)))
    required_qc = max(1, math.ceil(safe_div(build_units * content["qc"], available_minutes)))

    _set_role_count(roles, "Main Line · Worker A", 1)
    _set_role_count(roles, "Main Line · (spare slot)", max(0, required_worker_a - 1))
    _set_role_count(roles, "Main Line · Worker C", required_worker_c)
    _set_role_count(roles, "Sub-Assembly — Semi-skilled", required_sub_semi)
    _set_role_count(roles, "Sub-Assembly — Skilled (SA-04)", required_sub_skilled)
    _set_role_count(roles, "QC Inspector", required_qc)

    design_capacity = float(g["design_capacity"]) * shifts
    utilization = safe_div(build_units, design_capacity)

    # Operational support roles are activated as throughput grows beyond the
    # capacity of the original pilot team. These are explicit investor-model
    # scaling rules, not hidden Excel assumptions.
    base_staffed_capacity = min(
        safe_div(base_sub_total * available_minutes, content["subassembly_total"], design_capacity),
        safe_div(available_minutes, content["worker_a"], design_capacity),
        design_capacity,
    )
    above_pilot = build_units > base_staffed_capacity
    if above_pilot:
        support_blocks = max(1, math.ceil(build_units / max(design_capacity / 2, 1)))
        _set_role_count(roles, "Material Handler / Kitting", support_blocks)
        _set_role_count(roles, "Line Supervisor", support_blocks)
        _set_role_count(roles, "Stores In-charge", max(1, support_blocks))

    if utilization > 0.25:
        _set_role_count(roles, "Finance / Accounts", 1)
    if utilization > 0.50:
        _set_role_count(roles, "Mechanical Technician", 1)
        _set_role_count(roles, "Electrical Technician", 1)
        _set_role_count(roles, "Production Manager", 1)
        _set_role_count(roles, "Supply Chain Manager", 1)
    if utilization > 0.75:
        _set_role_count(roles, "Quality Manager", 1)
        _set_role_count(roles, "Industrial / Production Engineer", 1)

    if assumptions.get("include_compliance_roles", False):
        _set_role_count(roles, "Safety Officer (EHS)", 1)

    _set_role_count(roles, "Security Guards", max(1, shifts))
    _set_role_count(roles, "Housekeeping", max(1, shifts))

    salary_factor = (1 + float(assumptions.get("salary_inflation", 0.0))) ** year_index
    annual_payroll = 0.0
    total_headcount = 0
    role_rows = []
    for role in roles:
        count = int(role["required_count"])
        rate = float(role["monthly_rate"]) * salary_factor
        annual_cost = count * rate * 12
        annual_payroll += annual_cost
        total_headcount += count
        role_rows.append({
            "role": role["role"],
            "skill": role["skill"],
            "base_count": int(role["base_count"]),
            "required_count": count,
            "monthly_rate": rate,
            "annual_cost": annual_cost,
            "source": role.get("count_source", ""),
        })

    sub_capacity = safe_div((required_sub_semi + required_sub_skilled) * available_minutes, content["subassembly_total"])
    main_a_capacity = safe_div(required_worker_a * available_minutes, content["worker_a"], design_capacity)
    main_c_capacity = safe_div(required_worker_c * available_minutes, content["worker_c"], design_capacity)
    qc_capacity = safe_div(required_qc * available_minutes, content["qc"], design_capacity)
    staffed_capacity = min(sub_capacity, main_a_capacity, main_c_capacity, qc_capacity, design_capacity)

    return {
        "build_units": build_units,
        "annual_available_minutes_per_worker": available_minutes,
        "staffed_capacity": staffed_capacity,
        "equipment_capacity": design_capacity,
        "capacity_utilization": safe_div(build_units, staffed_capacity),
        "equipment_utilization": safe_div(build_units, design_capacity),
        "total_headcount": total_headcount,
        "annual_payroll": annual_payroll,
        "role_rows": role_rows,
        "required_subassembly_workers": required_sub_semi + required_sub_skilled,
        "required_mainline_workers": required_worker_a + required_worker_c,
        "required_qc": required_qc,
        "bottleneck": min(
            {
                "Sub-assembly": sub_capacity,
                "Main assembly walking worker": main_a_capacity,
                "Battery/tank station": main_c_capacity,
                "QC/test bench": qc_capacity,
                "Equipment nameplate": design_capacity,
            },
            key={
                "Sub-assembly": sub_capacity,
                "Main assembly walking worker": main_a_capacity,
                "Battery/tank station": main_c_capacity,
                "QC/test bench": qc_capacity,
                "Equipment nameplate": design_capacity,
            }.get,
        ),
    }


def calculate_opex(
    base: dict[str, Any], assumptions: dict[str, Any], build_units: float, year_index: int
) -> dict[str, Any]:
    baseline_volume = float(base["global"]["annual_build_volume"])
    fixed_inflation = (1 + float(assumptions.get("fixed_opex_inflation", 0.0))) ** year_index
    variable_inflation = (1 + float(assumptions.get("variable_opex_inflation", 0.0))) ** year_index
    share_overrides = assumptions.get("opex_variable_shares", {})

    lines = []
    fixed_total = 0.0
    variable_total = 0.0
    for line in base["opex"]["lines"]:
        share = float(share_overrides.get(line["name"], line.get("variable_share", 0.0)))
        share = min(max(share, 0.0), 1.0)
        base_amount = float(line["amount"])
        fixed_amount = base_amount * (1 - share) * fixed_inflation
        variable_per_build = safe_div(base_amount * share, baseline_volume)
        variable_amount = variable_per_build * build_units * variable_inflation
        total = fixed_amount + variable_amount
        fixed_total += fixed_amount
        variable_total += variable_amount
        lines.append({
            "name": line["name"],
            "base_amount": base_amount,
            "variable_share": share,
            "fixed_amount": fixed_amount,
            "variable_amount": variable_amount,
            "total": total,
            "source": line.get("source", ""),
        })
    return {
        "fixed": fixed_total,
        "variable": variable_total,
        "total": fixed_total + variable_total,
        "lines": lines,
    }


def material_cost_per_build(
    base: dict[str, Any], assumptions: dict[str, Any], product: str, year_index: int
) -> float:
    tier = str(assumptions.get(f"{product.lower()}_moq", "100"))
    product_data = base["bom"][product]
    tier_data = product_data["tiers"][tier]
    base_fx = float(assumptions.get("base_fx", product_data["base_fx"]))
    fx = base_fx * (1 + float(assumptions.get("fx_devaluation", 0.0))) ** year_index
    freight = float(base["global"]["inbound_freight_rate"])
    material_inflation = (1 + float(assumptions.get("material_inflation", 0.0))) ** year_index
    return float(tier_data["post_tax_usd"]) * fx * (1 + freight) * material_inflation


def calculate_unit_economics(
    base: dict[str, Any],
    assumptions: dict[str, Any],
    year_index: int,
    build_units: float,
    saleable_units: float,
    annual_payroll: float,
    opex: dict[str, Any],
) -> dict[str, Any]:
    yield_rate = float(assumptions["saleable_yield"])
    labour_per_saleable = safe_div(annual_payroll, saleable_units)
    opex_per_saleable = safe_div(opex["total"], saleable_units)
    fixed_opex_per_saleable = safe_div(opex["fixed"], saleable_units)
    variable_opex_per_build = safe_div(opex["variable"], build_units)
    capital_base = float(base["capex"]["project_total"]) * (1 + float(assumptions.get("capex_contingency_rate", 0.0)))
    annual_recovery = capital_base * capital_recovery_factor(
        float(assumptions["wacc"]), int(assumptions["recovery_years"])
    )
    recovery_per_saleable = safe_div(annual_recovery, saleable_units)
    sga = float(base["global"]["sga_per_bike"]) * (1 + float(assumptions.get("sga_inflation", 0.0))) ** year_index
    warranty = float(base["global"]["warranty_per_bike"]) * (1 + float(assumptions.get("warranty_inflation", 0.0))) ** year_index

    result: dict[str, Any] = {
        "shared": {
            "labour_per_saleable": labour_per_saleable,
            "opex_per_saleable": opex_per_saleable,
            "fixed_opex_per_saleable": fixed_opex_per_saleable,
            "variable_opex_per_build": variable_opex_per_build,
            "capital_recovery_per_saleable": recovery_per_saleable,
            "sga_per_saleable": sga,
            "warranty_per_saleable": warranty,
        }
    }

    for product in ("X1", "X7"):
        material_build = material_cost_per_build(base, assumptions, product, year_index)
        material_saleable = safe_div(material_build, yield_rate)
        operating_cost = material_saleable + labour_per_saleable + opex_per_saleable + sga + warranty
        excel_cost = operating_cost + recovery_per_saleable
        pricing_mode = assumptions.get("pricing_mode", "Workbook cost-plus (investor adjusted)")
        dealer_markup = float(assumptions["dealer_markup"])
        gst = float(assumptions["gst"])

        if pricing_mode == "Market price":
            market_price = float(assumptions[f"{product.lower()}_market_retail_price"])
            consumer_price = market_price * (1 + float(assumptions.get("retail_price_growth", 0.0))) ** year_index
            ex_factory = consumer_price / ((1 + dealer_markup) * (1 + gst))
        elif pricing_mode == "Target EBITDA margin":
            target = min(max(float(assumptions["target_margin"]), -0.95), 0.95)
            ex_factory = safe_div(operating_cost, 1 - target)
            consumer_price = ex_factory * (1 + dealer_markup) * (1 + gst)
        else:
            ex_factory = excel_cost * (1 + float(assumptions["manufacturer_markup"]))
            consumer_price = ex_factory * (1 + dealer_markup) * (1 + gst)

        contribution_per_saleable = (
            ex_factory
            - material_saleable
            - variable_opex_per_build / max(yield_rate, 1e-9)
            - sga
            - warranty
        )
        ebitda_per_saleable = ex_factory - operating_cost
        result[product] = {
            "material_per_build": material_build,
            "material_per_saleable": material_saleable,
            "labour_per_saleable": labour_per_saleable,
            "opex_per_saleable": opex_per_saleable,
            "capital_recovery_per_saleable": recovery_per_saleable,
            "sga_per_saleable": sga,
            "warranty_per_saleable": warranty,
            "operating_cost_to_serve": operating_cost,
            "excel_full_cost_to_serve": excel_cost,
            "ex_factory_price": ex_factory,
            "consumer_retail_price": consumer_price,
            "dealer_value": ex_factory * dealer_markup,
            "gst_value": ex_factory * (1 + dealer_markup) * gst,
            "ebitda_per_saleable": ebitda_per_saleable,
            "ebitda_margin": safe_div(ebitda_per_saleable, ex_factory),
            "contribution_per_saleable": contribution_per_saleable,
        }
    return result


def _weighted_unit(unit: dict[str, Any], key: str, mix_x1: float) -> float:
    return mix_x1 * float(unit["X1"][key]) + (1 - mix_x1) * float(unit["X7"][key])


def calculate_operating_forecast(base: dict[str, Any], assumptions: dict[str, Any]) -> list[dict[str, Any]]:
    volumes = scenario_volume_plan(base, assumptions)
    mix_x1 = float(assumptions["product_mix_x1"])
    yield_rate = float(assumptions["saleable_yield"])
    rows = []

    for index, build_units in enumerate(volumes):
        saleable_units = build_units * yield_rate
        capacity = calculate_capacity_and_labour(base, assumptions, build_units, index)
        opex = calculate_opex(base, assumptions, build_units, index)
        unit = calculate_unit_economics(
            base, assumptions, index, build_units, saleable_units, capacity["annual_payroll"], opex
        )
        x1_saleable = saleable_units * mix_x1
        x7_saleable = saleable_units - x1_saleable
        x1_build = build_units * mix_x1
        x7_build = build_units - x1_build

        revenue_x1 = x1_saleable * unit["X1"]["ex_factory_price"]
        revenue_x7 = x7_saleable * unit["X7"]["ex_factory_price"]
        revenue = revenue_x1 + revenue_x7
        materials = x1_build * unit["X1"]["material_per_build"] + x7_build * unit["X7"]["material_per_build"]
        sga = saleable_units * _weighted_unit(unit, "sga_per_saleable", mix_x1)
        warranty = saleable_units * _weighted_unit(unit, "warranty_per_saleable", mix_x1)
        payroll = capacity["annual_payroll"]
        total_opex = opex["total"]
        ebitda = revenue - materials - payroll - total_opex - sga - warranty

        project_capex = float(base["capex"]["project_total"]) * (1 + float(assumptions["capex_contingency_rate"]))
        depreciation = project_capex / max(int(assumptions["recovery_years"]), 1)
        ebit = ebitda - depreciation
        maintenance_capex = project_capex * float(assumptions["maintenance_capex_rate"])

        rows.append({
            "year": index + 1,
            "build_units": build_units,
            "saleable_units": saleable_units,
            "x1_build_units": x1_build,
            "x7_build_units": x7_build,
            "x1_saleable_units": x1_saleable,
            "x7_saleable_units": x7_saleable,
            "revenue": revenue,
            "materials": materials,
            "payroll": payroll,
            "opex_fixed": opex["fixed"],
            "opex_variable": opex["variable"],
            "opex": total_opex,
            "sga": sga,
            "warranty": warranty,
            "ebitda": ebitda,
            "ebitda_margin": safe_div(ebitda, revenue),
            "depreciation": depreciation,
            "ebit": ebit,
            "maintenance_capex": maintenance_capex,
            "capacity": capacity,
            "opex_detail": opex,
            "unit_economics": unit,
        })
    return rows


def calculate_working_capital(forecast: list[dict[str, Any]], assumptions: dict[str, Any]) -> list[dict[str, Any]]:
    inventory_days = float(assumptions["inventory_days"])
    receivable_days = float(assumptions["receivable_days"])
    payable_days = float(assumptions["payable_days"])
    rows = []
    previous_nwc = None
    for row in forecast:
        inventory = row["materials"] / 365 * inventory_days
        receivables = row["revenue"] / 365 * receivable_days
        payables = row["materials"] / 365 * payable_days
        nwc = inventory + receivables - payables
        delta = 0.0 if previous_nwc is None else nwc - previous_nwc
        rows.append({
            "year": row["year"],
            "inventory": inventory,
            "receivables": receivables,
            "payables": payables,
            "net_working_capital": nwc,
            "change_in_nwc": delta,
            "cash_conversion_cycle": inventory_days + receivable_days - payable_days,
        })
        previous_nwc = nwc
    return rows


def calculate_funding(
    base: dict[str, Any], assumptions: dict[str, Any], working_capital: list[dict[str, Any]]
) -> dict[str, Any]:
    base_capex = float(base["capex"]["project_total"])
    contingency = base_capex * float(assumptions["capex_contingency_rate"])
    project_capex = base_capex + contingency
    initial_nwc = working_capital[0]["net_working_capital"] if working_capital else 0.0
    preop = float(assumptions["pre_operating_cost"])
    total_funding = project_capex + initial_nwc + preop
    debt = total_funding * float(assumptions["debt_percent"])
    equity = total_funding - debt
    return {
        "base_capex": base_capex,
        "capex_contingency": contingency,
        "project_capex": project_capex,
        "initial_working_capital": initial_nwc,
        "pre_operating_cost": preop,
        "total_funding_required": total_funding,
        "debt_funding": debt,
        "equity_funding": equity,
    }


def calculate_debt_schedule(funding: dict[str, Any], assumptions: dict[str, Any], years: int) -> list[dict[str, Any]]:
    initial_debt = float(funding["debt_funding"])
    rate = float(assumptions["debt_interest_rate"])
    tenor = max(1, int(assumptions["debt_tenor_years"]))
    grace = max(0, int(assumptions["debt_grace_years"]))
    repayment_years = max(1, tenor - grace)
    annual_principal = initial_debt / repayment_years if initial_debt else 0.0
    opening = initial_debt
    rows = []
    for year in range(1, years + 1):
        principal = 0.0
        if year > grace and year <= tenor:
            principal = min(annual_principal, opening)
        interest = opening * rate
        closing = max(0.0, opening - principal)
        rows.append({
            "year": year,
            "opening_debt": opening,
            "interest": interest,
            "principal_repayment": principal,
            "closing_debt": closing,
        })
        opening = closing
    return rows


def finalize_forecast(
    forecast: list[dict[str, Any]],
    working_capital: list[dict[str, Any]],
    debt_schedule: list[dict[str, Any]],
    assumptions: dict[str, Any],
) -> list[dict[str, Any]]:
    tax_rate = float(assumptions["tax_rate"])
    rows = []
    retained_cash = 0.0
    for row, wc, debt in zip(forecast, working_capital, debt_schedule):
        pbt = row["ebit"] - debt["interest"]
        corporate_tax = max(pbt, 0.0) * tax_rate
        net_profit = pbt - corporate_tax
        nopat = row["ebit"] - max(row["ebit"], 0.0) * tax_rate
        project_fcf = nopat + row["depreciation"] - row["maintenance_capex"] - wc["change_in_nwc"]
        fcfe = net_profit + row["depreciation"] - row["maintenance_capex"] - wc["change_in_nwc"] - debt["principal_repayment"]
        dividends = max(fcfe, 0.0) * float(assumptions["dividend_payout"])
        additional_equity = max(-fcfe, 0.0)
        retained_cash += max(fcfe, 0.0) - dividends
        rows.append({
            **row,
            **wc,
            **debt,
            "profit_before_tax": pbt,
            "corporate_tax": corporate_tax,
            "net_profit": net_profit,
            "net_margin": safe_div(net_profit, row["revenue"]),
            "project_free_cash_flow": project_fcf,
            "free_cash_flow_to_equity": fcfe,
            "dividends": dividends,
            "additional_equity_required": additional_equity,
            "retained_cash": retained_cash,
        })
    return rows


def calculate_break_even(forecast_row: dict[str, Any], assumptions: dict[str, Any]) -> dict[str, Any]:
    unit = forecast_row["unit_economics"]
    mix = float(assumptions["product_mix_x1"])
    weighted_contribution = _weighted_unit(unit, "contribution_per_saleable", mix)
    annual_fixed_costs = forecast_row["payroll"] + forecast_row["opex_fixed"]
    units = safe_div(annual_fixed_costs, weighted_contribution, math.inf)
    revenue = units * _weighted_unit(unit, "ex_factory_price", mix) if math.isfinite(units) else math.inf
    return {
        "weighted_contribution_per_saleable": weighted_contribution,
        "annual_fixed_costs": annual_fixed_costs,
        "break_even_saleable_units": units,
        "break_even_build_units": safe_div(units, float(assumptions["saleable_yield"]), math.inf),
        "break_even_revenue": revenue,
    }


def calculate_cap_table(funding: dict[str, Any], assumptions: dict[str, Any]) -> list[dict[str, Any]]:
    names = list(assumptions.get("director_names", []))
    shares = [max(0.0, float(x)) for x in assumptions.get("director_shares", [])]
    if not names:
        names = ["Director A"]
        shares = [1.0]
    if len(shares) < len(names):
        shares += [0.0] * (len(names) - len(shares))
    total_share = sum(shares)
    normalized = [safe_div(share, total_share, 1 / len(names)) for share in shares[: len(names)]]
    equity = float(funding["equity_funding"])
    return [
        {
            "investor": name,
            "ownership_share": share,
            "initial_contribution": equity * share,
        }
        for name, share in zip(names, normalized)
    ]


def calculate_returns(
    final_forecast: list[dict[str, Any]], funding: dict[str, Any], assumptions: dict[str, Any]
) -> dict[str, Any]:
    if not final_forecast:
        return {}
    exit_multiple = float(assumptions["exit_ebitda_multiple"])
    final = final_forecast[-1]
    terminal_enterprise_value = max(final["ebitda"], 0.0) * exit_multiple
    terminal_equity_value = max(
        terminal_enterprise_value - final["closing_debt"] + final["retained_cash"], 0.0
    )

    project_cash_flows = [-float(funding["total_funding_required"])]
    equity_cash_flows = [-float(funding["equity_funding"])]
    for index, row in enumerate(final_forecast):
        project_cf = row["project_free_cash_flow"]
        equity_cf = row["dividends"] - row["additional_equity_required"]
        if index == len(final_forecast) - 1:
            project_cf += terminal_enterprise_value
            equity_cf += terminal_equity_value
        project_cash_flows.append(project_cf)
        equity_cash_flows.append(equity_cf)

    project_irr = irr(project_cash_flows)
    equity_irr = irr(equity_cash_flows)
    project_outflows = abs(sum(cf for cf in project_cash_flows if cf < 0))
    project_inflows = sum(cf for cf in project_cash_flows if cf > 0)
    equity_outflows = abs(sum(cf for cf in equity_cash_flows if cf < 0))
    equity_inflows = sum(cf for cf in equity_cash_flows if cf > 0)

    return {
        "terminal_enterprise_value": terminal_enterprise_value,
        "terminal_equity_value": terminal_equity_value,
        "project_cash_flows": project_cash_flows,
        "equity_cash_flows": equity_cash_flows,
        "project_irr": project_irr,
        "equity_irr": equity_irr,
        "project_npv": npv(float(assumptions["wacc"]), project_cash_flows),
        "equity_npv": npv(float(assumptions["wacc"]), equity_cash_flows),
        "project_moic": safe_div(project_inflows, project_outflows, math.nan),
        "equity_moic": safe_div(equity_inflows, equity_outflows, math.nan),
        "project_roi": safe_div(project_inflows - project_outflows, project_outflows, math.nan),
        "equity_roi": safe_div(equity_inflows - equity_outflows, equity_outflows, math.nan),
        "project_payback": payback_period(project_cash_flows),
        "equity_payback": payback_period(equity_cash_flows),
    }


def calculate_sensitivity(base: dict[str, Any], assumptions: dict[str, Any]) -> dict[str, Any]:
    volume_factors = [0.60, 0.80, 1.00, 1.20, 1.40]
    price_factors = [0.85, 0.925, 1.00, 1.075, 1.15]
    matrix = []
    for vf in volume_factors:
        row_values = []
        for pf in price_factors:
            trial = deepcopy(assumptions)
            trial["scenario"] = "Custom"
            trial["volume_plan"] = [round(v * vf) for v in scenario_volume_plan(base, assumptions)]
            trial["pricing_mode"] = "Market price"
            trial["x1_market_retail_price"] = float(assumptions["x1_market_retail_price"]) * pf
            trial["x7_market_retail_price"] = float(assumptions["x7_market_retail_price"]) * pf
            forecast = calculate_operating_forecast(base, trial)
            wc = calculate_working_capital(forecast, trial)
            funding = calculate_funding(base, trial, wc)
            debt = calculate_debt_schedule(funding, trial, len(forecast))
            final = finalize_forecast(forecast, wc, debt, trial)
            ret = calculate_returns(final, funding, trial)
            row_values.append(ret.get("equity_irr"))
        matrix.append(row_values)
    return {
        "volume_factors": volume_factors,
        "price_factors": price_factors,
        "equity_irr_matrix": matrix,
    }


def calculate_model(base: dict[str, Any], assumptions: dict[str, Any], include_sensitivity: bool = False) -> dict[str, Any]:
    assumptions = deepcopy(assumptions)
    assumptions["saleable_yield"] = min(max(float(assumptions["saleable_yield"]), 0.01), 1.0)
    assumptions["product_mix_x1"] = min(max(float(assumptions["product_mix_x1"]), 0.0), 1.0)

    forecast = calculate_operating_forecast(base, assumptions)
    working_capital = calculate_working_capital(forecast, assumptions)
    funding = calculate_funding(base, assumptions, working_capital)
    debt_schedule = calculate_debt_schedule(funding, assumptions, len(forecast))
    final_forecast = finalize_forecast(forecast, working_capital, debt_schedule, assumptions)
    break_even = calculate_break_even(final_forecast[0], assumptions)
    cap_table = calculate_cap_table(funding, assumptions)
    returns = calculate_returns(final_forecast, funding, assumptions)

    result = {
        "assumptions": assumptions,
        "forecast": final_forecast,
        "working_capital": working_capital,
        "funding": funding,
        "debt_schedule": debt_schedule,
        "break_even": break_even,
        "cap_table": cap_table,
        "returns": returns,
        "year1_unit_economics": final_forecast[0]["unit_economics"],
        "source_file": base.get("source_file", ""),
    }
    if include_sensitivity:
        result["sensitivity"] = calculate_sensitivity(base, assumptions)
    return result

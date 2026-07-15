from __future__ import annotations

from copy import deepcopy
from typing import Any


def linear_ramp(start: float, end: float, years: int = 5) -> list[int]:
    if years <= 1:
        return [round(start)]
    return [round(start + (end - start) * i / (years - 1)) for i in range(years)]


def make_default_assumptions(base: dict[str, Any]) -> dict[str, Any]:
    g = base["global"]
    volumes = linear_ramp(g["annual_build_volume"], g["design_capacity"], 5)
    x1_excel_price = base["bom"]["X1"]["tiers"]["100"]["material_pkr_cached"]
    x7_excel_price = base["bom"]["X7"]["tiers"]["100"]["material_pkr_cached"]
    # The retail prices below are initial UI defaults only. The model recalculates
    # Workbook cost-plus (investor adjusted) prices whenever that pricing mode is selected.
    return {
        "scenario": "Base",
        "years": 5,
        "volume_plan": volumes,
        "product_mix_x1": 0.50,
        "saleable_yield": g["saleable_yield"],
        "uptime": 0.85,
        "labour_efficiency": 0.85,
        "shifts": 1,
        "include_compliance_roles": False,
        "pricing_mode": "Workbook cost-plus (investor adjusted)",
        "x1_moq": "100",
        "x7_moq": "100",
        "x1_market_retail_price": g["benchmark_retail_price"],
        "x7_market_retail_price": round(
            (x7_excel_price + base["labour"]["annual_total"] / (g["annual_build_volume"] * g["saleable_yield"]) +
             base["opex"]["annual_total"] / (g["annual_build_volume"] * g["saleable_yield"]) +
             g["sga_per_bike"] + g["warranty_per_bike"])
            * (1 + g["manufacturer_markup"]) * (1 + g["dealer_markup"]) * (1 + g["gst"])
        ),
        "retail_price_growth": 0.00,
        "target_margin": g["target_margin"],
        "manufacturer_markup": g["manufacturer_markup"],
        "dealer_markup": g["dealer_markup"],
        "gst": g["gst"],
        "base_fx": base["bom"]["X1"]["base_fx"],
        "fx_devaluation": 0.05,
        "material_inflation": 0.03,
        "salary_inflation": 0.08,
        "fixed_opex_inflation": 0.07,
        "variable_opex_inflation": 0.05,
        "sga_inflation": 0.06,
        "warranty_inflation": 0.06,
        "wacc": g["wacc"],
        "recovery_years": int(base["capex"]["recovery_years"]),
        "tax_rate": 0.29,
        "maintenance_capex_rate": 0.02,
        "capex_contingency_rate": 0.10,
        "pre_operating_cost": 0.0,
        "inventory_days": 60.0,
        "receivable_days": 30.0,
        "payable_days": 30.0,
        "debt_percent": 0.0,
        "debt_interest_rate": 0.18,
        "debt_tenor_years": 5,
        "debt_grace_years": 0,
        "dividend_payout": 0.50,
        "exit_ebitda_multiple": 5.0,
        "director_names": ["Director A", "Director B", "Director C"],
        "director_shares": [1 / 3, 1 / 3, 1 / 3],
        "opex_variable_shares": {
            line["name"]: line["variable_share"] for line in base["opex"]["lines"]
        },
        "source_snapshot": deepcopy(base.get("source_cells", {})),
    }

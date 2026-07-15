from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from model.engine import calculate_model, calculate_sensitivity, scenario_volume_plan
from model.formatting import multiple, pct, pkr, years
from model.insights import generate_investor_insights
from .components import investor_kpis, metric_row, page_header, source_note


def _money_columns(df: pd.DataFrame, cols: list[str]) -> pd.io.formats.style.Styler:
    formatters = {c: lambda x: f"{x:,.0f}" for c in cols if c in df.columns}
    return df.style.format(formatters)


def _percentage_input(label: str, value: float, min_value: float = 0.0, max_value: float = 100.0, step: float = 0.5, help_text: str | None = None) -> float:
    return st.number_input(label, min_value=float(min_value), max_value=float(max_value), value=float(value * 100), step=float(step), help=help_text) / 100


def render_controls(base: dict[str, Any], a: dict[str, Any]) -> None:
    page_header("Dashboard Controls", "Every blue control changes the investor model; the baseline values trace back to the uploaded VoltRides workbook.")
    st.markdown(
        '<div class="callout"><b>Model boundary:</b> Excel supplies the operational and cost baseline. Investor assumptions that do not exist in the workbook—tax, working-capital days, debt, exit multiple and ownership—are shown separately here.</div>',
        unsafe_allow_html=True,
    )

    commercial, operations, finance, funding, ownership = st.tabs([
        "Commercial & Unit Economics", "Volume & Operations", "Finance & Cost Escalation", "Working Capital & Debt", "Ownership & Advanced"
    ])

    with commercial:
        c1, c2, c3 = st.columns(3)
        with c1:
            a["pricing_mode"] = st.selectbox(
                "Pricing mode",
                ["Workbook cost-plus (investor adjusted)", "Market price", "Target EBITDA margin"],
                index=["Workbook cost-plus (investor adjusted)", "Market price", "Target EBITDA margin"].index(a["pricing_mode"]),
                help="Workbook cost-plus (investor adjusted) reproduces the workbook logic. Market price tests investor economics at an independently entered retail price.",
            )
            a["product_mix_x1"] = st.slider("X1 share of total volume", 0.0, 1.0, float(a["product_mix_x1"]), 0.05)
            a["x1_moq"] = st.selectbox("X1 procurement MOQ", ["100", "500", "1000"], index=["100", "500", "1000"].index(str(a["x1_moq"])))
            a["x7_moq"] = st.selectbox("X7 procurement MOQ", ["100", "500", "1000"], index=["100", "500", "1000"].index(str(a["x7_moq"])))
        with c2:
            a["x1_market_retail_price"] = st.number_input("X1 market retail price (PKR)", min_value=0.0, value=float(a["x1_market_retail_price"]), step=5_000.0)
            a["x7_market_retail_price"] = st.number_input("X7 market retail price (PKR)", min_value=0.0, value=float(a["x7_market_retail_price"]), step=5_000.0)
            a["retail_price_growth"] = _percentage_input("Annual retail price growth", a["retail_price_growth"], -20, 30)
            a["target_margin"] = _percentage_input("Target EBITDA margin", a["target_margin"], -50, 60)
        with c3:
            a["manufacturer_markup"] = _percentage_input("Manufacturer markup on cost", a["manufacturer_markup"], 0, 100)
            a["dealer_markup"] = _percentage_input("Dealer / distributor markup", a["dealer_markup"], 0, 100)
            a["gst"] = _percentage_input("GST on retail", a["gst"], 0, 30)
            a["base_fx"] = st.number_input("Year 1 USD/PKR", min_value=1.0, value=float(a["base_fx"]), step=1.0)
            a["fx_devaluation"] = _percentage_input("Annual PKR devaluation", a["fx_devaluation"], -20, 50)
            a["material_inflation"] = _percentage_input("Annual supplier price inflation", a["material_inflation"], -20, 50)
        source_note("Excel sources: Sheet 12 cells C19:C34 and BOM post-tax USD values on Sheets 15 and 15.1.")

    with operations:
        c1, c2, c3 = st.columns(3)
        with c1:
            scenarios = ["Base", "Downside", "Upside", "Custom"]
            a["scenario"] = st.selectbox("Five-year production scenario", scenarios, index=scenarios.index(a["scenario"]))
            a["saleable_yield"] = _percentage_input("Saleable yield", a["saleable_yield"], 50, 100, 0.5)
            a["uptime"] = _percentage_input("Expected uptime", a["uptime"], 30, 100, 1)
        with c2:
            a["labour_efficiency"] = _percentage_input("Labour efficiency", a["labour_efficiency"], 30, 100, 1)
            a["shifts"] = st.number_input("Shifts", min_value=1, max_value=3, value=int(a["shifts"]), step=1)
            a["include_compliance_roles"] = st.toggle("Include EHS compliance role from Year 1", value=bool(a["include_compliance_roles"]))
        with c3:
            plan = scenario_volume_plan(base, a)
            st.metric("Year 1 build plan", f"{plan[0]:,.0f}")
            st.metric("Year 5 build plan", f"{plan[-1]:,.0f}")
            st.metric("Excel design capacity", f"{base['global']['design_capacity']:,.0f}")

        volume_df = pd.DataFrame({"Year": list(range(1, int(a["years"]) + 1)), "Build units": scenario_volume_plan(base, a)})
        edited = st.data_editor(
            volume_df,
            hide_index=True,
            disabled=["Year"] if a["scenario"] == "Custom" else ["Year", "Build units"],
            width="stretch",
            key="volume_plan_editor",
        )
        if a["scenario"] == "Custom":
            a["volume_plan"] = [int(x) for x in edited["Build units"].tolist()]
        source_note("Excel sources: annual build volume C7, yield C8, design capacity C10, working days C43 and takt C45 on Sheet 12; station minutes on Sheets 4 and 5.")

    with finance:
        c1, c2, c3 = st.columns(3)
        with c1:
            a["salary_inflation"] = _percentage_input("Annual salary inflation", a["salary_inflation"], -20, 50)
            a["fixed_opex_inflation"] = _percentage_input("Fixed OPEX inflation", a["fixed_opex_inflation"], -20, 50)
            a["variable_opex_inflation"] = _percentage_input("Variable OPEX inflation", a["variable_opex_inflation"], -20, 50)
        with c2:
            a["sga_inflation"] = _percentage_input("SG&A inflation", a["sga_inflation"], -20, 50)
            a["warranty_inflation"] = _percentage_input("Warranty inflation", a["warranty_inflation"], -20, 50)
            a["tax_rate"] = _percentage_input("Corporate income tax", a["tax_rate"], 0, 60)
        with c3:
            a["wacc"] = _percentage_input("WACC / discount rate", a["wacc"], 0, 80)
            a["recovery_years"] = st.number_input("CapEx recovery / useful life (years)", min_value=1, max_value=30, value=int(a["recovery_years"]), step=1)
            a["capex_contingency_rate"] = _percentage_input("CapEx contingency", a["capex_contingency_rate"], 0, 100)
            a["maintenance_capex_rate"] = _percentage_input("Annual maintenance CapEx", a["maintenance_capex_rate"], 0, 20)
        source_note("Excel sources: WACC Sheet 12 C15, recovery period Sheet 13 C8, project CapEx Sheet 10 D14, payroll Sheet 7 G60 and OPEX Sheet 14 D20.")

    with funding:
        c1, c2, c3 = st.columns(3)
        with c1:
            a["inventory_days"] = st.number_input("Inventory days", min_value=0.0, max_value=365.0, value=float(a["inventory_days"]), step=5.0)
            a["receivable_days"] = st.number_input("Receivable days", min_value=0.0, max_value=365.0, value=float(a["receivable_days"]), step=5.0)
            a["payable_days"] = st.number_input("Payable days", min_value=0.0, max_value=365.0, value=float(a["payable_days"]), step=5.0)
        with c2:
            a["debt_percent"] = _percentage_input("Debt share of initial funding", a["debt_percent"], 0, 100)
            a["debt_interest_rate"] = _percentage_input("Debt interest rate", a["debt_interest_rate"], 0, 80)
            a["debt_tenor_years"] = st.number_input("Debt tenor (years)", min_value=1, max_value=15, value=int(a["debt_tenor_years"]), step=1)
            a["debt_grace_years"] = st.number_input("Principal grace period (years)", min_value=0, max_value=10, value=int(a["debt_grace_years"]), step=1)
        with c3:
            a["pre_operating_cost"] = st.number_input("Pre-operating / launch cost (PKR)", min_value=0.0, value=float(a["pre_operating_cost"]), step=500_000.0)
            a["dividend_payout"] = _percentage_input("Dividend payout of positive FCFE", a["dividend_payout"], 0, 100)
            a["exit_ebitda_multiple"] = st.number_input("Exit EBITDA multiple", min_value=0.0, max_value=30.0, value=float(a["exit_ebitda_multiple"]), step=0.5)
        source_note("Working-capital and financing assumptions are investor-model additions because the Excel workbook currently leaves working capital at zero and has no debt schedule.")

    with ownership:
        st.subheader("Director ownership")
        ownership_df = pd.DataFrame({
            "Director / Investor": a["director_names"],
            "Ownership %": [x * 100 for x in a["director_shares"]],
        })
        edited = st.data_editor(ownership_df, hide_index=True, width="stretch", num_rows="dynamic", key="ownership_editor")
        names = [str(x).strip() for x in edited["Director / Investor"].tolist() if str(x).strip()]
        shares = [float(x) / 100 for x in edited.loc[edited["Director / Investor"].astype(str).str.strip() != "", "Ownership %"].fillna(0).tolist()]
        if names:
            a["director_names"] = names
            a["director_shares"] = shares
        share_total = sum(a["director_shares"])
        if abs(share_total - 1.0) > 0.001:
            st.warning(f"Ownership currently totals {share_total * 100:.1f}%. The engine normalizes the shares to 100% for calculations.")

        with st.expander("Advanced OPEX fixed/variable classification"):
            opex_df = pd.DataFrame([
                {
                    "Cost line": line["name"],
                    "Excel annual base (PKR)": line["amount"],
                    "Variable share %": a["opex_variable_shares"].get(line["name"], line["variable_share"]) * 100,
                    "Excel source": line["source"],
                }
                for line in base["opex"]["lines"]
            ])
            edited_opex = st.data_editor(opex_df, hide_index=True, disabled=["Cost line", "Excel annual base (PKR)", "Excel source"], width="stretch", key="opex_classification_editor")
            a["opex_variable_shares"] = {
                row["Cost line"]: min(max(float(row["Variable share %"]) / 100, 0), 1)
                for _, row in edited_opex.iterrows()
            }

        with st.expander("Excel source-cell audit"):
            st.dataframe(pd.DataFrame([{"Model input": k, "Excel source": v} for k, v in base["source_cells"].items()]), hide_index=True, width="stretch")


def render_operational_capacity(base: dict[str, Any], model: dict[str, Any]) -> None:
    page_header("Operational Capacity", "Station-time-based staffing and capacity, connected to the workbook's process times and payroll rates.")
    rows = []
    for row in model["forecast"]:
        cap = row["capacity"]
        rows.append({
            "Year": row["year"],
            "Build units": row["build_units"],
            "Staffed capacity": cap["staffed_capacity"],
            "Equipment capacity": cap["equipment_capacity"],
            "Staffed utilization": cap["capacity_utilization"],
            "Equipment utilization": cap["equipment_utilization"],
            "Headcount": cap["total_headcount"],
            "Annual payroll (PKR)": cap["annual_payroll"],
            "Bottleneck": cap["bottleneck"],
        })
    df = pd.DataFrame(rows)
    metric_row([
        ("Excel pilot headcount", f"{sum(r['base_count'] for r in base['labour']['roles']):,.0f}", None),
        ("Year 1 required headcount", f"{df.iloc[0]['Headcount']:,.0f}", None),
        ("Year 5 required headcount", f"{df.iloc[-1]['Headcount']:,.0f}", None),
        ("Year 1 staffed capacity", f"{df.iloc[0]['Staffed capacity']:,.0f}", None),
        ("Year 5 bottleneck", str(df.iloc[-1]["Bottleneck"]), None),
    ])

    chart_df = df.melt(id_vars=["Year"], value_vars=["Build units", "Staffed capacity", "Equipment capacity"], var_name="Series", value_name="Units")
    fig = px.line(chart_df, x="Year", y="Units", color="Series", markers=True, title="Build Plan vs Staffed and Equipment Capacity")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(df.style.format({"Staffed utilization": "{:.1%}", "Equipment utilization": "{:.1%}", "Annual payroll (PKR)": "{:,.0f}"}), hide_index=True, width="stretch")

    selected_year = st.selectbox("Inspect staffing year", df["Year"].tolist(), key="capacity_year")
    selected = model["forecast"][selected_year - 1]
    role_df = pd.DataFrame(selected["capacity"]["role_rows"])
    role_df = role_df[["role", "skill", "base_count", "required_count", "monthly_rate", "annual_cost", "source"]]
    st.subheader(f"Year {selected_year} staffing plan")
    st.dataframe(role_df.style.format({"monthly_rate": "{:,.0f}", "annual_cost": "{:,.0f}"}), hide_index=True, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Sub-assembly source times")
        st.dataframe(pd.DataFrame(base["operations"]["subassembly"]), hide_index=True, width="stretch")
    with c2:
        st.subheader("Main-line source times")
        st.dataframe(pd.DataFrame(base["operations"]["mainline"]), hide_index=True, width="stretch")


def render_unit_economics(base: dict[str, Any], model: dict[str, Any]) -> None:
    page_header("Unit Economics", "X1 and X7 economics by the selected MOQ, pricing method, yield and operating scale.")
    year = st.selectbox("Forecast year", [r["year"] for r in model["forecast"]], key="unit_year")
    row = model["forecast"][year - 1]
    unit = row["unit_economics"]

    cols = st.columns(2)
    for col, product in zip(cols, ["X1", "X7"]):
        u = unit[product]
        with col:
            st.subheader(product)
            metric_row([
                ("Consumer retail", pkr(u["consumer_retail_price"]), None),
                ("Company net revenue / bike", pkr(u["ex_factory_price"]), None),
                ("Operating cost / saleable bike", pkr(u["operating_cost_to_serve"]), None),
                ("EBITDA / bike", pkr(u["ebitda_per_saleable"]), pct(u["ebitda_margin"])),
            ], columns=2)

    stack_rows = []
    for product in ["X1", "X7"]:
        u = unit[product]
        for item, key in [
            ("Materials incl. yield", "material_per_saleable"),
            ("Labour", "labour_per_saleable"),
            ("OPEX", "opex_per_saleable"),
            ("SG&A", "sga_per_saleable"),
            ("Warranty", "warranty_per_saleable"),
            ("Capital recovery", "capital_recovery_per_saleable"),
        ]:
            stack_rows.append({"Product": product, "Cost element": item, "PKR / saleable bike": u[key]})
    stack_df = pd.DataFrame(stack_rows)
    fig = px.bar(stack_df, x="Product", y="PKR / saleable bike", color="Cost element", barmode="stack", title=f"Year {year} Cost Stack")
    st.plotly_chart(fig, width="stretch")

    table = []
    for product in ["X1", "X7"]:
        u = unit[product]
        table.append({
            "Product": product,
            "Material/build": u["material_per_build"],
            "Material/saleable": u["material_per_saleable"],
            "Labour/saleable": u["labour_per_saleable"],
            "OPEX/saleable": u["opex_per_saleable"],
            "Operating cost": u["operating_cost_to_serve"],
            "Capital recovery": u["capital_recovery_per_saleable"],
            "Ex-factory price": u["ex_factory_price"],
            "Consumer retail": u["consumer_retail_price"],
            "EBITDA margin": u["ebitda_margin"],
        })
    unit_df = pd.DataFrame(table)
    unit_formats = {c: "{:,.0f}" for c in unit_df.columns if c not in ["Product", "EBITDA margin"]}
    unit_formats["EBITDA margin"] = "{:.1%}"
    st.dataframe(unit_df.style.format(unit_formats), hide_index=True, width="stretch")
    source_note("BOM inputs are recalculated from the workbook's post-tax USD values at the selected FX and freight rate. Material cost is grossed up for saleable yield in the investor model.")


def render_five_year_forecast(model: dict[str, Any]) -> None:
    page_header("Five-Year Forecast", "Integrated operating plan, P&L and free-cash-flow forecast.")
    rows = []
    for r in model["forecast"]:
        rows.append({
            "Year": r["year"],
            "Build units": r["build_units"],
            "Saleable units": r["saleable_units"],
            "Revenue": r["revenue"],
            "Materials": r["materials"],
            "Payroll": r["payroll"],
            "OPEX": r["opex"],
            "SG&A": r["sga"],
            "Warranty": r["warranty"],
            "EBITDA": r["ebitda"],
            "EBITDA margin": r["ebitda_margin"],
            "Depreciation": r["depreciation"],
            "EBIT": r["ebit"],
            "Interest": r["interest"],
            "Tax": r["corporate_tax"],
            "Net profit": r["net_profit"],
            "Project FCF": r["project_free_cash_flow"],
            "FCFE": r["free_cash_flow_to_equity"],
        })
    df = pd.DataFrame(rows)
    metric_row([
        ("Year 1 revenue", pkr(df.iloc[0]["Revenue"]), None),
        ("Year 1 EBITDA", pkr(df.iloc[0]["EBITDA"]), pct(df.iloc[0]["EBITDA margin"])),
        ("Year 5 revenue", pkr(df.iloc[-1]["Revenue"]), None),
        ("Year 5 net profit", pkr(df.iloc[-1]["Net profit"]), None),
    ])

    plot_df = df.melt(id_vars=["Year"], value_vars=["Revenue", "EBITDA", "Net profit"], var_name="Metric", value_name="PKR")
    st.plotly_chart(px.bar(plot_df, x="Year", y="PKR", color="Metric", barmode="group", title="Revenue, EBITDA and Net Profit"), width="stretch")
    st.dataframe(df.style.format({
        "Build units": "{:,.0f}", "Saleable units": "{:,.0f}", "Revenue": "{:,.0f}", "Materials": "{:,.0f}",
        "Payroll": "{:,.0f}", "OPEX": "{:,.0f}", "SG&A": "{:,.0f}", "Warranty": "{:,.0f}",
        "EBITDA": "{:,.0f}", "EBITDA margin": "{:.1%}", "Depreciation": "{:,.0f}", "EBIT": "{:,.0f}",
        "Interest": "{:,.0f}", "Tax": "{:,.0f}", "Net profit": "{:,.0f}", "Project FCF": "{:,.0f}", "FCFE": "{:,.0f}",
    }), hide_index=True, width="stretch")


def render_working_capital(model: dict[str, Any]) -> None:
    page_header("Working Capital", "Inventory, receivables and payables convert accounting profit into cash requirements.")
    rows = model["working_capital"]
    df = pd.DataFrame(rows).rename(columns={
        "year": "Year", "inventory": "Inventory", "receivables": "Receivables", "payables": "Payables",
        "net_working_capital": "Net working capital", "change_in_nwc": "Change in NWC", "cash_conversion_cycle": "Cash conversion cycle",
    })
    funding = model["funding"]
    metric_row([
        ("Initial working capital", pkr(funding["initial_working_capital"]), None),
        ("Inventory days", f"{model['assumptions']['inventory_days']:.0f}", None),
        ("Receivable days", f"{model['assumptions']['receivable_days']:.0f}", None),
        ("Payable days", f"{model['assumptions']['payable_days']:.0f}", None),
        ("Cash conversion cycle", f"{df.iloc[0]['Cash conversion cycle']:.0f} days", None),
    ])
    plot_df = df.melt(id_vars=["Year"], value_vars=["Inventory", "Receivables", "Payables", "Net working capital"], var_name="Component", value_name="PKR")
    st.plotly_chart(px.line(plot_df, x="Year", y="PKR", color="Component", markers=True, title="Working-Capital Build"), width="stretch")
    st.dataframe(df.style.format({"Inventory": "{:,.0f}", "Receivables": "{:,.0f}", "Payables": "{:,.0f}", "Net working capital": "{:,.0f}", "Change in NWC": "{:,.0f}", "Cash conversion cycle": "{:.0f}"}), hide_index=True, width="stretch")


def render_funding_cap_table(model: dict[str, Any]) -> None:
    page_header("Funding & Cap Table", "Initial capital requirement, debt/equity mix and director ownership.")
    f = model["funding"]
    metric_row([
        ("Base Excel CapEx", pkr(f["base_capex"]), None),
        ("CapEx contingency", pkr(f["capex_contingency"]), None),
        ("Initial working capital", pkr(f["initial_working_capital"]), None),
        ("Total funding", pkr(f["total_funding_required"]), None),
        ("Debt funding", pkr(f["debt_funding"]), pct(model["assumptions"]["debt_percent"])),
        ("Equity funding", pkr(f["equity_funding"]), None),
    ])

    sources = pd.DataFrame({"Source": ["Debt", "Equity"], "PKR": [f["debt_funding"], f["equity_funding"]]})
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(px.pie(sources, names="Source", values="PKR", title="Funding Sources", hole=0.45), width="stretch")
    with c2:
        cap_df = pd.DataFrame(model["cap_table"]).rename(columns={"investor": "Director / Investor", "ownership_share": "Ownership", "initial_contribution": "Initial contribution (PKR)"})
        st.subheader("Cap table")
        st.dataframe(cap_df.style.format({"Ownership": "{:.1%}", "Initial contribution (PKR)": "{:,.0f}"}), hide_index=True, width="stretch")

    debt_df = pd.DataFrame(model["debt_schedule"]).rename(columns={
        "year": "Year", "opening_debt": "Opening debt", "interest": "Interest", "principal_repayment": "Principal repayment", "closing_debt": "Closing debt"
    })
    st.subheader("Debt schedule")
    st.dataframe(debt_df.style.format({c: "{:,.0f}" for c in debt_df.columns if c != "Year"}), hide_index=True, width="stretch")


def render_investor_returns(base: dict[str, Any], model: dict[str, Any]) -> None:
    page_header("Investor Returns", "Project and equity return measures, including terminal value and cash distributions.")
    r = model["returns"]
    metric_row([
        ("Project IRR", pct(r["project_irr"]) if r["project_irr"] is not None else "—", None),
        ("Equity IRR", pct(r["equity_irr"]) if r["equity_irr"] is not None else "—", None),
        ("Project NPV", pkr(r["project_npv"]), None),
        ("Equity NPV", pkr(r["equity_npv"]), None),
        ("Equity MOIC", multiple(r["equity_moic"]), None),
        ("Equity payback", years(r["equity_payback"]), None),
        ("Terminal equity value", pkr(r["terminal_equity_value"]), None),
    ])

    cf_df = pd.DataFrame({
        "Period": ["Initial"] + [f"Year {i}" for i in range(1, len(r["equity_cash_flows"]))],
        "Project cash flow": r["project_cash_flows"],
        "Equity cash flow": r["equity_cash_flows"],
    })
    st.plotly_chart(px.bar(cf_df.melt(id_vars=["Period"], var_name="Cash flow", value_name="PKR"), x="Period", y="PKR", color="Cash flow", barmode="group", title="Investor Cash Flows"), width="stretch")
    st.dataframe(cf_df.style.format({"Project cash flow": "{:,.0f}", "Equity cash flow": "{:,.0f}"}), hide_index=True, width="stretch")

    st.subheader("Volume / price sensitivity — Equity IRR")
    with st.spinner("Calculating sensitivity matrix..."):
        sensitivity = calculate_sensitivity(base, model["assumptions"])
    z = [[v * 100 if v is not None else None for v in row] for row in sensitivity["equity_irr_matrix"]]
    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=[f"{x:.1%}" for x in sensitivity["price_factors"]],
        y=[f"{x:.0%}" for x in sensitivity["volume_factors"]],
        colorbar_title="Equity IRR %",
        text=[["—" if v is None else f"{v:.1f}%" for v in row] for row in z],
        texttemplate="%{text}",
    ))
    fig.update_layout(title="Equity IRR by Price and Volume Factor", xaxis_title="Retail price factor", yaxis_title="Volume factor")
    st.plotly_chart(fig, width="stretch")


def _actuals_template(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)


def render_actuals(model: dict[str, Any], template_path: str | Path) -> None:
    page_header("Actuals Data", "Load monthly production, purchasing, payroll, sales and cash data to compare against the investor plan.")
    template = _actuals_template(template_path)
    st.download_button("Download actuals CSV template", data=template.to_csv(index=False).encode("utf-8"), file_name="voltrides_actuals_template.csv", mime="text/csv")
    uploaded = st.file_uploader("Upload completed actuals CSV", type=["csv"])
    actuals = pd.read_csv(uploaded) if uploaded else template.copy()
    edited = st.data_editor(actuals, hide_index=True, width="stretch", num_rows="dynamic", key="actuals_editor")

    numeric_cols = [c for c in edited.columns if c not in ["period", "product"]]
    for col in numeric_cols:
        edited[col] = pd.to_numeric(edited[col], errors="coerce").fillna(0)
    populated = edited[(edited[numeric_cols].abs().sum(axis=1) > 0)]
    if populated.empty:
        st.info("Enter or upload actuals to activate plan-versus-actual analysis.")
        return

    actual_revenue = populated["net_company_revenue"].sum()
    actual_ebitda = actual_revenue - populated[["material_cogs", "payroll", "opex", "sga", "warranty"]].sum().sum()
    actual_cash = populated["customer_cash_collected"].sum() - populated["supplier_cash_paid"].sum() - populated["payroll"].sum() - populated["opex"].sum() - populated["capex"].sum()
    periods = max(populated["period"].nunique(), 1)
    plan_factor = min(periods / 12, 1)
    y1 = model["forecast"][0]
    metric_row([
        ("Actual net revenue", pkr(actual_revenue), f"Plan pro-rata {pkr(y1['revenue'] * plan_factor)}"),
        ("Actual EBITDA", pkr(actual_ebitda), f"Plan pro-rata {pkr(y1['ebitda'] * plan_factor)}"),
        ("Actual net cash movement", pkr(actual_cash), None),
        ("Actual units sold", f"{populated['units_sold'].sum():,.0f}", f"Plan pro-rata {y1['saleable_units'] * plan_factor:,.0f}"),
    ])

    monthly = populated.groupby("period", as_index=False).agg({
        "net_company_revenue": "sum", "material_cogs": "sum", "payroll": "sum", "opex": "sum", "sga": "sum", "warranty": "sum",
        "units_built": "sum", "units_sold": "sum", "customer_cash_collected": "sum", "supplier_cash_paid": "sum", "capex": "sum",
    })
    monthly["EBITDA"] = monthly["net_company_revenue"] - monthly[["material_cogs", "payroll", "opex", "sga", "warranty"]].sum(axis=1)
    st.plotly_chart(px.bar(monthly.melt(id_vars=["period"], value_vars=["net_company_revenue", "EBITDA"], var_name="Metric", value_name="PKR"), x="period", y="PKR", color="Metric", barmode="group", title="Monthly Actual Revenue and EBITDA"), width="stretch")
    st.dataframe(monthly, hide_index=True, width="stretch")


def render_investor_dashboard(base: dict[str, Any], model: dict[str, Any]) -> None:
    page_header("Investor Dashboard", f"Integrated investor view based on {model['source_file']}.")
    kpis = investor_kpis(model)
    for start in range(0, len(kpis), 4):
        metric_row(kpis[start:start + 4])

    forecast = pd.DataFrame([{
        "Year": r["year"], "Revenue": r["revenue"], "EBITDA": r["ebitda"], "Net profit": r["net_profit"],
        "Project FCF": r["project_free_cash_flow"], "Saleable units": r["saleable_units"], "Headcount": r["capacity"]["total_headcount"],
    } for r in model["forecast"]])
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(px.bar(forecast.melt(id_vars=["Year"], value_vars=["Revenue", "EBITDA", "Net profit"], var_name="Metric", value_name="PKR"), x="Year", y="PKR", color="Metric", barmode="group", title="Earnings Growth"), width="stretch")
    with c2:
        cash = forecast.copy()
        cash["Cumulative project FCF"] = cash["Project FCF"].cumsum() - model["funding"]["total_funding_required"]
        st.plotly_chart(px.line(cash, x="Year", y="Cumulative project FCF", markers=True, title="Cumulative Project Cash Recovery"), width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        unit = model["year1_unit_economics"]
        unit_df = pd.DataFrame([
            {"Product": p, "Consumer retail": unit[p]["consumer_retail_price"], "Operating cost": unit[p]["operating_cost_to_serve"], "EBITDA / bike": unit[p]["ebitda_per_saleable"]}
            for p in ["X1", "X7"]
        ])
        st.plotly_chart(px.bar(unit_df.melt(id_vars=["Product"], var_name="Metric", value_name="PKR"), x="Product", y="PKR", color="Metric", barmode="group", title="Year 1 Unit Economics"), width="stretch")
    with c2:
        funding = model["funding"]
        funding_df = pd.DataFrame({"Component": ["Project CapEx", "Initial working capital", "Pre-operating cost"], "PKR": [funding["project_capex"], funding["initial_working_capital"], funding["pre_operating_cost"]]})
        st.plotly_chart(px.pie(funding_df, names="Component", values="PKR", hole=0.45, title="Initial Funding Requirement"), width="stretch")

    y1 = model["forecast"][0]
    alerts = []
    if model["assumptions"]["pricing_mode"] == "Workbook cost-plus (investor adjusted)":
        alerts.append("The current return case uses a cost-derived retail price; market demand at that price is not independently validated.")
    if y1["ebitda"] < 0:
        alerts.append("Year 1 EBITDA is negative under the selected assumptions.")
    if y1["capacity"]["capacity_utilization"] > 1:
        alerts.append("The Year 1 plan exceeds calculated staffed capacity.")
    if model["break_even"]["break_even_saleable_units"] > y1["saleable_units"]:
        alerts.append("Year 1 saleable units are below operating break-even.")
    if model["returns"]["equity_irr"] is None or model["returns"]["equity_irr"] < model["assumptions"]["wacc"]:
        alerts.append("Equity IRR does not currently exceed the selected hurdle rate.")
    if not alerts:
        st.success("The selected case clears the core operating, capacity and return checks.")
    else:
        st.markdown("<div class='warning-callout'><b>Investor attention:</b><br>" + "<br>".join(f"• {x}" for x in alerts) + "</div>", unsafe_allow_html=True)

    st.subheader("Automated Investor Commentary")
    insights = generate_investor_insights(base, model)
    for insight in insights:
        icon = {"positive": "✅", "warning": "⚠️", "negative": "🔴", "neutral": "ℹ️"}.get(insight["severity"], "ℹ️")
        st.markdown(f"**{icon} {insight['title']}**  \n{insight['text']}")

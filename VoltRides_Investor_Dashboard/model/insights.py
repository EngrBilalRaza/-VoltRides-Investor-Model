from __future__ import annotations

from copy import deepcopy
from typing import Any

from .engine import calculate_model, safe_div
from .formatting import pct, pkr


def generate_investor_insights(base: dict[str, Any], model: dict[str, Any]) -> list[dict[str, str]]:
    a = model["assumptions"]
    y1 = model["forecast"][0]
    y5 = model["forecast"][-1]
    funding = model["funding"]
    returns = model["returns"]
    break_even = model["break_even"]
    insights: list[dict[str, str]] = []

    if a["pricing_mode"] == "Workbook cost-plus (investor adjusted)":
        insights.append({
            "severity": "warning",
            "title": "Pricing is model-derived, not demand-validated",
            "text": "The current return case sets retail prices from cost plus markup. Investor approval should also test independently validated market prices and demand elasticity.",
        })

    break_even_cover = safe_div(y1["saleable_units"], break_even["break_even_saleable_units"])
    insights.append({
        "severity": "positive" if break_even_cover >= 1 else "negative",
        "title": "Year 1 break-even coverage",
        "text": f"Planned saleable units cover operating break-even by {break_even_cover:.2f}x. Break-even is approximately {break_even['break_even_saleable_units']:,.0f} saleable bikes.",
    })

    wc_share = safe_div(funding["initial_working_capital"], funding["total_funding_required"])
    insights.append({
        "severity": "warning" if wc_share > 0.40 else "neutral",
        "title": "Working capital is a major funding driver",
        "text": f"Initial working capital is {pkr(funding['initial_working_capital'])}, or {pct(wc_share)} of total initial funding. Supplier credit and inventory terms materially affect equity required.",
    })

    cap = y1["capacity"]
    capacity_cover = safe_div(cap["staffed_capacity"], y1["build_units"])
    insights.append({
        "severity": "positive" if capacity_cover >= 1 else "negative",
        "title": "Operational capacity check",
        "text": f"Year 1 staffed capacity is approximately {cap['staffed_capacity']:,.0f} builds versus a plan of {y1['build_units']:,.0f}. The calculated bottleneck is {cap['bottleneck']}.",
    })

    if returns.get("equity_irr") is None:
        severity = "negative"
        return_text = "Equity IRR is not measurable because the modeled equity cash flows do not recover the investment within the forecast and terminal case."
    else:
        severity = "positive" if returns["equity_irr"] >= a["wacc"] else "warning"
        return_text = f"Modeled equity IRR is {pct(returns['equity_irr'])} versus a {pct(a['wacc'])} hurdle rate, with an equity MOIC of {returns['equity_moic']:.1f}x."
    insights.append({"severity": severity, "title": "Return hurdle", "text": return_text})

    trial = deepcopy(a)
    trial["base_fx"] = float(a["base_fx"]) * 1.10
    fx_model = calculate_model(base, trial)
    fx_delta = fx_model["forecast"][0]["ebitda"] - y1["ebitda"]
    insights.append({
        "severity": "warning" if fx_delta < 0 else "neutral",
        "title": "10% FX stress",
        "text": f"A 10% weaker PKR changes Year 1 EBITDA by {pkr(fx_delta)}. Imported BOM exposure remains one of the strongest investor sensitivities.",
    })

    ebitda_growth = safe_div(y5["ebitda"] - y1["ebitda"], abs(y1["ebitda"]) if y1["ebitda"] else 1)
    insights.append({
        "severity": "positive" if y5["ebitda"] > y1["ebitda"] else "negative",
        "title": "Five-year operating leverage",
        "text": f"EBITDA moves from {pkr(y1['ebitda'])} in Year 1 to {pkr(y5['ebitda'])} in Year 5, a change of {pct(ebitda_growth)} relative to the Year 1 base.",
    })
    return insights

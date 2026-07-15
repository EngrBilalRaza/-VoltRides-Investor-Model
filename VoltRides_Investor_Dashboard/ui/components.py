from __future__ import annotations

import math
from typing import Any

import pandas as pd
import streamlit as st

from model.formatting import multiple, pct, pkr, years


NAVY = "#0B1F33"
BLUE = "#1F6FEB"
TEAL = "#0E9F6E"
AMBER = "#D97706"
RED = "#C2413B"
LIGHT = "#F5F7FA"


def inject_css() -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{ background: {LIGHT}; }}
        .block-container {{ padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px; }}
        h1, h2, h3 {{ color: {NAVY}; }}
        [data-testid="stSidebar"] {{ background: {NAVY}; }}
        [data-testid="stSidebar"] * {{ color: white; }}
        [data-testid="stMetric"] {{
            background: white; border: 1px solid #DFE5EC; border-radius: 12px;
            padding: 14px 16px; box-shadow: 0 2px 7px rgba(11,31,51,0.05);
        }}
        div[data-testid="stDataFrame"] {{ border: 1px solid #DFE5EC; border-radius: 10px; }}
        .source-note {{ color: #667085; font-size: 0.82rem; }}
        .callout {{ background: white; border-left: 5px solid {BLUE}; padding: 12px 16px;
                    border-radius: 8px; border-top: 1px solid #E6EAF0;
                    border-right: 1px solid #E6EAF0; border-bottom: 1px solid #E6EAF0; }}
        .warning-callout {{ background: #FFF8E6; border-left: 5px solid {AMBER}; padding: 12px 16px;
                    border-radius: 8px; }}
        .negative {{ color: {RED}; font-weight: 600; }}
        .positive {{ color: {TEAL}; font-weight: 600; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def source_note(text: str) -> None:
    st.markdown(f'<div class="source-note">{text}</div>', unsafe_allow_html=True)


def metric_row(items: list[tuple[str, Any, str | None]], columns: int | None = None) -> None:
    cols = st.columns(columns or len(items))
    for col, (label, value, delta) in zip(cols, items):
        col.metric(label, value, delta)


def format_money_df(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    styled = df.copy()
    for column in columns:
        if column in styled:
            styled[column] = styled[column].map(lambda x: pkr(float(x)) if pd.notna(x) else "—")
    return styled


def investor_kpis(model: dict[str, Any]) -> list[tuple[str, str, str | None]]:
    forecast = model["forecast"]
    returns = model["returns"]
    funding = model["funding"]
    break_even = model["break_even"]
    y1 = forecast[0]
    y5 = forecast[-1]
    return [
        ("Total funding required", pkr(funding["total_funding_required"]), None),
        ("Year 1 EBITDA", pkr(y1["ebitda"]), pct(y1["ebitda_margin"])),
        ("Year 5 EBITDA", pkr(y5["ebitda"]), pct(y5["ebitda_margin"])),
        ("Break-even saleable units", f"{break_even['break_even_saleable_units']:,.0f}", None),
        ("Equity IRR", pct(returns["equity_irr"]) if returns["equity_irr"] is not None else "—", None),
        ("Equity MOIC", multiple(returns["equity_moic"]), None),
        ("Equity payback", years(returns["equity_payback"]), None),
    ]


def numeric_table(rows: list[dict[str, Any]], columns: list[str] | None = None) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    return df[columns] if columns else df


def finite_or_none(value: float) -> float | None:
    return value if value is not None and math.isfinite(value) else None

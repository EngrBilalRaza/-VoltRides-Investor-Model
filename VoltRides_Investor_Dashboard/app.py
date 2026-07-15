from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

import streamlit as st

from model.defaults import make_default_assumptions
from model.engine import calculate_model
from model.source_mapping import extract_model_base, load_model_base
from ui.components import inject_css, investor_kpis, metric_row
from ui.pages import (
    render_actuals,
    render_controls,
    render_five_year_forecast,
    render_funding_cap_table,
    render_investor_dashboard,
    render_investor_returns,
    render_operational_capacity,
    render_unit_economics,
    render_working_capital,
)


ROOT = Path(__file__).resolve().parent
DEFAULT_WORKBOOK = ROOT / "data" / "VoltRides_Plant_Master_v4_10_July_2026.xlsx"
FALLBACK_JSON = ROOT / "data" / "fallback_model_base.json"
ACTUALS_TEMPLATE = ROOT / "data" / "actuals_template.csv"


st.set_page_config(
    page_title="VoltRides Investor Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()


@st.cache_data(show_spinner=False)
def load_default_base() -> dict:
    return load_model_base(DEFAULT_WORKBOOK, FALLBACK_JSON)


@st.cache_data(show_spinner=False)
def load_uploaded_base(file_bytes: bytes) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=True) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        return extract_model_base(tmp.name)


st.sidebar.markdown("# ⚡ VoltRides")
st.sidebar.caption("Investor Model & AI-ready Dashboard")
uploaded_workbook = st.sidebar.file_uploader("Replace source workbook", type=["xlsx"], help="The uploaded workbook must retain the source sheet names and mapped cells.")
if uploaded_workbook:
    workbook_bytes = uploaded_workbook.getvalue()
    try:
        base = load_uploaded_base(workbook_bytes)
        source_token = hashlib.sha256(workbook_bytes).hexdigest()
        base["source_file"] = uploaded_workbook.name
    except Exception as exc:
        st.sidebar.error(f"Could not read the uploaded workbook: {exc}")
        base = load_default_base()
        source_token = "bundled-workbook"
else:
    base = load_default_base()
    source_token = "bundled-workbook"

if st.session_state.get("source_token") != source_token:
    st.session_state["source_token"] = source_token
    st.session_state["assumptions"] = make_default_assumptions(base)

if "assumptions" not in st.session_state:
    st.session_state["assumptions"] = make_default_assumptions(base)

if st.sidebar.button("Reset investor assumptions", width="stretch"):
    st.session_state["assumptions"] = make_default_assumptions(base)
    st.rerun()

pages = [
    "Investor Dashboard",
    "Dashboard Controls",
    "Operational Capacity",
    "Unit Economics",
    "Five-Year Forecast",
    "Working Capital",
    "Funding & Cap Table",
    "Investor Returns",
    "Actuals Data",
]
page = st.sidebar.radio("Navigate", pages)
st.sidebar.divider()
st.sidebar.caption(f"Excel source: {base['source_file']}")
st.sidebar.download_button(
    "Download bundled source workbook",
    data=DEFAULT_WORKBOOK.read_bytes(),
    file_name=DEFAULT_WORKBOOK.name,
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
)
st.sidebar.caption("All PKR figures are nominal unless stated otherwise.")

a = st.session_state["assumptions"]

if page == "Dashboard Controls":
    render_controls(base, a)
    st.session_state["assumptions"] = a
    model = calculate_model(base, a)
    st.divider()
    st.subheader("Live investor outcome")
    for start in range(0, len(investor_kpis(model)), 4):
        metric_row(investor_kpis(model)[start:start + 4])
else:
    model = calculate_model(base, a)
    if page == "Investor Dashboard":
        render_investor_dashboard(base, model)
    elif page == "Operational Capacity":
        render_operational_capacity(base, model)
    elif page == "Unit Economics":
        render_unit_economics(base, model)
    elif page == "Five-Year Forecast":
        render_five_year_forecast(model)
    elif page == "Working Capital":
        render_working_capital(model)
    elif page == "Funding & Cap Table":
        render_funding_cap_table(model)
    elif page == "Investor Returns":
        render_investor_returns(base, model)
    elif page == "Actuals Data":
        render_actuals(model, ACTUALS_TEMPLATE)

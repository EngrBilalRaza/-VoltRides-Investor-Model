from pathlib import Path

from model.defaults import make_default_assumptions
from model.engine import calculate_model
from model.source_mapping import extract_model_base


ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "VoltRides_Plant_Master_v4_10_July_2026.xlsx"


def test_excel_baseline_is_loaded():
    base = extract_model_base(WORKBOOK)
    assert base["global"]["annual_build_volume"] == 600
    assert round(base["global"]["saleable_yield"], 2) == 0.97
    assert base["capex"]["project_total"] == 20_628_000
    assert base["labour"]["annual_total"] == 13_800_000
    assert round(base["opex"]["annual_total"]) == 13_508_260


def test_full_investor_model_runs():
    base = extract_model_base(WORKBOOK)
    assumptions = make_default_assumptions(base)
    model = calculate_model(base, assumptions)
    assert len(model["forecast"]) == 5
    assert model["funding"]["total_funding_required"] > base["capex"]["project_total"]
    assert model["forecast"][0]["saleable_units"] == 582
    assert model["year1_unit_economics"]["X1"]["consumer_retail_price"] > 0
    assert model["break_even"]["break_even_saleable_units"] > 0

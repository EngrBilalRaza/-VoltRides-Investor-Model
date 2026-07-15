from __future__ import annotations

from pathlib import Path
from typing import Any

from .xlsx_reader import XlsxReader, load_json


SOURCE_CELLS = {
    "annual_build_volume": "'12. Costing Inputs'!C7",
    "saleable_yield": "'12. Costing Inputs'!C8",
    "design_capacity": "'12. Costing Inputs'!C10",
    "wacc": "'12. Costing Inputs'!C15",
    "sga_per_bike": "'12. Costing Inputs'!C19",
    "warranty_per_bike": "'12. Costing Inputs'!C20",
    "manufacturer_markup": "'12. Costing Inputs'!C21",
    "dealer_markup": "'12. Costing Inputs'!C22",
    "gst": "'12. Costing Inputs'!C23",
    "maintenance_rate": "'12. Costing Inputs'!C27",
    "insurance_rate": "'12. Costing Inputs'!C28",
    "inbound_freight_rate": "'12. Costing Inputs'!C29",
    "benchmark_retail_price": "'12. Costing Inputs'!C33",
    "target_margin": "'12. Costing Inputs'!C34",
    "batch_size": "'12. Costing Inputs'!C40",
    "batches_per_year": "'12. Costing Inputs'!C41",
    "build_window_months": "'12. Costing Inputs'!C42",
    "working_days_per_month": "'12. Costing Inputs'!C43",
    "takt_minutes": "'12. Costing Inputs'!C45",
    "shift_minutes": "'12. Costing Inputs'!C44 × C45",
    "project_capex": "'10. CapEx Summary'!D14",
    "equipment_capex": "'10. CapEx Summary'!D8",
    "recovery_years": "'13. CapEx Recovery'!C8",
    "annual_labour": "'7. Labour Cost'!G60",
    "annual_opex": "'14. Operating Cost (OPEX)'!D20",
}


DEFAULT_VARIABLE_SHARES = {
    "Electricity (power)": 0.70,
    "Gas / fuel (paint ovens, heat chambers)": 0.80,
    "Water": 0.80,
    "Paint, phosphate & finishing chemicals": 1.00,
    "Welding consumables (wire / gas)": 1.00,
    "Packaging & dispatch consumables": 1.00,
    "Maintenance & spares": 0.30,
    "Building rent / lease": 0.00,
    "Insurance (plant, inventory, WC)": 0.00,
    "IT, telecom & software (incl. ERP AMC)": 0.10,
    "Office, admin, travel, professional fees": 0.10,
    "Inbound freight & clearing (if not in BOM)": 1.00,
    "Scrap / rework allowance (non-material)": 1.00,
    "Contingency / other": 0.20,
}


def _source(sheet: str, cell: str) -> str:
    return f"'{sheet}'!{cell}"


def _value(reader: XlsxReader, sheet: str, cell: str, default: float = 0.0) -> float:
    value = reader.cell(sheet, cell, default)
    return float(default if value is None else value)


def extract_model_base(xlsx_path: str | Path) -> dict[str, Any]:
    with XlsxReader(xlsx_path) as reader:
        costing = "12. Costing Inputs"
        capex_recovery = "13. CapEx Recovery"
        opex_sheet = "14. Operating Cost (OPEX)"
        capex_sheet = "10. CapEx Summary"
        labour_sheet = "7. Labour Cost"

        global_inputs = {
            "annual_build_volume": _value(reader, costing, "C7"),
            "saleable_yield": _value(reader, costing, "C8"),
            "design_capacity": _value(reader, costing, "C10"),
            "wacc": _value(reader, costing, "C15"),
            "sga_per_bike": _value(reader, costing, "C19"),
            "warranty_per_bike": _value(reader, costing, "C20"),
            "manufacturer_markup": _value(reader, costing, "C21"),
            "dealer_markup": _value(reader, costing, "C22"),
            "gst": _value(reader, costing, "C23"),
            "maintenance_rate": _value(reader, costing, "C27"),
            "insurance_rate": _value(reader, costing, "C28"),
            "inbound_freight_rate": _value(reader, costing, "C29"),
            "benchmark_retail_price": _value(reader, costing, "C33"),
            "target_margin": _value(reader, costing, "C34"),
            "batch_size": _value(reader, costing, "C40"),
            "batches_per_year": _value(reader, costing, "C41"),
            "build_window_months": _value(reader, costing, "C42"),
            "working_days_per_month": _value(reader, costing, "C43"),
            "bikes_per_day": _value(reader, costing, "C44"),
            "takt_minutes": _value(reader, costing, "C45"),
            "shift_minutes": _value(reader, costing, "C44") * _value(reader, costing, "C45"),
        }

        capex_lines = []
        for row in range(6, 14):
            name = reader.cell(capex_sheet, f"C{row}")
            if not name:
                continue
            capex_lines.append({
                "name": str(name),
                "amount": _value(reader, capex_sheet, f"D{row}"),
                "note": reader.cell(capex_sheet, f"F{row}") or "",
                "source": _source(capex_sheet, f"D{row}"),
            })

        opex_lines = []
        for row in range(6, 20):
            name = reader.cell(opex_sheet, f"C{row}")
            if not name:
                continue
            name = str(name)
            opex_lines.append({
                "name": name,
                "amount": _value(reader, opex_sheet, f"D{row}"),
                "basis": reader.cell(opex_sheet, f"E{row}") or "",
                "note": reader.cell(opex_sheet, f"F{row}") or "",
                "variable_share": DEFAULT_VARIABLE_SHARES.get(name, 0.0),
                "source": _source(opex_sheet, f"D{row}"),
            })

        labour_roles = []
        for row in range(27, 59):
            role = reader.cell(labour_sheet, f"C{row}")
            if not role:
                continue
            labour_roles.append({
                "role": str(role),
                "skill": reader.cell(labour_sheet, f"D{row}") or "",
                "base_count": _value(reader, labour_sheet, f"E{row}"),
                "monthly_rate": _value(reader, labour_sheet, f"F{row}"),
                "notes": reader.cell(labour_sheet, f"H{row}") or "",
                "count_source": _source(labour_sheet, f"E{row}"),
                "rate_source": _source(labour_sheet, f"F{row}"),
            })

        subassembly = []
        sub_sheet = "4. Sub-Assemblies"
        for row in range(6, 15):
            station = reader.cell(sub_sheet, f"B{row}")
            if not station:
                continue
            subassembly.append({
                "station": station,
                "description": reader.cell(sub_sheet, f"C{row}") or "",
                "skill": reader.cell(sub_sheet, f"E{row}") or "",
                "worker": reader.cell(sub_sheet, f"F{row}") or "",
                "minutes": _value(reader, sub_sheet, f"G{row}"),
                "source": _source(sub_sheet, f"G{row}"),
            })

        mainline = []
        main_sheet = "5. Main Assembly Line"
        for row in range(6, 12):
            station = reader.cell(main_sheet, f"B{row}")
            if not station:
                continue
            mainline.append({
                "station": station,
                "description": reader.cell(main_sheet, f"C{row}") or "",
                "skill": reader.cell(main_sheet, f"D{row}") or "",
                "worker": reader.cell(main_sheet, f"F{row}") or "",
                "minutes": _value(reader, main_sheet, f"G{row}"),
                "source": _source(main_sheet, f"G{row}"),
            })

        bom: dict[str, Any] = {}
        for product, sheet in (("X1", "15. X1 BOM (Material)"), ("X7", "15.1 X7- BOM (Material) ")):
            fx = _value(reader, sheet, "F13")
            tiers = {}
            for moq, column in ((100, "F"), (500, "H"), (1000, "J")):
                tiers[str(moq)] = {
                    "post_tax_usd": _value(reader, sheet, f"{column}14"),
                    "material_pkr_cached": _value(reader, sheet, f"{column}17"),
                    "source_usd": _source(sheet, f"{column}14"),
                    "source_pkr": _source(sheet, f"{column}17"),
                }
            bom[product] = {"base_fx": fx, "tiers": tiers}

        return {
            "source_file": Path(xlsx_path).name,
            "source_cells": SOURCE_CELLS,
            "global": global_inputs,
            "capex": {
                "project_total": _value(reader, capex_sheet, "D14"),
                "equipment_subtotal": _value(reader, capex_sheet, "D8"),
                "recovery_years": _value(reader, capex_recovery, "C8"),
                "lines": capex_lines,
            },
            "opex": {
                "annual_total": _value(reader, opex_sheet, "D20"),
                "lines": opex_lines,
            },
            "labour": {
                "annual_total": _value(reader, labour_sheet, "G60"),
                "roles": labour_roles,
            },
            "operations": {
                "subassembly": subassembly,
                "mainline": mainline,
                "working_days_per_month": global_inputs["working_days_per_month"],
                "shift_minutes": global_inputs["shift_minutes"],
            },
            "bom": bom,
        }


def load_model_base(xlsx_path: str | Path, fallback_json: str | Path | None = None) -> dict[str, Any]:
    try:
        return extract_model_base(xlsx_path)
    except Exception:
        if fallback_json and Path(fallback_json).exists():
            return load_json(fallback_json)
        raise

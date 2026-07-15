from __future__ import annotations

import json
import posixpath
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from xml.etree import ElementTree as ET


CELL_RE = re.compile(r"^([A-Z]+)(\d+)$")


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _coerce_number(raw: str | None) -> Any:
    if raw is None or raw == "":
        return None
    try:
        number = float(raw)
    except ValueError:
        return raw
    return int(number) if number.is_integer() else number


@dataclass(frozen=True)
class CellRecord:
    address: str
    value: Any
    formula: str | None = None


class XlsxReader:
    """Small, dependency-free XLSX reader for the model's mapped source cells.

    It reads cell values and cached formula results directly from the XLSX XML.
    It intentionally does not attempt to recalculate arbitrary Excel formulas.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(self.path)
        self._zip = zipfile.ZipFile(self.path)
        self._shared_strings = self._load_shared_strings()
        self._sheet_paths = self._load_sheet_paths()
        self._sheet_cache: dict[str, dict[str, CellRecord]] = {}

    def close(self) -> None:
        self._zip.close()

    def __enter__(self) -> "XlsxReader":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @property
    def sheet_names(self) -> list[str]:
        return list(self._sheet_paths)

    def _load_shared_strings(self) -> list[str]:
        try:
            root = ET.fromstring(self._zip.read("xl/sharedStrings.xml"))
        except KeyError:
            return []
        strings: list[str] = []
        for si in root:
            if _local_name(si.tag) != "si":
                continue
            parts = [node.text or "" for node in si.iter() if _local_name(node.tag) == "t"]
            strings.append("".join(parts))
        return strings

    def _load_sheet_paths(self) -> dict[str, str]:
        workbook = ET.fromstring(self._zip.read("xl/workbook.xml"))
        rels = ET.fromstring(self._zip.read("xl/_rels/workbook.xml.rels"))
        rel_map: dict[str, str] = {}
        for rel in rels:
            if _local_name(rel.tag) != "Relationship":
                continue
            target = rel.attrib.get("Target", "")
            if target.startswith("/"):
                path = target.lstrip("/")
            else:
                path = posixpath.normpath(posixpath.join("xl", target))
            rel_map[rel.attrib.get("Id", "")] = path

        result: dict[str, str] = {}
        for node in workbook.iter():
            if _local_name(node.tag) != "sheet":
                continue
            name = node.attrib["name"]
            rel_id = next((v for k, v in node.attrib.items() if k.endswith("}id")), None)
            if rel_id and rel_id in rel_map:
                result[name] = rel_map[rel_id]
        return result

    def _load_sheet(self, sheet_name: str) -> dict[str, CellRecord]:
        if sheet_name in self._sheet_cache:
            return self._sheet_cache[sheet_name]
        if sheet_name not in self._sheet_paths:
            raise KeyError(f"Worksheet not found: {sheet_name}")

        root = ET.fromstring(self._zip.read(self._sheet_paths[sheet_name]))
        records: dict[str, CellRecord] = {}
        for cell in root.iter():
            if _local_name(cell.tag) != "c":
                continue
            address = cell.attrib.get("r")
            if not address:
                continue
            cell_type = cell.attrib.get("t")
            formula: str | None = None
            raw_value: str | None = None
            inline_parts: list[str] = []
            for child in cell:
                name = _local_name(child.tag)
                if name == "f":
                    formula = child.text
                elif name == "v":
                    raw_value = child.text
                elif name == "is":
                    inline_parts = [n.text or "" for n in child.iter() if _local_name(n.tag) == "t"]

            if cell_type == "s":
                index = int(raw_value or 0)
                value = self._shared_strings[index] if index < len(self._shared_strings) else None
            elif cell_type == "inlineStr":
                value = "".join(inline_parts)
            elif cell_type == "b":
                value = raw_value == "1"
            elif cell_type in {"str", "e"}:
                value = raw_value
            else:
                value = _coerce_number(raw_value)
            records[address] = CellRecord(address=address, value=value, formula=formula)

        self._sheet_cache[sheet_name] = records
        return records

    def cell(self, sheet_name: str, address: str, default: Any = None) -> Any:
        return self._load_sheet(sheet_name).get(address, CellRecord(address, default)).value

    def formula(self, sheet_name: str, address: str) -> str | None:
        record = self._load_sheet(sheet_name).get(address)
        return record.formula if record else None

    def row(self, sheet_name: str, row_number: int, columns: Iterable[str]) -> list[Any]:
        return [self.cell(sheet_name, f"{column}{row_number}") for column in columns]


def save_json(data: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))

"""Typed dataset templates, CSV/XLSX parsing, column mapping, strict validation, and PDF suggestion extraction."""

import csv
import io
import re
import zipfile
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

try:
    import openpyxl  # type: ignore

    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

VALID_DATASET_TYPES = ("suppliers", "inventory", "financials", "links")

# Canonical field specifications per dataset type.
# Each entry: {key, label, type, required, hints, min, max, example}
DATASET_SCHEMAS: Dict[str, List[Dict[str, Any]]] = {
    "suppliers": [
        {"key": "supplier_id", "label": "Supplier ID", "type": "str", "required": True, "hints": ("supplier_id", "vendor_id", "supp_id", "code", "id"), "example": "VEND-101"},
        {"key": "name", "label": "Supplier Name", "type": "str", "required": True, "hints": ("supplier_name", "vendor_name", "supplier", "vendor", "company", "name"), "example": "Acme Components Ltd"},
        {"key": "country", "label": "Country / Region", "type": "str", "required": False, "hints": ("country", "region", "location", "geography"), "example": "Germany"},
        {"key": "category", "label": "Category", "type": "str", "required": False, "hints": ("category", "commodity", "type", "segment"), "example": "Electronics"},
        {"key": "tier", "label": "Tier (1-5)", "type": "int", "required": False, "min": 1, "max": 5, "hints": ("tier", "supplier_tier"), "example": 1},
        {"key": "lead_time_days", "label": "Lead Time (days)", "type": "int", "required": False, "min": 0, "hints": ("lead_time_days", "lead_time", "leadtime"), "example": 30},
        {"key": "single_source", "label": "Single Source (true/false)", "type": "bool", "required": False, "hints": ("single_source", "sole_source", "exclusive"), "example": "true"},
        {"key": "financial_rating", "label": "Financial Rating", "type": "str", "required": False, "hints": ("financial_rating", "credit_rating", "rating"), "example": "A"},
        {"key": "reliability_score", "label": "Reliability Score (0-1)", "type": "float", "required": False, "min": 0.0, "max": 1.0, "hints": ("reliability_score", "reliability", "otd", "on_time_rate"), "example": 0.94},
        {"key": "annual_spend", "label": "Annual Spend", "type": "float", "required": False, "min": 0.0, "hints": ("annual_spend_usd", "annual_spend", "spend", "amount", "value_usd", "revenue"), "example": 2500000},
        {"key": "currency", "label": "Currency (ISO 3-letter)", "type": "currency", "required": False, "hints": ("currency", "curr", "ccy"), "example": "USD"},
    ],
    "inventory": [
        {"key": "part_id", "label": "Part / SKU ID", "type": "str", "required": True, "hints": ("part_id", "sku", "item_id", "material_id", "code"), "example": "PART-101"},
        {"key": "part_name", "label": "Part Name", "type": "str", "required": True, "hints": ("part_name", "item_name", "description", "material_name", "name"), "example": "Control Board v2"},
        {"key": "supplier_id", "label": "Primary Supplier ID", "type": "str", "required": False, "hints": ("supplier_id", "vendor_id", "primary_supplier"), "example": "VEND-101"},
        {"key": "current_stock_units", "label": "On-Hand Stock", "type": "float", "required": False, "min": 0.0, "hints": ("current_stock_units", "current_stock", "on_hand", "stock", "quantity", "qty"), "example": 1200},
        {"key": "safety_stock_units", "label": "Safety Stock", "type": "float", "required": False, "min": 0.0, "hints": ("safety_stock_units", "safety_stock", "min_stock", "buffer_stock"), "example": 400},
        {"key": "daily_consumption_units", "label": "Daily Consumption", "type": "float", "required": False, "min": 0.0, "hints": ("daily_consumption_units", "daily_consumption", "daily_usage", "burn_rate"), "example": 50},
        {"key": "reorder_lead_time_days", "label": "Reorder Lead Time (days)", "type": "int", "required": False, "min": 0, "hints": ("reorder_lead_time_days", "lead_time_days", "lead_time"), "example": 28},
        {"key": "unit_cost", "label": "Unit Cost", "type": "float", "required": False, "min": 0.0, "hints": ("unit_cost_usd", "unit_cost", "cost_per_unit", "price"), "example": 85.0},
        {"key": "finished_product", "label": "Finished Product", "type": "str", "required": False, "hints": ("finished_product", "product_name", "product", "assembly"), "example": "Widget Pro"},
        {"key": "daily_revenue_impact", "label": "Daily Revenue Impact", "type": "float", "required": False, "min": 0.0, "hints": ("daily_revenue_impact_usd", "daily_revenue_impact", "daily_revenue", "rev_per_day"), "example": 40000},
        {"key": "currency", "label": "Currency (ISO 3-letter)", "type": "currency", "required": False, "hints": ("currency", "curr", "ccy"), "example": "USD"},
        {"key": "unit_of_measure", "label": "Unit of Measure", "type": "str", "required": False, "hints": ("unit_of_measure", "uom", "unit", "units"), "example": "units"},
    ],
    "financials": [
        {"key": "period", "label": "Reporting Period", "type": "str", "required": True, "hints": ("period", "fiscal_period", "quarter", "reporting_period"), "example": "2025-Q1"},
        {"key": "entity_name", "label": "Entity Name", "type": "str", "required": False, "hints": ("entity_name", "entity", "company", "company_name"), "example": "Northstar Robotics"},
        {"key": "period_start", "label": "Period Start Date", "type": "date", "required": False, "hints": ("period_start", "start_date", "from_date"), "example": "2025-01-01"},
        {"key": "period_end", "label": "Period End Date", "type": "date", "required": False, "hints": ("period_end", "end_date", "to_date"), "example": "2025-03-31"},
        {"key": "days_in_period", "label": "Days in Period", "type": "int", "required": False, "min": 1, "max": 366, "hints": ("days_in_period", "period_days", "days"), "example": 90},
        {"key": "currency", "label": "Currency (ISO 3-letter)", "type": "currency", "required": False, "hints": ("currency", "curr", "ccy"), "example": "USD"},
        {"key": "revenue", "label": "Revenue", "type": "float", "required": False, "hints": ("revenue", "sales", "net_sales", "total_revenue"), "example": 12000000},
        {"key": "cogs", "label": "COGS", "type": "float", "required": False, "hints": ("cogs", "cost_of_goods_sold", "cost_of_sales"), "example": 7800000},
        {"key": "gross_profit", "label": "Gross Profit", "type": "float", "required": False, "hints": ("gross_profit", "gp"), "example": 4200000},
        {"key": "operating_expenses", "label": "Operating Expenses", "type": "float", "required": False, "hints": ("operating_expenses", "opex"), "example": 2400000},
        {"key": "operating_income", "label": "Operating Income (EBIT)", "type": "float", "required": False, "hints": ("operating_income", "ebit", "operating_profit"), "example": 1800000},
        {"key": "net_income", "label": "Net Income", "type": "float", "required": False, "hints": ("net_income", "net_profit", "profit_after_tax"), "example": 1350000},
        {"key": "cash_and_equivalents", "label": "Cash & Equivalents", "type": "float", "required": False, "hints": ("cash_and_equivalents", "cash", "cash_balance"), "example": 3200000},
        {"key": "marketable_securities", "label": "Marketable Securities", "type": "float", "required": False, "hints": ("marketable_securities", "short_term_investments"), "example": 0},
        {"key": "accounts_receivable", "label": "Accounts Receivable", "type": "float", "required": False, "hints": ("accounts_receivable", "receivables", "ar"), "example": 2100000},
        {"key": "inventory", "label": "Inventory Value", "type": "float", "required": False, "hints": ("inventory", "inventory_value", "inventories"), "example": 1800000},
        {"key": "current_assets", "label": "Current Assets", "type": "float", "required": False, "hints": ("current_assets", "total_current_assets"), "example": 7100000},
        {"key": "total_assets", "label": "Total Assets", "type": "float", "required": False, "hints": ("total_assets", "assets"), "example": 18500000},
        {"key": "accounts_payable", "label": "Accounts Payable", "type": "float", "required": False, "hints": ("accounts_payable", "payables", "ap"), "example": 1400000},
        {"key": "short_term_debt", "label": "Short-Term Debt", "type": "float", "required": False, "hints": ("short_term_debt", "st_debt"), "example": 500000},
        {"key": "current_liabilities", "label": "Current Liabilities", "type": "float", "required": False, "hints": ("current_liabilities", "total_current_liabilities"), "example": 3100000},
        {"key": "long_term_debt", "label": "Long-Term Debt", "type": "float", "required": False, "hints": ("long_term_debt", "lt_debt"), "example": 4200000},
        {"key": "total_debt", "label": "Total Debt", "type": "float", "required": False, "hints": ("total_debt", "debt"), "example": 4700000},
        {"key": "total_liabilities", "label": "Total Liabilities", "type": "float", "required": False, "hints": ("total_liabilities", "liabilities"), "example": 7300000},
        {"key": "total_equity", "label": "Total Equity", "type": "float", "required": False, "hints": ("total_equity", "shareholders_equity", "equity"), "example": 11200000},
        {"key": "retained_earnings", "label": "Retained Earnings", "type": "float", "required": False, "hints": ("retained_earnings",), "example": 4800000},
        {"key": "operating_cash_flow", "label": "Operating Cash Flow", "type": "float", "required": False, "hints": ("operating_cash_flow", "ocf", "cfo"), "example": 1650000},
        {"key": "market_value_equity", "label": "Market Value of Equity", "type": "float", "required": False, "hints": ("market_value_equity", "market_cap"), "example": 22000000},
    ],
    "links": [
        {"key": "supplier_id", "label": "Supplier ID", "type": "str", "required": True, "hints": ("supplier_id", "vendor_id", "supp_id"), "example": "VEND-101"},
        {"key": "part_id", "label": "Part / SKU ID", "type": "str", "required": True, "hints": ("part_id", "sku", "item_id", "component_id"), "example": "PART-101"},
        {"key": "product_name", "label": "Product Name", "type": "str", "required": True, "hints": ("product_name", "finished_product", "product", "assembly"), "example": "Widget Pro"},
        {"key": "daily_revenue_impact", "label": "Daily Revenue Impact", "type": "float", "required": False, "min": 0.0, "hints": ("daily_revenue_impact", "daily_revenue", "rev_per_day"), "example": 40000},
        {"key": "allocation_pct", "label": "Allocation (%)", "type": "float", "required": False, "min": 0.0, "max": 100.0, "hints": ("allocation_pct", "share_pct", "allocation", "share"), "example": 100.0},
        {"key": "lead_time_days", "label": "Link Lead Time (days)", "type": "int", "required": False, "min": 0, "hints": ("lead_time_days", "lead_time"), "example": 28},
        {"key": "currency", "label": "Currency (ISO 3-letter)", "type": "currency", "required": False, "hints": ("currency", "curr", "ccy"), "example": "USD"},
    ],
}


def get_schema_descriptors() -> Dict[str, List[Dict[str, Any]]]:
    """Return frontend-safe schema metadata for all dataset types."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for dtype, fields in DATASET_SCHEMAS.items():
        out[dtype] = [
            {
                "key": f["key"],
                "label": f["label"],
                "type": f["type"],
                "required": f["required"],
                "example": f["example"],
            }
            for f in fields
        ]
    return out


def suggest_mapping_for_dataset(columns: List[str], dataset_type: Optional[str]) -> Dict[str, str]:
    """Suggest column mappings from uploaded headers to canonical fields."""
    if not dataset_type or dataset_type not in DATASET_SCHEMAS:
        return {}
    suggested: Dict[str, str] = {}
    lower_map = {c.lower().strip(): c for c in columns}
    for spec in DATASET_SCHEMAS[dataset_type]:
        key = spec["key"]
        for hint in spec["hints"]:
            if hint in lower_map:
                suggested[key] = lower_map[hint]
                break
        if key not in suggested:
            for col in columns:
                cl = col.lower().strip()
                if any(h in cl for h in spec["hints"] if len(h) >= 4):
                    suggested[key] = col
                    break
    return suggested


# ---------------------------------------------------------------------------
# XLSX Reader / Writer (uses openpyxl if installed, stdlib OOXML fallback)
# ---------------------------------------------------------------------------

def _col_letter_to_idx(col_ref: str) -> int:
    letters = "".join(ch for ch in col_ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _idx_to_col_letter(idx: int) -> str:
    result = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def parse_xlsx_bytes(content: bytes) -> Tuple[List[str], List[Dict[str, Any]], int]:
    """Parse first worksheet of an .xlsx file into (columns, records, skipped_rows)."""
    if HAS_OPENPYXL:
        try:
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
            if not header_row:
                raise ValueError("XLSX workbook has no header row.")
            columns = [str(c).strip() if c is not None else "" for c in header_row]
            valid_cols = [(i, c) for i, c in enumerate(columns) if c]
            if not valid_cols:
                raise ValueError("XLSX header row is empty.")
            out_cols = [c for _, c in valid_cols]
            records: List[Dict[str, Any]] = []
            skipped = 0
            for r_idx, row in enumerate(rows_iter, start=1):
                cleaned: Dict[str, Any] = {}
                for c_idx, c_name in valid_cols:
                    val = row[c_idx] if c_idx < len(row) else None
                    if isinstance(val, datetime):
                        cleaned[c_name] = val.date().isoformat()
                    elif isinstance(val, date):
                        cleaned[c_name] = val.isoformat()
                    elif isinstance(val, str):
                        cleaned[c_name] = val.strip()
                    else:
                        cleaned[c_name] = val
                if not any(v not in (None, "") for v in cleaned.values()):
                    skipped += 1
                    continue
                row_text = " | ".join(f"{k}: {v}" for k, v in cleaned.items() if v not in (None, ""))
                records.append(
                    {
                        "page_or_row": f"row:{r_idx}",
                        "record_index": r_idx,
                        "payload": cleaned,
                        "text_chunk": row_text,
                    }
                )
            wb.close()
            return out_cols, records, skipped
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Failed to read XLSX file: {exc}")

    # Pure-stdlib OOXML fallback (works without openpyxl installed)
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise ValueError("Invalid XLSX file: not a valid ZIP/OOXML archive.")

    with zf:
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("m:si", ns):
                texts = [t.text or "" for t in si.findall(".//m:t", ns)]
                shared_strings.append("".join(texts))

        sheet_candidates = sorted(n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        if not sheet_candidates:
            raise ValueError("XLSX archive contains no worksheet XML.")
        ws_root = ET.fromstring(zf.read(sheet_candidates[0]))

        parsed_rows: List[Dict[int, Any]] = []
        max_col = -1
        for row_el in ws_root.findall(".//m:sheetData/m:row", ns):
            row_vals: Dict[int, Any] = {}
            for cell_el in row_el.findall("m:c", ns):
                ref = cell_el.attrib.get("r", "")
                c_idx = _col_letter_to_idx(ref) if ref else (max(row_vals.keys(), default=-1) + 1)
                c_type = cell_el.attrib.get("t", "")
                val: Any = None
                if c_type == "inlineStr":
                    val = "".join(t.text or "" for t in cell_el.findall(".//m:t", ns))
                else:
                    v_el = cell_el.find("m:v", ns)
                    if v_el is not None and v_el.text is not None:
                        if c_type == "s":
                            si_idx = int(v_el.text)
                            val = shared_strings[si_idx] if 0 <= si_idx < len(shared_strings) else ""
                        elif c_type == "b":
                            val = v_el.text == "1"
                        elif c_type == "str":
                            val = v_el.text
                        else:
                            val = v_el.text
                row_vals[c_idx] = val.strip() if isinstance(val, str) else val
                if c_idx > max_col:
                    max_col = c_idx
            parsed_rows.append(row_vals)

        if not parsed_rows:
            raise ValueError("XLSX worksheet is empty.")

        header_vals = parsed_rows[0]
        valid_cols = [
            (i, str(header_vals.get(i, "")).strip())
            for i in range(max_col + 1)
            if str(header_vals.get(i, "")).strip()
        ]
        if not valid_cols:
            raise ValueError("XLSX header row is empty.")

        out_cols = [name for _, name in valid_cols]
        records = []
        skipped = 0
        for r_idx, row_vals in enumerate(parsed_rows[1:], start=1):
            cleaned = {name: row_vals.get(i) for i, name in valid_cols}
            if not any(v not in (None, "") for v in cleaned.values()):
                skipped += 1
                continue
            row_text = " | ".join(f"{k}: {v}" for k, v in cleaned.items() if v not in (None, ""))
            records.append(
                {
                    "page_or_row": f"row:{r_idx}",
                    "record_index": r_idx,
                    "payload": cleaned,
                    "text_chunk": row_text,
                }
            )
        return out_cols, records, skipped


def generate_template_bytes(dataset_type: str, fmt: str = "csv") -> Tuple[bytes, str, str]:
    """Generate downloadable CSV or XLSX template bytes for a dataset type."""
    if dataset_type not in DATASET_SCHEMAS:
        raise ValueError(f"Unknown dataset type '{dataset_type}'. Choose from: {', '.join(VALID_DATASET_TYPES)}")
    fields = DATASET_SCHEMAS[dataset_type]
    headers = [f["key"] for f in fields]
    example_row = [f["example"] for f in fields]
    fmt_lower = fmt.lower()

    if fmt_lower == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\r\n")
        writer.writerow(headers)
        writer.writerow(example_row)
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", f"nexusai_{dataset_type}_template.csv"

    if fmt_lower == "xlsx":
        if HAS_OPENPYXL:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = dataset_type
            ws.append(headers)
            ws.append(example_row)
            out = io.BytesIO()
            wb.save(out)
            wb.close()
            return (
                out.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                f"nexusai_{dataset_type}_template.xlsx",
            )

        # Minimal valid OOXML workbook (Excel & openpyxl compatible)
        def _xml_row(row_num: int, vals: List[Any]) -> str:
            cells = []
            for idx, v in enumerate(vals):
                ref = f"{_idx_to_col_letter(idx)}{row_num}"
                if isinstance(v, bool):
                    cells.append(f'<c r="{ref}" t="b"><v>{1 if v else 0}</v></c>')
                elif isinstance(v, (int, float)):
                    cells.append(f'<c r="{ref}"><v>{v}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{xml_escape(str(v))}</t></is></c>')
            return f'<row r="{row_num}">{"".join(cells)}</row>'

        sheet_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{_xml_row(1, headers)}{_xml_row(2, example_row)}</sheetData>'
            "</worksheet>"
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="{xml_escape(dataset_type)}" sheetId="1" r:id="rId1"/></sheets>'
            "</workbook>"
        )
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        )
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("xl/workbook.xml", workbook_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
            zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"nexusai_{dataset_type}_template.xlsx",
        )

    raise ValueError("Template format must be 'csv' or 'xlsx'.")


# ---------------------------------------------------------------------------
# Strict Typed Validation Engine
# ---------------------------------------------------------------------------

def _parse_strict_float(raw: Any) -> Tuple[Optional[float], bool]:
    if raw is None:
        return None, True
    if isinstance(raw, bool):
        return None, False
    if isinstance(raw, (int, float)):
        return float(raw), True
    s = str(raw).strip()
    if s == "":
        return None, True
    # Allow thousands commas and leading currency symbols only — reject arbitrary words like "abc" or "N/A"
    cleaned = re.sub(r"^[$\u20ac\u00a3\u20b9\s]+", "", s)
    cleaned = cleaned.replace(",", "")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = f"-{cleaned[1:-1]}"
    if not re.match(r"^-?\d+(\.\d+)?$", cleaned):
        return None, False
    return float(cleaned), True


def _parse_strict_int(raw: Any) -> Tuple[Optional[int], bool]:
    val, ok = _parse_strict_float(raw)
    if not ok or val is None:
        return None, ok
    if abs(val - round(val)) > 1e-6:
        return None, False
    return int(round(val)), True


def _parse_strict_bool(raw: Any) -> Tuple[Optional[bool], bool]:
    if raw is None:
        return None, True
    if isinstance(raw, bool):
        return raw, True
    s = str(raw).strip().lower()
    if s == "":
        return None, True
    if s in ("true", "yes", "y", "1"):
        return True, True
    if s in ("false", "no", "n", "0"):
        return False, True
    return None, False


def _parse_strict_date(raw: Any) -> Tuple[Optional[date], bool]:
    if raw is None:
        return None, True
    if isinstance(raw, datetime):
        return raw.date(), True
    if isinstance(raw, date):
        return raw, True
    s = str(raw).strip()
    if s == "":
        return None, True
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date(), True
        except ValueError:
            continue
    return None, False


def _primary_key(dataset_type: str, norm: Dict[str, Any]) -> Optional[Tuple[str, ...]]:
    if dataset_type == "suppliers":
        v = norm.get("supplier_id")
        return (v,) if v else None
    if dataset_type == "inventory":
        v = norm.get("part_id")
        return (v,) if v else None
    if dataset_type == "financials":
        v = norm.get("period")
        return (v,) if v else None
    if dataset_type == "links":
        s, p, pr = norm.get("supplier_id"), norm.get("part_id"), norm.get("product_name")
        return (s, p, pr) if (s and p and pr) else None
    return None


def validate_dataset_rows(
    dataset_type: str,
    records: List[Dict[str, Any]],
    mapping: Dict[str, str],
    columns: List[str],
    existing_keys: Optional[set] = None,
    known_supplier_ids: Optional[set] = None,
    known_part_ids: Optional[set] = None,
    default_currency: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate rows strictly against DATASET_SCHEMAS without fabricating defaults or zeros."""
    if dataset_type not in DATASET_SCHEMAS:
        raise ValueError(f"Unknown dataset type '{dataset_type}'.")

    schema = DATASET_SCHEMAS[dataset_type]
    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    missing_counts: Dict[str, int] = {}
    currencies_seen: Dict[str, List[str]] = {}
    units_seen: Dict[str, List[str]] = {}
    seen_pks: Dict[Tuple[str, ...], str] = {}
    normalized_rows: List[Dict[str, Any]] = []

    col_set = set(columns)
    for spec in schema:
        mapped_col = mapping.get(spec["key"])
        if spec["required"] and (not mapped_col or mapped_col not in col_set):
            errors.append(
                {
                    "row": "header",
                    "column": spec["key"],
                    "code": "MISSING_REQUIRED_COLUMN",
                    "message": f"Required field '{spec['label']}' ({spec['key']}) is not mapped to any uploaded column.",
                }
            )

    for rec in records:
        row_ref = rec["page_or_row"]
        payload = rec["payload"] if isinstance(rec["payload"], dict) else {}
        norm: Dict[str, Any] = {"_page_or_row": row_ref}

        parsed_dates: Dict[str, date] = {}
        for spec in schema:
            key = spec["key"]
            mapped_col = mapping.get(key)
            raw = payload.get(mapped_col) if (mapped_col and mapped_col in payload) else None
            ftype = spec["type"]

            if ftype == "str":
                val = str(raw).strip() if raw is not None else None
                if val == "":
                    val = None
            elif ftype == "currency":
                val = str(raw).strip().upper() if raw is not None else None
                if val == "":
                    val = None
                elif val is not None and (len(val) != 3 or not val.isalpha()):
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "INVALID_CURRENCY",
                            "message": f"Invalid currency code '{val}'. Use a 3-letter ISO code (e.g. USD, EUR, INR).",
                        }
                    )
                    val = None
            elif ftype == "float":
                val, ok = _parse_strict_float(raw)
                if not ok:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "INVALID_NUMBER",
                            "message": f"Expected a number for '{spec['label']}', got '{raw}'.",
                        }
                    )
                    val = None
                elif val is not None:
                    if "min" in spec and val < spec["min"]:
                        errors.append(
                            {
                                "row": row_ref,
                                "column": mapped_col or key,
                                "code": "OUT_OF_RANGE",
                                "message": f"'{spec['label']}' must be >= {spec['min']}, got {val}.",
                            }
                        )
                    if "max" in spec and val > spec["max"]:
                        errors.append(
                            {
                                "row": row_ref,
                                "column": mapped_col or key,
                                "code": "OUT_OF_RANGE",
                                "message": f"'{spec['label']}' must be <= {spec['max']}, got {val}.",
                            }
                        )
            elif ftype == "int":
                val, ok = _parse_strict_int(raw)
                if not ok:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "INVALID_INTEGER",
                            "message": f"Expected a whole number for '{spec['label']}', got '{raw}'.",
                        }
                    )
                    val = None
                elif val is not None:
                    if "min" in spec and val < spec["min"]:
                        errors.append(
                            {
                                "row": row_ref,
                                "column": mapped_col or key,
                                "code": "OUT_OF_RANGE",
                                "message": f"'{spec['label']}' must be >= {spec['min']}, got {val}.",
                            }
                        )
                    if "max" in spec and val > spec["max"]:
                        errors.append(
                            {
                                "row": row_ref,
                                "column": mapped_col or key,
                                "code": "OUT_OF_RANGE",
                                "message": f"'{spec['label']}' must be <= {spec['max']}, got {val}.",
                            }
                        )
            elif ftype == "bool":
                val, ok = _parse_strict_bool(raw)
                if not ok:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "INVALID_BOOLEAN",
                            "message": f"Expected true/false or yes/no for '{spec['label']}', got '{raw}'.",
                        }
                    )
                    val = None
            elif ftype == "date":
                dt, ok = _parse_strict_date(raw)
                if not ok:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "INVALID_DATE",
                            "message": f"Expected a valid date (YYYY-MM-DD) for '{spec['label']}', got '{raw}'.",
                        }
                    )
                    val = None
                else:
                    if dt is not None:
                        parsed_dates[key] = dt
                    val = dt.isoformat() if dt is not None else None
            else:
                val = raw

            if val is None:
                if spec["required"]:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": mapped_col or key,
                            "code": "MISSING_REQUIRED_VALUE",
                            "message": f"Required value '{spec['label']}' is missing.",
                        }
                    )
                else:
                    missing_counts[key] = missing_counts.get(key, 0) + 1

            norm[key] = val

        # Currency & unit tracking
        if norm.get("currency"):
            currencies_seen.setdefault(norm["currency"], []).append(row_ref)
        if dataset_type == "inventory" and norm.get("unit_of_measure"):
            units_seen.setdefault(norm["unit_of_measure"].lower(), []).append(row_ref)

        # Date range & reporting period consistency check (financials)
        if dataset_type == "financials":
            ps = parsed_dates.get("period_start")
            pe = parsed_dates.get("period_end")
            if ps and pe:
                if pe < ps:
                    errors.append(
                        {
                            "row": row_ref,
                            "column": "period_end",
                            "code": "INVALID_DATE_RANGE",
                            "message": f"period_end ({pe.isoformat()}) cannot be earlier than period_start ({ps.isoformat()}).",
                        }
                    )
                else:
                    span_days = (pe - ps).days + 1
                    if norm.get("days_in_period") is None:
                        norm["days_in_period"] = span_days
                    elif abs(norm["days_in_period"] - span_days) > 3:
                        warnings.append(
                            {
                                "row": row_ref,
                                "column": "days_in_period",
                                "code": "PERIOD_DAYS_MISMATCH",
                                "message": f"days_in_period ({norm['days_in_period']}) differs from period span ({span_days} days).",
                            }
                        )

        # Duplicate primary key check
        pk = _primary_key(dataset_type, norm)
        if pk is not None:
            if pk in seen_pks:
                errors.append(
                    {
                        "row": row_ref,
                        "column": "primary_key",
                        "code": "DUPLICATE_ROW",
                        "message": f"Duplicate key {pk} already seen at {seen_pks[pk]}.",
                    }
                )
            else:
                seen_pks[pk] = row_ref
            if existing_keys and pk in existing_keys:
                warnings.append(
                    {
                        "row": row_ref,
                        "column": "primary_key",
                        "code": "EXISTING_RECORD_UPDATE",
                        "message": f"Record {pk} already exists in this workspace and will be updated.",
                    }
                )

        # Cross-file link integrity warnings
        if dataset_type == "links":
            if known_supplier_ids is not None and norm.get("supplier_id") and norm["supplier_id"] not in known_supplier_ids:
                warnings.append(
                    {
                        "row": row_ref,
                        "column": "supplier_id",
                        "code": "UNKNOWN_SUPPLIER_ID",
                        "message": f"Supplier ID '{norm['supplier_id']}' is not yet in this workspace's suppliers dataset.",
                    }
                )
            if known_part_ids is not None and norm.get("part_id") and norm["part_id"] not in known_part_ids:
                warnings.append(
                    {
                        "row": row_ref,
                        "column": "part_id",
                        "code": "UNKNOWN_PART_ID",
                        "message": f"Part ID '{norm['part_id']}' is not yet in this workspace's inventory dataset.",
                    }
                )

        normalized_rows.append(norm)

    # Mixed currency rule: block ingest when conflicting currencies appear in one file
    if len(currencies_seen) > 1:
        detail = ", ".join(f"{cur} ({len(rows)} rows)" for cur, rows in sorted(currencies_seen.items()))
        errors.append(
            {
                "row": "file",
                "column": "currency",
                "code": "MIXED_CURRENCIES",
                "message": f"Mixed currencies detected in this file: {detail}. Standardize to a single currency before ingesting.",
            }
        )
    elif len(currencies_seen) == 0 and default_currency:
        warnings.append(
            {
                "row": "file",
                "column": "currency",
                "code": "CURRENCY_NOT_SPECIFIED",
                "message": f"No currency column values provided; monetary values remain untagged (workspace currency: {default_currency}).",
            }
        )

    # Mixed unit of measure warning (inventory)
    if len(units_seen) > 1:
        detail = ", ".join(f"{u} ({len(rows)} rows)" for u, rows in sorted(units_seen.items()))
        warnings.append(
            {
                "row": "file",
                "column": "unit_of_measure",
                "code": "MIXED_UNITS",
                "message": f"Multiple units of measure detected: {detail}. Verify ratios compare compatible units.",
            }
        )

    detected_currency = next(iter(currencies_seen.keys()), None) if len(currencies_seen) == 1 else None
    return {
        "is_valid": len(errors) == 0,
        "errors": errors[:100],
        "warnings": warnings[:100],
        "error_count": len(errors),
        "warning_count": len(warnings),
        "missing_field_summary": missing_counts,
        "detected_currency": detected_currency,
        "detected_units": sorted(units_seen.keys()),
        "normalized_rows": normalized_rows,
    }


# ---------------------------------------------------------------------------
# PDF Deterministic Value Suggestion Extractor (Human Confirmation Required)
# ---------------------------------------------------------------------------

_PDF_PATTERNS: List[Tuple[str, str, str]] = [
    ("financials", "revenue", r"(?:total\s+)?revenue[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "cogs", r"(?:cost of goods sold|cogs|cost of sales)[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "gross_profit", r"gross\s+profit[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "operating_income", r"(?:operating\s+income|ebit)[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "net_income", r"net\s+(?:income|profit)[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "cash_and_equivalents", r"cash(?:\s+and\s+(?:cash\s+)?equivalents)?[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "current_assets", r"(?:total\s+)?current\s+assets[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "current_liabilities", r"(?:total\s+)?current\s+liabilities[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "total_assets", r"total\s+assets[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "total_debt", r"total\s+debt[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "total_equity", r"(?:total\s+)?(?:shareholders'?\s+)?equity[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "inventory", r"inventor(?:y|ies)[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
    ("financials", "operating_cash_flow", r"operating\s+cash\s+flow[:\s]+\$?([\d,]+(?:\.\d+)?)\s*(million|m|billion|b|thousand|k)?"),
]


def _apply_scale(num_str: str, scale: Optional[str]) -> str:
    val = float(num_str.replace(",", ""))
    sc = (scale or "").lower()
    if sc in ("billion", "b"):
        val *= 1_000_000_000.0
    elif sc in ("million", "m"):
        val *= 1_000_000.0
    elif sc in ("thousand", "k"):
        val *= 1_000.0
    return str(round(val, 2))


def extract_pdf_suggestions(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extract candidate numeric values from PDF text as pending suggestions for human review."""
    suggestions: List[Dict[str, Any]] = []
    seen = set()
    for rec in records:
        text = rec.get("text_chunk") or ""
        page_ref = rec.get("page_or_row") or "page:1"
        currency = "USD" if "$" in text else ("EUR" if "EUR" in text or "\u20ac" in text else ("INR" if "INR" in text or "\u20b9" in text else None))
        period_match = re.search(r"\b(20\d{2}-Q[1-4]|20\d{2}-FY|FY\s?20\d{2}|Q[1-4]\s?20\d{2})\b", text, re.IGNORECASE)
        period = period_match.group(1).upper().replace(" ", "-") if period_match else None

        for target_dataset, field_name, pattern in _PDF_PATTERNS:
            for m in re.finditer(pattern, text, re.IGNORECASE):
                scaled = _apply_scale(m.group(1), m.group(2))
                dedup_key = (page_ref, target_dataset, field_name, scaled)
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)
                start = max(0, m.start() - 40)
                end = min(len(text), m.end() + 40)
                suggestions.append(
                    {
                        "page_ref": page_ref,
                        "target_dataset": target_dataset,
                        "field_name": field_name,
                        "suggested_value": scaled,
                        "excerpt": text[start:end].replace("\n", " ").strip(),
                        "currency": currency,
                        "period": period,
                    }
                )
    return suggestions[:100]

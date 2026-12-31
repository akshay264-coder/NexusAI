import csv
import io
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from fpdf import FPDF
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.v1.scenarios import _build_snapshot_comparison_rows
from backend.app.core.audit import record_audit_event
from backend.app.core.database import get_db
from backend.app.core.workspace import get_active_company
from backend.app.models.investigation import Company, ScenarioSnapshot, SynthesisRun, User
from backend.app.security.auth import get_current_user

router = APIRouter(prefix="/reports", tags=["Report Exports"])


class ReportExportRequest(BaseModel):
    format: Literal["pdf", "md", "csv"]
    title: str = Field(default="NexusAI Risk Intelligence Brief", min_length=1, max_length=255)
    snapshot_a_id: Optional[str] = None
    snapshot_b_id: Optional[str] = None
    narrative_text: Optional[str] = None
    run_id: Optional[str] = None


def _safe_filename(title: str, ext: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", title.strip()).strip("_").lower()[:60] or "nexusai_report"
    return f"{slug}.{ext}"


def _neutralize_csv_cell(val: Any) -> str:
    """Neutralize CSV spreadsheet formula injection per OWASP guidance."""
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def _latin1_safe(text: str) -> str:
    """Ensure core PDF fonts render cleanly without encoding crashes."""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b7": "|",
        "\u2192": "->",
        "\u00a0": " ",
    }
    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def _fmt_num(val: Any, unit: str = "") -> str:
    if val is None:
        return "-"
    if isinstance(val, (int, float)):
        if unit == "USD":
            return f"${val:,.0f}"
        if unit == "%":
            return f"{val:.1f}%"
        if unit == "x":
            return f"{val:.2f}x"
        if unit == "days":
            return f"{val:.1f}d"
        return f"{val:,.2f}"
    return str(val)


def _render_markdown(
    title: str,
    generated_at: str,
    name_a: Optional[str],
    name_b: Optional[str],
    rows: List[Dict[str, Any]],
    narrative: str,
    citations: List[Dict[str, Any]],
) -> str:
    lines = [
        f"# {title}",
        "",
        f"**Generated:** {generated_at}",
        "",
    ]
    if rows:
        col_a = name_a or "Snapshot A"
        col_b = name_b or "Snapshot B"
        lines.extend(
            [
                "## Scenario Comparison",
                "",
                f"| Metric | {col_a} | {col_b} | Abs Delta | Pct Delta |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for r in rows:
            unit = r.get("unit", "")
            lines.append(
                f"| {r['label']} | {_fmt_num(r['value_a'], unit)} | {_fmt_num(r['value_b'], unit)} | "
                f"{_fmt_num(r['abs_delta'], unit)} | {_fmt_num(r['pct_delta'], '%')} |"
            )
        lines.append("")

    if narrative.strip():
        lines.extend(["## Narrative Brief", "", narrative.strip(), ""])

    if citations:
        lines.extend(["## Evidence Citations", ""])
        for c in citations:
            lines.append(
                f"- **[{c.get('index', '?')}]** `{c.get('source_name', 'source')}` ({c.get('page_or_row', '-')}) - "
                f"{str(c.get('excerpt', '')).strip()}"
            )
        lines.append("")

    return "\n".join(lines)


def _render_csv(
    title: str,
    generated_at: str,
    name_a: Optional[str],
    name_b: Optional[str],
    rows: List[Dict[str, Any]],
    narrative: str,
    citations: List[Dict[str, Any]],
) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(["Section", "Metric / Source", name_a or "Snapshot A", name_b or "Snapshot B", "Abs Delta", "Pct Delta", "Unit"])
    writer.writerow(["Meta", "Report Title", _neutralize_csv_cell(title), _neutralize_csv_cell(generated_at), "", "", ""])
    for r in rows:
        writer.writerow(
            [
                "Comparison",
                _neutralize_csv_cell(r.get("label")),
                _neutralize_csv_cell(r.get("value_a")),
                _neutralize_csv_cell(r.get("value_b")),
                _neutralize_csv_cell(r.get("abs_delta")),
                _neutralize_csv_cell(r.get("pct_delta")),
                _neutralize_csv_cell(r.get("unit", "")),
            ]
        )
    if narrative.strip():
        writer.writerow(["Narrative", "Brief", _neutralize_csv_cell(narrative.strip()), "", "", "", ""])
    for c in citations:
        writer.writerow(
            [
                "Citation",
                _neutralize_csv_cell(f"[{c.get('index', '?')}] {c.get('source_name', '')}"),
                _neutralize_csv_cell(c.get("page_or_row", "")),
                _neutralize_csv_cell(c.get("excerpt", "")),
                _neutralize_csv_cell(c.get("relevance", "")),
                "",
                "",
            ]
        )
    return buf.getvalue()


class _NexusPDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", size=8)
        self.set_text_color(113, 113, 122)
        self.cell(0, 6, f"NexusAI Risk Intelligence  |  Page {self.page_no()}/{{nb}}", align="C")


def _render_pdf(
    title: str,
    generated_at: str,
    name_a: Optional[str],
    name_b: Optional[str],
    rows: List[Dict[str, Any]],
    narrative: str,
    citations: List[Dict[str, Any]],
) -> bytes:
    """Render a neutral charcoal/gray typography-first PDF brief via fpdf2."""
    pdf = _NexusPDF(format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(15, 16, 15)
    pdf.add_page()

    # Title block (neutral zinc ink, thin bottom rule)
    pdf.set_font("Helvetica", style="B", size=16)
    pdf.set_text_color(24, 24, 27)
    pdf.multi_cell(0, 8, _latin1_safe(title), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    pdf.set_text_color(113, 113, 122)
    pdf.cell(0, 6, _latin1_safe(f"Generated: {generated_at}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(228, 228, 231)
    pdf.line(15, pdf.get_y() + 1, 195, pdf.get_y() + 1)
    pdf.ln(5)

    # Comparison table
    if rows:
        pdf.set_font("Helvetica", style="B", size=11)
        pdf.set_text_color(24, 24, 27)
        pdf.cell(0, 7, "Scenario Comparison", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

        col_widths = [54, 34, 34, 31, 27]
        headers = [
            "Metric",
            _latin1_safe((name_a or "Snapshot A")[:18]),
            _latin1_safe((name_b or "Snapshot B")[:18]),
            "Abs Delta",
            "Pct Delta",
        ]
        pdf.set_fill_color(244, 244, 245)
        pdf.set_draw_color(228, 228, 231)
        pdf.set_font("Helvetica", style="B", size=8)
        pdf.set_text_color(63, 63, 70)
        for w, h in zip(col_widths, headers):
            pdf.cell(w, 6.5, h, border=1, fill=True, align="L" if h == "Metric" else "R")
        pdf.ln()

        pdf.set_font("Helvetica", size=8)
        pdf.set_text_color(24, 24, 27)
        for r in rows:
            unit = r.get("unit", "")
            vals = [
                _latin1_safe(str(r["label"])[:30]),
                _latin1_safe(_fmt_num(r["value_a"], unit)),
                _latin1_safe(_fmt_num(r["value_b"], unit)),
                _latin1_safe(_fmt_num(r["abs_delta"], unit)),
                _latin1_safe(_fmt_num(r["pct_delta"], "%")),
            ]
            for i, (w, v) in enumerate(zip(col_widths, vals)):
                pdf.cell(w, 6, v, border=1, align="L" if i == 0 else "R")
            pdf.ln()
        pdf.ln(5)

    # Narrative Brief
    if narrative.strip():
        pdf.set_font("Helvetica", style="B", size=11)
        pdf.set_text_color(24, 24, 27)
        pdf.cell(0, 7, "Narrative Brief", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9.5)
        pdf.set_text_color(39, 39, 42)
        for para in narrative.strip().split("\n"):
            if not para.strip():
                pdf.ln(2.5)
            else:
                pdf.multi_cell(0, 5, _latin1_safe(para), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    # Citations
    if citations:
        pdf.set_font("Helvetica", style="B", size=11)
        pdf.set_text_color(24, 24, 27)
        pdf.cell(0, 7, "Evidence Citations", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=8.5)
        pdf.set_text_color(82, 82, 91)
        for c in citations:
            line = f"[{c.get('index', '?')}] {c.get('source_name', 'source')} ({c.get('page_or_row', '-')}) - {str(c.get('excerpt', ''))[:220]}"
            pdf.multi_cell(0, 4.5, _latin1_safe(line), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)

    return bytes(pdf.output())


def _render_one_page_summary_pdf(summary: Dict[str, Any]) -> bytes:
    """Render a strictly 1-page A4 executive summary PDF a manager can share."""
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(13, 12, 13)
    pdf.add_page()

    currency = summary.get("currency") or "USD"
    period = summary.get("selected_period") or "No period"
    prev_period = summary.get("previous_period")
    period_label = f"{period} vs. {prev_period}" if prev_period else period
    gen_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Header
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.set_text_color(15, 23, 42)
    title_str = f"{summary.get('company_name', 'Company')} - Executive Risk Summary"
    if summary.get("is_demo"):
        title_str += " [DEMO DATA]"
    pdf.cell(0, 6.5, _latin1_safe(title_str[:90]), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", size=8)
    pdf.set_text_color(82, 96, 113)
    pdf.cell(
        0,
        4.5,
        _latin1_safe(f"Period: {period_label}   |   Currency: {currency}   |   Generated: {gen_at}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_draw_color(226, 232, 240)
    pdf.line(13, pdf.get_y() + 1, 197, pdf.get_y() + 1)
    pdf.ln(4)

    # 4 Plain-English Answers
    answers = summary.get("answers") or {}
    blocks = [
        ("1. What happened?", str(answers.get("what_happened") or "")),
        ("2. How much money is affected?", str(answers.get("how_much_money") or "")),
        ("3. Why?", str(answers.get("why") or "")),
    ]
    for heading, body in blocks:
        pdf.set_font("Helvetica", style="B", size=9)
        pdf.set_text_color(15, 76, 129)
        pdf.cell(0, 4.5, _latin1_safe(heading), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=8)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(0, 3.8, _latin1_safe(body[:380]), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.8)

    actions = answers.get("what_should_we_do") or []
    pdf.set_font("Helvetica", style="B", size=9)
    pdf.set_text_color(15, 76, 129)
    pdf.cell(0, 4.5, "4. What should we do?", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)
    pdf.set_text_color(15, 23, 42)
    for act in actions[:3]:
        pdf.multi_cell(0, 3.8, _latin1_safe(f"- {str(act)[:180]}"), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Actual Results Table
    pdf.set_font("Helvetica", style="B", size=9.5)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 5.5, "Actual Results (from uploaded financial records)", new_x="LMARGIN", new_y="NEXT")

    col_w = [36, 25, 25, 24, 34, 40]
    headers = ["Metric", period[:12], (prev_period or "Prev")[:12], "Change", "Formula", "Source"]
    pdf.set_fill_color(241, 244, 248)
    pdf.set_draw_color(226, 232, 240)
    pdf.set_font("Helvetica", style="B", size=7.2)
    pdf.set_text_color(71, 85, 105)
    for w, h in zip(col_w, headers):
        pdf.cell(w, 5.2, _latin1_safe(h), border=1, fill=True, align="L")
    pdf.ln()

    actual = summary.get("actual_results") or {}
    pdf.set_font("Helvetica", size=7)
    pdf.set_text_color(15, 23, 42)
    for key in ("revenue", "profit_or_loss", "cash", "debt", "current_ratio"):
        m = actual.get(key) or {}
        if m.get("status") != "calculated":
            val_txt = "Cannot calc"
            chg_txt = "-"
        else:
            unit = m.get("unit")
            val_txt = f"{m['value']:.2f}x" if unit == "ratio" else f"{currency} {m['value']:,.0f}"
            chg = m.get("pct_delta")
            chg_txt = f"{chg:+.1f}%" if isinstance(chg, (int, float)) else "-"
        prev_v = m.get("previous_value")
        prev_txt = (
            f"{prev_v:.2f}x" if (m.get("unit") == "ratio" and isinstance(prev_v, (int, float)))
            else (f"{currency} {prev_v:,.0f}" if isinstance(prev_v, (int, float)) else "-")
        )
        src_txt = f"{m.get('source_file') or 'missing'} ({m.get('source_row') or '-'})"
        vals = [
            str(m.get("label", key))[:22],
            val_txt[:15],
            prev_txt[:15],
            chg_txt[:12],
            str(m.get("formula") or "")[:24],
            src_txt[:26],
        ]
        for w, v in zip(col_w, vals):
            pdf.cell(w, 5.0, _latin1_safe(v), border=1, align="L")
        pdf.ln()
    pdf.ln(3.5)

    # Estimated Loss Section (Visually Separated!)
    est = summary.get("estimated_loss") or {}
    pdf.set_fill_color(255, 241, 242)
    pdf.set_draw_color(244, 63, 94)
    pdf.set_font("Helvetica", style="B", size=9)
    pdf.set_text_color(185, 28, 28)
    pdf.cell(0, 6, "ESTIMATED LOSS (HYPOTHETICAL - NOT AN ACTUAL RECORDED LOSS)", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", size=7.8)
    pdf.set_text_color(15, 23, 42)
    if est.get("status") == "calculated":
        est_line = (
            f"If {est.get('supplier_name')} ({est.get('supplier_id')}) stops for {est.get('disruption_days')} days: "
            f"Estimated sales at risk = {currency} {est.get('estimated_revenue_at_risk', 0):,.0f}. "
            f"Stock buffer: {est.get('buffer_days')} days | Gap: {est.get('net_downtime_days')} days."
        )
    else:
        est_line = f"Cannot calculate estimated loss. Missing: {', '.join(est.get('missing_fields') or ['supplier/inventory data'])}."
    pdf.multi_cell(0, 4.2, _latin1_safe(est_line), border="LR", wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=6.8)
    pdf.set_text_color(82, 96, 113)
    meta_line = (
        f"Formula: {est.get('formula') or '-'} | "
        f"Source: {est.get('source_file') or 'missing'} ({est.get('source_row') or '-'})"
    )
    pdf.multi_cell(0, 3.8, _latin1_safe(meta_line[:220]), border="LRB", wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Compact Risk Path
    rpath = summary.get("risk_path") or []
    if rpath:
        pdf.set_font("Helvetica", style="B", size=8.5)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(0, 4.5, "Risk Path", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=7.3)
        pdf.set_text_color(71, 85, 105)
        chain = " -> ".join(f"{h['label']}: {h['entity']}" for h in rpath)
        pdf.multi_cell(0, 3.8, _latin1_safe(chain[:280]), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2.5)

    # Assumptions & Missing Data Disclosure
    missing = summary.get("missing_data") or []
    pdf.set_font("Helvetica", style="B", size=8)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 4.2, "Causal Note & Missing Data", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=7)
    pdf.set_text_color(82, 96, 113)
    pdf.multi_cell(0, 3.5, _latin1_safe(str(summary.get("causal_note") or "")[:240]), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    if missing:
        pdf.multi_cell(0, 3.5, _latin1_safe("Missing: " + "; ".join(missing[:4])[:280]), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")

    assumptions = est.get("assumptions") or []
    if assumptions:
        pdf.multi_cell(0, 3.5, _latin1_safe("Assumptions: " + " ".join(assumptions[:3])[:260]), wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")

    # Single-page footer
    pdf.set_y(-11)
    pdf.set_font("Helvetica", size=7)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 5, "NexusAI  |  One-Page Executive Risk Summary  |  Page 1/1", align="C")
    return bytes(pdf.output())


@router.get("/summary-pdf")
def export_one_page_summary_pdf(
    period: Optional[str] = Query(default=None),
    supplier_id: Optional[str] = Query(default=None),
    disruption_days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company),
):
    """Export a shareable 1-page A4 executive summary PDF strictly scoped to the active company."""
    from backend.app.api.v1.analytics import get_executive_summary

    summary = get_executive_summary(
        period=period,
        supplier_id=supplier_id,
        disruption_days=disruption_days,
        db=db,
        company=company,
    )
    pdf_bytes = _render_one_page_summary_pdf(summary)
    filename = _safe_filename(f"{company.name}_{summary.get('selected_period') or 'summary'}_brief", "pdf")
    record_audit_event(
        db,
        user,
        action="report.summary_pdf_exported",
        target_type="report",
        target_id=filename,
        details={"company_id": company.id, "period": summary.get("selected_period"), "disruption_days": disruption_days},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/export")
def export_report(
    payload: ReportExportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company),
):
    """Export a risk brief & scenario comparison as PDF, Markdown, or formula-safe CSV scoped to the active company."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows: List[Dict[str, Any]] = []
    name_a: Optional[str] = None
    name_b: Optional[str] = None
    narrative = payload.narrative_text or ""
    citations: List[Dict[str, Any]] = []

    if payload.snapshot_a_id and payload.snapshot_b_id:
        snap_a = (
            db.query(ScenarioSnapshot)
            .filter(ScenarioSnapshot.id == payload.snapshot_a_id, ScenarioSnapshot.company_id == company.id)
            .first()
        )
        snap_b = (
            db.query(ScenarioSnapshot)
            .filter(ScenarioSnapshot.id == payload.snapshot_b_id, ScenarioSnapshot.company_id == company.id)
            .first()
        )
        if not snap_a or not snap_b:
            raise HTTPException(status_code=404, detail="One or both scenario snapshots were not found in this workspace.")
        name_a = snap_a.name
        name_b = snap_b.name
        rows = _build_snapshot_comparison_rows(snap_a.metrics_json or {}, snap_b.metrics_json or {})
        if not narrative and (snap_a.narrative_report or snap_b.narrative_report):
            narrative = snap_b.narrative_report or snap_a.narrative_report or ""

    if payload.run_id:
        run = (
            db.query(SynthesisRun)
            .filter(SynthesisRun.id == payload.run_id, SynthesisRun.company_id == company.id)
            .first()
        )
        if not run:
            raise HTTPException(status_code=404, detail=f"Synthesis run '{payload.run_id}' not found in this workspace.")
        if not narrative:
            narrative = run.output_text or ""
        citations = run.citations_json or []

    filename = _safe_filename(payload.title, payload.format)
    record_audit_event(
        db,
        user,
        action="report.exported",
        target_type="report",
        target_id=filename,
        details={"format": payload.format, "title": payload.title, "run_id": payload.run_id},
    )

    if payload.format == "pdf":
        data = _render_pdf(payload.title, generated_at, name_a, name_b, rows, narrative, citations)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if payload.format == "md":
        md_text = _render_markdown(payload.title, generated_at, name_a, name_b, rows, narrative, citations)
        return Response(
            content=md_text.encode("utf-8"),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    csv_text = _render_csv(payload.title, generated_at, name_a, name_b, rows, narrative, citations)
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

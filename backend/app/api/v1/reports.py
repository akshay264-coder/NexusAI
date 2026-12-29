import csv
import io
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from fpdf import FPDF
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.v1.scenarios import _build_snapshot_comparison_rows
from backend.app.core.audit import record_audit_event
from backend.app.core.database import get_db
from backend.app.models.investigation import ScenarioSnapshot, SynthesisRun, User
from backend.app.security.auth import UserRole, require_roles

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


@router.post("/export")
def export_report(
    payload: ReportExportRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Export a risk brief & scenario comparison as PDF, Markdown, or formula-safe CSV."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows: List[Dict[str, Any]] = []
    name_a: Optional[str] = None
    name_b: Optional[str] = None
    narrative = payload.narrative_text or ""
    citations: List[Dict[str, Any]] = []

    if payload.snapshot_a_id and payload.snapshot_b_id:
        snap_a = db.query(ScenarioSnapshot).filter(ScenarioSnapshot.id == payload.snapshot_a_id).first()
        snap_b = db.query(ScenarioSnapshot).filter(ScenarioSnapshot.id == payload.snapshot_b_id).first()
        if not snap_a or not snap_b:
            raise HTTPException(status_code=404, detail="One or both scenario snapshots were not found.")
        name_a = snap_a.name
        name_b = snap_b.name
        rows = _build_snapshot_comparison_rows(snap_a.metrics_json or {}, snap_b.metrics_json or {})
        if not narrative and (snap_a.narrative_report or snap_b.narrative_report):
            narrative = snap_b.narrative_report or snap_a.narrative_report or ""

    if payload.run_id:
        run = db.query(SynthesisRun).filter(SynthesisRun.id == payload.run_id).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Synthesis run '{payload.run_id}' not found.")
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

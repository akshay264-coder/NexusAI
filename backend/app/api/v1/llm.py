import json
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.api.v1.analytics import (
    _load_default_financials,
    _load_default_inventory,
    _load_default_suppliers,
)
from backend.app.core.audit import record_audit_event
from backend.app.core.company_data import (
    load_company_financial_data,
    load_company_inventory_data,
    load_company_suppliers_data,
)
from backend.app.core.database import SessionLocal, get_db
from backend.app.core.llm_provider import LLMProvider
from backend.app.core.llm_runtime import (
    build_llm_status_snapshot,
    get_runtime_llm_config,
    resolve_effective_provider_and_model,
    update_runtime_llm_config,
)
from backend.app.core.workspace import get_active_company
from backend.app.models.investigation import Company, SynthesisFeedback, SynthesisRun, UploadedDataRecord, UploadedDataSource, User
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.rag import RetrievalQuery
from backend.app.security.auth import UserRole, require_roles

router = APIRouter(prefix="/llm", tags=["LLM Runtime & Streaming"])


class LLMConfigUpdateRequest(BaseModel):
    mode: Optional[str] = Field(default=None, description="demo | ollama | cloud")
    ollama_base_url: Optional[str] = Field(default=None, max_length=255)
    ollama_model: Optional[str] = Field(default=None, max_length=128)
    cloud_provider: Optional[str] = Field(default=None, description="gemini | openai | groq | anthropic")
    cloud_model: Optional[str] = Field(default=None, max_length=128)
    allow_fallback: Optional[bool] = None


class LLMStreamRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    system_instruction: Optional[str] = Field(
        default="You are NexusAI, an enterprise financial and supply chain risk intelligence analyst. Ground all numbers strictly in provided deterministic metrics and clearly note assumptions."
    )
    mode: Optional[str] = Field(default=None, description="Optional per-request override: demo | ollama | cloud")
    cloud_provider: Optional[str] = Field(default=None, description="Optional override: gemini | openai | groq | anthropic")
    model: Optional[str] = Field(default=None, max_length=128)
    allow_fallback: Optional[bool] = None
    include_enterprise_context: bool = True
    cloud_consent: Optional[bool] = None
    context: Optional[Dict[str, Any]] = None


def _build_enterprise_context_summary(db: Optional[Session] = None, company: Optional[Company] = None) -> str:
    """Summarize real deterministic analytics strictly scoped to the active company workspace."""
    if company is not None and not company.is_demo and db is not None:
        fin_input, fin_sources, currency, fin_missing = load_company_financial_data(db, company)
        supps, _, _, supp_missing = load_company_suppliers_data(db, company)
        inv_items, _, _, inv_missing = load_company_inventory_data(db, company)
        lines = [f"Grounded Company Workspace: {company.name} (currency: {currency or company.default_currency})"]
        if fin_input:
            fin = FinancialIntelligenceEngine.analyze(fin_input, strict_missing=True, source_meta=fin_sources, currency=currency)
            cr = fin.liquidity.current_ratio.value
            wc = fin.liquidity.working_capital.value
            z = fin.altman_z_score.z_score
            lines.append(
                f"- Financials ({fin.period}): Current Ratio {f'{cr:.4f}x' if cr is not None else 'Cannot calculate'}, "
                f"Working Capital {f'{currency} {wc:,.0f}' if wc is not None else 'Cannot calculate'}, "
                f"Altman Z-Score {z if z is not None else 'Cannot calculate'}, "
                f"Risk {fin.composite_financial_risk_score if fin.composite_financial_risk_score is not None else 'Cannot calculate'} ({fin.risk_level})."
            )
        else:
            lines.append(f"- Financials: Cannot calculate (missing: {', '.join(fin_missing)}).")
        if supps:
            sup = SupplierRiskEngine.analyze(supps)
            lines.append(
                f"- Suppliers: {sup.total_suppliers} vendors ({currency} {sup.total_annual_spend_usd:,.0f} spend), "
                f"HHI {sup.herfindahl_hirschman_index:.1f} ({sup.hhi_market_concentration}), "
                f"Single-source {sup.single_source_spend_pct:.2f}%, Top critical: {', '.join(sup.top_critical_suppliers) or 'None'}."
            )
        else:
            lines.append(f"- Suppliers: Cannot calculate (missing: {', '.join(supp_missing)}).")
        if inv_items:
            ops = OperationalIntelligenceEngine.analyze(inv_items)
            lines.append(
                f"- Operations: Min Days of Supply {ops.minimum_days_of_supply:.1f}d, "
                f"Primary bottleneck: {ops.critical_bottleneck_part or 'None'}."
            )
        else:
            lines.append(f"- Operations: Cannot calculate (missing: {', '.join(inv_missing)}).")
        return "\n".join(lines)

    try:
        fin = FinancialIntelligenceEngine.analyze(_load_default_financials())
        sup = SupplierRiskEngine.analyze(_load_default_suppliers())
        ops = OperationalIntelligenceEngine.analyze(_load_default_inventory())
        cr = fin.liquidity.current_ratio.value
        z = fin.altman_z_score.z_score
        return (
            f"Grounded NexusAI Demo Baseline ({fin.entity_name}, {fin.period}):\n"
            f"- Liquidity: Current Ratio {cr:.4f}x, Working Capital ${fin.liquidity.working_capital.value:,.0f}, "
            f"Altman Z-Score {z if z is not None else 'Unavailable'} ({fin.altman_z_score.zone}), "
            f"Financial Risk {fin.composite_financial_risk_score:.1f}/100 ({fin.risk_level}).\n"
            f"- Suppliers: {sup.total_suppliers} vendors (${sup.total_annual_spend_usd:,.0f} spend), "
            f"HHI {sup.herfindahl_hirschman_index:.1f} ({sup.hhi_market_concentration}), "
            f"Single-source spend {sup.single_source_spend_pct:.2f}%, "
            f"Top critical: {', '.join(sup.top_critical_suppliers) or 'None'}.\n"
            f"- Operations: Minimum Days of Supply {ops.minimum_days_of_supply:.1f}d, "
            f"Primary bottleneck: {ops.critical_bottleneck_part or 'None'}, "
            f"Max lead-time exposure gap: {ops.assembly_downtime_threat_days:.1f}d."
        )
    except Exception:
        return "Deterministic baseline dataset unavailable for context grounding."


@router.get("/config")
def get_llm_config(probe: bool = Query(default=True, description="Ping Ollama /api/tags with a short timeout")):
    """Inspect active LLM runtime mode, available models, and boolean cloud key flags (no secrets exposed)."""
    return build_llm_status_snapshot(probe_ollama_live=probe)


def _apply_config_update(
    payload: LLMConfigUpdateRequest,
    db: Session,
    user: User,
) -> Dict[str, Any]:
    try:
        update_runtime_llm_config(
            mode=payload.mode,
            ollama_base_url=payload.ollama_base_url,
            ollama_model=payload.ollama_model,
            cloud_provider=payload.cloud_provider,
            cloud_model=payload.cloud_model,
            allow_fallback=payload.allow_fallback,
            db=db,
            updated_by=user.email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    snapshot = build_llm_status_snapshot(probe_ollama_live=True)
    record_audit_event(
        db,
        user,
        action="llm.config_updated",
        target_type="runtime_setting",
        target_id="llm_config",
        details={
            "mode": snapshot.get("mode"),
            "effective_provider": snapshot.get("effective_provider"),
            "effective_model": snapshot.get("effective_model"),
            "allow_fallback": snapshot.get("allow_fallback"),
        },
    )
    return snapshot


@router.post("/config")
def post_llm_config(
    payload: LLMConfigUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Switch active LLM mode/provider/model at runtime and persist preference (no secrets stored)."""
    return _apply_config_update(payload, db, user)


@router.put("/config")
def put_llm_config(
    payload: LLMConfigUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Update active LLM mode/provider/model at runtime and persist preference (no secrets stored)."""
    return _apply_config_update(payload, db, user)


def _retrieve_citations_for_prompt(
    prompt: str,
    db: Session,
    top_k: int = 5,
    company_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieve grounded evidence citations strictly scoped to the active company workspace."""
    citations: List[Dict[str, Any]] = []
    seen_ids = set()

    try:
        hits = default_retriever.search(
            RetrievalQuery(query=prompt, top_k=top_k, min_score=0.0, use_hybrid=True, company_id=company_id)
        )
    except Exception:
        hits = []

    chunk_meta_by_id = {f"EVID-{c.chunk_id}": c.metadata or {} for c in default_retriever.chunks}

    for hit in hits:
        if hit.evidence_id in seen_ids:
            continue
        seen_ids.add(hit.evidence_id)
        cmeta = chunk_meta_by_id.get(hit.evidence_id, {})
        source_id = cmeta.get("source_id") if cmeta.get("uploaded") else None
        citations.append(
            {
                "index": len(citations) + 1,
                "evidence_id": hit.evidence_id,
                "source_name": hit.doc_name,
                "source_id": source_id,
                "page_or_row": hit.page_or_row,
                "excerpt": hit.text[:280],
                "relevance": round(float(hit.score), 4),
            }
        )

    # Supplement ONLY from this company's SQL uploaded records if retriever hasn't indexed them
    if len(citations) < top_k:
        try:
            q = db.query(UploadedDataRecord).join(UploadedDataSource, UploadedDataRecord.source_id == UploadedDataSource.id)
            if company_id is not None:
                q = q.filter(UploadedDataSource.company_id == company_id)
            q_rows = q.order_by(UploadedDataRecord.created_at.desc()).limit(20).all()
            prompt_tokens = {w for w in prompt.lower().split() if len(w) > 3}
            for rec in q_rows:
                evid = f"EVID-{rec.vector_chunk_id or rec.id}"
                if evid in seen_ids:
                    continue
                txt = (rec.text_chunk or "").strip()
                if not txt:
                    continue
                lower_txt = txt.lower()
                overlap = sum(1 for tok in prompt_tokens if tok in lower_txt)
                if overlap > 0 or not citations:
                    seen_ids.add(evid)
                    citations.append(
                        {
                            "index": len(citations) + 1,
                            "evidence_id": evid,
                            "source_name": rec.source.filename if rec.source else "uploaded_source",
                            "source_id": rec.source_id,
                            "page_or_row": rec.page_or_row,
                            "excerpt": txt[:280],
                            "relevance": round(min(1.0, 0.35 + overlap * 0.15), 4),
                        }
                    )
                    if len(citations) >= top_k:
                        break
        except Exception:
            pass

    return citations


@router.post("/stream")
async def stream_llm_response(
    request: Request,
    payload: LLMStreamRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
    company: Company = Depends(get_active_company),
):
    """Stream token-by-token LLM output via SSE with local-first cloud consent gate and company isolation."""
    state = get_runtime_llm_config()
    eff_mode, eff_provider, eff_model = resolve_effective_provider_and_model(
        mode=payload.mode,
        cloud_provider=payload.cloud_provider,
        model=payload.model,
    )
    allow_fb = state["allow_fallback"] if payload.allow_fallback is None else payload.allow_fallback

    # Local-first privacy gate: NEVER send real company data to a cloud LLM without explicit consent
    if eff_mode == "cloud" and not company.is_demo:
        has_consent = bool(company.cloud_ai_consent) or (payload.cloud_consent is True)
        if not has_consent:
            record_audit_event(
                db,
                user,
                action="llm.cloud_blocked_no_consent",
                target_type="company",
                target_id=company.id,
                details={"provider": eff_provider, "model": eff_model},
                status="failed",
            )
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "CLOUD_CONSENT_REQUIRED",
                    "message": f"Sending {company.name}'s data to cloud AI provider '{eff_provider}' requires explicit approval. Keep data local with Demo or Ollama, or approve cloud AI use.",
                    "provider": eff_provider,
                    "model": eff_model,
                    "company_id": company.id,
                    "company_name": company.name,
                },
            )

    provider = LLMProvider(
        provider="demo" if eff_mode == "demo" else eff_provider,
        model=eff_model,
        allow_fallback=allow_fb,
    )

    context_data = dict(payload.context or {})
    prompt_to_send = payload.prompt
    citations: List[Dict[str, Any]] = []

    if payload.include_enterprise_context:
        summary_block = _build_enterprise_context_summary(db=db, company=company)
        citations = _retrieve_citations_for_prompt(payload.prompt, db, top_k=5, company_id=company.id)
        context_data.setdefault("enterprise_summary", summary_block)
        context_data["citations"] = citations

        if eff_mode != "demo":
            ev_lines = "\n".join(
                f"[{c['index']}] {c['source_name']} ({c['page_or_row']}): {c['excerpt']}"
                for c in citations
            )
            citation_instruction = (
                "\n\nCite supporting evidence inline using markers like [1], [2] matching the numbered sources below. "
                "Do not invent citation numbers."
                if ev_lines
                else ""
            )
            prompt_to_send = f"{summary_block}\n\nEvidence Sources:\n{ev_lines}{citation_instruction}\n\nUser Question: {payload.prompt}"

    # Create persisted synthesis_run record up-front scoped to company_id
    run_id = str(uuid.uuid4())
    context_data["run_id"] = run_id
    try:
        db.add(
            SynthesisRun(
                id=run_id,
                company_id=company.id,
                title=payload.prompt.strip()[:120] or "Synthesis Run",
                prompt=payload.prompt,
                output_text="",
                citations_json=citations,
                llm_mode=eff_mode,
                provider="demo-deterministic" if eff_mode == "demo" else eff_provider,
                model=eff_model,
                status="stopped",
                created_by=user.email,
            )
        )
        db.commit()
    except Exception:
        db.rollback()

    async def event_stream():
        accumulated_parts: List[str] = []
        final_status = "stopped"
        final_provider = "demo-deterministic" if eff_mode == "demo" else eff_provider
        final_model = eff_model
        final_mode = eff_mode
        final_latency: Optional[float] = None
        final_tokens: Optional[int] = None
        try:
            async for event in provider.stream_generate(
                prompt=prompt_to_send,
                system_instruction=payload.system_instruction or "",
                context_data=context_data,
                cancel_check=request.is_disconnected,
            ):
                if "meta" in event and isinstance(event["meta"], dict):
                    final_mode = event["meta"].get("mode", final_mode)
                    final_provider = event["meta"].get("provider", final_provider)
                    final_model = event["meta"].get("model", final_model)
                if isinstance(event.get("token"), str):
                    accumulated_parts.append(event["token"])
                if event.get("error"):
                    final_status = "error"
                if event.get("done"):
                    if event.get("error"):
                        final_status = "error"
                    else:
                        final_status = "completed"
                        final_latency = event.get("latency_ms")
                        final_tokens = event.get("tokens_used")
                    event.setdefault("run_id", run_id)
                    event.setdefault("status", final_status)

                if await request.is_disconnected():
                    if final_status != "completed":
                        final_status = "stopped"
                    break
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:
            final_status = "error"
            yield f"data: {json.dumps({'error': str(exc), 'code': 'STREAM_ERROR'})}\n\n"
            yield f"data: {json.dumps({'done': True, 'error': True, 'run_id': run_id, 'status': 'error'})}\n\n"
        finally:
            try:
                with SessionLocal() as save_db:
                    row = save_db.query(SynthesisRun).filter(SynthesisRun.id == run_id).first()
                    if row is not None:
                        row.output_text = "".join(accumulated_parts)
                        row.llm_mode = final_mode
                        row.provider = final_provider
                        row.model = final_model
                        row.latency_ms = final_latency
                        row.token_count = final_tokens
                        row.status = final_status
                        save_db.commit()
            except Exception:
                pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _run_summary_dict(r: SynthesisRun) -> Dict[str, Any]:
    return {
        "id": r.id,
        "title": r.title,
        "prompt": r.prompt,
        "llm_mode": r.llm_mode,
        "provider": r.provider,
        "model": r.model,
        "latency_ms": r.latency_ms,
        "token_count": r.token_count,
        "status": r.status,
        "citation_count": len(r.citations_json or []),
        "created_by": r.created_by,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    }


@router.get("/runs")
def list_synthesis_runs(
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
) -> List[Dict[str, Any]]:
    """List saved synthesis runs newest first strictly scoped to the active company workspace."""
    query = db.query(SynthesisRun).filter(SynthesisRun.company_id == company.id)
    if q and q.strip():
        needle = f"%{q.strip().lower()}%"
        from sqlalchemy import func, or_

        query = query.filter(
            or_(
                func.lower(SynthesisRun.title).like(needle),
                func.lower(SynthesisRun.prompt).like(needle),
            )
        )
    rows = query.order_by(SynthesisRun.created_at.desc()).limit(limit).all()
    return [_run_summary_dict(r) for r in rows]


@router.get("/runs/{run_id}")
def get_synthesis_run(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
    company: Company = Depends(get_active_company),
) -> Dict[str, Any]:
    """Fetch full saved synthesis run scoped to the active company workspace."""
    r = db.query(SynthesisRun).filter(SynthesisRun.id == run_id, SynthesisRun.company_id == company.id).first()
    if not r:
        raise HTTPException(status_code=404, detail=f"Synthesis run '{run_id}' not found.")
    fb = (
        db.query(SynthesisFeedback)
        .filter(
            SynthesisFeedback.run_id == run_id,
            SynthesisFeedback.created_by == user.email,
            SynthesisFeedback.evidence_id.is_(None),
        )
        .first()
    )
    data = _run_summary_dict(r)
    data.update(
        {
            "output_text": r.output_text,
            "citations_json": r.citations_json or [],
            "my_feedback": (
                {
                    "rating": fb.rating,
                    "reason_tag": fb.reason_tag,
                    "comment": fb.comment,
                }
                if fb
                else None
            ),
        }
    )
    return data


@router.delete("/runs/{run_id}")
def delete_synthesis_run(
    run_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
    company: Company = Depends(get_active_company),
) -> Dict[str, Any]:
    """Delete a saved synthesis run (ADMIN or run owner only, scoped to workspace)."""
    r = db.query(SynthesisRun).filter(SynthesisRun.id == run_id, SynthesisRun.company_id == company.id).first()
    if not r:
        raise HTTPException(status_code=404, detail=f"Synthesis run '{run_id}' not found.")
    if user.role != UserRole.ADMIN.value and r.created_by != user.email:
        raise HTTPException(status_code=403, detail="Only ADMIN or the run owner can delete this synthesis run.")
    db.delete(r)
    db.commit()
    return {"message": f"Deleted synthesis run '{run_id}'.", "id": run_id}

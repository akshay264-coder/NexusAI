import json
from typing import Any, Dict, Optional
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
from backend.app.core.database import get_db
from backend.app.core.llm_provider import LLMProvider
from backend.app.core.llm_runtime import (
    build_llm_status_snapshot,
    get_runtime_llm_config,
    resolve_effective_provider_and_model,
    update_runtime_llm_config,
)
from backend.app.models.investigation import User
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
    context: Optional[Dict[str, Any]] = None


def _build_enterprise_context_summary() -> str:
    """Summarize real deterministic analytics so LLM streaming stays grounded in actual metrics."""
    try:
        fin = FinancialIntelligenceEngine.analyze(_load_default_financials())
        sup = SupplierRiskEngine.analyze(_load_default_suppliers())
        ops = OperationalIntelligenceEngine.analyze(_load_default_inventory())
        cr = fin.liquidity.current_ratio.value
        z = fin.altman_z_score.z_score
        return (
            f"Grounded NexusAI Baseline ({fin.entity_name}, {fin.period}):\n"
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
    return build_llm_status_snapshot(probe_ollama_live=True)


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


@router.post("/stream")
async def stream_llm_response(
    request: Request,
    payload: LLMStreamRequest,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Stream token-by-token LLM output via Server-Sent Events (supports Demo, Ollama, and Cloud providers)."""
    state = get_runtime_llm_config()
    eff_mode, eff_provider, eff_model = resolve_effective_provider_and_model(
        mode=payload.mode,
        cloud_provider=payload.cloud_provider,
        model=payload.model,
    )
    allow_fb = state["allow_fallback"] if payload.allow_fallback is None else payload.allow_fallback

    provider = LLMProvider(
        provider="demo" if eff_mode == "demo" else eff_provider,
        model=eff_model,
        allow_fallback=allow_fb,
    )

    context_data = dict(payload.context or {})
    prompt_to_send = payload.prompt
    if payload.include_enterprise_context:
        summary_block = _build_enterprise_context_summary()
        context_data.setdefault("enterprise_summary", summary_block)
        if eff_mode != "demo":
            prompt_to_send = f"{summary_block}\n\nUser Question: {payload.prompt}"

    async def event_stream():
        try:
            async for event in provider.stream_generate(
                prompt=prompt_to_send,
                system_instruction=payload.system_instruction or "",
                context_data=context_data,
                cancel_check=request.is_disconnected,
            ):
                if await request.is_disconnected():
                    break
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc), 'code': 'STREAM_ERROR'})}\n\n"
            yield f"data: {json.dumps({'done': True, 'error': True})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

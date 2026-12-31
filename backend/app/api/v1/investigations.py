import hashlib
import json
import asyncio
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.company_data import (
    load_company_financial_data,
    load_company_inventory_data,
    load_company_suppliers_data,
)
from backend.app.core.database import get_db, SessionLocal
from backend.app.core.workspace import get_active_company, get_active_company_for_write
from backend.app.graph.builder import get_company_graph_engine
from backend.app.models.investigation import (
    Company,
    Investigation,
    AgentTask,
    EvidenceItem,
    SimulationRun,
    Recommendation,
    User,
)
from backend.app.security.auth import UserRole, require_roles
from backend.app.services.jobs import BackgroundJobManager
from backend.app.schemas.investigation import (
    InvestigationCreate,
    InvestigationRead,
)
from backend.app.orchestration.state import InvestigationState
from backend.app.agents.workflow import investigation_workflow

router = APIRouter(prefix="/investigations", tags=["Multi-Agent Investigations"])

# In-memory execution store for real-time state and streaming
RUNNING_INVESTIGATIONS: Dict[str, Dict[str, Any]] = {}


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _init_graph_state(
    inv: Investigation,
    payload: InvestigationCreate,
    db: Optional[Session] = None,
    company: Optional[Company] = None,
) -> InvestigationState:
    input_datasets: Dict[str, Any] = {}
    eval_flags: Optional[Dict[str, Any]] = None
    if company is not None and not company.is_demo and db is not None:
        fin_input, fin_sources, currency, _ = load_company_financial_data(db, company)
        supps, supp_sources, _, _ = load_company_suppliers_data(db, company)
        inv_items, inv_sources, _, _ = load_company_inventory_data(db, company)
        input_datasets = {
            "is_demo": False,
            "company_id": company.id,
            "currency": currency or company.default_currency,
            "financials": fin_input.model_dump() if fin_input else None,
            "financial_sources": fin_sources,
            "suppliers": [s.model_dump() for s in supps],
            "supplier_sources": supp_sources,
            "inventory": [i.model_dump() for i in inv_items],
            "inventory_sources": inv_sources,
        }
        eval_flags = {
            "company_id": company.id,
            "use_rag": True,
            "use_graph": True,
            "graph_engine": get_company_graph_engine(db, company),
        }
    elif company is not None and company.is_demo:
        input_datasets = {"is_demo": True, "company_id": company.id, "currency": "USD"}
        eval_flags = {"company_id": company.id, "use_rag": True, "use_graph": True}

    return {
        "investigation_id": inv.id,
        "user_query": inv.description or inv.title,
        "target_company": inv.target_entity,
        "input_datasets": input_datasets,
        "scenario_parameters": payload.scenario_parameters or {},
        "financial_findings": None,
        "supplier_findings": None,
        "operational_findings": None,
        "scenario_findings": None,
        "propagation_findings": None,
        "graph_context": None,
        "eval_flags": eval_flags,
        "evidence_references": [],
        "contradictions": [],
        "critic_approved": False,
        "critic_feedback": None,
        "verification_results": None,
        "final_report": None,
        "investigation_status": "CREATED",
        "active_subtasks": [],
        "completed_subtasks": [],
        "current_phase": "INIT",
        "next_agent": None,
        "retry_count": 0,
        "max_retries": 2,
        "agent_execution_history": [],
        "created_at": inv.created_at.isoformat() if inv.created_at else get_utc_now().isoformat(),
        "updated_at": inv.updated_at.isoformat() if inv.updated_at else get_utc_now().isoformat(),
    }


def _open_session(db_bind=None) -> Session:
    if db_bind is not None:
        return sessionmaker(autocommit=False, autoflush=False, bind=db_bind)()
    return SessionLocal()


def _run_and_persist(inv_id: str, state: InvestigationState, db_bind=None):
    """Execute LangGraph workflow and persist all agent tasks, evidence, and recommendations to DB."""
    try:
        RUNNING_INVESTIGATIONS[inv_id]["status"] = "RUNNING"
        final_state = investigation_workflow.run(state)
        RUNNING_INVESTIGATIONS[inv_id]["state"] = final_state
        RUNNING_INVESTIGATIONS[inv_id]["status"] = "COMPLETED"

        # Persist to database
        with _open_session(db_bind) as db:
            inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
            if inv:
                inv.status = final_state.get("investigation_status", "COMPLETED")
                inv.updated_at = get_utc_now()

                # Save Risk Score & Level strictly if computed (never fabricate 68.5 / HIGH)
                fin = final_state.get("financial_findings") or {}
                inv.risk_score = fin.get("composite_financial_risk_score")
                inv.risk_level = fin.get("risk_level") or "CANNOT_CALCULATE"

                # 1. Persist Agent Tasks (deduplicated per execution)
                seen_task_ids = set()
                for entry in final_state.get("agent_execution_history", []):
                    tid = str(entry["task_id"])[:36]
                    if tid in seen_task_ids:
                        continue
                    seen_task_ids.add(tid)
                    task = AgentTask(
                        id=tid,
                        investigation_id=inv_id,
                        agent_name=entry["agent_name"],
                        task_description=entry["action"],
                        status=entry["status"],
                        input_data={"summary": entry["input_summary"]},
                        output_data={"summary": entry["output_summary"], "tokens": entry["token_usage"]},
                        confidence_score=entry["confidence_score"],
                    )
                    db.merge(task)

                # 2. Persist Evidence Items (deduplicated and investigation-scoped within VARCHAR(36))
                seen_ev_keys = set()
                for ev in final_state.get("evidence_references", []):
                    raw_ev_id = str(ev["id"])
                    if raw_ev_id in seen_ev_keys:
                        continue
                    seen_ev_keys.add(raw_ev_id)
                    scoped_ev_id = "ev-" + hashlib.sha256(f"{inv_id}:{raw_ev_id}".encode("utf-8")).hexdigest()[:32]
                    db_ev = EvidenceItem(
                        id=scoped_ev_id,
                        investigation_id=inv_id,
                        source_type=str(ev["source_type"])[:100],
                        source_name=str(ev["source_name"])[:255],
                        page_or_row=str(ev.get("page_or_row"))[:255] if ev.get("page_or_row") is not None else None,
                        extracted_text=ev["extracted_text"],
                        entity_associated=str(inv.target_entity)[:255],
                        verification_status=str(ev.get("verification_status", "VERIFIED"))[:50],
                        confidence_score=ev.get("confidence_score", 1.0),
                    )
                    db.merge(db_ev)

                # 3. Persist Recommendations (deduplicated within VARCHAR(36))
                seen_rec_ids = set()
                final_rep = final_state.get("final_report") or {}
                for rec in final_rep.get("recommendations", []):
                    raw_rec_id = str(rec["id"])
                    if raw_rec_id in seen_rec_ids:
                        continue
                    seen_rec_ids.add(raw_rec_id)
                    scoped_rec_id = "rec-" + hashlib.sha256(f"{inv_id}:{raw_rec_id}".encode("utf-8")).hexdigest()[:31]
                    db_rec = Recommendation(
                        id=scoped_rec_id,
                        investigation_id=inv_id,
                        priority=rec["priority"],
                        action_title=rec["action_title"],
                        action_details=rec["action_details"],
                        estimated_cost_usd=rec.get("estimated_cost_usd"),
                        estimated_risk_reduction=rec.get("estimated_risk_reduction"),
                        status="PENDING_APPROVAL",
                    )
                    db.merge(db_rec)

                # 4. Persist Simulation Run
                sim = final_state.get("scenario_findings")
                if sim:
                    sim_run = SimulationRun(
                        investigation_id=inv_id,
                        scenario_type=sim.get("scenario_type", "SUPPLIER_FAILURE"),
                        parameters=sim.get("parameters", {}),
                        baseline_metrics=sim.get("baseline", {}),
                        shocked_metrics=sim.get("stressed", {}),
                        delta_metrics={
                            "delta_revenue_usd": sim.get("delta_revenue_usd"),
                            "delta_revenue_pct": sim.get("delta_revenue_pct"),
                            "delta_working_capital_usd": sim.get("delta_working_capital_usd"),
                        },
                    )
                    db.add(sim_run)

                db.commit()

    except Exception as e:
        RUNNING_INVESTIGATIONS[inv_id]["status"] = "FAILED"
        RUNNING_INVESTIGATIONS[inv_id]["error"] = str(e)
        with _open_session(db_bind) as db:
            inv = db.query(Investigation).filter(Investigation.id == inv_id).first()
            if inv:
                inv.status = "FAILED"
                db.commit()


# ---------------------------------------------------------------------------
# API CONTROLLERS
# ---------------------------------------------------------------------------

@router.get("", response_model=List[InvestigationRead])
def list_investigations(
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """List persisted investigations scoped to the active company workspace."""
    return (
        db.query(Investigation)
        .filter(Investigation.company_id == company.id)
        .order_by(Investigation.created_at.desc())
        .all()
    )


@router.post("", response_model=InvestigationRead)
def create_investigation(
    payload: InvestigationCreate,
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company_for_write),
):
    """Create a new risk investigation scoped to the active company workspace."""
    active_company = company if isinstance(company, Company) else None
    is_demo = active_company.is_demo if active_company is not None else True
    target = payload.target_entity if is_demo else active_company.name
    inv = Investigation(
        company_id=active_company.id if active_company is not None else "demo-apex",
        title=payload.title,
        description=payload.description,
        target_entity=target,
        status="CREATED",
        risk_level="MEDIUM" if is_demo else None,
        risk_score=50.0 if is_demo else None,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)

    state = _init_graph_state(inv, payload, db=db, company=active_company)
    RUNNING_INVESTIGATIONS[inv.id] = {
        "status": "CREATED",
        "state": state,
    }
    return inv


def _run_and_persist_job(inv_id: str, state: InvestigationState, job_id: Optional[str] = None, db_bind=None):
    with _open_session(db_bind) as db:
        if job_id:
            BackgroundJobManager.mark_running(db, job_id)
    _run_and_persist(inv_id, state, db_bind=db_bind)
    with _open_session(db_bind) as db:
        if job_id:
            st = RUNNING_INVESTIGATIONS.get(inv_id, {}).get("status", "COMPLETED")
            if st == "FAILED":
                BackgroundJobManager.mark_failed(db, job_id, RUNNING_INVESTIGATIONS.get(inv_id, {}).get("error", "Execution failed"))
            else:
                BackgroundJobManager.mark_completed(db, job_id, {"investigation_id": inv_id, "status": st})


@router.post("/{id}/run")
def run_investigation(
    id: str,
    background_tasks: BackgroundTasks,
    async_mode: bool = False,
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company_for_write),
):
    """Trigger the LangGraph supervisor workflow for the investigation with persistent job tracking."""
    active_company = company if isinstance(company, Company) else None
    q = db.query(Investigation).filter(Investigation.id == id)
    if active_company is not None:
        q = q.filter(Investigation.company_id == active_company.id)
    inv = q.first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    if id not in RUNNING_INVESTIGATIONS:
        # Reconstruct initial state
        create_payload = InvestigationCreate(
            title=inv.title,
            description=inv.description,
            target_entity=inv.target_entity,
        )
        RUNNING_INVESTIGATIONS[id] = {
            "status": "CREATED",
            "state": _init_graph_state(inv, create_payload, db=db, company=active_company),
        }

    job, is_new = BackgroundJobManager.enqueue_or_get(
        db=db,
        job_type="INVESTIGATION",
        target_id=id,
        idempotency_key=f"inv-run:{id}",
    )
    if not is_new and async_mode:
        return {
            "investigation_id": id,
            "job_id": job.id,
            "status": job.status,
            "message": "Investigation job already active.",
        }

    state = RUNNING_INVESTIGATIONS[id]["state"]
    db_bind = db.get_bind() if hasattr(db, "get_bind") else None
    if async_mode and background_tasks is not None:
        RUNNING_INVESTIGATIONS[id]["status"] = "RUNNING"
        background_tasks.add_task(_run_and_persist_job, id, state, job.id, db_bind)
        return {
            "investigation_id": id,
            "job_id": job.id,
            "status": "RUNNING",
            "message": "LangGraph multi-agent orchestration queued in background.",
        }

    _run_and_persist_job(id, state, job.id, db_bind=db_bind)
    return {
        "investigation_id": id,
        "job_id": job.id,
        "status": RUNNING_INVESTIGATIONS[id]["status"],
        "message": "LangGraph multi-agent orchestration executed successfully.",
    }


@router.get("/{id}/status")
def get_investigation_status(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve live status, current phase, and active subtasks."""
    if id in RUNNING_INVESTIGATIONS:
        state = RUNNING_INVESTIGATIONS[id].get("state", {})
        return {
            "investigation_id": id,
            "status": RUNNING_INVESTIGATIONS[id].get("status", "UNKNOWN"),
            "current_phase": state.get("current_phase", "IDLE"),
            "active_subtasks": state.get("active_subtasks", []),
            "completed_subtasks": state.get("completed_subtasks", []),
            "retry_count": state.get("retry_count", 0),
            "critic_approved": state.get("critic_approved", False),
        }

    inv = db.query(Investigation).filter(Investigation.id == id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return {
        "investigation_id": id,
        "status": inv.status,
        "current_phase": "COMPLETED" if inv.status == "COMPLETED" else "IDLE",
        "active_subtasks": [],
        "completed_subtasks": [],
        "retry_count": 0,
        "critic_approved": True,
    }


@router.get("/{id}/agents")
def get_agent_execution_logs(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve detailed agent task execution history and observability metrics."""
    if id in RUNNING_INVESTIGATIONS:
        state = RUNNING_INVESTIGATIONS[id].get("state", {})
        return {
            "investigation_id": id,
            "tasks": state.get("agent_execution_history", []),
        }

    tasks = db.query(AgentTask).filter(AgentTask.investigation_id == id).all()
    return {
        "investigation_id": id,
        "tasks": [
            {
                "task_id": t.id,
                "agent_name": t.agent_name,
                "action": t.task_description,
                "status": t.status,
                "confidence_score": t.confidence_score,
                "output_summary": t.output_data.get("summary") if t.output_data else None,
            }
            for t in tasks
        ],
    }


@router.get("/{id}/results")
def get_investigation_results(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve full structured results including final executive report and cross-domain findings."""
    if id in RUNNING_INVESTIGATIONS and RUNNING_INVESTIGATIONS[id].get("state"):
        state = RUNNING_INVESTIGATIONS[id]["state"]
        return {
            "investigation_id": id,
            "status": RUNNING_INVESTIGATIONS[id]["status"],
            "financial_findings": state.get("financial_findings"),
            "supplier_findings": state.get("supplier_findings"),
            "operational_findings": state.get("operational_findings"),
            "scenario_findings": state.get("scenario_findings"),
            "propagation_findings": state.get("propagation_findings"),
            "evidence_references": state.get("evidence_references", []),
            "contradictions": state.get("contradictions", []),
            "verification_results": state.get("verification_results"),
            "final_report": state.get("final_report"),
        }

    inv = db.query(Investigation).filter(Investigation.id == id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    recs = db.query(Recommendation).filter(Recommendation.investigation_id == id).all()
    evs = db.query(EvidenceItem).filter(EvidenceItem.investigation_id == id).all()
    tasks = db.query(AgentTask).filter(AgentTask.investigation_id == id).all()
    sims = db.query(SimulationRun).filter(SimulationRun.investigation_id == id).order_by(SimulationRun.created_at.desc()).all()

    serialized_evs = [
        {
            "id": e.id,
            "source_type": e.source_type,
            "source_name": e.source_name,
            "page_or_row": e.page_or_row,
            "extracted_text": e.extracted_text,
            "confidence_score": e.confidence_score,
        }
        for e in evs
    ]
    serialized_recs = [
        {
            "id": r.id,
            "priority": r.priority,
            "action_title": r.action_title,
            "action_details": r.action_details,
            "estimated_cost_usd": r.estimated_cost_usd,
            "estimated_risk_reduction": r.estimated_risk_reduction,
            "status": r.status,
        }
        for r in recs
    ]

    final_report = None
    if inv.status == "COMPLETED":
        report_task = next((t for t in tasks if "Report" in t.agent_name and t.output_data), None)
        critic_task = next((t for t in tasks if "Critic" in t.agent_name), None)
        sim_latest = sims[0] if sims else None
        rev_delta = (sim_latest.delta_metrics or {}).get("delta_revenue_usd") if sim_latest else None
        sim_note = (
            f" Stressed simulation revenue impact: ${abs(float(rev_delta)):,.2f}."
            if isinstance(rev_delta, (int, float))
            else ""
        )
        summary_text = (
            (report_task.output_data.get("summary") if report_task and report_task.output_data else None)
            or f"Persisted cross-domain risk report for {inv.target_entity}: Risk Level {inv.risk_level} (Score {inv.risk_score}).{sim_note} Supported by {len(serialized_evs)} verified evidence items."
        )
        final_report = {
            "report_id": f"REP-{inv.id[:7]}",
            "investigation_id": inv.id,
            "generated_at": (inv.updated_at or inv.created_at).isoformat(),
            "verification_status": "PASSED" if (critic_task and critic_task.status == "COMPLETED") else inv.status,
            "executive_summary": summary_text,
            "epistemic_breakdown": {
                "assumptions": ["Loaded from persisted SQLite investigation state."],
                "missing_inputs": [],
            },
            "recommendations": serialized_recs,
            "evidence_references": serialized_evs,
        }

    return {
        "investigation_id": id,
        "status": inv.status,
        "target_entity": inv.target_entity,
        "risk_level": inv.risk_level,
        "risk_score": inv.risk_score,
        "evidence_references": serialized_evs,
        "recommendations": serialized_recs,
        "final_report": final_report,
    }


@router.get("/{id}/stream")
async def stream_investigation_events(
    id: str,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Server-Sent Events (SSE) stream providing real-time execution logs as agents progress."""
    async def event_generator():
        last_logged = 0
        for _ in range(60):  # Stream up to 60 seconds
            if id in RUNNING_INVESTIGATIONS:
                state = RUNNING_INVESTIGATIONS[id].get("state", {})
                history = state.get("agent_execution_history", [])
                if len(history) > last_logged:
                    for entry in history[last_logged:]:
                        data_payload = json.dumps({
                            "agent": entry["agent_name"],
                            "action": entry["action"],
                            "status": entry["status"],
                            "output": entry.get("output_summary"),
                            "confidence": entry.get("confidence_score"),
                            "timestamp": entry.get("start_time"),
                        })
                        yield f"data: {data_payload}\n\n"
                    last_logged = len(history)

                if RUNNING_INVESTIGATIONS[id].get("status") in ["COMPLETED", "FAILED"]:
                    yield f"data: {json.dumps({'event': 'FINISHED', 'status': RUNNING_INVESTIGATIONS[id]['status']})}\n\n"
                    break

            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

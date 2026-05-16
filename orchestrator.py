import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

import redis as redis_lib

from agents.critique_agent import critique
from agents.intent_agent import detect_intent
from agents.labor_agent import estimate_labor
from agents.material_agent import estimate_materials
from agents.scope_agent import next_turn
from agents.synthesis_agent import synthesize
from models.schemas import (
    CostEstimate, CritiqueResult, ProjectSpec, ProjectType, TurnResult
)
from tracer import make_span, save_html

SESSION_TTL = 86400  # seconds (24 hours)

_redis = redis_lib.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"), decode_responses=True)


def _key(session_id: str) -> str:
    return f"hce:session:{session_id}"


def _load(session_id: str) -> dict:
    raw = _redis.get(_key(session_id))
    if not raw:
        raise KeyError(f"Session {session_id} not found or expired")
    return json.loads(raw)


def _save(session_id: str, data: dict) -> None:
    _redis.setex(_key(session_id), SESSION_TTL, json.dumps(data))


def start(user_input: str) -> tuple[str, TurnResult]:
    """Begin a new estimation session. Returns (session_id, first turn)."""
    spans = []

    t0 = time.time()
    project_type = detect_intent(user_input)
    spans.append(make_span("IntentAgent", user_input, project_type, t0))

    session_id = str(uuid.uuid4())
    history = [{"role": "user", "content": user_input}]
    scope_turn = 1

    t0 = time.time()
    result = next_turn(project_type, history)
    spans.append(make_span(f"ScopeAgent (turn {scope_turn})", {"project_type": project_type, "history": history}, result, t0))

    if isinstance(result, ProjectSpec):
        return session_id, _finish_pipeline(session_id, {}, result, spans)

    history.append({"role": "assistant", "content": result})
    _save(session_id, {"project_type": project_type.value, "history": history, "spans": spans, "scope_turn": scope_turn})
    return session_id, TurnResult(status="question", question=result)


def reply(session_id: str, user_reply: str) -> TurnResult:
    """Continue an existing session with a user reply."""
    data = _load(session_id)
    project_type = ProjectType(data["project_type"])
    history = data["history"]
    spans = data.get("spans", [])
    scope_turn = data.get("scope_turn", 1) + 1

    history.append({"role": "user", "content": user_reply})

    t0 = time.time()
    result = next_turn(project_type, history)
    spans.append(make_span(f"ScopeAgent (turn {scope_turn})", {"project_type": project_type, "history": history}, result, t0))

    if isinstance(result, ProjectSpec):
        return _finish_pipeline(session_id, data, result, spans)

    history.append({"role": "assistant", "content": result})
    _save(session_id, {**data, "history": history, "spans": spans, "scope_turn": scope_turn})
    return TurnResult(status="question", question=result)


def approve(session_id: str, override: Optional[dict] = None) -> TurnResult:
    """Human approves a flagged estimate, optionally overriding low/mid/high."""
    data = _load(session_id)
    estimate_data = data["estimate"]
    spans = data.get("spans", [])

    decision = "approved as-is"
    if override:
        estimate_data = {**estimate_data, **override}
        decision = f"edited → low=${override.get('low')}, mid=${override.get('mid')}, high=${override.get('high')}"

    estimate = CostEstimate(**estimate_data)
    critique_result = CritiqueResult(**data["critique"])

    t0 = time.time()
    spans.append(make_span(
        "HumanReview",
        {"flagged_estimate": data["estimate"], "critique_flags": data["critique"]["flags"]},
        {"decision": decision, "final_low": estimate.low, "final_mid": estimate.mid, "final_high": estimate.high},
        t0,
    ))

    _save(session_id, {**data, "status": "complete"})
    trace_path = save_html(session_id, spans)
    return TurnResult(status="complete", estimate=estimate, critique=critique_result, trace_path=trace_path)


def _finish_pipeline(session_id: str, data: dict, spec: ProjectSpec, spans: list) -> TurnResult:
    """Run the estimation pipeline and return either awaiting_review or complete."""
    pipeline_spans, estimate, critique_result = _run_pipeline(spec)
    spans = spans + pipeline_spans

    if not critique_result.validated:
        _save(session_id, {
            **data,
            "status": "awaiting_review",
            "estimate": estimate.model_dump(mode="json"),
            "critique": critique_result.model_dump(mode="json"),
            "spans": spans,
        })
        return TurnResult(status="awaiting_review", estimate=estimate, critique=critique_result)

    _save(session_id, {**data, "status": "complete", "spans": spans})
    trace_path = save_html(session_id, spans)
    return TurnResult(status="complete", estimate=estimate, critique=critique_result, trace_path=trace_path)


def _run_pipeline(spec: ProjectSpec) -> tuple[list[dict], CostEstimate, CritiqueResult]:
    parallel_spans: list[dict] = []

    def run_labor():
        t0 = time.time()
        result = estimate_labor(spec)
        parallel_spans.append(make_span("LaborAgent", spec, result, t0))
        return result

    def run_materials():
        t0 = time.time()
        result = estimate_materials(spec)
        parallel_spans.append(make_span("MaterialAgent", spec, result, t0))
        return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        labor_future = executor.submit(run_labor)
        material_future = executor.submit(run_materials)
        labor = labor_future.result()
        materials = material_future.result()

    parallel_spans.sort(key=lambda s: s["agent"])

    t0 = time.time()
    estimate = synthesize(spec, labor, materials)
    synth_span = make_span("SynthesisAgent", {"spec": spec, "labor": labor, "materials": materials}, estimate, t0)

    t0 = time.time()
    critique_result = critique(spec, estimate)
    critique_span = make_span("CritiqueAgent", {"spec": spec, "estimate": estimate}, critique_result, t0)

    return parallel_spans + [synth_span, critique_span], estimate, critique_result

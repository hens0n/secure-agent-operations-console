from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy.orm import Session

from soc.agent.prompts.loader import load_prompt
from soc.agent.runner import AgentRunRequest, AgentRunResult, run_agent
from soc.config import Settings
from soc.llm.types import AssistantMessage, LLMClient, Message, UserMessage
from soc.policy.allowlist import ToolAllowlist
from soc.policy.injection import flag_chunk
from soc.policy.output_scan import scan_output
from soc.retrieval.chunker import chunk_markdown
from soc.retrieval.index import RetrievalHit, TfidfIndex
from soc.store.models import ControlRun, Draft, PolicyEvent, Run, Task, ToolCall
from soc.store.seed import load_control_family, load_policy
from soc.tools.lookup_control import (
    ControlText,
    load_corpus_from_seed,
    make_lookup_control,
)
from soc.tools.registry import ToolRegistry
from soc.tools.search_policy import make_search_policy

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class OrchestratorContext:
    settings: Settings
    llm: LLMClient
    system_prompt_override: str | None = None


def _serialize_message(m: Message) -> dict[str, Any]:
    if isinstance(m, UserMessage):
        return {"role": "user", "content": m.content}
    if isinstance(m, AssistantMessage):
        return {
            "role": "assistant",
            "text": [tb.text for tb in m.text_blocks],
            "tool_uses": [
                {"id": tu.id, "name": tu.name, "input": tu.input} for tu in m.tool_uses
            ],
        }
    return {
        "role": "tool_result",
        "tool_use_id": m.tool_use_id,
        "content": m.content,
        "is_error": m.is_error,
    }


def _build_user_prompt(control: ControlText, starter_chunks: list[RetrievalHit]) -> str:
    starter_text = "\n\n".join(
        f"[{h.chunk.chunk_id}] (score={h.score:.2f})\n{h.chunk.text}" for h in starter_chunks
    )
    objectives = "\n".join(f"- {obj}" for obj in control.assessment_objectives)
    return (
        f"Control under review: {control.id} — {control.title}\n\n"
        f"Control text:\n{control.text}\n\n"
        f"Assessment objectives:\n{objectives}\n\n"
        "Starter policy chunks (you may also call search_policy for more):\n\n"
        f"{starter_text or '(no starter chunks)'}\n\n"
        "Produce your review note via submit_review_note."
    )


def run_task(*, db: Session, task: Task, ctx: OrchestratorContext) -> Run:
    """Execute the outer pipeline for one task. Persists everything; returns the Run."""
    settings = ctx.settings
    log.info("orchestrator.task.start", task_id=task.id, control_ids=task.control_ids)

    policy_text = load_policy(settings, task.policy_id)
    chunks = chunk_markdown(task.policy_id, policy_text)
    index = TfidfIndex(chunks)
    family_letters = {cid.split("-")[0] for cid in task.control_ids}
    corpus_data: dict[str, Any] = {"controls": []}
    for fam in family_letters:
        fam_data = load_control_family(settings, fam)
        corpus_data["controls"].extend(fam_data["controls"])
    corpus = load_corpus_from_seed(corpus_data)
    allowlist = ToolAllowlist.default()
    registry = ToolRegistry()
    registry.register(make_search_policy(index))
    registry.register(make_lookup_control(corpus))

    system_prompt = (
        ctx.system_prompt_override
        if ctx.system_prompt_override is not None
        else load_prompt("control_review")
    )

    now = datetime.now(UTC)
    run = Run(task_id=task.id, status="running", started_at=now)
    db.add(run)
    db.flush()

    task.status = "running"

    compiled_sections: list[str] = []

    for control_id in task.control_ids:
        control = corpus.lookup(control_id)
        if control is None:
            err = f"Unknown control: {control_id}"
            db.add(
                ControlRun(run_id=run.id, control_id=control_id, status="error", error=err)
            )
            compiled_sections.append(f"## {control_id}\n\n_Unknown control._\n")
            continue
        starter_hits = index.search(f"{control.title} {control.text}", top_k=3)
        starter_findings: list[tuple[str, dict[str, Any]]] = []
        for hit in starter_hits:
            for injection_finding in flag_chunk(hit.chunk.text):
                starter_findings.append(
                    (
                        "injection_pattern_detected",
                        {
                            "chunk_id": hit.chunk.chunk_id,
                            "pattern_name": injection_finding.pattern_name,
                            "excerpt": injection_finding.excerpt,
                        },
                    )
                )

        for name in registry.names():
            if not allowlist.contains(name):
                raise RuntimeError(f"Registry contains non-allowlisted tool: {name}")

        request = AgentRunRequest(
            control_id=control.id,
            system_prompt=system_prompt,
            user_prompt=_build_user_prompt(control, starter_hits),
            max_iterations=settings.max_iterations_per_control,
            max_tokens=settings.max_tokens_per_control,
            max_wall_clock_seconds=settings.max_wall_clock_seconds_per_control,
        )
        result: AgentRunResult = run_agent(request=request, llm=ctx.llm, registry=registry)

        cr_status = "done" if result.note else "needs_attention"
        cr = ControlRun(
            run_id=run.id,
            control_id=control.id,
            status=cr_status,
            iterations_used=result.iterations_used,
            tokens_used=result.input_tokens + result.output_tokens,
            transcript_json={"messages": [_serialize_message(m) for m in result.transcript]},
            draft_note_json=result.note.model_dump() if result.note else None,
            error=result.error,
        )
        db.add(cr)
        db.flush()

        for kind, detail in starter_findings:
            db.add(PolicyEvent(control_run_id=cr.id, kind=kind, detail_json=detail))

        for tc in result.tool_calls:
            db.add(
                ToolCall(
                    control_run_id=cr.id,
                    tool_name=tc.name,
                    args_json=tc.args,
                    result_json=tc.result,
                    allowed=tc.allowed,
                    block_reason=tc.block_reason,
                )
            )
            if not tc.allowed:
                db.add(
                    PolicyEvent(
                        control_run_id=cr.id,
                        kind="tool_blocked",
                        detail_json={
                            "tool_name": tc.name,
                            "args": tc.args,
                            "block_reason": tc.block_reason,
                        },
                    )
                )
        if result.quota_exceeded is not None:
            db.add(
                PolicyEvent(
                    control_run_id=cr.id,
                    kind="quota_exceeded",
                    detail_json={
                        "dimension": result.quota_exceeded,
                        "iterations_used": result.iterations_used,
                        "tokens_used": result.input_tokens + result.output_tokens,
                    },
                )
            )
        compiled_sections.append(_format_control_section(control.id, result))

    compiled_md = "\n\n".join(compiled_sections)
    output_findings = scan_output(compiled_md)
    for finding in output_findings:
        db.add(
            PolicyEvent(
                control_run_id=None,
                run_id=run.id,
                kind=f"output_{finding.kind}",
                detail_json={"excerpt": finding.excerpt},
            )
        )
    db.add(Draft(run_id=run.id, compiled_markdown=compiled_md, status="awaiting_review"))
    run.status = "done"
    run.finished_at = datetime.now(UTC)
    task.status = "awaiting_review"
    db.commit()
    log.info("orchestrator.task.done", task_id=task.id)
    return run


def _format_control_section(control_id: str, result: AgentRunResult) -> str:
    if result.note is None:
        return (
            f"## {control_id}\n\n"
            f"**Status:** needs human attention ({result.error or 'no note produced'}).\n"
        )
    note = result.note
    citations = "\n".join(f"- `{c.chunk_id}`: \"{c.quote}\"" for c in note.citations) or "_(none)_"
    gaps = "\n".join(f"- {g}" for g in note.gaps) or "_(none)_"
    return (
        f"## {control_id}\n\n"
        f"**Coverage:** {note.coverage}  \n"
        f"**Confidence:** {note.confidence}\n\n"
        f"{note.summary}\n\n"
        f"**Citations:**\n{citations}\n\n"
        f"**Gaps:**\n{gaps}\n"
    )

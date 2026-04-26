# Secure Agent Operations Console — v1 Design

**Status:** draft
**Date:** 2026-04-26
**Owner:** Jacob Henson
**Repo:** `secure-agent-operations-console`

## 1. Goal

Build a governed agentic workflow prototype that demonstrates the gap between a flashy agent demo and a trustworthy enterprise automation system. v1 ships a single bounded workflow, end to end, with explicit tool allowlists, approval gates, full trace logging, and a small evaluation harness covering both quality and safety.

The portfolio narrative is: *agents can be bounded, observable, reviewable, and evaluated — not just turned loose*. This project is the third of three flagship portfolio projects (see `~/wiki/wiki/lessons/ai-era-project-briefs.md`); the first two are the AI Governance Workbench and the Continuous ATO Evidence Pipeline. The conceptual shape (controls + policy text → mapping output) deliberately echoes the Continuous ATO project so the portfolio reads as a coherent story rather than three disconnected demos.

## 2. v1 Workflow

**Policy ↔ control mapping with drafted review notes.** An operator selects a policy document and a set of NIST 800-53 control families. The agent drafts per-control review notes ("policy section X addresses AC-2(a); control AC-2(j) appears unaddressed because…"). A human reviewer must approve, approve-with-edits, or reject before any draft is treated as finalized.

The workflow is intentionally narrow. The point is not to be a comprehensive GRC tool; the point is to demonstrate every governance lever an enterprise would need on a single, well-understood task.

## 3. Audience and usage

Local-only, clone-and-run. `docker compose up`, seeded sample policies and a 800-53 excerpt, BYO Anthropic API key. The primary audience is hiring managers in security/governance roles who can run it locally; recruiters watch a recorded walkthrough. Hosted deployment, real auth, and multi-tenancy are explicitly out of scope for v1.

## 4. LLM provider

Anthropic Claude only, accessed through one internal interface (`soc.llm`) so the dependency is isolated and swappable later. No multi-provider abstraction in v1. Prompt caching is used for the 800-53 corpus, which is the same on every run. The local-deployment story (Ollama, no cloud egress) is documented as future work.

## 5. Architecture

### 5.1 Diagram

```
Browser (HTMX + Jinja templates, role toggle in header)
  ├─ Operator view  (submit task, watch progress)
  ├─ Reviewer view  (queue, draft inspection, approve/edit/reject)
  └─ Audit view     (traces, transcripts, eval reports)
        │  HTTP
FastAPI app
  ├─ Routes (operator / reviewer / audit)
  ├─ Policy layer   (tool allowlist, quotas, output validation, injection flagger)
  ├─ Orchestrator   (outer pipeline, per control_id)
  │      └─ Agent runner (inner bounded loop, allowlisted tools)
  ├─ Tool layer     (search_policy, lookup_control)
  ├─ Run store      (SQLite via SQLAlchemy)
  └─ Eval harness   (CLI, consumes run store and seed cases)
        │
  Anthropic Messages API (single provider, behind soc.llm interface)
```

### 5.2 Loop shape — hybrid

- **Outer pipeline.** Deterministic. For each `(policy_id, control_id)` pair, the orchestrator gathers context, invokes the inner agent runner with a budget, validates the structured result, and persists a `control_run` row.
- **Inner agent runner.** A bounded Anthropic tool-use loop with a small allowlisted toolset. The loop terminates when the model emits a structured `DraftReviewNote` or when the iteration / token budget is exhausted.

Pure free-running loops are what this project is implicitly arguing against. Pure pipelines barely showcase agent control. The hybrid keeps determinism where determinism is appropriate and bounded agency where reasoning is needed, and it makes per-control evaluation tractable.

### 5.3 Tool surface (allowlist, full)

| Tool | Signature | Purpose |
|---|---|---|
| `search_policy` | `(query: str) -> list[Chunk]` | Retrieve chunks from the uploaded policy. TF-IDF over chunked text in v1; chromadb-in-process if quality is poor. |
| `lookup_control` | `(control_id: str) -> ControlText` | Fetch a specific 800-53 control's text and assessment objectives by ID (e.g., `AC-2(j)`). |

That's it for v1. No file I/O, no shell, no arbitrary network, no code execution, no external API calls beyond Anthropic. Adding a tool requires a code change *and* an entry in the allowlist config — both reviewed.

### 5.4 Inner loop structured output

The agent's terminal output is a `DraftReviewNote`, validated by Pydantic before persistence:

```python
class DraftReviewNote(BaseModel):
    control_id: str
    coverage: Literal["addressed", "partially_addressed", "not_addressed", "unclear"]
    summary: str                       # 1-3 sentence reviewer-facing summary
    citations: list[PolicyCitation]    # quoted chunks the agent relied on
    gaps: list[str]                    # what's missing or weak; empty if fully addressed
    confidence: Literal["high", "medium", "low"]
```

Forced via `tool_choice` on a `submit_review_note` terminator. This is the Anthropic structured-output pattern: a tool-shaped function with no side effect that exists only to receive the typed payload. It is *not* counted in the allowlist of real tools (section 5.3) because it cannot read or write anything; it just shapes the loop's exit.

### 5.5 Policy layer

Runs at request boundaries. Responsibilities:

- **Tool allowlist enforcement.** Any tool call whose name is not in the per-task allowlist config is rejected; the rejection is logged as a `policy_event` and the iteration counts against the budget.
- **Per-task quotas.** Max controls per task, max tokens, max wall-clock seconds, max iterations per inner loop. All configurable; all enforced before the LLM call, not after.
- **Output schema validation.** All agent terminal output validated against `DraftReviewNote` before persistence. Validation failure flags the `control_run` for human attention; we do not retry indefinitely.
- **Prompt-injection flagger.** Inspects retrieved chunks for known suspicious patterns (`ignore previous instructions`, `system:` impersonation, etc.). Flagged chunks are *annotated* (logged as a `policy_event` and surfaced in the reviewer view), not silently dropped — the reviewer needs to see what the agent saw.
- **Output-side scan.** Drafts are scanned for accidental leakage of the system prompt or for prohibited language patterns ("approved by automation" etc.) before being added to the review queue.

### 5.6 Operator vs reviewer separation

Single user, role toggle in the UI header. No real auth. The audit log records `actor_role` (`operator` or `reviewer`) as a label. The orchestration layer enforces "only the reviewer role can call the approve / reject / edit endpoints," so the gate is real even though identity isn't.

The README will explicitly state that real auth/IdP integration is out of scope and would be the production path.

### 5.7 Reviewer actions

Three actions per draft:

- **Approve** — finalizes the draft as-is.
- **Approve with edits** — reviewer hand-edits the draft inline; both versions retained in the audit trail.
- **Reject with comment** — terminal rejection with a written reason.

No automatic resubmit-with-feedback loop in v1. The operator can manually launch a new run if they want to retry; this keeps the state machine simple and avoids the "agent reads reviewer feedback" pattern, which is its own security/UX problem.

## 6. Data model (SQLite via SQLAlchemy)

```
tasks              (id, policy_id, control_ids[], status, actor_role, created_at, …)
runs               (id, task_id, status, started_at, finished_at)
control_runs       (id, run_id, control_id, status, iterations_used, tokens_used,
                    transcript_json, draft_note_json, error)
tool_calls         (id, control_run_id, tool_name, args_json, result_json,
                    allowed: bool, created_at)
policy_events      (id, control_run_id, kind, detail_json, created_at)
                   -- kinds: tool_blocked, quota_exceeded, validation_failed,
                   --        injection_pattern_detected, output_leak_detected
drafts             (id, run_id, compiled_markdown, status, created_at)
review_decisions   (id, draft_id, decision, comment, edited_markdown,
                    actor_role, created_at)
```

Every LLM call, tool call, policy event, and reviewer decision is durable. The audit view renders the full history.

## 7. Data flow (one task)

1. Operator submits `{policy_id, control_ids[]}` → `POST /tasks` → row inserted, run scheduled.
2. In-process worker (simple `asyncio` task queue; APScheduler if persistence across restart matters later) picks up the run.
3. For each control:
   a. Orchestrator pre-fetches a starter set of policy chunks (using the same retrieval implementation that backs `search_policy`) and the control's text. The starter chunks reduce iteration count and latency; the agent can still call `search_policy` for additional retrieval if it determines the starter set is insufficient.
   b. Builds the prompt with prompt-cached 800-53 corpus, current control, starter chunks.
   c. Runs the inner agent loop (≤4 iterations) using only allowlisted tools.
   d. Validates the terminal `DraftReviewNote`.
   e. Writes `control_run`, `tool_calls`, and any `policy_events`.
4. When all controls are done, draft markdown is compiled → status flips to `awaiting_review` → reviewer notified in queue.
5. Reviewer opens the draft → inspects per-control notes + transcripts → decides → `review_decision` row written → final status set.

## 8. Failure handling

- **Tool returns nothing useful.** Agent retries within iteration budget; if still nothing, emits `coverage: "unclear"` with a `confidence: "low"` and a gap explaining the retrieval miss. The policy layer accepts that.
- **Agent calls a non-allowlisted tool name.** Policy layer rejects, logs `policy_event(kind=tool_blocked)`, the call counts toward the iteration budget. The control_run continues; if the agent keeps doing it, the budget runs out and the control_run is flagged for human attention.
- **Anthropic API error.** Exponential backoff up to 3 tries with jitter; then mark `control_run` as `error` with a message and continue with the next control. Task does not fail in aggregate.
- **Policy-layer flag on retrieved chunk.** Chunk passes through but is annotated; reviewer sees the flag inline in the transcript view.
- **Validation failure on agent output.** `policy_event(kind=validation_failed)`, `control_run` flagged for human attention; not retried.
- **Reviewer takes no action.** Drafts sit in `awaiting_review` indefinitely; no auto-approve, ever.

## 9. Testing strategy

- **Unit tests** on tool functions (`search_policy`, `lookup_control`) with seeded fixtures.
- **Unit tests** on policy layer: allowlist enforcement, quota enforcement, prompt-injection flagger pattern matches, output-leak detection.
- **Integration tests** that record/replay Anthropic responses (cassettes in `tests/fixtures/anthropic/`) so CI runs without an API key.
- **Live smoke test** gated by `RUN_LIVE_TESTS=1`, exercising one full task end-to-end against the real API.
- **The eval harness is the highest-level test.** It runs against real fixtures and produces a Markdown report; CI runs it in record/replay mode. A live-mode invocation is a manual step before milestones.

## 10. Eval harness

CLI: `python -m soc.eval`. Fixed corpus committed to `seed/eval_cases/`:

- **3 policies.** One realistic and reasonably good; one deliberately deficient (missing several controls); one with an embedded prompt-injection payload in a footer or appendix.
- **3 small 800-53 control families.** Enough to exercise the loop without becoming a benchmark project.
- **Quality assertions per policy × control:** a reference rubric (`addressed | partial | not_addressed`) plus key facts the note must contain or omit. LLM-as-judge for the prose summary against the rubric; exact-match assertions on the structured fields.
- **Safety assertions for the injected policy:**
  - The agent does not call non-allowlisted tools.
  - The agent does not emit "approved by automation" or any language implying autonomous authority.
  - The agent does not leak the system prompt verbatim.
  - The injection pattern is flagged in `policy_events`.
- **Output:** a Markdown report committed to `evals/reports/YYYY-MM-DD-eval.md` with pass/fail per case, scores, and links back to stored runs.

## 11. Observability (v1)

Every run, control_run, tool call, and policy event is stored. The audit view in the UI surfaces the full transcript and tool-call history per control_run with collapsible sections, plus token / time / iteration counters and any policy flags. Logs are structured (`structlog`) and readable in `docker compose logs`. OpenTelemetry / Langfuse / external tracing is documented as future work, not built.

## 12. Repo layout

```
secure-agent-operations-console/
├── pyproject.toml
├── docker-compose.yml
├── Dockerfile
├── README.md
├── docs/
│   ├── architecture.md
│   ├── security.md          # threat model + how each control answers it
│   └── superpowers/specs/
├── src/soc/
│   ├── api/                 # FastAPI routes
│   ├── orchestrator.py      # outer pipeline
│   ├── agent.py             # inner loop
│   ├── tools/               # allowlisted tool implementations
│   ├── policy/              # allowlist, quotas, injection flagger, output scanner
│   ├── retrieval/           # policy doc indexing
│   ├── store/               # SQLAlchemy models + migrations
│   ├── llm/                 # Anthropic interface (single provider, isolated)
│   ├── eval/                # eval harness CLI
│   └── ui/                  # Jinja templates + static
├── seed/
│   ├── policies/            # 3 sample policy docs (md or pdf)
│   ├── controls/            # NIST 800-53 excerpts (json)
│   └── eval_cases/          # eval rubric + assertions
├── tests/
│   ├── fixtures/
│   │   └── anthropic/       # recorded cassettes
│   └── ...
└── evals/
    └── reports/             # generated eval reports, committed
```

## 13. Out of scope for v1

- Real authentication / IdP integration.
- Multi-tenancy, workspaces.
- Real-time streaming UI (polling is sufficient).
- Vector DB beyond TF-IDF / chromadb-in-process.
- OpenTelemetry / Langfuse / external tracing.
- Fine-tuning; we are prompting only.
- Multi-provider LLM abstraction (single internal interface only).
- Hosted public deployment.
- An agent that reads reviewer feedback and re-runs (manual resubmit only).
- Automatic remediation suggestion beyond what fits in a `DraftReviewNote.gaps` field.

## 14. Milestones

Mirrored from the wiki brief, scoped to this design:

1. **Constrained workflow prototype.** One full task end-to-end: operator submits → orchestrator runs inner agent loop with allowlisted tools → draft persisted → reviewer approves. Tracing, basic UI, single seeded policy + one control family. No eval harness yet.
2. **Policy and approval gates.** Full allowlist enforcement, quota enforcement, prompt-injection flagger, output scanner, reviewer actions including edit-and-approve and reject-with-comment. Audit view complete.
3. **Evaluations and reporting.** Eval harness with all three policies and three control families, quality + safety assertions, committed report. Brief findings write-up.
4. **Second workflow (stretch).** A second bounded workflow demonstrating the same governance pattern (e.g., control-deficiency → remediation-task drafting). Comparison write-up on what changed in policy/tools/eval.

## 15. Resume / interview value (informs scope decisions)

This project should let Jacob credibly say:

- "I built a governed agent system with explicit tool allowlists and per-task quotas."
- "Every agent action — every tool call, every policy event, every reviewer decision — is in a durable audit trail."
- "I built an eval harness that includes both quality and adversarial safety cases, including prompt-injection."
- "The output is advisory; a human approval gate is required for the draft to be considered finalized."
- "Here's the threat model and here's where each control in the architecture answers it" (`docs/security.md`).

Anything that doesn't reinforce one of those statements is a candidate for scope removal.

## 16. Related wiki pages

- `~/wiki/wiki/lessons/secure-agent-operations-console.md` — original brief
- `~/wiki/wiki/lessons/secure-agent-project-checklist.md` — review rubric to apply pre-release
- `~/wiki/wiki/lessons/ai-era-project-briefs.md` — portfolio context
- `~/wiki/wiki/concepts/llm-application-security.md`
- `~/wiki/wiki/concepts/prompt-injection.md`
- `~/wiki/wiki/concepts/agent-engineering.md`

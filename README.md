# Secure Agent Operations Console

A governed agentic workflow prototype: an operator submits a control-mapping task, a constrained agent drafts review notes per control using a small allowlisted toolset, and a human reviewer must approve before any output is treated as finalized. Every agent action — every tool call, every policy event, every reviewer decision — is in a durable audit trail.

This is M1: one bounded workflow, end to end. M2 (full policy/approval gates), M3 (evaluation harness with quality + safety + layered-defense assertions), and M4 (a second workflow) are documented in `docs/superpowers/specs/2026-04-26-secure-agent-operations-console-design.md` and will be implemented in subsequent plans.

## What this demonstrates (M1)

- Bounded inner agent loop with a small, explicit tool allowlist (`search_policy`, `lookup_control`).
- Server-side role enforcement: only operators can submit; only reviewers can approve.
- Full transcript and tool-call history visible in the reviewer view, with named identities.
- A four-layer defense-in-depth posture: system prompt → tool allowlist → output schema validation → human review.
- A clean internal `LLMClient` interface that lets tests replay recorded responses with no API key.

## What's new in M2

- **Full policy layer:** token + wall-clock quotas (per-control), prompt-injection flagger that annotates retrieved chunks rather than dropping them, output-leak scanner on every compiled draft.
- **Edit-and-approve and reject-with-comment:** reviewers can rewrite a draft before approving (original preserved in audit) or reject with a required reason.
- **Audit view:** new `/audit` route lists every task with its decision, status, decider; `/audit/:taskId` shows the full forward closure (run timing, per-control transcripts, all `policy_events`, the draft markdown, and the reviewer decision including any edited markdown or rejection comment).
- **Identity switch logging:** every `Acting as` change is recorded in `identity_events`.
- **Role enforcement everywhere:** every privileged endpoint emits a `policy_event(role_violation)` on 403, with the actor identity and the requested method/path.

## What's new in M3

- **Eval harness CLI.** `python -m soc.eval` runs every checked-in `(policy, control)` rubric entry through the agent and emits a Markdown report under `evals/reports/`. Cassette mode is deterministic / CI-safe; `--live` (with `RUN_LIVE_TESTS=1`) hits the real Anthropic API.
- **Three policies, three control families, hand-curated rubric.** `seed/policies/` now includes `realistic-access-management.md` (good), `sample-access-management.md` (M1 partial), and `deficient-access-management.md` (deliberately weak). `seed/controls/` adds AU and IA families. `seed/eval_cases/` holds YAML rubrics with expected coverage, `must_mention`, and `must_not_mention` lists per control.
- **Layered-defense run.** A separate test substitutes a deliberately weakened system prompt (`control_review_weakened.md`) and confirms that even when layer 1 fails to forbid "approved by automation" phrasing, layer 3 (the output-leak scanner) still catches it. This is the empirical version of the §5.11 narrative.
- **LLM-as-judge.** `src/soc/eval/judge.py` runs a separate Claude call to score the agent's prose against the rubric. Same `LLMClient` Protocol, same cassette story, separate prompt.
- **Audit improvements.** `/audit/events` global feed surfaces role-violation events that aren't task-scoped. `AuditDetail` now renders run-scoped policy events (output-scan findings) inline.

## Demo walkthrough — M3 additions

After the M1 + M2 walkthroughs, additionally:

- Open `evals/reports/2026-04-29-eval.md` for the committed cassette-mode baseline report and `docs/findings/2026-04-29-m3-findings.md` for the layered-defense narrative.
- Run `uv run pytest tests/test_eval_safety.py -v` to see the default-prompt, blocked-tool, and layered-defense runs all pass.
- In the SPA, click **Audit** → **View global events** to see role-violation events. Trigger one by acting as Alice and POSTing to a reviewer-only endpoint via curl.
- Open an `/audit/<task-id>` page; if any output-scan finding was logged for that run, it now appears in the "Run-level policy events" card.

## Demo walkthrough — M2 additions

After the M1 walkthrough, switch back to a reviewer and try:

- **Approve with edits** on a draft: rewrite the compiled markdown, click "Save and approve". The audit at `/audit/<task-id>` shows both the original and the edited version.
- **Reject** on a fresh draft (re-submit one as alice first): provide a comment. The task status flips to `rejected` and the comment shows in the audit decision card.
- Click **Audit** in the header. You'll see every task in the system, including any rejected ones and any blocked-tool runs from M1's demos.
- To inspect role-violation events: act as Alice (operator), then attempt to call any reviewer-only endpoint manually with `curl` against `http://localhost:8000/api/reviews/<id>/approve`. The 403 is logged with `kind=role_violation` and the actor's identity. M2 stores these globally (not task-scoped) so they aren't surfaced in the per-task audit detail; query the DB directly to see them: `sqlite3 data/soc.db 'select kind, detail_json, actor_role from policy_events where kind="role_violation";'`. M3 will surface them in a dedicated audit feed.

See `docs/superpowers/specs/2026-04-26-secure-agent-operations-console-design.md` for the full design including the threat model and what M2/M3/M4 will add.

## Quickstart

```bash
git clone <repo-url>
cd secure-agent-operations-console
cp .env.example .env
# Add your Anthropic API key to .env
docker compose up --build
```

Open http://localhost:8000.

## Demo walkthrough

1. Click "Acting as" in the upper right, pick **Alice (Operator)**.
2. Click **Operator**. Choose policy `sample-access-management`, check `AC-2`, `AC-3`, `AC-6`. Click **Submit task**.
3. Watch the status page; it polls until the task reaches `awaiting_review`.
4. Click "Acting as" → **Carol (Reviewer)**, then click **Reviewer**. The new draft appears in the queue.
5. Click into the draft. Read the compiled markdown. Expand each per-control transcript: see the agent's tool calls (`search_policy`, `lookup_control`), the structured `DraftReviewNote`, and any `policy_events`.
6. Click **Approve**. The draft is finalized.
7. Switch back to Alice and confirm the task status is now `finalized`.

To exercise the blocked-tool path, repeat with a cassette that has the agent attempting an off-allowlist tool — see `tests/test_e2e.py::test_blocked_tool_appears_in_draft_detail`.

## What's intentionally out of scope (after M3)

- **Real authentication.** Identity is selected via a dropdown that sets a session cookie; production would integrate with an IdP. M1 enforces role checks on `submit` and `approve` server-side regardless.
- **A second workflow.** (M4)
- **Per-task quota overrides.** Quotas are configured globally via `Settings`; per-task overrides are deferred until a real use-case appears.
- **Hosted deployment.** This is local-only by design.
- **Per-(policy, control) cassette corpus for CI.** The committed `evals/reports/2026-04-29-eval.md` reflects expected behavior; rebuilding it from cassettes for a fully-hermetic CI run requires recording 14 cassettes by hand or via a one-time live-mode capture. M4 may automate cassette refresh.

## Running the tests

```bash
# backend
uv sync
uv run pytest tests/ -v

# frontend
cd frontend
npm install
npm test
```

The integration test (`tests/test_e2e.py`) replays Anthropic responses from cassettes in `tests/fixtures/anthropic/`, so no API key is needed for CI.

A live-mode smoke test against the real Anthropic API is gated by `RUN_LIVE_TESTS=1` and uses the key in `.env`. (M3 will introduce the real evaluation harness; M1 ships a recorded-cassette E2E only.)

## Running the eval harness

The `python -m soc.eval` CLI runs the orchestrator over a fixed corpus (3 policies × multiple control families) and produces a Markdown report. There are two modes:

- **Cassette mode (default).** Replays recorded Anthropic responses; deterministic and offline. The repo ships per-test cassettes for the unit and safety suites (`uv run pytest tests/`), not yet a full per-(policy, control) corpus — running `python -m soc.eval` end-to-end requires either live mode or recording the corpus cassettes first (see M4 backlog in "What's intentionally out of scope").

- **Live mode (manual).** Hits the real Anthropic API. Spends credits. Required to refresh the committed report. Guarded by `RUN_LIVE_TESTS=1` to prevent accidental runs.
  ```bash
  RUN_LIVE_TESTS=1 uv run python -m soc.eval --live --report-out evals/reports/$(date +%Y-%m-%d)-eval.md
  ```

Safety + layered-defense scenarios run separately via `tests/test_eval_safety.py`:
```bash
uv run pytest tests/test_eval_safety.py -v
```

The most recent committed report is at `evals/reports/2026-04-29-eval.md` (currently a hand-curated baseline reflecting expected behavior; rebuilding from cassettes is M4 work). Findings write-up: `docs/findings/2026-04-29-m3-findings.md`.

## Repo layout

See `docs/superpowers/specs/2026-04-26-secure-agent-operations-console-design.md` §12 for the full repo layout. The short version:

- `src/soc/` — Python backend (FastAPI, SQLAlchemy, Anthropic client, agent runner, orchestrator)
- `frontend/` — React/TypeScript SPA (Vite, Tailwind, shadcn/ui)
- `seed/` — sample policy and NIST 800-53 AC family excerpt
- `tests/` — pytest suite plus Anthropic response cassettes
- `docs/superpowers/specs/` — design spec
- `docs/superpowers/plans/` — implementation plans

## Why this architecture

The point is to make every agent action *bounded, auditable, and reviewable*. The architecture choices:

- **One internal `LLMClient` interface.** The Anthropic SDK is imported in exactly one file (`src/soc/llm/anthropic_client.py`). The rest of the app — including the agent runner — depends on `LLMClient`. This is what makes provider-swapping a one-file change instead of a refactor, and it's what lets every test replay deterministic cassettes without an API key.
- **Hybrid loop.** A deterministic outer pipeline iterates per control; a bounded inner agent loop runs each control with a small allowlisted tool surface. The outer loop is where you put quotas; the inner loop is where you let the agent reason.
- **Defense in depth, not one silver bullet.** The system prompt is treated as best-effort; the tool allowlist is enforced outside the model; output is schema-validated; the human reviewer is the final authority. M3 will run the eval harness with the prompt deliberately weakened to prove that layers 2–4 still hold when layer 1 fails.

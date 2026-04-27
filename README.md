# Secure Agent Operations Console

A governed agentic workflow prototype: an operator submits a control-mapping task, a constrained agent drafts review notes per control using a small allowlisted toolset, and a human reviewer must approve before any output is treated as finalized. Every agent action — every tool call, every policy event, every reviewer decision — is in a durable audit trail.

This is M1: one bounded workflow, end to end. M2 (full policy/approval gates), M3 (evaluation harness with quality + safety + layered-defense assertions), and M4 (a second workflow) are documented in `docs/superpowers/specs/2026-04-26-secure-agent-operations-console-design.md` and will be implemented in subsequent plans.

## What this demonstrates (M1)

- Bounded inner agent loop with a small, explicit tool allowlist (`search_policy`, `lookup_control`).
- Server-side role enforcement: only operators can submit; only reviewers can approve.
- Full transcript and tool-call history visible in the reviewer view, with named identities.
- A four-layer defense-in-depth posture: system prompt → tool allowlist → output schema validation → human review.
- A clean internal `LLMClient` interface that lets tests replay recorded responses with no API key.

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

## What's intentionally out of scope in M1

- **Real authentication.** Identity is selected via a dropdown that sets a session cookie; production would integrate with an IdP. M1 enforces role checks on `submit` and `approve` server-side regardless.
- **Edit-and-approve, reject-with-comment.** Approve is the only reviewer action in M1. (M2)
- **Quotas beyond a hard iteration cap.** Per-token / wall-clock quotas, prompt-injection flagger, output-leak scanner. (M2)
- **Audit view.** A dedicated `/audit` route. (M2)
- **Evaluation harness.** Quality + safety + layered-defense runs. (M3)
- **A second workflow.** (M4)
- **Hosted deployment.** This is local-only by design.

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

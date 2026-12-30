 # Technical overview and flow

How Startup Igniter works end to end. For pictures see [diagrams.md](diagrams.md); for product rules see [product.md](product.md); for decisions see the ADRs in [architecture/](architecture/).

## 1. Components

| Component | Where | Role |
|---|---|---|
| Frontend | `frontend/` | React 18 + TypeScript + Vite SPA. Talks to the API with a Supabase JWT. |
| API | `backend/api/` | FastAPI routers: auth, ideas/analyses, chat, billing, integrations, export (plus older forum/phases/projects). |
| Services | `backend/services/` | `runner.py` (background runs), `entitlements.py` (plans), `report_export.py`, `netsafe.py`. |
| Data | `backend/db/` | SQLAlchemy models, Alembic migrations (`0001` schema, `0002` RLS, `0003` product tables). |
| Pipeline | `ai/pipeline.py` | `run_pipeline`: the single entry for a 13-crew run, independent of the web framework. |
| Crews | `ai/crews/`, `ai/agents/`, `ai/services/` | The analysis stages. |
| Evidence | `ai/evidence/` | Source pool, GitHub/HN signals, claim ledger. |
| LLM layer | `ai/llm/` | Gateway, providers (self-hosted, fallback, mock), structured output, chat. |
| Model hosting | `training/serve/` | vLLM launch scripts for the DGX. |

## 2. Runtime topology

The models run on a shared DGX; the app runs on the developer PC (or a deploy host).
An SSH tunnel forwards ports `47001` (Qwen3-32B) and `47002` (Qwen3-8B) so the backend
calls `localhost`. The API listens on `47000` and the frontend on `5173`.
`dev.cmd` starts the tunnel, API and frontend, then health-checks all four.
See [ops/local-dev.md](ops/local-dev.md).

## 3. Request flow: running an analysis

1. **Sign in.** The frontend signs in through Supabase Auth and receives a JWT.
   The API verifies it against the project's JWKS (`backend/core/auth.py`); an
   invalid or missing token is a 401.
2. **Create an idea.** `POST /ideas` stores the title and text, owned by the user id.
3. **Start a run.** `POST /ideas/{id}/analyses`:
   - checks ownership, the hourly cap (6 per user, else 429), and the free quota
     (3 analyses for non-Pro, else 402 with `upgrade_required`);
   - inserts an `analyses` row (`status=running`, next `version`);
   - returns **202** with the analysis id and starts the run as an asyncio task.
4. **Stream progress.** The client opens `GET /analyses/{id}/events`, an NDJSON
   stream. The runner buffers events in memory, so a reconnect replays them.
5. **Run.** `backend/services/runner.py` waits for one of 2 slots (the DGX is
   shared) and runs `run_pipeline` in a worker thread, forwarding `emit` events.
   `should_stop` is polled between crews so a cancel stops spending LLM calls.
6. **Save.** On success the report JSON is written to `analyses.result`, with
   `overall_score`, `verdict`, `grounding_score` and `status=complete`. A core-crew failure sets `status=failed`
   with `error`; a cancel sets `cancelled`.
7. **Read.** `GET /analyses/{id}` returns the report. A new analysis starts with
   `unlocked=false`; the read unlocks it if the user is now Pro. A locked analysis
   goes through `entitlements.redact`, leaving score and verdict only.

Because state is in-process, run **one** API process. Scaling out needs the events
in Redis and the pipeline in a worker (noted by a `ponytail:` comment in `runner.py`).

## 4. The pipeline in detail

`run_pipeline(idea_text, project_id, mock, github_repo, emit, should_stop)`:

```
for crew in [idea_validation, market_research, research_patent, feasibility,
             business_planning, product_development, legal_compliance,
             branding_marketing, funding, growth_scaling, community,
             skeptic, reporting]:
    run crew with the results so far
    emit crew_start / crew_complete (or crew_failed)
    after idea_validation: build the shared source pool
after all crews: build the evidence ledger, then finalize()
```

- **Core crews** (`idea_validation`, `market_research`, `research_patent`): an
  exception aborts the run. Every other crew fails soft: its result is `None`,
  it is listed in `failed_crews`, and later crews continue.
- **Crews 1-3** are services that run one schema-validated LLM call per agent,
  then a summary call.
- **Crews 4-12 and the skeptic** use `ai/crews/spec_runner.py::run_spec_crew`:
  one structured call at the heavy tier (12000 max tokens).
  - System prompt: the crew's `docs/phases/<NN>-*.md` plus the matching
    `docs/agents/*.md` (found by the `**Crew:**` header line). This is why those
    docs are code inputs.
  - User prompt: `project_id`, the idea, a **digest** of prior crews (headline
    score, summary, key fields from `ai/shared/digest.py`), optional crew-specific
    research, and the numbered source block from the pool.
  - Result: validated against the crew's Pydantic schema; `project_id` is forced.
- **Mock mode** returns each crew's labelled mock result. `used_mock` records
  any live-mode fallback, so the report's `mode` is honest.

## 5. Grounding and the evidence ledger

1. **Source pool** (`ai/evidence/sources.py`, built once after crew 1, live mode only):
   web search/scrape results are numbered and de-duplicated; GitHub (competing or
   linked repos) and Hacker News signals are added (`signals.py`, keyless).
   Every crew prompt after that includes the same numbered sources.
2. **Ledger** (`ai/evidence/ledger.py::build_ledger`), after the last crew:
   - **Extract:** per crew (skipping `skeptic`, `reporting`, `community`) the model
     returns up to 5 claims, each tagged `external_fact`, `estimate`, `plan`,
     `own_feature` or `score`. Only `external_fact` claims are checked.
   - **Match:** sources are split into overlapping sentence windows; the top
     passages by token overlap are chosen (numbers weigh double; minimum overlap 0.2).
   - **Verify:** the model must return a quote. A claim is `supported` only if
     the quote appears **verbatim** in a retrieved passage; otherwise
     `unsupported` (no relevant source) or `contradicted`.
   - **Retry:** unsupported claims get one targeted web search (up to 12) and a
     second verification attempt.
   - **Score:** grounding = supported / total.
3. A ledger failure is logged and the report is still produced without one.

## 6. Scoring (`finalize` in `ai/pipeline.py`)

All scores are 0-100 and confidence is 0-1 inside crews, normalised by
`ai/shared/digest.py`; the report exposes confidence as a percentage.

1. Base = validation 35% + market 35% + novelty 30%.
2. If feasibility or funding exist: `base*0.8 + mean(feasibility, funding)*0.2`.
3. If the skeptic exists: `x*0.85 + survival_score*0.15`.
4. Range: the wider of the skeptic's low/high and the base; without a skeptic,
   plus or minus 15% of the missing confidence.
5. Confidence = `0.6*mean(crew confidence) + 0.4*grounding`; without a ledger,
   `0.8*mean`.
6. Verdict label comes from the skeptic and is forced to `pivot` when it
   contradicts the score (no-go at 70+, or go below 35).

## 7. LLM layer

- `ai/llm/gateway.py::get_gateway().invoke_structured(system, user, schema, tier, max_tokens)`.
- **Tiers:** heavy and reasoning use Qwen3-32B (`LLM_BASE_URL`, port 47001); fast
  uses Qwen3-8B (`LLM_BASE_URL_FAST`, port 47002). Both speak the OpenAI-compatible
  API (`providers/openai_http.py`, `selfhosted.py`).
- **Provider order:** self-hosted, then a fallback, then mock. Mock is allowed only
  when `LLM_ALLOW_MOCK` is true and never in production.
- **Output handling:** `<think>` blocks are stripped, the JSON is parsed and
  validated against the schema, and failures go through a bounded repair loop
  (`structured.py`).
- `CURRENCY_RULE` is added to prompts so answers use rupees.
- `ai/llm/chat.py` backs the co-founder chat.

## 8. Billing and entitlements

- **Plans:** Free (3 analyses, redacted), Report ₹299 (one analysis), Pro ₹999/month.
  Prices are in `backend/core/config.py` in paise. `is_pro` is true for an
  `active` or `cancelled` subscription still inside its paid period.
- **Pro-only features:** chat, integrations, experiments, export (`PRO_FEATURES`).
- **Checkout:** `POST /billing/report-order` or `/subscribe` creates a Razorpay order
  or subscription (the Pro plan is created on first use) and a `payments` /
  `subscriptions` row. The client pays in Razorpay Checkout and calls
  `POST /billing/verify`, which checks the signature and applies the change
  (unlock the analysis or activate Pro).
- **Webhook:** `POST /billing/webhook` inserts the event id into `webhook_events`
  first, so a retried event is ignored. It then applies the same state change.
  It needs `RAZORPAY_WEBHOOK_SECRET` and a public URL.
- `POST /billing/dev-activate` simulates payment only when `BILLING_DEV_MODE` is set
  and never in production.

## 9. Chat, experiments, integrations, export

- **Chat (Pro):** `GET`/`POST /ideas/{id}/chat` sends the idea and latest report as
  context. The reply may include an idea-edit **proposal** (`pending`); accepting or
  dismissing it goes through `POST /chat/messages/{id}/proposal`.
- **Experiments:** the skeptic's testable hypotheses can be seeded as trackable
  rows (`open`, `running`, `validated`, `invalidated`).
- **Rescan:** `POST /ideas/{id}/rescan` re-checks the market for an idea.
- **Integrations:** a provider (`github`, `slack`, `notion`, `webhook`) and its
  secret are stored per user. `POST /analyses/{id}/push/...` builds tasks from the
  report (`build_tasks`) and sends them. Outbound URLs pass `services/netsafe.py`
  to block internal addresses.
- **Export:** `GET /analyses/{id}/export?format=md|pdf`. PDF uses WeasyPrint when its
  native libraries exist (the Docker image installs them) and falls back to a plain
  `fpdf2` layout otherwise (Windows dev).

## 10. Security model

- Supabase JWT verified against JWKS; no unverified-claims path.
- Postgres RLS on (migration `0002`) plus an ownership check in every router.
- CORS limited to `ALLOWED_ORIGINS` (`http://localhost:5173` in dev). A crashed
  request skips CORS headers, so a browser "CORS error" can hide a 500.
- Outbound integration URLs filtered by `netsafe`.
- Hourly run cap per user; two concurrent runs overall.
- Secrets live in `backend/.env` (gitignored).

## 11. Frontend flow

`App.tsx` routes between the landing page, auth, dashboard (ideas list), idea page,
pricing, billing and integrations. The idea page starts a run, reads the NDJSON
stream to show per-crew progress, then renders the report: score and range, verdict,
skeptic tab, evidence tab, experiments and chat. A 402 response is turned into an
upgrade prompt. Scores are shown as returned (0-100); the UI never guesses a scale.
Open it as `localhost:5173`, not `127.0.0.1`.

## 12. Testing and CI

`.github/workflows/ci.yml`: backend and AI tests (`pytest tests ../ai/tests`),
frontend `npm run typecheck` and `npm run build`, and a check that no `$` prices exist.
Pipeline and ledger tests: `ai/tests/test_evidence_and_pipeline.py`; API tests:
`backend/tests/test_product_api.py`.

## 13. Known limits

- In-memory run state: one API process only.
- Crews 4-12 are one call each; a 32B model may be shallow where a crew has many roles.
- The ledger proves a claim is in a source, not that the source is right.
- Model choice (Qwen3) rests on published benchmarks; the eval harness in
  [ops/eval.md](ops/eval.md) is meant to confirm it. No LoRA adapters are trained yet.
- The styled PDF needs GTK/Pango on the host.
- The model host is shared: ports `8000-8002` belong to other users.

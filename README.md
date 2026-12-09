# Event Manager AI

Enter an event type, date, budget and guest count. Three agents collaborate:

1. **Mastermind** turns the brief into a strict `MasterPlan` (constraints, per-guest food target, buffer %, milestones, schedule window).
2. **Workhorse** builds the schedule, a categorised budget (the sum can never exceed the budget) and a prioritised checklist with due dates relative to the event.
3. **Devil's Advocate** audits it and returns `CritiqueResult { approved, score, issues, revision_instructions }`.

Rejected drafts go back to the Workhorse with the feedback, **at most 2 revision cycles** (hard-capped in code). The critic's verdict is combined with deterministic checks (`backend/agents/checks.py`), so an arithmetic error can never be approved. If the budget is still exceeded after the last revision, every line is scaled down automatically and the plan is flagged "Needs your review".

## Run it

```bash
# Backend (Python 3.12)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set DATABASE_URL and LLM_API_KEY
uvicorn main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev                 # http://localhost:5173 (proxies /api to :8000)
```

For production: `npm run build` in `frontend/`, then run only the backend; it serves `frontend/dist`.

Tables are created automatically on startup. With no `LLM_API_KEY` the app runs in **demo mode** (templated agents whose first draft is intentionally flawed, so you can watch the review loop).

## Configuration (`backend/.env`)

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Local Postgres or Supabase. `postgresql://...?sslmode=require` is converted for asyncpg automatically. |
| `LLM_PROVIDER` | `gemini` (google-genai), `openai` (any OpenAI-compatible endpoint), or `mock` |
| `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | Credentials and model; empty `LLM_MODEL` uses the provider default |
| `MAX_REVISIONS` | 0-2 |
| `APPROVAL_SCORE` | Minimum critic score for approval (default 80) |

To add another model provider, implement `LLMClient.generate_json` in `backend/llm/` and register it in `llm/__init__.py`.

## API

- `POST /api/events` returns 202 with the event id; the pipeline runs in the background
- `GET /api/events/{id}` returns status, live agent trace, iterations and the final result
- `GET /api/events` lists recent plans
- `GET /api/health`

## Tests

`cd backend && pip install -r requirements-dev.txt && pytest` (uses SQLite and the mock LLM; no key or Postgres needed).

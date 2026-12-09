import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import services
from config import get_settings
from database import init_db
from llm import get_llm
from routers import events

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()  # automatic table creation
    await services.mark_stale_runs_failed()
    llm = get_llm()
    logging.getLogger("event_manager").info("LLM provider: %s (%s)", llm.provider, llm.model)
    yield
    await services.cancel_running()


app = FastAPI(title="Event Manager AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(events.router)


@app.get("/api/health")
async def health():
    llm = get_llm()
    return {
        "status": "ok",
        "llm_provider": llm.provider,
        "model": llm.model,
        "demo_mode": llm.provider == "mock",
        "max_revisions": min(settings.max_revisions, 2),
    }


# Serve the built frontend (npm run build) from the same process when present.
_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")

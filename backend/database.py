import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config import get_settings
from models import Base

log = logging.getLogger("event_manager.db")


def prepare_database_url(raw_url: str) -> tuple[str, dict]:
    """Normalise Postgres/Supabase URLs for asyncpg and translate libpq-style options."""
    url = make_url(raw_url)
    connect_args: dict = {}
    if url.drivername in {"postgres", "postgresql", "postgresql+psycopg2", "postgresql+psycopg"}:
        url = url.set(drivername="postgresql+asyncpg")
    if url.drivername.startswith("postgresql+asyncpg"):
        query = dict(url.query)
        sslmode = query.pop("sslmode", None)
        query.pop("ssl", None)
        url = url.set(query=query)
        if sslmode and sslmode != "disable":
            connect_args["ssl"] = sslmode
        # Supabase/PgBouncer transaction pooler does not support prepared statements.
        if "pooler" in (url.host or "") or url.port == 6543:
            connect_args["statement_cache_size"] = 0
    return url.render_as_string(hide_password=False), connect_args


_url, _connect_args = prepare_database_url(get_settings().database_url)
engine = create_async_engine(_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def init_db(retries: int = 8, delay: float = 2.0) -> None:
    """Create tables automatically; retry while the database is still starting up."""
    for attempt in range(1, retries + 1):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await conn.execute(text("SELECT 1"))
            log.info("Database ready")
            return
        except Exception as exc:  # noqa: BLE001
            if attempt == retries:
                raise
            log.warning("Database not ready (%s). Retry %d/%d", exc.__class__.__name__, attempt, retries)
            await asyncio.sleep(delay)


async def get_session():
    async with SessionLocal() as session:
        yield session

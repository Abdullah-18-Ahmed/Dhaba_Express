"""The Online assignment database and request-scoped sessions."""
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema
from sqlmodel import Session, SQLModel, create_engine, select

from app.config import get_settings
from app.models import MENU, Dish
from dhaba.postgres import ROOT_CA

settings = get_settings()
if settings.hosted and not settings.online_database_url:
    raise RuntimeError("Set ONLINE_DATABASE_URL for the hosted Online app.")
url = make_url(settings.online_database_url if settings.hosted else settings.database_url)
USING_POSTGRES = url.get_backend_name() == "postgresql"
ONLINE_SCHEMA = "dhaba_online"
POSTGRES_OPTIONS = {
    "sslmode": "verify-full",
    "sslrootcert": str(ROOT_CA.resolve()),
    "connect_timeout": 10,
    "prepare_threshold": None,
}

if USING_POSTGRES:
    engine = create_engine(
        url.set(drivername="postgresql+psycopg"),
        connect_args=POSTGRES_OPTIONS,
        poolclass=NullPool,
    ).execution_options(schema_translate_map={None: ONLINE_SCHEMA})
elif url.get_backend_name() == "sqlite" and not settings.hosted:
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 10})
else:
    raise RuntimeError("Use the Supabase PostgreSQL connection for the hosted Online app.")


def init_db() -> None:
    if not USING_POSTGRES and url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    with engine.begin() as connection:
        if USING_POSTGRES:
            # Serialize concurrent cold starts without holding pooled session locks.
            connection.execute(text("SELECT pg_advisory_xact_lock(734201, 0)"))
            connection.execute(CreateSchema(ONLINE_SCHEMA, if_not_exists=True))
            connection.execute(text("REVOKE ALL ON SCHEMA dhaba_online FROM PUBLIC, anon, authenticated, service_role"))
        SQLModel.metadata.create_all(connection)
        with Session(bind=connection) as session:
            if session.exec(select(Dish.id).limit(1)).first() is None:
                session.add_all(Dish(**row) for row in MENU)
                session.flush()


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session, scope="function")]

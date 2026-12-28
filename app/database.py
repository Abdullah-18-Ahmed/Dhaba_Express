"""The Online assignment database and request-scoped sessions."""
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, create_engine, select

from app.config import get_settings
from app.models import MENU, Dish

settings = get_settings()
url = make_url(settings.database_url)
if url.get_backend_name() != "sqlite":
    raise RuntimeError("The Online assignment requires its own SQLite database.")
engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 10})


def init_db() -> None:
    if url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        if session.exec(select(Dish.id).limit(1)).first() is None:
            session.add_all(Dish(**row) for row in MENU)
            session.commit()


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session, scope="function")]

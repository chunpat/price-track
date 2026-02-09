from __future__ import annotations

from sqlmodel import SQLModel, Session, create_engine

from .settings import settings

engine = create_engine(settings.database_url, echo=False)


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    return Session(engine)

from sqlmodel import SQLModel

from app.core.database import get_engine, get_session

engine = get_engine()
Base = SQLModel


def get_db():
    yield from get_session()


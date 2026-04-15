from functools import lru_cache
from time import sleep
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings

@lru_cache
def get_engine():
    settings = get_settings()
    kwargs = {"echo": False}
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
    return create_engine(settings.database_url, **kwargs)


def init_db(retries: int = 10, delay_seconds: float = 1.5) -> None:
    settings = get_settings()
    from app import models  # noqa: F401

    if settings.run_migrations_on_startup:
        config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", settings.database_url)
        config.set_main_option(
            "script_location",
            str(Path(__file__).resolve().parents[2] / "migrations"),
        )
        command.upgrade(config, "head")
        return

    engine = get_engine()
    last_error: Exception | None = None
    for _ in range(retries):
        try:
            SQLModel.metadata.create_all(engine)
            return
        except Exception as exc:  # pragma: no cover - startup resilience
            last_error = exc
            sleep(delay_seconds)
    if last_error is not None:
        raise last_error


def get_session():
    with Session(get_engine()) as session:
        yield session

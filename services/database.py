"""Database engine, session factory, bootstrap and backup."""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker

from core import paths
from core.logging import get_logger

log = get_logger("database")

_engine = None
_SessionLocal: sessionmaker | None = None


def get_engine():
    global _engine
    if _engine is None:
        db_path = paths.database_path()
        _engine = create_engine(
            f"sqlite:///{db_path.as_posix()}",
            echo=False,
            future=True,
            connect_args={"check_same_thread": False, "timeout": 15},
        )
    return _engine


def get_session_factory() -> sessionmaker:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)
    return _SessionLocal


def new_session() -> Session:
    return get_session_factory()()


def bootstrap() -> None:
    """Create schema if needed (development path; production uses Alembic)."""
    import models  # noqa: F401  (registers all mappers)
    from models.base import Base

    engine = get_engine()
    with engine.connect() as conn:
        has_users_table = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='user_settings'")
        ).fetchone()
    if has_users_table is None:
        Base.metadata.create_all(engine)
        log.info("database schema created at %s", paths.database_path())
        stamp_alembic()


def stamp_alembic() -> None:
    """Mark the fresh database with the current Alembic head if possible."""
    try:
        from alembic.config import Config
        from alembic import command

        cfg = _alembic_config()
        command.stamp(cfg, "head")
    except Exception:
        log.warning("alembic stamp skipped", exc_info=True)


def run_migrations() -> None:
    try:
        from alembic import command
        from alembic.config import Config

        cfg = _alembic_config()
        command.upgrade(cfg, "head")
        log.info("alembic migrations applied")
    except Exception:
        log.warning("alembic upgrade failed, falling back to create_all", exc_info=True)
        bootstrap()


def _alembic_config() -> "Config":
    from alembic.config import Config

    root = paths.app_root()
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    cfg.set_main_option(
        "sqlalchemy.url", f"sqlite:///{paths.database_path().as_posix()}"
    )
    return cfg


def backup_database() -> Path:
    src = paths.database_path()
    if not src.exists():
        raise FileNotFoundError(src)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dst = paths.backups_dir() / f"wech_dm_{stamp}.db"
    # Use sqlite3 backup API for a consistent snapshot.
    con = sqlite3.connect(str(src))
    try:
        dst_con = sqlite3.connect(str(dst))
        try:
            with dst_con:
                con.backup(dst_con)
        finally:
            dst_con.close()
    finally:
        con.close()
    log.info("database backup created: %s", dst)
    return dst


def restore_database(backup_file: Path) -> None:
    dst = paths.database_path()
    shutil.copy2(backup_file, dst)
    log.info("database restored from %s", backup_file)


def wipe_all_data() -> None:
    engine = get_engine()
    import models
    from models.base import Base

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    log.info("all local data wiped")


def counts_by_table() -> dict[str, int]:
    """Diagnostic helper for WCH CORE."""
    out: dict[str, int] = {}
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'alembic%'")
        ).fetchall()
        for (table,) in rows:
            out[table] = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
    return out

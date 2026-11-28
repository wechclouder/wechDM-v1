"""Application logging setup."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from core import paths

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_root: logging.Logger | None = None


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _root
    if _root is not None:
        return _root
    log_dir = paths.logs_dir()
    logfile = log_dir / "wech_dm.log"

    root = logging.getLogger("wech")
    root.setLevel(level)
    fmt = logging.Formatter(_LOG_FORMAT)

    fh = logging.FileHandler(logfile, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)

    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    root.addHandler(sh)

    logging.getLogger("telethon").setLevel(logging.WARNING)
    _root = root
    return root


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger("wech." + name)


def log_file_path() -> Path:
    return paths.logs_dir() / "wech_dm.log"


def clear_old_logs(keep: int = 5) -> None:
    """Trim log file if it grows too large (simple rotation by size)."""
    try:
        f = log_file_path()
        if f.exists() and f.stat().st_size > 5 * 1024 * 1024:
            rotated = paths.logs_dir() / "wech_dm.1.log"
            rotated.write_text(f.read_text(encoding="utf-8", errors="replace")[-2_000_000:], encoding="utf-8")
            f.write_text("", encoding="utf-8")
    except OSError:
        pass

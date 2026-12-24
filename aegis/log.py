"""Runtime technical log.

Operators never see tracebacks. Technical details go to ``logs/aegis.log``
(git-ignored) so a maintainer can diagnose problems later over SSH or by
reading the SD card. Logging must never raise.
"""
from __future__ import annotations

import logging
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aegis.knowledge import ROOT


LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "aegis.log"
LOG_MAX_BYTES = 256 * 1024
LOG_BACKUPS = 2
LOGGER_NAME = "aegis"


def get_logger() -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(
            LOG_FILE, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS, encoding="utf-8"
        )
    except Exception:
        handler = logging.NullHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def log_exception(message: str, exc: BaseException) -> None:
    """Record ``exc`` with its traceback. Never raises."""
    try:
        details = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        get_logger().error("%s\n%s", message, details.rstrip())
    except Exception:
        pass


def friendly_error(exc: BaseException, limit: int = 60) -> str:
    """One-line, operator-safe description of an exception."""
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
    summary = f"{type(exc).__name__}: {text}" if text else type(exc).__name__
    return summary if len(summary) <= limit else summary[: limit - 3] + "..."

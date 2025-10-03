
from __future__ import annotations
import logging, os
from logging.handlers import RotatingFileHandler
from rich.logging import RichHandler

def setup_logger(name: str = "kb_ingest", level: str | int | None = None) -> logging.Logger:
    if level is None:
        level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if logger.handlers:
        return logger
    console = RichHandler(rich_tracebacks=True, markup=True)
    console.setLevel(level)
    log_path = os.getenv("LOG_PATH", "/tmp/CBW-kb_ingest.log")
    file_h = RotatingFileHandler(log_path, maxBytes=2_000_000, backupCount=3)
    file_h.setLevel(level)
    file_h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(console); logger.addHandler(file_h); logger.propagate = False
    return logger

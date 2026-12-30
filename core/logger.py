# core/logger.py
# Centralised logging — writes to console + apply_log.txt

import logging
import os
from pathlib import Path

LOG_FILE = Path("data/apply_log.txt")


def setup_logger(name: str = "fresherbot") -> logging.Logger:
    LOG_FILE.parent.mkdir(exist_ok=True)

    log = logging.getLogger(name)
    if log.handlers:
        return log  # already set up

    log.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S")

    # Console
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    log.addHandler(ch)

    # File
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    log.addHandler(fh)

    return log


def read_log_file() -> str:
    if LOG_FILE.exists():
        return LOG_FILE.read_text(encoding="utf-8")
    return ""

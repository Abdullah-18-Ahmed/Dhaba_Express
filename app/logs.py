"""Logging setup. READY: you do not need to change this file.

Every module gets its own logger with:  log = logging.getLogger(__name__)
Messages go to the screen and to logs/dhaba.log.
"""

import logging
from pathlib import Path

from app.config import get_settings

LOG_FILE = Path("logs") / "dhaba.log"


def setup_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if any(getattr(h, "_dhaba", False) for h in root.handlers):
        return  # already set up (for example, when the tests start the app again)
    fmt = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    handlers = [logging.StreamHandler()]
    if not get_settings().hosted:
        LOG_FILE.parent.mkdir(exist_ok=True)
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    for handler in handlers:
        handler.setFormatter(fmt)
        handler._dhaba = True
        root.addHandler(handler)
    root.setLevel(level)

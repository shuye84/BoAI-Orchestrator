"""Atomic JSON persistence shared by every writer in the project.

Readers never see a half-written official file: the full content is written
to a temporary file in the same directory, closed, and then swapped in with
os.replace(). This module imports nothing from the project. fsync is
deliberately not used (atomicity is guaranteed, power-loss durability is not).
"""

import json
import os
from pathlib import Path


def write_json(path, record):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")  # same directory, so os.replace stays on one filesystem
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    finally:
        # Best-effort cleanup. finally also runs on KeyboardInterrupt (a BaseException).
        # A cleanup failure must never replace the original write/replace exception,
        # and the official file is never touched here.
        try:
            tmp.unlink()
        except OSError:
            pass

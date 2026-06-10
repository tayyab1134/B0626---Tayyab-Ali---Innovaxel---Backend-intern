import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from filelock import FileLock
from contextlib import contextmanager

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "events.json"
LOCK_PATH = DB_PATH.with_suffix(".lock")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DB_PATH.exists():
        initial = {
            "next_event_id": 1,
            "next_registration_id": 1,
            "events": [],
            "registrations": [],
        }
        with open(DB_PATH, "w", encoding="utf-8") as fh:
            json.dump(initial, fh)


def load_data(timeout: float = 30.0) -> dict:
    lock = FileLock(str(LOCK_PATH))
    with lock.acquire(timeout=timeout):
        with open(DB_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)


def save_data(data: dict, timeout: float = 30.0) -> None:
    lock = FileLock(str(LOCK_PATH))
    with lock.acquire(timeout=timeout):
        dirpath = DB_PATH.parent
        with NamedTemporaryFile("w", delete=False, dir=dirpath, encoding="utf-8") as tmp:
            json.dump(data, tmp)
            temp_name = tmp.name
        os.replace(temp_name, DB_PATH)


@contextmanager
def locked_data(timeout: float = 30.0):
    """Acquire the file lock, yield the parsed JSON data, and persist changes on exit."""
    lock = FileLock(str(LOCK_PATH))
    with lock.acquire(timeout=timeout):
        with open(DB_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        try:
            yield data
            dirpath = DB_PATH.parent
            with NamedTemporaryFile("w", delete=False, dir=dirpath, encoding="utf-8") as tmp:
                json.dump(data, tmp)
                temp_name = tmp.name
            os.replace(temp_name, DB_PATH)
        finally:
            pass

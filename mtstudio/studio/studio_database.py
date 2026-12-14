"""Choose SQLite database files without losing data from the older extension."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import closing
from pathlib import Path


_migration_lock = threading.Lock()


def database_path(folder: Path, name: str) -> Path:
    """Return ``name.db``, importing ``name.sqlite`` once when necessary.

    SQLite's backup API copies a consistent snapshot, including any committed
    changes still in a write-ahead log. The old file remains as a backup.
    Once a .db file exists, it is the only active database for this process.
    """
    current = folder / f'{name}.db'
    previous = folder / f'{name}.sqlite'

    with _migration_lock:
        if not current.exists() and previous.is_file():
            folder.mkdir(parents=True, exist_ok=True)
            # Open the old database read-only so a typo cannot create an empty one.
            with closing(sqlite3.connect(previous.resolve().as_uri() + '?mode=ro', uri=True)) as source:
                with closing(sqlite3.connect(current)) as destination:
                    source.backup(destination)

    return current

"""The adapters that exist, by file extension. A company adds its own by calling `register` from a module it imports at start."""
from __future__ import annotations

from pathlib import Path

from mtstudio.documents.adapters.base import Adapter

ADAPTERS: dict[str, Adapter] = {}
BY_EXTENSION: dict[str, str] = {}
RECORD: Adapter | None = None   # the fallback: store the file and write a record of it (level 0)


def register(adapter: Adapter) -> Adapter:
    if not adapter.id or adapter.id in ADAPTERS:
        raise ValueError(f'Adapter id {adapter.id!r} is empty or already registered.')
    for extension in adapter.accepts:
        if extension in BY_EXTENSION:
            raise ValueError(f'{extension} is already read by {BY_EXTENSION[extension]}.')
    ADAPTERS[adapter.id] = adapter
    for extension in adapter.accepts:
        BY_EXTENSION[extension] = adapter.id
    return adapter


def set_record(adapter: Adapter) -> Adapter:
    global RECORD
    RECORD = adapter
    return adapter


def find(filename: str) -> Adapter | None:
    """The adapter that reads this file name, or None (the file is then stored as a record)."""
    name = BY_EXTENSION.get(Path(filename or '').suffix.lower())
    return ADAPTERS.get(name) if name else None


def get(adapter_id: str) -> Adapter:
    if adapter_id not in ADAPTERS:
        raise ValueError(f'There is no adapter {adapter_id!r}. Known: {", ".join(sorted(ADAPTERS)) or "none"}.')
    return ADAPTERS[adapter_id]


def for_pipeline(pipeline: str | None) -> Adapter | None:
    """The adapter named by a document's `extraction pipeline` (`markdown-text` is the adapter `markdown`)."""
    name = {'email': 'mail'}.get((pipeline or '').removesuffix('-text'), (pipeline or '').removesuffix('-text'))   # phase 1 wrote markdown-text, text-text and email-text
    return ADAPTERS.get(name) or (RECORD if name == 'record' else None)


def catalog() -> list[dict]:
    rows = [ADAPTERS[key].info() for key in sorted(ADAPTERS)]
    if RECORD is not None:
        rows.append({**RECORD.info(), 'accepts': ['any other file']})
    return rows

"""Which MT files each open Studio page has in its tabs (App.jsx sends the list when it changes and every half minute).

A page holds its unsaved draft itself, so on disk a new file being built still looks like the empty starter. Before an untouched new file
is removed, the server asks here whether another page still has it open (2026-12-11: closing a tab in one window deleted NewModel3.mt and
NewModel4.mt while a live build was filling them in another)."""
from __future__ import annotations

import threading
import time

KEPT_SECONDS = 3600     # a page that stopped asking (a sleeping tab asks rarely) counts this long: the cost is one empty file kept
MAX_PAGES, MAX_PATHS = 64, 200
_LOCK = threading.Lock()
_PAGES: dict[str, tuple[float, frozenset]] = {}


def _key(path) -> str:
    return str(path).replace('\\', '/').lower()      # Windows ignores case


def note(page: str, paths) -> None:
    """The files `page` has open now; an empty list when it closes."""
    page = str(page or '')[:80]
    if not page:
        return
    held = frozenset(_key(path) for path in (paths if isinstance(paths, list) else [])[:MAX_PATHS])
    with _LOCK:
        _PAGES.pop(page, None)
        if held:
            _PAGES[page] = (time.monotonic(), held)
        while len(_PAGES) > MAX_PAGES:
            _PAGES.pop(next(iter(_PAGES)))


def add(page: str, path: str) -> None:
    """`page` is opening `path`: said before the page itself says so."""
    page = str(page or '')[:80]
    if page:
        with _LOCK:
            _, held = _PAGES.pop(page, (0.0, frozenset()))
            _PAGES[page] = (time.monotonic(), held | {_key(path)})


def open_elsewhere(path: str, page: str = '', within: float = KEPT_SECONDS) -> bool:
    """Does a page other than `page` have `path` open? `within`: how many seconds ago it may have said so."""
    wanted, oldest = _key(path), time.monotonic() - within
    with _LOCK:
        return any(at >= oldest and wanted in held for other, (at, held) in _PAGES.items() if other != str(page or '')[:80])

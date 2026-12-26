"""What each step of a model took when it was last really built, remembered while the Studio runs.

A build names the steps an earlier build answered (mt_compute ComputeRuntime.module_reused). Their own time now is nearly nothing, which says
nothing to a person who looks for the slow step, so the reply gives the time they took when they were built: `module_reused: {step: ms or null}`.
A model nothing changed in is answered as a whole, and then every step is a reused one."""
from __future__ import annotations

import threading
from collections import OrderedDict

MODELS = 64      # models remembered; the one not built for longest goes first

_built: 'OrderedDict[str, dict]' = OrderedDict()
_lock = threading.Lock()


def note(model: str, timings: dict, reused: dict, whole: bool = False) -> tuple[dict, dict]:
    """(seconds of each step in this build, {reused step: ms it took when built, or None}). `whole`: the model itself was answered by an earlier build."""
    with _lock:
        known = _built.setdefault(model, {})
        _built.move_to_end(model)
        while len(_built) > MODELS:
            _built.popitem(last=False)
        if whole and not timings:
            return {name: 0.0 for name in known}, dict(known)
        for name, seconds in timings.items():
            if not reused.get(name):
                known[name] = round(seconds * 1000, 1)
        return dict(timings), {name: known.get(name) for name, kept in reused.items() if kept}


def known(model: str) -> dict:
    """{step: ms it took when it was last really built} of a model, as this Studio remembers it (audit REV-026: shown in Inspect design); {} when
    it was not built here yet. `model` is the source path; a key that ends with it (another root) is taken too."""
    with _lock:
        if model in _built:
            return dict(_built[model])
        tail = str(model).replace('\\', '/')
        return next((dict(row) for key, row in _built.items() if str(key).replace('\\', '/').endswith(tail)), {})

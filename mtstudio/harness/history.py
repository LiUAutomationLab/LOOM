"""A project's version history starts on its own the first time an assistant changes something in it.

Version history (studio_versions: `output/versions/<project>.git`, beside the library) is the safety net for agent work: every applied
proposal is recorded as a version a person can compare and go back to. It used to start only when a person pressed Start history, and
most projects never had one, so an applied proposal left no trace to go back to. `ensure` starts it, recording the project as it is
before the change, when an agent run or a Chat change is applied or an automation is switched on. It never blocks that work: without
git, or if the history cannot be started, it says why and the work goes on.
"""
from __future__ import annotations

import shutil
from pathlib import Path


def ensure(root, project: str) -> str:
    """Start the project's history if it has none. Returns 'started', 'tracking', or why it could not ('' when there is no project)."""
    if not project:
        return ''
    from mtstudio.studio import studio_versions
    try:
        if studio_versions.tracking(Path(root), project):
            return 'tracking'
        if not shutil.which('git'):
            return 'git is not installed, so no version history was started'
        studio_versions.start(Path(root), project)
        return 'started'
    except Exception as error:   # noqa: BLE001  (the work that called this goes on)
        return f'the version history could not be started: {error}'[:200]

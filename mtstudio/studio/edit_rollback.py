"""The build of a feature panel's live preview while a feature is edited (Round 3 PF-031, 2026-12-09).

SolidWorks rolls the tree back to the feature being edited while its PropertyManager is open, so a change rebuilds that feature and shows it
over the model before it, not everything after it. Here a panel's preview sends the draft with `build_upto: <feature>` to /edit: the draft is
built as history.upto leaves it (the modules after the feature left out, the newest result of each chain shown), which the call cache and
the held results answer for every feature before it. The reply stands for the draft (its `source` is the draft's text, so the 3D view takes
it as the draft's build) and says `built_upto`. The panel's OK sends the draft without it, and the whole model is built once.

Measured on ToolBox, an edit of hammerHead.dx, warm, 10 builds each, in process (MT_HELD=0), the build plus encoding its reply as JSON:
the whole draft (authored_workspace, what /edit did) 1.51 s median (1.19 s best), 97 meshes, 64 MB of JSON; up to hammerHead 0.89 s median
(0.76 s best, history.upto's 0.12-0.15 s included), 26 meshes, 44 MB. Most of what is left is the toolbox body itself, built before the hammer.
"""
from __future__ import annotations

from pathlib import Path


def rolled_workspace(root: Path, relative: str, source: str, name: str) -> dict:
    from mtstudio.studio.studio_history_replay import history_upto
    from mtstudio.studio.studio_source_editing import authored_workspace
    try:
        copy = history_upto(root, source, {'name': name})['replay_source']
    except ValueError:      # the feature is gone or is the last one's chain only: the whole draft, as without the roll-back
        return authored_workspace(root, relative, source)
    result = dict(authored_workspace(root, relative, copy))
    # the reply is the draft's: the 3D view takes a reply whose text is the draft's as its model. Code positions of the copy are not the
    # draft's (its later modules and outputs are cut), so none are given until the whole build at OK.
    result.update(source=source, source_map={}, built_upto=name)
    return result

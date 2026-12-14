"""/api/library/preview-difference: the exact removed and added material of a feature panel's live preview (F-c, mtstudio.kernel.preview_difference).

The window asks after the preview's own build is in, with the text the panel started from (`before`) and the text it previewed (`after`). Both have been built
for the window already, so their builds are read back from the kept builds (studio_source_editing); the Booleans are the only new work."""
from __future__ import annotations

from pathlib import Path


def _rows(root: Path, path: str, source: str) -> list:
    from mtstudio.studio.studio_source_editing import authored_workspace
    return list(((authored_workspace(root, path, source).get('wireframe') or {}).get('meshes')) or [])


def preview_difference(root: Path, payload: dict) -> dict:
    from mtstudio.kernel.preview_difference import difference
    path, before, after = str(payload.get('source_path') or ''), payload.get('before'), payload.get('after')
    if not path or not isinstance(before, str) or not isinstance(after, str):
        return {'exact': False, 'why': 'a preview needs the source before and after'}
    if before == after:
        return {'exact': True}
    try:
        return difference(path, _rows(root, path, before), _rows(root, path, after))
    except Exception as error:      # a text that does not build has no difference to show
        return {'exact': False, 'why': str(error)[:200]}

"""The live window mirror (docs/harness/24, next 1): an agent's view shown in the person's Studio window, and the window's view given to
the agent.

    agent -> window   the view tools (view_look, view_move) publish each view they draw: the camera, what is highlighted, hidden or shown
                      alone, a section, the paths and marks. The window, while "Follow agent" is on, asks for what is new
                      (GET /api/view-mirror?after=N) and moves its own camera and overlays to match.
    window -> agent   while Follow is on, the window reports its camera, the model it shows and what is selected
                      (POST /api/view-mirror/window, only from the Studio window). view_from_window gives that to the agent.

Nothing here changes a model: it is views only. It lives in the Studio process, so MCP sessions served by the Studio (POST /mcp) and the
window meet here; a stdio MCP server in another process publishes into its own copy and nobody sees it. Coordinates are the model's
(Z up), lengths in mm.
"""
from __future__ import annotations

import threading
import time

KEEP = 50                  # the newest views kept for a window that asks late
WINDOW_FRESH_S = 120.0     # a window report older than this is not the window's view any more

_lock = threading.Lock()
_events: list[dict] = []
_seq = 0
_window: dict | None = None


def publish(view: dict, who: str = '') -> int:
    """Add an agent's view; returns its number."""
    global _seq
    with _lock:
        _seq += 1
        _events.append({**view, 'seq': _seq, 'who': who or 'An agent', 'at': time.time()})
        del _events[:-KEEP]
        return _seq


def since(after: int = 0) -> dict:
    """{'seq': the newest number, 'events': the views after `after`} (only the newest when many came: the window jumps to it)."""
    with _lock:
        newer = [event for event in _events if event['seq'] > after]
        return {'seq': _seq, 'events': newer[-1:]}


def report_window(state: dict) -> dict:
    """The window's camera, model and selection, as the window sends them (checked and cut to size)."""
    global _window
    camera = state.get('camera') or {}

    def numbers(values, count):
        values = list(values or [])[:count]
        if len(values) != count or not all(isinstance(v, (int, float)) and abs(v) < 1e9 for v in values):
            raise ValueError(f'camera values must be {count} numbers')
        return [float(v) for v in values]
    clean = {'source_path': str(state.get('source_path') or '')[:400],
             'camera': {'target_mm': numbers(camera.get('target_mm'), 3), 'direction': numbers(camera.get('direction'), 3),
                        'up': numbers(camera.get('up') or [0, 0, 1], 3), 'height_mm': numbers([camera.get('height_mm')], 1)[0],
                        'projection': 'orthographic' if camera.get('projection') == 'orthographic' else 'perspective'},
             'selected': [str(item)[:200] for item in (state.get('selected') or [])][:40],
             'size_px': numbers(state.get('size_px') or [800, 600], 2),
             'picks': _picks(state.get('picks'), numbers),
             'at': time.time()}
    if clean['camera']['height_mm'] <= 0:
        raise ValueError('camera height_mm must be above 0')
    with _lock:
        _window = clean
    return {'ok': True}


def _picks(raw, numbers) -> list[dict]:
    """The person's last picks (face, edge, point), as the window sends them: kind, at_mm, the face's direction and the body."""
    out = []
    for item in (raw if isinstance(raw, list) else [])[-6:]:
        if not isinstance(item, dict) or item.get('kind') not in ('face', 'edge', 'point'):
            continue
        try:
            row = {'kind': item['kind'], 'at_mm': numbers(item.get('at_mm'), 3)}
            if item.get('normal') is not None:
                row['normal'] = numbers(item['normal'], 3)
        except ValueError:
            continue
        if item.get('body'):
            row['body'] = str(item['body'])[:200]
        out.append(row)
    return out


def window() -> dict | None:
    """The window's last report, or None when there is none or it is stale."""
    with _lock:
        if _window is None or time.time() - _window['at'] > WINDOW_FRESH_S:
            return None
        return dict(_window)


def clear() -> None:
    """For tests."""
    global _seq, _window
    with _lock:
        _events.clear()
        _seq = 0
        _window = None

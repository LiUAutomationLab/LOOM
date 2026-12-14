"""An always-on record of how long the Studio takes to answer, so a slowdown shows up by itself instead of by someone noticing.

Every request the server answers is noted: its route, how long it took in total, where the time went (the stages of the
Server-Timing header) and how many bytes went out. The page adds what only it can see, such as the time from a parameter edit
to the new model on screen (`POST /api/perf/ui`). `GET /api/perf` returns the summary: per route the count, the median, the
95th percentile and the worst, plus the slowest recent requests. The last requests are also kept in a file under the cache
folder (perf/requests.jsonl, trimmed to a few hundred kilobytes), so the record survives a restart.

MT_PERF_LOG=0 turns the file off (the in-memory record stays; it costs microseconds per request)."""
from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from pathlib import Path

RING = 4000                 # requests kept in memory
FILE_LIMIT = 400_000        # bytes of the log file before the older half is dropped
SLOW_SECONDS = 0.5          # a request over this is listed as slow

_lock = threading.Lock()
_ring: deque = deque(maxlen=RING)
_started = time.time()


def _file() -> Path | None:
    if os.environ.get('MT_PERF_LOG') == '0':
        return None
    from mtstudio.disk_cache import REPO_ROOT
    return Path(os.environ.get('MT_CACHE_DIR') or REPO_ROOT / '.mt-cache') / 'perf' / 'requests.jsonl'


def route_of(path: str) -> str:
    """The path without its query: what requests are grouped by."""
    return path.split('?', 1)[0] or '/'


def record(method: str, path: str, status: int, seconds: float, stages: dict | None = None, size: int = 0, source: str = 'server', note: str = '') -> dict:
    """Note one request (or one measurement from the page). Never raises: measuring must not break answering."""
    row = {'t': round(time.time(), 3), 'source': source, 'method': method, 'route': route_of(path), 'status': int(status),
           'ms': round(1000 * seconds, 1), 'bytes': int(size or 0)}
    if stages:
        row['stages'] = {name: round(1000 * value, 1) for name, value in stages.items() if isinstance(value, (int, float))}
    if note:
        row['note'] = str(note)[:120]
    with _lock:
        _ring.append(row)
    if seconds >= 0.05 or source != 'server':       # the file keeps what is worth looking at; fast replies would only fill it
        _append(row)
    return row


def _append(row: dict) -> None:
    try:
        target = _file()
        if target is None:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with _lock:
            with open(target, 'a', encoding='utf-8') as handle:
                handle.write(json.dumps(row, separators=(',', ':')) + '\n')
            if target.stat().st_size > FILE_LIMIT:
                lines = target.read_text(encoding='utf-8').splitlines()
                target.write_text('\n'.join(lines[len(lines) // 2:]) + '\n', encoding='utf-8')
    except (OSError, ValueError):
        pass


def _percentile(sorted_values: list, fraction: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, int(round(fraction * (len(sorted_values) - 1))))
    return sorted_values[index]


def summary(since: float = 0.0) -> dict:
    """Per route: how many, median, 95th percentile, worst and the stage that took the most on average; plus the slowest requests."""
    with _lock:
        rows = [row for row in _ring if row['t'] >= since]
    routes: dict = {}
    for row in rows:
        routes.setdefault((row['source'], row['route']), []).append(row)
    table = []
    for (source, route), group in routes.items():
        times = sorted(row['ms'] for row in group)
        stage_sum: dict = {}
        for row in group:
            for name, value in (row.get('stages') or {}).items():
                if name != 'total':
                    stage_sum[name] = stage_sum.get(name, 0.0) + value
        top = max(stage_sum.items(), key=lambda item: item[1]) if stage_sum else None
        table.append({'source': source, 'route': route, 'count': len(group), 'median_ms': _percentile(times, 0.5), 'p95_ms': _percentile(times, 0.95),
                      'max_ms': times[-1], 'total_ms': round(sum(times), 1), 'errors': sum(1 for row in group if row['status'] >= 400),
                      'bytes_median': _percentile(sorted(row['bytes'] for row in group), 0.5),
                      'main_stage': {'name': top[0], 'mean_ms': round(top[1] / len(group), 1)} if top else None})
    table.sort(key=lambda item: -item['total_ms'])      # what costs the most overall first, not only the single slowest
    slow = sorted((row for row in rows if row['ms'] >= 1000 * SLOW_SECONDS), key=lambda row: -row['ms'])[:20]
    return {'since': since or _started, 'requests': len(rows), 'routes': table, 'slow': slow, 'slow_over_ms': 1000 * SLOW_SECONDS}


def recent(limit: int = 200) -> list:
    with _lock:
        return list(_ring)[-limit:]


def reset() -> None:
    with _lock:
        _ring.clear()

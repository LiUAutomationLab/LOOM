"""Live run updates: GET /api/runs/events, a Server-Sent Events stream of every agent run's state and progress.

Missions and Proposals polled the run files every 2 s. Now `runs._write` (every create, state change and progress step goes through it)
calls `publish`, and each open stream gets a small event: `{id, project, state, step, message, progress}` (no source, no trace; the page
reads the run itself when it wants more). The pages keep a slow poll as a fallback, and their old fast poll when the stream cannot open.

The stream must never hold up the server or a run:
- each stream has its own thread (the server is a ThreadingHTTPServer) and its own bounded queue; `publish` never waits, and a client
  whose queue fills (it stopped reading) is dropped: its stream ends and EventSource reconnects and reads the page again;
- writes to the socket time out (WRITE_TIMEOUT), so a stalled client frees its thread;
- at most MAX_LISTENERS streams at once (a further one gets 503 and the page polls);
- a comment line every HEARTBEAT seconds keeps proxies and the browser from closing an idle stream, and finds clients that went away;
- `close_all` (at shutdown) ends every stream at once.
"""
from __future__ import annotations

import json
import threading
from collections import deque

HEARTBEAT = 15.0       # seconds between keep-alive comments
MAX_QUEUE = 64         # events waiting for one client before it counts as stalled and is dropped
MAX_LISTENERS = 32     # open streams at once
WRITE_TIMEOUT = 10.0   # seconds one write to a client may take
RETRY_MS = 3000        # how long EventSource waits before it reconnects

_listeners: set = set()
_guard = threading.Lock()
_closed = False


class Closed(Exception):
    """The stream ends: the client was dropped as slow, or the server is stopping."""


class Listener:
    def __init__(self, limit: int = MAX_QUEUE):
        self.items: deque = deque()
        self.limit = limit
        self.closed = False
        self.reason = ''
        self.condition = threading.Condition()

    def offer(self, event: dict) -> bool:
        """Queue an event without ever waiting. A full queue drops this client (False)."""
        with self.condition:
            if self.closed:
                return False
            if len(self.items) >= self.limit:
                self.closed, self.reason = True, 'slow'
                self.items.clear()
                self.condition.notify_all()
                return False
            self.items.append(event)
            self.condition.notify_all()
            return True

    def close(self, reason: str = 'closed') -> None:
        with self.condition:
            if not self.closed:
                self.closed, self.reason = True, reason
            self.condition.notify_all()

    def next(self, timeout: float):
        """The next event, or None when `timeout` passed with nothing (time for a heartbeat). Raises Closed when the stream ends."""
        with self.condition:
            if not self.items and not self.closed:
                self.condition.wait(timeout)
            if self.closed:
                raise Closed(self.reason)
            return self.items.popleft() if self.items else None


def subscribe(limit: int = MAX_QUEUE):
    """A new listener, or None when the server is stopping or MAX_LISTENERS streams are open."""
    with _guard:
        if _closed or len(_listeners) >= MAX_LISTENERS:
            return None
        listener = Listener(limit)
        _listeners.add(listener)
        return listener


def unsubscribe(listener) -> None:
    with _guard:
        _listeners.discard(listener)
    listener.close()


def listener_count() -> int:
    with _guard:
        return len(_listeners)


def event_of(run: dict) -> dict:
    """The small public form of a run's state: enough for a page to know what changed, never its source or trace."""
    usage = run.get('usage') if isinstance(run.get('usage'), dict) else {}
    try:
        progress = round(float(run.get('progress') or 0.0), 3)
    except (TypeError, ValueError):
        progress = 0.0
    return {'id': str(run.get('id') or ''), 'project': str(run.get('project') or ''), 'state': str(run.get('status') or ''),
            'step': usage['edit_steps'] if isinstance(usage.get('edit_steps'), int) else 0,
            'message': str(run.get('message') or '')[:200], 'progress': progress}


def publish(run: dict) -> int:
    """Tell every open stream about this run. Never waits and never raises; returns how many clients got it."""
    try:
        event = event_of(run)
    except Exception:
        return 0
    return _offer(event)


def publish_activity(project: str, ident: str, count: int, state: str = 'running') -> int:
    """A run's activity feed grew (harness/run_activity.py): `{id, project, state, activity}`. The page that shows that feed reads the new
    events; pages that read whole runs skip these (they come up to twice a second while an agent works)."""
    try:
        event = {'id': str(ident or ''), 'project': str(project or ''), 'state': str(state or ''), 'activity': int(count or 0)}
    except (TypeError, ValueError):
        return 0
    return _offer(event)


def _offer(event: dict) -> int:
    with _guard:
        targets = list(_listeners)
    sent = 0
    for listener in targets:
        if listener.offer(event):
            sent += 1
        else:
            with _guard:
                _listeners.discard(listener)
    return sent


def close_all() -> None:
    """Server shutdown: end every stream now and refuse new ones."""
    global _closed
    with _guard:
        _closed = True
        targets = list(_listeners)
        _listeners.clear()
    for listener in targets:
        listener.close('shutdown')


def reopen() -> None:
    """Accept streams again (tests, or a server started again in the same process)."""
    global _closed
    with _guard:
        _closed = False


def frame(event: dict) -> bytes:
    return ('event: run\ndata: ' + json.dumps(event, ensure_ascii=False, separators=(',', ':')) + '\n\n').encode('utf-8')


def serve(handler, heartbeat: float = HEARTBEAT) -> None:
    """Answer GET /api/runs/events on this handler's own thread until the client goes, is dropped, or the server stops."""
    listener = subscribe()
    if listener is None:
        body = b'{"error": "Too many live update streams; the page polls instead."}'
        handler.send_response(503)
        handler.send_header('Content-Type', 'application/json')
        handler.send_header('Content-Length', str(len(body)))
        handler.send_header('Retry-After', '30')
        handler.end_headers()
        handler.wfile.write(body)
        return
    handler.close_connection = True      # the stream owns the connection to its end
    try:
        try:
            handler.connection.settimeout(WRITE_TIMEOUT)
        except (AttributeError, OSError):
            pass
        handler.send_response(200)
        handler.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        handler.send_header('Cache-Control', 'no-cache')
        handler.send_header('X-Accel-Buffering', 'no')
        handler.end_headers()
        handler.wfile.write(f'retry: {RETRY_MS}\n: open\n\n'.encode('ascii'))
        handler.wfile.flush()
        while True:
            try:
                event = listener.next(heartbeat)
            except Closed:
                break
            handler.wfile.write(b': ping\n\n' if event is None else frame(event))
            handler.wfile.flush()
    except OSError:      # the client went away (reset, aborted, broken pipe) or stalled past WRITE_TIMEOUT
        pass
    finally:
        unsubscribe(listener)

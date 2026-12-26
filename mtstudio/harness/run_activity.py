"""What an agent is doing, as it does it: its short notes in order and each tool call with its arguments, state and a short result.

The Proposals page shows this live on a run's card (ActivityFeed.jsx), the way the Chat shows its own thinking and steps, and keeps it
after the run ends. It is written beside the run, not into it: a run file can be large (the source it started from), and rewriting it
for every call would slow the agent. Here each event is one JSON line appended to `<run id>.activity.jsonl`, batched: at most one write
every FLUSH seconds, with a timer so a call that runs long still shows as running.

Events (a reader folds them into items by `i`):
  {"i": 3, "kind": "note", "t": 12.4, "text": "..."}                         the model's words between tool calls
  {"i": 4, "kind": "thinking", "t": 12.4, "text": "..."}                     its thinking, only when a person turned on "show thinking"
  {"i": 5, "kind": "tool", "t": 12.5, "tool": "mt.describe_class", "args": {...}, "state": "running"}
  an event of an agent that draws one part beside others carries "by": the part's name (product_team.py)
  {"i": 5, "kind": "done", "t": 13.1, "state": "ok"|"failed", "result": "...", "seconds": 0.6}

Outside agents (Claude Code, OpenCode ... over Studio's MCP) have no run until they hand in: their calls go to a live log of their
session in `<runs>/live/<key>.activity.jsonl` with a small `<key>.json` beside it, listed on the Proposals page while they work. Their
thinking never reaches Studio; what they send does (a tool call may carry a `note`). Handing in copies the session's events since its
last hand-in to the new run.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

FLUSH = 0.5          # seconds between writes at most
MAX_EVENTS = 1500    # events written as they come for one run or session; past it a call's end still is, and the last TAIL events at close (HB-011)
TAIL = 60
MAX_TEXT = 1200      # characters of one note
MAX_RESULT = 240     # characters of a call's short result
MAX_ARG = 160        # characters of one argument value
LIVE_MINUTES = 30    # an outside session with no call for this long is no longer listed as working
_THINK = re.compile(r'<think>(.*?)(?:</think>|$)', re.S)
_KEY = re.compile(r'[a-f0-9]{12}')


def split_thinking(text: str, thinking: str = '') -> tuple[str, str]:
    """(what it says, what it thought): `<think>` blocks are taken out of the words; a separate thinking field joins them."""
    text = str(text or '')
    thought = [str(thinking or '').strip()] + [part.strip() for part in _THINK.findall(text)]
    said = _THINK.sub('', text).strip()
    return said, '\n\n'.join(part for part in thought if part)


def short_args(arguments) -> dict:
    """The arguments as a person reads them in one line: every value as short text."""
    if not isinstance(arguments, dict):
        return {}
    out = {}
    for key, value in list(arguments.items())[:12]:
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
        text = ' '.join(text.split())
        out[str(key)[:40]] = text if len(text) <= MAX_ARG else text[:MAX_ARG - 1] + '…'
    return out


def short_result(ok: bool, error: str = '', data=None) -> str:
    """A failed call's error, or the first words of what an ok call returned."""
    if not ok:
        text = str(error or 'failed')
    elif data is None:
        text = 'done'
    elif isinstance(data, str):
        text = data
    elif isinstance(data, dict):   # the facts in one line: `builds=true, bodies=1 item, mt=2,345 characters` (a picture is not text)
        text = ', '.join(f'{key}={_brief(key, value)}' for key, value in list(data.items())[:12])
    else:
        text = json.dumps(data, ensure_ascii=False, default=str)
    text = ' '.join(text.split())
    return text if len(text) <= MAX_RESULT else text[:MAX_RESULT - 1] + '…'


def _brief(key: str, value) -> str:
    if key == 'image':
        return 'a picture'
    if isinstance(value, bool) or value is None:
        return json.dumps(value)
    if isinstance(value, (int, float)):
        return f'{value:.6g}' if isinstance(value, float) else str(value)
    if isinstance(value, str):
        value = ' '.join(value.split())
        return value if len(value) <= 60 else f'{len(value):,} characters'
    if isinstance(value, (list, tuple)):
        return f'{len(value)} item' + ('' if len(value) == 1 else 's')
    if isinstance(value, dict):
        return f'{len(value)} field' + ('' if len(value) == 1 else 's')
    return str(value)[:60]


class Recorder:
    """Appends events to one file, batched. `path` may be None until it is known (an outside session before it opens a draft): events
    wait in memory and are written once a path is given (`attach`). `on_flush(count)` is told after each write (a live event)."""

    def __init__(self, path: Path | None, *, on_flush=None, show_thinking: bool = False, started: float | None = None, count: int = 0):
        self.path = Path(path) if path else None
        self.on_flush, self.show_thinking = on_flush, show_thinking
        self.started = time.monotonic() if started is None else started
        self.items = count        # next item index
        self.count = count        # events written or waiting
        self.pending: list[dict] = []
        self.dropped = 0
        self.started_calls: set = set()   # the calls whose start was written: their end is always written too
        self.tail: list[dict] = []        # past the cap: the newest events, written at close so the feed shows how the run ended
        self.gap_said = False
        self.lock = threading.RLock()
        self.last = 0.0
        self.timer: threading.Timer | None = None

    def _t(self) -> float:
        return round(time.monotonic() - self.started, 1)

    def _add(self, event: dict) -> None:
        with self.lock:
            if self.count >= MAX_EVENTS:
                if event.get('kind') == 'done' and event.get('i') in self.started_calls:   # a call shown running must end (HB-011)
                    self.started_calls.discard(event['i'])
                    self._put(event)
                    return
                self.dropped += 1
                self.tail = (self.tail + [event])[-TAIL:]
                if not self.gap_said:
                    self.gap_said = True
                    self._put({'i': self.items, 'kind': 'note', 'gap': True, 't': self._t(),
                               'text': 'The feed is long: later events are counted and the last ones shown when the run ends.'})
                    self.items += 1
                return
            if event.get('kind') == 'tool':
                self.started_calls.add(event.get('i'))
            elif event.get('kind') == 'done':
                self.started_calls.discard(event.get('i'))
            self._put(event)

    def _put(self, event: dict) -> None:
        self.count += 1
        self.pending.append(event)
        self._schedule()

    def _schedule(self) -> None:
        wait = FLUSH - (time.monotonic() - self.last)
        if wait <= 0:
            self.flush()
        elif self.timer is None:
            self.timer = threading.Timer(wait, self.flush)
            self.timer.daemon = True
            self.timer.start()

    def by(self, name: str) -> '_By':
        """The same feed for an agent that draws the part `name` beside others (product_team.py): its events carry `by`."""
        return _By(self, name)

    def note(self, text: str, thinking: str = '', **more) -> None:
        """The model's words between calls; its thinking only when a person asked to see it."""
        said, thought = split_thinking(text, thinking)
        if thought and self.show_thinking:
            self._item({'kind': 'thinking', 'text': thought[:MAX_TEXT], **more})
        if said:
            self._item({'kind': 'note', 'text': said[:MAX_TEXT], **more})

    def _item(self, event: dict) -> int:
        with self.lock:
            index = self.items
            self.items += 1
            self._add({'i': index, **event, 't': self._t()})
            return index

    def start(self, tool: str, arguments=None, **more) -> int:
        return self._item({'kind': 'tool', 'tool': str(tool or '?'), 'args': short_args(arguments), 'state': 'running', **more})

    def finish(self, index: int, ok: bool, result: str = '', seconds: float | None = None, steered: bool = False) -> None:
        """`steered`: refused on purpose to send the agent another way (tools.ToolError steer), not a failure."""
        if index is None or index < 0:
            return
        self._add({'i': index, 'kind': 'done', 't': self._t(), 'state': 'ok' if ok else 'steered' if steered else 'failed', 'result': str(result or '')[:MAX_RESULT],
                   **({'seconds': round(float(seconds), 2)} if seconds is not None else {})})

    def attach(self, path: Path) -> None:
        with self.lock:
            self.path = Path(path)
            self.flush()

    def flush(self) -> int:
        """Write what waits. Never raises: the feed is for a person to watch, not part of the run's result."""
        with self.lock:
            self.timer = None
            if self.path is None or not self.pending:
                return 0
            rows, self.pending = self.pending, []
            self.last = time.monotonic()
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, 'a', encoding='utf-8', newline='\n') as stream:
                    stream.write(''.join(json.dumps(row, ensure_ascii=False, default=str) + '\n' for row in rows))
            except OSError:
                return 0
            count = self.count
        if self.on_flush:
            try:
                self.on_flush(count)
            except Exception:   # noqa: BLE001
                pass
        return len(rows)

    def close(self) -> None:
        with self.lock:
            if self.tail:   # past the cap: how many were not shown, then the newest events, so the feed ends where the run ended (HB-011)
                tail, self.tail = self.tail, []
                hidden = self.dropped - len(tail)
                if hidden > 0:
                    self._put({'i': self.items, 'kind': 'note', 'gap': True, 't': self._t(), 'text': f'{hidden:,} events not shown.'})
                    self.items += 1
                for event in tail:
                    self._put(event)
            if self.timer is not None:
                self.timer.cancel()
                self.timer = None
            self.flush()


class _By:
    def __init__(self, recorder: Recorder, name: str):
        self.recorder, self.name, self.finish = recorder, name, recorder.finish

    def note(self, text: str, thinking: str = '') -> None:
        self.recorder.note(text, thinking, by=self.name)

    def start(self, tool: str, arguments=None) -> int:
        return self.recorder.start(tool, arguments, by=self.name)


# -- where the events are ---------------------------------------------------------------------------------------------------------
def run_path(root, project: str, run_id: str) -> Path:
    from mtstudio.harness import runs
    return runs._path(root, project, run_id).with_suffix('.activity.jsonl')


def live_folder(root, project: str) -> Path:
    from mtstudio.harness import runs
    return runs.folder(root, project) / 'live'


def _publish(project: str, ident: str, count: int, state: str = 'running') -> None:
    try:
        from mtstudio.studio import run_events
        run_events.publish_activity(project, ident, count, state)
    except Exception:   # noqa: BLE001
        pass


def for_run(root, run: dict) -> Recorder:
    """The recorder of a Studio agent's run. Events continue after the ones a file already holds (a plan run that is then built)."""
    path = run_path(root, run['project'], run['id'])
    count = _count(path)
    return Recorder(path, show_thinking=bool(run.get('show_thinking')), count=count,
                    on_flush=lambda n: _publish(run['project'], run['id'], n, str(run.get('status') or 'running')))


def _count(path: Path) -> int:
    try:
        with open(path, encoding='utf-8') as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
    except (OSError, ValueError):
        return 0
    return max((row.get('i', -1) for row in rows), default=-1) + 1


def _lines(path: Path) -> int:
    try:
        with open(path, encoding='utf-8') as stream:
            return sum(1 for line in stream if line.strip())
    except OSError:
        return 0


_READ_AT: dict = {}     # path -> (line number, byte offset, file id) just after the last whole line a read went past
_READ_KEPT = 64


def read_events(path: Path, since: int = 0) -> dict:
    """The events from line `since` on, and where the next read starts.
    The file only grows (one JSON line per event), and the page asks every second during a live build: a read starts where the last one
    ended instead of reading the whole file again (speed audit SPD-022)."""
    since = max(0, int(since or 0))
    key = str(path)
    try:
        info = os.stat(path)
        line_no, offset = 0, 0
        kept = _READ_AT.get(key)
        if kept and kept[0] <= since and kept[1] <= info.st_size and kept[2] == info.st_ino:   # same file, not one made again
            line_no, offset = kept[:2]
        with open(path, 'rb') as stream:
            stream.seek(offset)
            data = stream.read()
    except OSError:
        return {'events': [], 'next': 0}
    parts = data.split(b'\n')
    events, broken = [], False
    for raw in parts[:-1]:                  # whole lines (a newline after them)
        if line_no >= since:
            try:
                events.append(json.loads(raw.decode('utf-8')))
            except ValueError:              # a line cut by a write in progress is read the next time
                broken = True
                break
        line_no += 1
        offset += len(raw) + 1
    if not broken and line_no >= since and parts[-1].strip():   # a last line with no newline yet: read if whole, not kept as a start
        try:
            events.append(json.loads(parts[-1].decode('utf-8')))
        except ValueError:
            pass
    _READ_AT[key] = (line_no, offset, info.st_ino)
    while len(_READ_AT) > _READ_KEPT:
        _READ_AT.pop(next(iter(_READ_AT)))
    return {'events': events, 'next': since + len(events)}


# tools that may work in a draft and still only read or measure it: told as what they do, not as building
_READS = {'draft.read', 'draft.state', 'file.list', 'spec.reread'}
_CHECKS = {'draft.measure', 'draft.verify', 'draft.flex', 'draft.try_input', 'draft.try_parameter', 'sketch.solve'}


def _kind(tool_id: str, access: str) -> str:
    """What a tool call is to the person watching, for its colour on the card: look, build, check, ask, plan or read."""
    name = tool_id.replace('.', '_')
    if name.startswith('view_'):
        return 'look'
    if name.startswith(('ask_', 'feedback_')):
        return 'ask'
    if tool_id in _READS:
        return 'read'
    if tool_id in _CHECKS:
        return 'check'
    if name.startswith('todo_'):
        return 'plan'
    if 'validate' in name or 'check' in name or name.startswith('part_probe'):
        return 'check'
    return 'build' if access == 'propose' else 'read'


def described(events: list) -> list:
    """The events, each tool call with the words (`label`) and the kind (`look`) its colour on a card comes from."""
    from mtstudio.harness import tools
    words = {'todo_write': 'To-do list'}   # the loop's own tools, outside the registry
    for event in events:
        if event.get('kind') == 'tool':
            name = str(event.get('tool') or '')
            key = tools.resolve_name(name) or ''
            tool = tools.REGISTRY.get(key)
            event.update(label=tool.label if tool else words.get(name.replace('.', '_')) or name.replace('_', ' ').capitalize(), look=_kind(key or name, tool.access if tool else 'read'))
    return events


def read(root, project: str, ident: str, since: int = 0) -> dict:
    """GET /api/harness/runs/activity: a run's events (`ident` a run id) or an outside session's (`live-<key>`)."""
    if str(ident or '').startswith('live-'):
        key = ident[5:]
        if not _KEY.fullmatch(key):
            raise ValueError('That is not a live session.')
        path = live_folder(root, project) / f'{key}.activity.jsonl'
        meta = _meta(live_folder(root, project) / f'{key}.json')
        found = read_events(path, since)
        return {**found, 'events': described(found['events']), 'id': ident, 'live': True, 'meta': meta}
    found = read_events(run_path(root, project, ident), since)
    return {**found, 'events': described(found['events']), 'id': ident}


# -- outside agents ---------------------------------------------------------------------------------------------------------------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _meta(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


class OutsideLog:
    """One outside agent's session: its calls as they happen, written into the project once it opens a draft there."""

    def __init__(self, root, key: str = '', client: str = ''):
        self.root = Path(root)
        self.key = key if _KEY.fullmatch(key or '') else secrets.token_hex(6)
        self.client = client
        self.project, self.source_path = '', ''
        self.handed = 0            # events already handed in with a run
        self.recorder = Recorder(None, on_flush=self._flushed)

    def _folder(self) -> Path:
        return live_folder(self.root, self.project)

    def _flushed(self, count: int) -> None:
        self._write_meta()
        _publish(self.project, f'live-{self.key}', count)

    def _write_meta(self, **extra) -> None:
        if not self.project:
            return
        path = self._folder() / f'{self.key}.json'
        meta = _meta(path)
        meta.update({'key': self.key, 'client': self.client or 'outside agent', 'source_path': self.source_path, 'updated': _now(), 'count': self.recorder.count,
                     'handed': self.handed, **extra})
        meta.setdefault('started', _now())
        meta.setdefault('runs', [])
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps(meta, ensure_ascii=False), encoding='utf-8')
            temporary.replace(path)
        except OSError:
            pass

    def located(self, project: str, source_path: str) -> None:
        """The session opened a draft in `project`: from now on (and what waited) its events are written there."""
        if not project:
            return
        if project != self.project:
            first = not self.project
            if not first:
                self.recorder.flush()   # what the session did in the project it leaves stays there
            self.project = project
            path = self._folder() / f'{self.key}.activity.jsonl'
            self.handed = int(_meta(self._folder() / f'{self.key}.json').get('handed') or 0)
            items, lines = _count(path), _lines(path)   # a file this session wrote before (here earlier, or before a restart): carry on after it
            with self.recorder.lock:
                waiting = [row for row in self.recorder.pending]   # only calls made before any project was known wait here
                base = min((row['i'] for row in waiting), default=self.recorder.items)
                for row in waiting:
                    row['i'] = row['i'] - base + items
                self.recorder.items = items + (self.recorder.items - base if waiting else 0)
                self.recorder.count = lines + len(waiting)
            self.source_path = source_path
            self.recorder.attach(path)
        else:
            self.source_path = source_path or self.source_path
        self._write_meta()

    def call(self, tool: str, arguments: dict, note: str = '') -> int:
        if note:
            self.recorder.note(note)
        return self.recorder.start(tool, arguments)

    def done(self, index: int, envelope: dict) -> None:
        self.recorder.finish(index, bool(envelope.get('ok')), short_result(bool(envelope.get('ok')), envelope.get('error') or '', envelope.get('data')), envelope.get('seconds'), steered=bool(envelope.get('steer')))

    def hand_in(self, run: dict) -> None:
        """Copy the session's events since its last hand-in to the new run, numbered from 0, so the run keeps what led to it."""
        self.recorder.flush()
        if not self.project:
            return
        source = self._folder() / f'{self.key}.activity.jsonl'
        rows = read_events(source, self.handed)['events']
        if rows:
            base = min(row.get('i', 0) for row in rows if row.get('kind') != 'done') if any(row.get('kind') != 'done' for row in rows) else 0
            kept = [{**row, 'i': row['i'] - base} for row in rows if row.get('i', 0) >= base]
            try:
                path = run_path(self.root, run['project'], run['id'])
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(path, 'a', encoding='utf-8', newline='\n') as stream:
                    stream.write(''.join(json.dumps(row, ensure_ascii=False, default=str) + '\n' for row in kept))
            except OSError:
                pass
        self.handed += len(rows)
        meta = _meta(self._folder() / f'{self.key}.json')
        self._write_meta(runs=[*(meta.get('runs') or []), run['id']][-20:])


def live_sessions(root, project: str, minutes: float = LIVE_MINUTES) -> list[dict]:
    """The outside sessions of a project with a call in the last `minutes` and something not yet handed in, newest first."""
    folder = live_folder(root, project)
    rows = []
    cutoff = time.time() - minutes * 60
    for path in folder.glob('*.json') if folder.is_dir() else []:
        try:
            if path.stat().st_mtime < cutoff:
                continue
        except OSError:
            continue
        meta = _meta(path)
        if not meta or int(meta.get('count') or 0) <= int(meta.get('handed') or 0):
            continue
        calls = sum(1 for row in read_events(path.with_suffix('.activity.jsonl'), int(meta.get('handed') or 0))['events'] if row.get('kind') == 'tool')
        rows.append({'id': f"live-{meta.get('key')}", 'client': meta.get('client') or 'outside agent', 'source_path': meta.get('source_path') or '',
                     'started': meta.get('started'), 'updated': meta.get('updated'), 'calls': calls,
                     'runs': meta.get('runs') or []})
    rows.sort(key=lambda row: row.get('updated') or '', reverse=True)
    return rows

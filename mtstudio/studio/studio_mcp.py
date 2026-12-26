"""The Studio's /mcp address: outside agents (Claude Code, Claude Desktop through mcp_bridge, any MCP client) connect to this running Studio.

    POST   /mcp                one JSON-RPC message or a batch (MCP Streamable HTTP, JSON replies); initialize opens a session (Mcp-Session-Id)
    GET    /mcp                405: this server sends no stream of its own
    DELETE /mcp                ends the session named in Mcp-Session-Id
    GET    /api/mcp/settings   the person's settings (access off/read/propose, pinned project) and how to connect
    POST   /api/mcp/settings   change them: only from the Studio window (X-MT-Transport), like every other write of a person's rules

Only requests from this computer are answered: an outside agent elsewhere on the network gets 403 even when the Studio listens on every address.
The rules (what is offered, drafts, guards, hand-in) are in mcp_server.StudioServer and harness/outside_agent.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from http import HTTPStatus

_SESSIONS: dict = {}


def sessions(root):
    from mtstudio.harness.mcp_server import HttpSessions
    key = str(root)
    if key not in _SESSIONS:
        _SESSIONS[key] = HttpSessions(root)
    return _SESSIONS[key]


def _local(handler) -> bool:
    try:
        return str(handler.client_address[0]) in ('127.0.0.1', '::1', '::ffff:127.0.0.1')
    except (AttributeError, IndexError, TypeError):
        return False


def _send(handler, status: int, value, headers: dict | None = None) -> None:
    body = b'' if value is None else json.dumps(value, ensure_ascii=False, default=str).encode('utf-8')
    handler.send_response(status)
    for key, item in (headers or {}).items():
        handler.send_header(key, item)
    if value is not None:
        handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Content-Length', str(len(body)))
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    if body:
        handler.wfile.write(body)
    handler.sent_bytes = len(body)


def post(handler) -> None:
    if not _local(handler):
        _send(handler, HTTPStatus.FORBIDDEN, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32001, 'message': 'Outside agents can connect only from this computer.'}})
        return
    length = int(handler.headers.get('Content-Length', '0') or 0)
    if length < 0 or length > 4_000_000:
        _send(handler, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'The request is too large.'}})
        return
    body = handler.rfile.read(length)
    key = handler.headers.get('X-MT-Run')
    if key:   # OpenCode working for the Chat: its calls belong to one live run (harness/opencode_agent.py)
        from mtstudio.harness.opencode_agent import bridge
        run = bridge(key)
        status, headers, reply = run.post(body) if run else (404, {}, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32000, 'message': 'This run has ended.'}})
        _send(handler, status, reply, headers)
        return
    from urllib.parse import parse_qs, urlparse
    wanted = (parse_qs(urlparse(handler.path).query).get('groups') or [''])[0]   # /mcp?groups=studio,draft,part: only these tool groups (TL-009)
    groups = tuple(part for part in wanted.split(',') if part.strip()) or None
    status, headers, reply = sessions(handler.library_root).post(body, handler.headers.get('Mcp-Session-Id'), groups)
    _send(handler, status, reply, headers)


def get(handler) -> None:
    _send(handler, HTTPStatus.METHOD_NOT_ALLOWED, {'error': 'This MCP server answers POST only (no event stream).'}, {'Allow': 'POST, DELETE'})


def delete(handler) -> None:
    if not _local(handler):
        _send(handler, HTTPStatus.FORBIDDEN, {'error': 'Only from this computer.'})
        return
    closed = sessions(handler.library_root).close(handler.headers.get('Mcp-Session-Id'))
    _send(handler, HTTPStatus.OK if closed else HTTPStatus.NOT_FOUND, {'closed': closed})


def settings(root, port: int | None = None) -> dict:
    from mtstudio.harness import outside_agent
    values = outside_agent.read_settings(root)
    url = f'http://localhost:{port}/mcp' if port else '/mcp'
    live = sessions(root)
    with live.guard:
        clients = sorted({str(server.context.state.get('client_name') or 'an MCP client') for server, _, _ in live.sessions.values()})
        states = [server.context.state for server, _, _ in live.sessions.values()]
    return {**values, 'levels': list(outside_agent.LEVELS), 'url': url, 'sessions': len(live.sessions), 'clients': clients,
            'forced': outside_agent.forced(), 'projects': projects(root), 'proposals': waiting(root), 'waiting': waiting_by_project(root),
            'made_files': made_files(root, states),
            'claude_code': f'claude mcp add --transport http mt-studio {url}',
            'python': sys.executable, 'repo': str(Path(__file__).resolve().parents[2]), 'bridge': f'python -m mtstudio.harness.mcp_bridge {url}'}


def projects(root) -> list[str]:
    """The User Library projects a person can pin outside agents to."""
    folder = Path(root) / 'User Library'
    return sorted(path.name for path in folder.iterdir() if path.is_dir() and not path.name.startswith('.')) if folder.is_dir() else []


def waiting_by_project(root) -> dict:
    """{project: count} of proposals from outside agents (runs handed in over MCP) waiting for a person's Apply or Reject."""
    from mtstudio.harness import runs
    found = {}
    for project in projects(root):
        try:
            count = sum(1 for row in runs.listing(root, project) if row.get('status') == 'proposed' and str(row.get('model') or '').startswith('outside:'))
        except (OSError, ValueError):
            continue
        if count:
            found[project] = count
    return found


def waiting(root) -> int:
    """How many proposals from outside agents wait, in all projects."""
    return sum(waiting_by_project(root).values())


def save_settings(root, payload: dict, port: int | None = None) -> dict:
    from mtstudio.harness import outside_agent
    if payload.get('remove_made'):   # a person removes a file an outside session made and has not handed in (TL-027)
        remove_made(root, str(payload['remove_made']))
        return settings(root, port)
    outside_agent.save_settings(root, payload)
    return settings(root, port)


def made_files(root, states: list) -> list[dict]:
    """The files the open outside sessions made and have not handed in (TL-027): who made it, the path, and whether it is still as
    made. They go when the session ends (TL-003); this lets a person see and remove them sooner."""
    base, rows = Path(root).resolve(), []
    for state in states:
        handed = set(state.get('handed_in') or [])
        for path, text in list((state.get('created') or {}).items()):
            if path in handed:
                continue
            target = base / path
            try:
                now = target.read_text(encoding='utf-8').replace('\r\n', '\n') if target.is_file() else None
            except OSError:
                now = None
            if now is None:
                continue
            rows.append({'path': path, 'client': str(state.get('client_name') or 'an MCP client'), 'untouched': now == str(text or '').replace('\r\n', '\n')})
    return sorted(rows, key=lambda row: row['path'])


def remove_made(root, path: str) -> list[str]:
    """Remove one file an open outside session made, on the rule a rejected proposal follows: only if still as made and nothing else uses it."""
    from mtstudio.harness import outside_agent, runs
    live = sessions(root)
    with live.guard:
        states = [server.context.state for server, _, _ in live.sessions.values()]
    for state in states:
        text = (state.get('created') or {}).get(path)
        if text is None or path in set(state.get('handed_in') or []):
            continue
        removed = runs.drop_created(root, {'project': outside_agent.project_of(path), 'made_files': [{'path': path, 'text': text}]}, record=False)
        if not removed:
            raise ValueError(f'{path} was changed since it was made, or another file uses it: it stays.')
        state['created'].pop(path, None)
        return removed
    raise ValueError(f'No open outside session made {path}.')

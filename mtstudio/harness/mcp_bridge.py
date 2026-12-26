"""A stdio MCP server that forwards to a running Studio's /mcp address, for clients that only start local programs (Claude Desktop).

    .venv\\Scripts\\python -m mtstudio.harness.mcp_bridge http://localhost:3031/mcp

Reads one JSON-RPC message per line on standard input, POSTs it to the Studio, writes the reply on standard output. It keeps the session id the
Studio gave at `initialize`, and starts a new session by itself if the Studio restarted (404). Uses only the standard library, so it runs in any
Python 3.9+, not only the Studio's own. Nothing is decided here: the Studio checks every request (access level, project, rules).
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse


class Bridge:
    def __init__(self, url: str, timeout: float = 600.0):
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            raise ValueError('Give the Studio\'s MCP address, such as http://localhost:3031/mcp')
        self.url, self.timeout = url, timeout
        self.session: str | None = None
        self.initialize: dict | None = None     # replayed when the Studio restarted and forgot the session

    def _post(self, message) -> tuple[int, dict | list | None, dict]:
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.session:
            headers['Mcp-Session-Id'] = self.session
        request = urllib.request.Request(self.url, data=json.dumps(message).encode('utf-8'), headers=headers, method='POST')
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read()
                return response.status, (json.loads(body) if body else None), dict(response.headers)
        except urllib.error.HTTPError as error:
            body = error.read()
            try:
                return error.code, (json.loads(body) if body else None), dict(error.headers)
            except ValueError:
                return error.code, None, {}

    def send(self, message) -> dict | list | None:
        if isinstance(message, dict) and message.get('method') == 'initialize':
            self.session, self.initialize = None, message
        try:
            status, reply, headers = self._post(message)
            if status in (400, 404) and self.initialize is not None and not (isinstance(message, dict) and message.get('method') == 'initialize'):
                self.session = None
                status, _, headers = self._post(self.initialize)
                self.session = headers.get('Mcp-Session-Id') or headers.get('mcp-session-id')
                self._post({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
                status, reply, headers = self._post(message)
        except (OSError, ValueError) as error:
            return self._error(message, f'LOOM is not answering at {self.url}: {error}. Is it running?')
        session = headers.get('Mcp-Session-Id') or headers.get('mcp-session-id')
        if session:
            self.session = session
        if reply is None and status >= 400:
            return self._error(message, f'LOOM answered HTTP {status}.')
        if isinstance(reply, dict) and reply.get('id') is None and isinstance(message, dict) and message.get('id') is not None:
            # the Studio's refusals (403 off, 400 no session) carry id null: the client matches answers by id and would wait for ever (TL-006)
            error = reply.get('error')
            text = error.get('message') if isinstance(error, dict) else str(error or f'LOOM answered HTTP {status}.')
            return self._error(message, text)
        return reply

    @staticmethod
    def _error(message, text: str):
        if isinstance(message, dict) and 'id' in message:
            return {'jsonrpc': '2.0', 'id': message['id'], 'error': {'code': -32000, 'message': text}}
        return None

    def serve(self, source, sink) -> None:
        """Requests go to the Studio one at a time, in order, on a worker; the reading goes on meanwhile, so a client's cancel reaches the Studio
        while the call it stops is still running (TL-011)."""
        import queue
        import threading
        written, work = threading.Lock(), queue.Queue()

        def write(reply) -> None:
            if reply is not None:
                with written:
                    sink.write(json.dumps(reply, ensure_ascii=False) + '\n')
                    sink.flush()

        def worker() -> None:
            while True:
                message = work.get()
                if message is None:
                    return
                write(self.send(message))

        thread = threading.Thread(target=worker, name='mcp-bridge', daemon=True)
        thread.start()
        for line in source:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except ValueError:
                write({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error: one JSON message per line.'}})
                continue
            if isinstance(message, dict) and message.get('method') == 'notifications/cancelled' and 'id' not in message and self.session:
                threading.Thread(target=self.send, args=(message,), daemon=True).start()   # not queued behind the call it stops
                continue
            work.put(message)
        work.put(None)
        thread.join()


def main(argv=None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    url = arguments[0] if arguments else 'http://localhost:3031/mcp'
    try:
        bridge = Bridge(url)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    bridge.serve(sys.stdin, sys.stdout)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

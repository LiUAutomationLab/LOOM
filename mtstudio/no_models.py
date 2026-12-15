"""MT_NO_MODELS=1: this process, and every Python process it starts, finds no Ollama server (2026-12-14).

The tests run the Chat, the helper and the search by meaning. With Ollama open on the same PC they loaded real models, filled the graphics cards and the
person's own 3D view could not start. A connection to Ollama's port is refused here, as on a PC without it; a stand-in server of a test is on its own port."""
from __future__ import annotations

import os
import socket

PORT = 11434


def close() -> None:
    if getattr(socket.socket, '_mt_no_models', False):
        return
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex

    def is_ollama(address):
        return isinstance(address, tuple) and len(address) > 1 and address[1] == PORT

    def refused(self, address):
        if is_ollama(address):
            raise ConnectionRefusedError(f'No connection to port {PORT}: MT_NO_MODELS is set, so tests load no models')
        return connect(self, address)

    def refused_ex(self, address):
        return 10061 if is_ollama(address) else connect_ex(self, address)

    socket.socket.connect, socket.socket.connect_ex, socket.socket._mt_no_models = refused, refused_ex, True


if os.environ.get('MT_NO_MODELS') == '1':
    close()

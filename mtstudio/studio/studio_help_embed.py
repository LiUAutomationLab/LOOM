"""Meaning-based search for the help bot: a passage and a question are turned into vectors by a small embedding model in Ollama, and what lies close is what is about the same thing.

The word search cannot know that "round the edges" and "fillet", or "stiffening" and "stiffener", are the same thing; the vectors can. It adds to the word search, it
never replaces it: with no embedding model installed (or Ollama not running) every function here says "nothing" and the bot answers as before.

The vectors of the passages are kept in `output/help/embeddings.npz` (by a hash of each passage, so a changed passage is re-embedded and nothing else is), and the first
question after the app starts builds what is missing on a background thread while the word search answers. Nothing is downloaded or installed from here.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CACHE = REPO / 'output' / 'help' / 'embeddings.npz'
PREFERRED = ('nomic-embed-text', 'mxbai-embed', 'bge-', 'all-minilm', 'snowflake-arctic-embed')
BATCH = 32
_LOCK = threading.Lock()
_STATE: dict = {'vectors': {}, 'model': '', 'building': False, 'failed_until': 0.0, 'loaded': False}


def _post(base_url: str, path: str, payload: dict, seconds: float):
    request = urllib.request.Request(base_url.rstrip('/') + path, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=seconds) as response:
        return json.loads(response.read().decode('utf-8'))


def embedding_model(base_url: str) -> str:
    """The name of an installed embedding model, or '' (a model is an embedding model when its name says so)."""
    try:
        with urllib.request.urlopen(base_url.rstrip('/') + '/api/tags', timeout=3) as response:
            names = [row['name'] for row in json.loads(response.read().decode('utf-8')).get('models', [])]
    except Exception:
        return ''
    for wanted in PREFERRED:
        for name in names:
            if name.startswith(wanted):
                return name
    return next((name for name in names if 'embed' in name), '')


def _document(row: tuple) -> str:
    title, text, _ = row[0], row[1], row[2]
    return f'search_document: {title}. {text[:700]}'


def _key(model: str, row: tuple) -> str:
    return hashlib.sha1((model + '\n' + _document(row)).encode('utf-8')).hexdigest()


def _normalise(vector):
    import numpy as np
    array = np.asarray(vector, dtype='float32')
    norm = float(np.linalg.norm(array)) or 1.0
    return array / norm


def _load() -> None:
    if _STATE['loaded']:
        return
    _STATE['loaded'] = True
    try:
        import numpy as np
        if CACHE.is_file():
            data = np.load(CACHE, allow_pickle=False)
            _STATE['model'] = str(data['model'])
            _STATE['vectors'] = dict(zip((str(key) for key in data['keys']), data['vectors']))
    except Exception:   # a damaged cache is rebuilt
        _STATE['vectors'] = {}


def _save() -> None:
    try:
        import numpy as np
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        keys = list(_STATE['vectors'])
        np.savez(CACHE, model=np.array(_STATE['model']), keys=np.array(keys), vectors=np.stack([_STATE['vectors'][key] for key in keys]) if keys else np.zeros((0, 1), dtype='float32'))
    except Exception:   # not being able to keep the vectors only costs a rebuild
        pass


def _build(base_url: str, model: str, rows: list[tuple]) -> None:
    try:
        missing = [row for row in rows if _key(model, row) not in _STATE['vectors']]
        for start in range(0, len(missing), BATCH):
            chunk = missing[start:start + BATCH]
            reply = _post(base_url, '/api/embed', {'model': model, 'input': [_document(row) for row in chunk]}, 120)
            with _LOCK:
                for row, vector in zip(chunk, reply['embeddings']):
                    _STATE['vectors'][_key(model, row)] = _normalise(vector)
        if missing:
            _save()
    except Exception:
        _STATE['failed_until'] = time.monotonic() + 60
    finally:
        _STATE['building'] = False


DEFAULT_URL = 'http://127.0.0.1:11434'
_CHOSEN: dict = {}


def _server(base_url: str) -> tuple[str, str]:
    """(address, embedding model) of the first Ollama that has one: this computer, else the address the Chat model uses. Remembered for a minute."""
    now = time.monotonic()
    hit = _CHOSEN.get(base_url)
    if hit and now - hit[0] < 60:
        return hit[1]
    found = ('', '')
    for address in dict.fromkeys([DEFAULT_URL, base_url.rstrip('/')]):   # this computer first: small, quick and free; then the one the Chat model uses
        model = embedding_model(address)
        if model:
            found = (address, model)
            break
    _CHOSEN[base_url] = (now, found)
    return found


def similar(base_url: str, question: str, rows: list[tuple], limit: int = 6) -> list[tuple[int, float]]:
    """(index into rows, cosine) of the passages closest in meaning to the question, best first; [] while there is nothing to compare with (no embedding
    model, the vectors still being built, or any failure)."""
    if time.monotonic() < _STATE['failed_until'] or not rows:
        return []
    try:
        import numpy as np
    except Exception:
        return []
    _load()
    base_url, model = _server(base_url)
    if not model:
        _STATE['failed_until'] = time.monotonic() + 30
        return []
    if _STATE['model'] != model:
        _STATE.update(model=model, vectors={})
    have = [(index, _STATE['vectors'].get(_key(model, row))) for index, row in enumerate(rows)]
    missing = sum(1 for _, vector in have if vector is None)
    if missing and not _STATE['building']:
        _STATE['building'] = True
        threading.Thread(target=_build, args=(base_url, model, list(rows)), daemon=True).start()
    present = [(index, vector) for index, vector in have if vector is not None]
    if len(present) < max(20, len(rows) // 2):
        return []   # most of the passages are not embedded yet: the word search answers meanwhile
    try:
        reply = _post(base_url, '/api/embed', {'model': model, 'input': ['search_query: ' + question[:400]]}, 20)
        query = _normalise(reply['embeddings'][0])
    except Exception:
        _STATE['failed_until'] = time.monotonic() + 30
        return []
    matrix = np.stack([vector for _, vector in present])
    scores = matrix @ query
    order = np.argsort(-scores)[:limit]
    return [(present[int(i)][0], float(scores[int(i)])) for i in order]


def wait_until_built(base_url: str, rows: list[tuple], seconds: float = 120.0) -> bool:
    """For tests and the evaluation: build the vectors now and wait for them. True when every passage has one."""
    _load()
    base_url, model = _server(base_url)
    if not model:
        return False
    if _STATE['model'] != model:
        _STATE.update(model=model, vectors={})
    _STATE['building'] = True
    _build(base_url, model, list(rows))
    return all(_key(model, row) in _STATE['vectors'] for row in rows)


def embed_texts(texts: list[str], base_url: str = DEFAULT_URL, kind: str = 'document', seconds: float = 30.0):
    """Unit vectors for any texts (kind 'document' or 'query'), kept in the same cache as the help passages; None when there is no
    embedding model or Ollama does not answer. Used by the Chat's search to find conversations by meaning."""
    if time.monotonic() < _STATE['failed_until'] or not texts:
        return None
    try:
        import numpy as np  # noqa: F401
    except Exception:
        return None
    _load()
    base_url, model = _server(base_url)
    if not model:
        return None
    if _STATE['model'] != model:
        _STATE.update(model=model, vectors={})
    prefixed = [f'search_{kind}: {str(text)[:1500]}' for text in texts]
    keys = [hashlib.sha1((model + '\n' + text).encode('utf-8')).hexdigest() for text in prefixed]
    missing = [i for i, key in enumerate(keys) if key not in _STATE['vectors']]
    try:
        for start in range(0, len(missing), BATCH):
            chunk = missing[start:start + BATCH]
            reply = _post(base_url, '/api/embed', {'model': model, 'input': [prefixed[i] for i in chunk]}, seconds)
            with _LOCK:
                for i, vector in zip(chunk, reply['embeddings']):
                    _STATE['vectors'][keys[i]] = _normalise(vector)
    except Exception:
        _STATE['failed_until'] = time.monotonic() + 30
        return None
    if missing and kind == 'document':   # queries are not worth keeping
        _save()
    return [_STATE['vectors'][key] for key in keys]

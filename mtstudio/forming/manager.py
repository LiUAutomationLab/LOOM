"""Starts and watches the forming study. One study at a time, in a separate low-priority process using one CPU thread."""
import json
import os
import subprocess
import sys
import time

from mtstudio.forming import study
from mtstudio.paths import REPO_ROOT

FOLDER = REPO_ROOT / 'output' / 'forming'
_process = None


def _running():
    return _process is not None and _process.poll() is None


def start(config):
    global _process
    if _running():
        raise ValueError('A forming study is already running. Wait for it to finish.')
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name in ('result.json', 'status.json'):
        (FOLDER / name).unlink(missing_ok=True)
    (FOLDER / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    (FOLDER / 'status.json').write_text(json.dumps({'state': 'running', 'stage': 'Starting', 'done': 0, 'total': 1, 'updated': time.time()}), encoding='utf-8')
    env = {**os.environ, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'PYTHONPATH': str(REPO_ROOT)}
    flags = (getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0) | getattr(subprocess, 'CREATE_NO_WINDOW', 0)) if os.name == 'nt' else 0
    _process = subprocess.Popen([sys.executable, '-B', '-m', 'mtstudio.forming.job', str(FOLDER / 'config.json'), str(FOLDER)], cwd=str(REPO_ROOT), env=env,
                                creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **({} if os.name == 'nt' else {'preexec_fn': lambda: os.nice(10)}))
    return status()


def status():
    """The state of the study: idle, running (with a stage and progress), done (with the result) or error."""
    file = FOLDER / 'status.json'
    if not file.exists():
        saved = FOLDER / 'result.json'
        return {'state': 'done', 'result': json.loads(saved.read_text(encoding='utf-8'))} if saved.exists() else {'state': 'idle'}
    state = json.loads(file.read_text(encoding='utf-8'))
    if state['state'] == 'running' and not _running() and time.time() - state.get('updated', 0) > 5:
        return {'state': 'error', 'message': 'The study stopped unexpectedly.'}
    if state['state'] == 'done':
        state['result'] = json.loads((FOLDER / 'result.json').read_text(encoding='utf-8'))
    return state


def cancel():
    if _running():
        _process.terminate()
        (FOLDER / 'status.json').unlink(missing_ok=True)
    return status()


def predict(left, right):
    model = FOLDER / 'model.pkl'
    if not model.exists():
        raise ValueError('Train the surrogate first')
    return study.predict(str(model), float(left), float(right))

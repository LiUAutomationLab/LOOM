"""Pick a message's route with a small decision model (d3, vLLM Semantic Router's family on Ollama) before anything else runs.

d3 does not write text: asked one question with labelled choices, it scores each and names the best. A message read as a plain question
goes straight to the chat's answer; anything else (a part, an assembly, a document or a change) still gets the full request record from
stage 1. Set MT_CHAT_ROUTER=d3:2b to use it (the stage-1 comparison, 2026-12-07). Ollama exposes decisions through `ollama run --ask`."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

ROUTES = {
    'question': 'A question about the open model or about CAD: how heavy, what is it made of, why is it shaped so, how many holes',
    'change': 'A request to change the open model: make it thicker, move, add or remove a feature, change a size',
    'part': 'A request to make a new single part from scratch: a bracket, a hook, a plate',
    'assembly': 'A request to make something of several parts joined together: a shelf with brackets, a frame with legs',
    'document': 'A request for a drawing, report or other document',
}
ASK = 'What does the person want from the CAD assistant with this message?'


def command(model: str, choices=ROUTES) -> list[str]:
    exe = shutil.which('ollama') or 'ollama'
    out = [exe, 'run', model, '--ask', ASK]
    for label, words in choices.items():
        out += ['--choice', f'{label}={words}']
    return out + ['--format', 'json', '--keepalive', '5m']   # a few minutes, not half an hour of GPU memory a queued job may need (CH-014)


def parse(text: str, choices=ROUTES) -> tuple[str, dict]:
    """The chosen label and the scores, from d3's answer (JSON when it gives it, else the first label named)."""
    scores = {}
    try:
        data = json.loads(text[text.find('{'):] if '{' in (text or '') else text)   # the CLI may print a spinner before the JSON
    except ValueError:
        data = None
    if isinstance(data, dict) and isinstance(data.get('answers'), dict) and data['answers']:
        data = next(iter(data['answers'].values()))   # Ollama's decision answer: {"answers": {"q1": {"choice": ..., "probabilities": {...}}}}
    if isinstance(data, dict):
        for key in ('probabilities', 'scores', 'choices'):
            value = data.get(key)
            if isinstance(value, dict):
                scores = {str(k): float(v) for k, v in value.items() if isinstance(v, (int, float))}
            elif isinstance(value, list):
                for row in value:
                    if isinstance(row, dict):
                        label = row.get('label') or row.get('choice') or row.get('name')
                        score = row.get('score', row.get('probability'))
                        if label is not None and isinstance(score, (int, float)):
                            scores[str(label)] = float(score)
        label = data.get('choice') or data.get('label') or data.get('answer') or data.get('decision')
        if isinstance(label, str) and label in choices:
            return label, scores
        if scores:
            return max(scores, key=scores.get), scores
    found = re.search(r'\b(' + '|'.join(map(re.escape, choices)) + r')\b', text or '')
    if found:
        return found.group(1), scores
    raise ValueError(f'The router gave no route: {str(text)[:200]}')


def environment(host: str = '') -> dict:
    """The CLI's environment, pointed at the Chat's own Ollama server (OLLAMA_HOST): without it the CLI asked this PC's default server,
    whatever address the Chat uses (audit CS-029)."""
    import os
    env = dict(os.environ)
    if host:
        from mtstudio.studio.chat.service import ollama_root
        env['OLLAMA_HOST'] = ollama_root(host)
    return env


def route(model: str, message: str, timeout: float = 60.0, host: str = '') -> tuple[str, dict]:
    """('question' | 'change' | 'part' | 'assembly' | 'document', scores). Raises when the model cannot be asked. `host` is the Chat's
    Ollama address (its base_url); '' keeps the CLI's own default."""
    done = subprocess.run(command(model), input=message, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                          env=environment(host))
    if done.returncode != 0:
        raise ValueError(f'The router failed: {(done.stderr or done.stdout).strip()[:200]}')
    return parse(done.stdout)

"""Answer a question from the feature registry, with a language model that understands it, and say which records the answer rests on.

The word search of the help bot finds passages that share words with a question. This finds the records (ribbon buttons, classes, settings, commands, agent tools) that
are about the same thing by MEANING (embedding vectors, merged with the word search), gives the best few to the model, and asks it to answer from them only and to name
the ids it used. The answer is kept only when:
  * the model says the records are enough, and
  * every id it cites is one it was given, and at least one is cited.
Otherwise the answer is None and the bot carries on as before ("I do not know that one yet" stays the honest reply). Nothing is made up on the way: the text shown is the
model's wording of what the cited records say, and the cited records are returned as the sources so the page can link them.

It needs a model (Preferences > Assistant) and works without an embedding model (word search alone). Never raises: any failure is None.
"""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

TOP = 8   # records given to the model (6 left the right one out for long questions: the bolt-with-washers-and-nut record came 7th to 9th)
SYSTEM = (
    'You answer questions about MT Studio, a parametric CAD program, using ONLY the numbered records you are given.\n'
    'Rules:\n'
    '- Use only facts in the records. Never add a feature, button, key, setting or number that is not in them.\n'
    '- Answer in one to three plain sentences. Say where to find it when a record says where.\n'
    '- If a record says how to choose between features ("use when"), use it.\n'
    '- If the records do not answer the question, set "enough" to false and leave the answer empty. A record with status planned or gap means MT Studio does NOT have it yet: say so.\n'
    '- "cites" lists the ids of the records you used, copied exactly.\n'
    'Answer with JSON only: {"enough": true, "answer": "...", "cites": ["id", "id"]}'
)


def _text_of(row: dict) -> str:
    """What a record says, as one block for the model and for the meaning search."""
    from mtstudio.studio import feature_registry
    detail = row.get('detail') or {}
    parts = [f"{row['kind']} {row['name']}", feature_registry.where(row), row.get('summary') or '']
    if detail.get('use_when'):
        parts.append('Use when: ' + detail['use_when'])
    if detail.get('inputs'):
        parts.append('Inputs: ' + ', '.join(f"{i['name']} ({i['type']}{', default ' + f"{i['default']:g}" + (' ' + i['unit'] if i.get('unit') else '') if isinstance(i.get('default'), (int, float)) and not isinstance(i.get('default'), bool) and i.get('default') else ', default ' + str(i['default']) if i.get('default') else ''})" for i in detail['inputs'][:8]))
    if row.get('status') and row['status'] != 'built':
        parts.append('Status: ' + row['status'])
    return ' | '.join(part for part in parts if part)


def _rows() -> list[dict]:
    from mtstudio.studio import feature_registry
    data = feature_registry.load()
    return [row for row in data['features'] if row['kind'] not in feature_registry.PLANS and row['kind'] not in ('parity', 'model')]


def retrieve(base_url: str, question: str, limit: int = TOP) -> list[dict]:
    """The records closest to the question: the meaning search and the word search merged (reciprocal rank), best first."""
    from mtstudio.studio import feature_registry, studio_help_embed
    rows = _rows()
    ranks: dict[str, float] = {}
    pool = limit * 3   # a few more from each search than are given: the copies below are folded away first
    # a long question shares only some of its words with the record it is about, so the word search asks for a quarter of them, not half
    for position, hit in enumerate(feature_registry.search(question, limit=pool, coverage=0.25)):
        ranks[hit['id']] = ranks.get(hit['id'], 0.0) + 1.0 / (10 + position)
    try:
        passages = [(row['name'], _text_of(row), row['id']) for row in rows]
        for position, (index, score) in enumerate(studio_help_embed.similar(base_url, question, passages, limit=pool)):
            if score >= 0.35:
                ranks[rows[index]['id']] = ranks.get(rows[index]['id'], 0.0) + 1.0 / (10 + position)
    except Exception:
        pass
    by_id = {row['id']: row for row in rows}
    # one button often sits on several ribbon tabs with the same text (Bill (CSV) on four): one copy is enough for the model, the others would push
    # the records about something else out of the few it is given
    found, seen = [], set()
    for identifier, _ in sorted(ranks.items(), key=lambda kv: -kv[1]):
        row = by_id.get(identifier)
        said = (row or {}).get('summary') or identifier
        if row and said not in seen:
            seen.add(said)
            found.append(row)
    return found[:limit]


def _chat(helper: dict, prompt: str, seconds: float = 90.0) -> str:
    body = {'model': helper['model'], 'stream': False, 'format': 'json', 'think': False, 'keep_alive': '30m',
            'options': {'temperature': 0.1, 'num_predict': 400, 'num_ctx': 4096},
            'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt}]}
    request = urllib.request.Request(helper['base_url'].rstrip('/') + '/api/chat', data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=seconds) as response:
        return json.loads(response.read().decode('utf-8')).get('message', {}).get('content', '')


def parse(text: str, allowed: set[str]) -> dict | None:
    """{'answer', 'cites'} when the model's reply is a grounded answer, else None (not enough, nothing cited, or a cited id it was not given)."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get('enough') is not True:
        return None
    answer = ' '.join(str(data.get('answer') or '').split())
    cites = [c for c in (data.get('cites') or []) if isinstance(c, str)]
    if not answer or not cites or any(c not in allowed for c in cites):
        return None
    if re.match(r'\W*(not found|i (do not|don.t) know)', answer, re.I):
        return None
    return {'answer': answer, 'cites': list(dict.fromkeys(cites))}


def answer_from_records(helper: dict, question: str, records: list[dict]) -> dict | None:
    if not records:
        return None
    block = '\n'.join(f"[{row['id']}] {_text_of(row)[:600]}" for row in records)
    try:
        reply = _chat(helper, f'Records:\n{block}\n\nQuestion: {question[:400]}')
    except Exception:
        return None
    grounded = parse(reply, {row['id'] for row in records})
    if not grounded:
        return None
    by_id = {row['id']: row for row in records}
    sources = [{'kind': 'feature', 'ref': i, 'title': by_id[i]['name']} for i in grounded['cites']]
    return {'mood': 'happy', 'kind': 'answer', 'title': by_id[grounded['cites'][0]]['name'], 'answer': grounded['answer'],
            'read': 'Feature records: ' + ', '.join(grounded['cites'][:3]), 'sources': sources, 'cites': grounded['cites'], 'worded_by_model': True,
            'question': question, 'confidence': 'medium', 'can_reword': False}


def answer(root: Path, question: str, helper: dict | None = None, base_url: str = '') -> dict | None:
    """The cited answer, or None (no model, nothing close, or the records do not answer it)."""
    try:
        if helper is None:   # understanding a question and weighing records is the larger model's job (the small helper cannot: it answers "not enough" to everything)
            from mtstudio.studio import studio_helper_model
            helper = studio_helper_model.resolve_agent(root)
        if not helper:
            return None
        return answer_from_records(helper, question, retrieve(base_url or helper['base_url'], question))
    except Exception:
        return None


def warm(base_url: str) -> bool:
    """Embed every record now and wait (tests and the benchmark; the app does it on a thread at the first question). True when all are embedded."""
    from mtstudio.studio import studio_help_embed
    rows = _rows()
    return studio_help_embed.wait_until_built(base_url, [(row['name'], _text_of(row), row['id']) for row in rows], seconds=600)

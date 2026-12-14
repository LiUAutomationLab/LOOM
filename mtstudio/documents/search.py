"""Search over document units, using the harness's own ranking (harness/search.py): BM25 over weighted fields, and a passage must
cover most of the query's words to count, so one shared word is never an answer.

This replaces the full-text table of phase 1, so there is one search engine in the program and Library search, Oscar and the `doc.*`
tools rank the same way. Each unit is a passage with its section path, title, text and quantities; hits carry the document, anchor, line
and review state, so a reader can open the unit and see where it came from.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.documents import links
from mtstudio.harness import search as ranking


def passages(index: links.Index) -> list[dict]:
    """One passage per unit of every indexed document, in a form the ranker can score."""
    rows = []
    for doc in index.docs.values():
        for unit in doc['parsed']['units']:
            if unit['kind'] in {'list', 'section', 'procedure', 'clause'} and not (unit.get('title') or '').strip():
                continue
            texts = [unit.get('title') or '', unit.get('text') or '', unit.get('statement') or '', unit.get('rationale') or '', unit.get('expression') or '']
            if unit['kind'] == 'table':
                texts += [' '.join(unit.get('columns', []))] + [' '.join(cell.get('text', '') for cell in row['cells']) for row in unit.get('rows', [])]
            if unit['kind'] == 'message':
                texts += list((unit.get('header') or {}).values())
            if unit['kind'] == 'attachment':
                texts.append(unit['text'])
            body = ' '.join(dict.fromkeys(part for part in texts if part))   # a requirement's title, text and statement are often the same sentence: say it once
            if not body.strip():
                continue
            rows.append({'key': (doc['path'], unit['anchor'], unit['locator'].get('mt_line')), 'doc': doc['ref'], 'title': doc['title'], 'path': doc['path'], 'project': doc['project'] or '',
                         'profile': doc['parsed']['descriptor'].get('profile') or '', 'status': doc['status'], 'anchor': unit['anchor'], 'kind': unit['kind'],
                         'line': unit['locator'].get('mt_line'), 'review': unit.get('review') or 'written', 'text': body, 'unit_title': unit.get('title') or '',
                         'section': ' / '.join(unit.get('path') or []),
                         'fields': [(unit.get('title') or '', 3.0), (unit['anchor'], 3.0), (' '.join(unit.get('path') or []), 1.5), (body, 1.0), (doc['title'], 0.5)]})
    return rows


def passages_for(index: links.Index) -> list[dict]:
    """The passages of an index, made once: an index is rebuilt (and so replaced) whenever a document changes."""
    if not hasattr(index, 'passages'):
        index.passages = passages(index)
    return index.passages


def snippet(text: str, query: str, width: int = 160) -> str:
    """A window of `text` around the first word of the query that occurs in it, with the matches in [brackets]."""
    words = sorted({word for word in re.findall(r'\w+', query or '') if len(word) > 1}, key=len, reverse=True)
    flat = ' '.join(text.split())
    hit = re.search('|'.join(re.escape(word) for word in words), flat, re.I) if words else None
    start = max(0, (hit.start() if hit else 0) - width // 3)
    piece = flat[start:start + width]
    if words:
        piece = re.sub('(' + '|'.join(re.escape(word) for word in words) + ')', r'[\1]', piece, flags=re.I)
    return ('... ' if start else '') + piece + (' ...' if start + width < len(flat) else '')


def search(root: Path, query: str, *, project: str | None = None, kind: str | None = None, status: str | None = None, limit: int = 40) -> dict:
    """Units that cover most of the query's words, best first. `kind` narrows to one unit kind, `status` to one document status."""
    index = links.index_for(root, project)
    rows = [row for row in passages_for(index) if (not kind or row['kind'] == kind) and (not status or row['status'] == status)]
    ranked = ranking.rank(query or '', [(row['key'], row['fields']) for row in rows], limit=max(1, min(int(limit), 200)))
    by_key = {row['key']: row for row in rows}
    from mtstudio.documents import applicability
    results = []
    for key, score in ranked:
        row = by_key[key]
        applies = True   # most units carry no condition; only a conditional one is judged (against the document's model), True / False / None (cannot tell)
        doc = index.docs[row['path']]
        unit = index.unit_of(row['path'], row['anchor'])
        if unit and applicability.conditions_of(doc['parsed'], unit):
            applies = applicability.judge(Path(root), index, doc, unit)['applies']
        results.append({'applies': applies, 'path': row['path'], 'document': row['doc'], 'doc_title': row['title'], 'anchor': row['anchor'], 'kind': row['kind'], 'line': row['line'], 'review': row['review'],
                        'title': row['unit_title'], 'text': row['text'], 'profile': row['profile'], 'status': row['status'], 'project': row['project'], 'score': score,
                        'section': row['section'], 'snippet': snippet(row['text'], query)})
    return {'query': query, 'results': results}

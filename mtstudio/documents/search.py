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
                         'fields': [(unit.get('title') or '', 3.0), (unit['anchor'], 3.0), (' '.join(unit.get('path') or []), 1.5), (body, 1.0), (doc['title'], 0.5), (doc['ref'], 0.5)]})
    return rows


_PAGES: dict = {}   # (file, sha256) -> the text of each page: a stored file is read once


def _stored_pages(root: Path, doc: dict) -> list[str]:
    """The text of each page of the PDF a record keeps (DOC-015), read by program and never reviewed. Empty when there is none, the
    file cannot be read, or PyMuPDF is not installed."""
    source = doc['parsed'].get('source') or {}
    native = str(source.get('native') or '')
    if not native.lower().endswith('.pdf'):
        return []
    from mtstudio.documents.library import _inside
    folder = (Path(root).resolve() / doc['path']).parent
    path = folder / native
    if not (_inside(path, folder) and path.is_file()):   # inside the document's own folder only: a `native "../../x.pdf"` is never read (R2-P09)
        return []
    key = (str(path), source.get('sha256') or '', path.stat().st_mtime_ns)
    if key not in _PAGES:
        try:
            import pymupdf
            with pymupdf.open(path) as document:
                pages = [page.get_text() for page in document]
        except Exception:   # no reader, or a file it cannot open (locked, say): tried again next time, found by its name meanwhile (R2-P45)
            return []
        while len(_PAGES) >= 64:   # the newest 64 files kept, not every file ever searched (R2-P45)
            _PAGES.pop(next(iter(_PAGES)))
        _PAGES[key] = pages
    return _PAGES[key]


def page_passages(index: links.Index) -> list[dict]:
    """One passage per page of each stored PDF, marked unreviewed: a hit points at the page, not at a reviewed line."""
    rows = []
    for doc in index.docs.values():
        for number, text in enumerate(_stored_pages(index.root, doc), 1):
            body = ' '.join(text.split())
            if not body:
                continue
            rows.append({'key': (doc['path'], f'page {number}', None), 'doc': doc['ref'], 'title': doc['title'], 'path': doc['path'], 'project': doc['project'] or '',
                         'profile': doc['parsed']['descriptor'].get('profile') or '', 'status': doc['status'], 'anchor': f'page {number}', 'kind': 'page',
                         'line': None, 'review': 'unreviewed', 'text': body, 'unit_title': f'Page {number} of the stored file', 'section': '',
                         'fields': [(body, 1.0), (doc['title'], 0.5)]})
    return rows


def passages_for(index: links.Index) -> list[dict]:
    """The passages of an index, made once: an index is rebuilt (and so replaced) whenever a document changes."""
    if not hasattr(index, 'passages'):
        index.passages = passages(index) + page_passages(index)
    return index.passages


def fold(text: str) -> str:
    """Letters without their marks, for matching only: höjd and hojd are one word to search."""
    import unicodedata
    return ''.join(char for char in unicodedata.normalize('NFKD', str(text)) if not unicodedata.combining(char))


def snippet(text: str, query: str, width: int = 160) -> str:
    """A window of `text` around the first word of the query that occurs in it, with the matches in [brackets]."""
    words = sorted({word for word in re.findall(r'\w+', query or '') if len(word) > 1}, key=len, reverse=True)
    flat = ' '.join(text.split())
    whole = r'\b(' + '|'.join(re.escape(word) for word in words) + r')\b'   # M6 is marked in "M6 bolt", not inside "M60" (R2-P46)
    hit = (re.search(whole, flat, re.I) or re.search('|'.join(re.escape(word) for word in words), flat, re.I)) if words else None
    start = max(0, (hit.start() if hit else 0) - width // 3)
    piece = flat[start:start + width]
    if words:
        piece = re.sub(whole, r'[\1]', piece, flags=re.I)
    return ('... ' if start else '') + piece + (' ...' if start + width < len(flat) else '')


def search(root: Path, query: str, *, project: str | None = None, kind: str | None = None, status: str | None = None, limit: int = 40) -> dict:
    """Units that cover most of the query's words, best first. `kind` narrows to one unit kind, `status` to one document status."""
    index = links.index_for(root, project)
    rows = [row for row in passages_for(index) if (not kind or row['kind'] == kind) and (not status or row['status'] == status)]
    limit = max(1, min(int(limit), 200))
    ranked = ranking.rank(fold(query or ''), [(row['key'], row.setdefault('folded', [(fold(text), weight) for text, weight in row['fields']])) for row in rows], limit=limit)   # hojd finds höjd (R2-F38)
    wanted = ' '.join(str(query or '').split()).casefold()
    if wanted:   # an id or an anchor typed as it is written comes first: TP-001, R-2.1 (R2-F15)
        exact, seen_docs = [], set()
        for row in rows:
            doc_id = str(index.docs[row['path']].get('id') or '').casefold()
            if str(row['anchor']).casefold() == wanted or (wanted in {doc_id, str(row['doc']).casefold()} and row['path'] not in seen_docs):
                exact.append((row['key'], 99.0))
                seen_docs.add(row['path'])
        known = {key for key, _ in exact}
        ranked = (exact + [hit for hit in ranked if hit[0] not in known])[:limit]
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

"""What happened to the helper's answers, on this computer, and the digest of it for whoever improves the helper.

The page sends one small event per thing that happens to an answer (`record`):
  shown        an answer was put on screen (its kind, confidence and the records it rests on)
  helped       the person pressed Helped;                  didnt_help    Didn't help (or saved it as a question)
  rephrased    the person asked again within half a minute (a silent "that was not it")
  ran          the person pressed the button the answer named within two minutes: the best sign it helped, with no click needed
  guide_done   a "Do it with me" list was finished;        show          "Show me" was pressed
Each event carries the answer's id (made by the page), the title and the record ids: never the person's model, files or what they typed elsewhere. The
question itself is kept only when "Record errors to improve MT Studio" is on (the page sends it then, and only then). Events stay in
<library>/../output/help/turns.jsonl; nothing is sent anywhere.

`digest` reads them back: how often answers were followed, what was asked and not answered, which answers did not help, which records answer most.
`python tools/help_digest.py` prints it; GET /api/help/digest returns it.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

EVENTS = ('shown', 'helped', 'didnt_help', 'rephrased', 'ran', 'guide_done', 'show')
KEEP = 20000   # events kept: the oldest are dropped past this


def path(root: Path) -> Path:
    return Path(root).resolve().parent / 'output' / 'help' / 'turns.jsonl'


def record(root: Path, payload: dict) -> dict:
    """Keep one event. Only the fields named here are kept, cut to size, so a page cannot store anything else."""
    event = str(payload.get('event') or '')
    if event not in EVENTS:
        raise ValueError(f'Not a helper event: {event!r}.')
    row = {'at': round(time.time(), 1), 'event': event, 'id': str(payload.get('id') or '')[:40],
           'kind': str(payload.get('kind') or '')[:20], 'confidence': str(payload.get('confidence') or '')[:10],
           'title': str(payload.get('title') or '')[:120], 'sources': [str(ref)[:120] for ref in (payload.get('sources') or [])][:4],
           'by_agent': bool(payload.get('by_agent'))}
    question = str(payload.get('question') or '').strip()
    if question:   # the page sends it only when the person agreed to recording
        row['question'] = ' '.join(question.split())[:300]
    target = path(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    _trim(target)
    return {'kept': True}


def _trim(target: Path) -> None:
    try:
        if target.stat().st_size < 4_000_000:
            return
        lines = target.read_text(encoding='utf-8').splitlines()[-KEEP:]
        target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    except OSError:
        pass


def read(root: Path) -> list[dict]:
    rows = []
    try:
        for line in path(root).read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        pass
    return rows


def _key(question: str) -> str:
    """Questions that say the same thing in other order or case fall together."""
    words = sorted(set(re.findall(r'[a-z0-9]+', question.lower())) - {'how', 'do', 'i', 'a', 'an', 'the', 'to', 'is', 'my', 'in', 'of', 'what', 'where', 'can', 'you'})
    return ' '.join(words)


def digest(root: Path, top: int = 15) -> dict:
    """The improver's view of the helper's answers."""
    rows = read(root)
    by_id = defaultdict(list)
    for row in rows:
        by_id[row['id']].append(row)
    answered = [events for events in by_id.values() if any(e['event'] == 'shown' and e['kind'] == 'answer' for e in events)]
    gaps = [events for events in by_id.values() if any(e['event'] == 'shown' and e['kind'] == 'gap' for e in events)]
    def has(events, name):
        return any(e['event'] == name for e in events)
    shown = lambda events: next(e for e in events if e['event'] == 'shown')
    followed = [events for events in answered if has(events, 'ran') or has(events, 'guide_done') or has(events, 'helped')]
    unhelpful = [events for events in answered if has(events, 'didnt_help') or has(events, 'rephrased')]
    unanswered = Counter(_key(shown(events).get('question', '')) for events in gaps if shown(events).get('question'))
    sources = Counter(ref for events in answered for ref in shown(events).get('sources', []))
    return {
        'answers': len(answered), 'gaps': len(gaps),
        'followed': len(followed), 'followed_share': round(len(followed) / len(answered), 2) if answered else 0.0,
        'ran_the_command': sum(1 for events in answered if has(events, 'ran')),
        'did_not_help': len(unhelpful),
        'by_the_step_loop': sum(1 for events in answered if shown(events).get('by_agent')),
        'unanswered_questions': [{'question': key, 'times': count} for key, count in unanswered.most_common(top) if key],
        'answers_that_did_not_help': [{'title': shown(events).get('title'), 'question': shown(events).get('question', ''), 'sources': shown(events).get('sources', [])}
                                      for events in unhelpful][:top],
        'records_answering_most': [{'ref': ref, 'times': count} for ref, count in sources.most_common(top)],
        'note': 'Questions appear only for answers given while "Record errors to improve MT Studio" was on.',
    }

"""The helper's "Do it with me": a ribbon button's own record turned into a checklist the page ticks off as the person works.

The record of a ribbon button says where it is and, in its summary, what to do with it ("Click the solid, then the faces to remove as openings (none
clicked opens the top), type the wall thickness. You get the part hollowed to that wall."). The checklist is:
  1. press the button (shown in the ribbon);                      the page ticks it when the ribbon runs that button (mt-ribbon-run)
  2..n. the clicks and values the summary names, in its order;    ticked by the person, or with the last step
  n+1. OK, to add the feature;                                    ticked when a feature is added (mt-feature-added)
Nothing is invented: the middle steps are the summary's own clauses. A summary with no step in it gives a checklist of the button and OK alone.
"""
from __future__ import annotations

import re

STEP_VERBS = ('click', 'pick', 'type', 'choose', 'select', 'set', 'drag', 'enter', 'draw', 'press', 'give', 'turn on', 'turn off', 'tick', 'open', 'move')


def steps_of(summary: str) -> list[str]:
    """The clauses of a record's summary that tell the person to do something, in order ("Click the solid", "then the faces to remove…", "type the wall")."""
    text = re.split(r'\.\s+(?:You get|It |This |The result|Use it)', summary.strip(), maxsplit=1)[0]   # what you get is not a step
    text = re.sub(r'\([^)]*\)', '', text)   # asides in brackets stay in the summary, not in a step
    parts = re.split(r',\s*(?:then\s+)?|;\s*|\.\s+|\s+then\s+|:\s+', text)
    out = []
    for part in parts:
        part = ' '.join(part.split()).strip(' .,')
        if not part:
            continue
        lower = part.lower()
        if lower.startswith(STEP_VERBS) or (out and lower.startswith(('the ', 'a ', 'an '))):   # "then the faces to remove": the click goes on
            out.append(part[0].upper() + part[1:] if lower.startswith(STEP_VERBS) else 'Click ' + part)
    return out[:6]


def guide(row: dict, show: dict) -> dict | None:
    """The checklist for a ribbon button's record, or None (not a ribbon button, or a planned one)."""
    if row.get('kind') != 'ribbon' or str(row.get('status') or 'built') != 'built':
        return None
    from mtstudio.studio import feature_registry
    where = feature_registry.where(row)
    detail = row.get('detail') or {}
    inserts = bool(detail.get('class')) if isinstance(detail, dict) else False   # a feature button opens a panel; OK adds the feature
    steps = [{'text': f'Press {row["name"]} ({where})', 'done_when': {'event': 'mt-ribbon-run', 'label': row['name']}, 'show': show}]
    steps += [{'text': text} for text in steps_of(row.get('summary') or '')]
    if inserts:
        steps.append({'text': 'Press OK to add it', 'done_when': {'event': 'mt-feature-added'}})
    return {'title': f'Do it with me: {row["name"]}', 'steps': steps}

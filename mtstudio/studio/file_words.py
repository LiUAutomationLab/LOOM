"""The words the New file starters leave in a file, kept true (hand-built assembly, 2026-12-13).

  * The summary (GAP-010): a finished part still said "A new part: one point at the origin". While the summary is the Studio's own (the starter's, or
    the one written here), each edit writes it again from what the file holds: "Base plate: made with extrude and hole at points." or "Shaft stand: an
    assembly of base plate, shaft and flanged bush." A summary somebody typed is never changed.
  * The hints (GAP-012): "Sizes you can change, such as: ..." goes once its block has content of its own.
  * The name of a part's result (GAP-011, GAP-040, GAP-068): `body`, not the step that made it first. Mates and assemblies read that name, and the
    step that gives it changes with every feature added."""
from __future__ import annotations

import json
import re

from mtstudio.language.mt_source_document import mask, sections

STARTERS = ('A new part: one point at the origin. Sketch on a plane, then extrude, cut, fillet.',
            'A new assembly: bring in the parts, ground one, connect the rest.')
SUMMARY = re.compile(r'\bsummary\s+("(?:[^"\\]|\\.)*")')
# the starters' comments, by the block each stands above or in; matched by how they begin, so a starter's later wording still goes
HINTS = {'descriptor': ('// What this file is: a part others', '// What this file is: an assembly others'),
         'naturalLanguage': ('// What the part is and what it is for', '// What the assembly is and what it is for'),
         'methodSignature': ('// What this part gives to others', '// Every part in the assembly, one output each', '// inserts this one gets them together, as its'),
         'configuration': ('// Sizes you can change, such as', '// Values you can change, such as'),
         'algorithm': ('// How it is built, from top to bottom', '// How it goes together: the parts')}
QUIET = re.compile(r'^Geometry\.(?:Points|Planes|Sketches|Curves|Profiles|Construction)\.|^Collections\.')
MOST = 5


def words(name: str) -> str:
    """BasePlate -> base plate."""
    text = re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|_', ' ', str(name)).strip()
    return ' '.join(word if word.isupper() and len(word) > 1 else word.lower() for word in text.split())


def _joined(items: list[str]) -> str:
    items = items if len(items) <= MOST else [*items[:MOST - 1], 'more']
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ' and ' + items[-1]


def _role(source: str) -> str:
    from mtstudio.studio.studio_document import _read_block
    try:
        return (_read_block(source, 'descriptor').get('role') or '').strip()
    except ValueError:
        return ''


def _steps(source: str) -> list[dict]:
    from mtstudio.studio.studio_commands import list_modules
    return [row for row in list_modules(source) if row.get('class') and not row.get('suppressed')]


def summary_for(source: str) -> str | None:
    """What the file holds in one line, or None while there is nothing to say."""
    role, title = _role(source), re.search(r'\bMT\s+([A-Za-z_]\w*)', mask(source))
    if role not in ('Part', 'Assembly') or not title:
        return None
    short = lambda row: words(re.sub(r'\.Variant_[0-9a-f]+$', '', row['class']).split('<')[0].rsplit('.', 1)[-1])
    if role == 'Part':
        rows, how = [row for row in _steps(source) if not QUIET.match(row['class'])], 'made with'
    else:
        from mtstudio.studio.assembly_mates import is_component
        rows, how = [row for row in _steps(source) if is_component(row)], 'an assembly of'
        if any(str(row['class']).endswith('.Component') for row in rows):   # a Component step is named by its step, not by its class: "an assembly of
            short = lambda row: words(str(row.get('bindings', {}).get('name') or row['name']).strip('"'))   # component" said nothing (2026-12-22)
    found = list(dict.fromkeys(short(row) for row in rows))
    name = words(title[1])
    return f'{name[:1].upper()}{name[1:]}: {how} {_joined(found)}.' if found else None


def _summary(source: str):
    """(the text, where its string is), or None."""
    block = next((row for row in sections(source) if row['name'] == 'naturalLanguage'), None)
    found = SUMMARY.search(source, block['open'], block['end']) if block else None
    try:
        return (json.loads(found[1]), found.span(1)) if found else None
    except ValueError:
        return None


def _summary_kept_true(before: str, after: str) -> str:
    old, now = _summary(before), _summary(after)
    if not old or not now or old[0] != now[0] or (old[0] not in STARTERS and old[0] != summary_for(before)):
        return after
    wanted = summary_for(after) or (STARTERS[0 if _role(after) == 'Part' else 1])
    return after if wanted == now[0] else after[:now[1][0]] + json.dumps(wanted, ensure_ascii=False) + after[now[1][1]:]


def _without_hints(source: str) -> str:
    # the starter's own point at the origin is not content yet
    built = any(row['class'] != 'Geometry.Points.PointXYZ' or row['name'] != 'origin' for row in _steps(source))
    filled = {row['name']: bool(row['body'].strip()) if row['name'] == 'configuration' else built for row in sections(source)}
    gone = tuple(hint for name, hints in HINTS.items() if filled.get(name) for hint in hints)
    if not gone:
        return source
    lines, text = source.split('\n'), '\n'.join
    return text(line for line in lines if not line.strip().startswith(gone))


def kept_true(before: str, after: str) -> str:
    """`after` (an edit's result, made from `before`) with its starter words brought up to date. A file they cannot be read in is left as it is."""
    if before == after:
        return after
    try:
        return _without_hints(_summary_kept_true(before, after))
    except ValueError:
        return after


def result_name(source: str, name: str, kind: str) -> str:
    """The name a step's shown result gets in the outputs: in a file said to be a Part, what it is (body, surface, bodies); elsewhere the step's name,
    which in an assembly is the part's."""
    if _role(source) != 'Part':
        return name
    return {'Solid': 'body', 'List<Solid>': 'bodies', 'Surface': 'surface'}.get(kind, name)

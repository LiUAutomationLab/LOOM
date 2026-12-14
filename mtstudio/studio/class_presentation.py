"""How a class shows in the Studio's Browser, worked out from what the class itself declares, for every class: the Standard Library's,
a project's own library classes and a plugin's.

Three layers (decided 2026-12-06 after a review of all 451 classes):
1. Worked out here from the class's signature and its knowledge file (Hole.mt -> Hole.knowledge, mtstudio/harness/class_facts.py):
   - section: a single Point or Plane output is reference geometry; everything else is a feature (components and mates below);
   - step: no geometric output at all (a cursor, a port, a number) makes nothing to see;
   - kind (the colour): from the outputs (points and grids lay things out, profiles and curves are sketch geometry) and, for a solid,
     from the knowledge file's `effects` (volume down: a cut; up: added) and `returns` (new: added; changed: a modification);
   - part (a component of an assembly): a User Library class that makes its own solid and takes none.
2. Declared only where 1 gets it wrong, in the class's knowledge file:  `shows { kind pattern; section component; label "Extrude"; }`.
3. How each kind and section is drawn (icons, colours) stays in the app (ui/src/classPresentation.js).

The app gets the result in the catalogue (module.catalog) and on each module of a class the catalogue does not hold (module.list).
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.harness import class_facts

KINDS = ('material', 'output', 'reference', 'sketch', 'cut', 'layout', 'pattern', 'modify', 'add', 'other')
SECTIONS = ('reference', 'feature', 'component', 'mate')
SOLID = re.compile(r'^(List<)?Solid>?$')
GEOMETRY = re.compile(r'Solid|Surface|Curve|Profile|Point|Plane|Mesh|Line|Shape|Wire|Sketch|Body|Assembly|Group|Frame|Polygon|Spline|Arc|Circle')
SKETCHY = re.compile(r'Profile|Curve|Sketch|Surface|Line|Wire|Polygon|Spline|Arc|Circle|Mesh|Shape')
SHOWS = re.compile(r'\bshows\s*\{((?:[^{}"]|"(?:[^"\\]|\\.)*")*)\}')
SHOWS_FIELD = re.compile(r'\b(kind|section|label|step|part|why)\s+("(?:[^"\\]|\\.)*"|[A-Za-z]+)\s*;')


def declared(knowledge: str) -> dict:
    """The `shows { ... }` exceptions of a knowledge file: {kind, section, label, step, part}; `why` says why for the reader and is not
    sent. An unknown kind or section is refused loudly."""
    body = class_facts.block(knowledge) or ''
    found = SHOWS.search(body)
    out: dict = {}
    for key, value in SHOWS_FIELD.findall(found.group(1)) if found else []:
        if key == 'why':
            continue
        value = value[1:-1].replace('\\"', '"') if value.startswith('"') else value
        if key == 'kind' and value not in KINDS or key == 'section' and value not in SECTIONS:
            raise ValueError(f'shows {key} {value}: not one of {KINDS if key == "kind" else SECTIONS}')
        out[key] = value in ('true', 'yes') if key in ('step', 'part') else value
    return out


def _types(rows) -> list[str]:
    return [str(row.get('type') or '') for row in rows or []]


MATERIAL_INPUT = re.compile(r'^(material|appearance|colou?r|property|decal|image|canvas|plasticRule)s?$', re.I)


def derive(method: dict, knowledge: str = '') -> dict:
    """What the class's own declarations say about how it shows (layer 1), before its `shows` exceptions."""
    outs = _types(method.get('outputs'))
    signature = method.get('method_signature') or {}
    inputs = [*(signature.get('geometry_inputs') or []), *(method.get('parameters') or [])]
    names = {str(row.get('name')) for row in inputs}
    solid_in = [row for row in inputs if SOLID.match(str(row.get('type'))) and row.get('required', True)]   # an optional target is not "worked on"
    facts = class_facts.parse(knowledge) if knowledge else {}
    # what the class does to the volume: as its knowledge file states it, else as it did in the library's models and probes (measured)
    volume = (facts.get('effects') or {}).get('volume', '') or class_facts.measured(method.get('qualified_class', '')).get('volume', '')
    step = bool(outs) and not any(GEOMETRY.search(kind) for kind in outs)
    section = 'feature'
    if any(SOLID.match(kind) for kind in outs):
        if {'parent', 'grounded'} & names:
            section, kind = 'mate', 'modify'                     # puts a solid on another (a joint, a mate) or holds it fixed
        elif 'operation' in names:
            kind = 'add'                                         # join by default (an extrude that can also cut)
        elif solid_in and 'count' in names and any(kind.startswith('List<') for kind in outs):
            kind = 'pattern'                                     # one solid in, many out
        elif solid_in and any(MATERIAL_INPUT.match(name) for name in names):
            kind = 'material'                                    # what it is made of or looks like, not its shape
        elif volume.startswith('down'):
            kind = 'cut'
        elif volume.startswith(('up', 'positive')) or (volume != 'same' and (facts.get('returns') == 'new' or not solid_in)):
            kind = 'add'
        else:
            kind = 'modify'
    elif any(re.search(r'Assembly|Group', kind) for kind in outs):
        kind = 'add'
    elif any(SKETCHY.search(kind) for kind in outs):
        kind = 'sketch'
    elif outs and outs[0] in ('Point', 'Plane'):
        section, kind = 'reference', 'reference'
    elif any(re.match(r'^List<(List<)?Point>>?$', kind) or kind in ('Port', 'Cursor') for kind in outs):
        kind = 'layout'
    else:
        kind = 'other'
    user = str(method.get('source_path', '')).startswith('User Library/')
    part = user and any(SOLID.match(kind) for kind in outs) and not solid_in
    return {'section': section, 'kind': kind, 'step': step, 'part': part}


def presentation(method: dict, root: Path | str) -> dict:
    """Layer 1 with the class's declared exceptions on top: {section, kind, step, part, label?}."""
    path = method.get('source_path')
    knowledge = class_facts.companion_text(Path(root) / path) if path else ''
    return {**derive(method, knowledge), **declared(knowledge)}

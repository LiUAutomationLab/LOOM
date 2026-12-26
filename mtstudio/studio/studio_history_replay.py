"""Feature-by-feature history replay (SC159): the model as it was right after one feature.

`history_upto` takes the draft source and a feature (module) name and returns a copy of the source that builds only that feature and the
ones before it: every later module is left out, the model outputs that read them go too, and the newest result of each chain built so far
(a module nothing kept reads: the solid after the last feature on it, a sketch not yet used) becomes a model output, so the 3D view shows
the model exactly as it stood at that point. The copy is for the view only; the draft and the file are never changed.
"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask, sections

# The results the 3D view can draw, in the order a module's outputs are tried.
SHOWN_TYPES = ('Solid', 'List<Solid>', 'Surface', 'List<Surface>', 'Profile', 'List<Profile>', 'Curve', 'List<Curve>')
NOT_FEATURES = re.compile(r'^Geometry\.(Points|Planes)\.')
RESTS_ON = re.compile(r'^Geometry\.(Points|Planes|Sketches)\.')
OUTPUT_NAME = re.compile(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)')
OUTPUT_STATEMENT = re.compile(r'\boutput\b[^;]*;')
# An output that reads a variable of the algorithm, not a module's port: `output List<Solid> white source steps.white;` (a list the
# pieces are appended to, as ChessSet does); a `let` that makes such a variable; a `for each` whose modules are made once per round.
OUTPUT_VARIABLE = re.compile(r'\boutput\s+[\w<>, ]+?\s+\w+\s+source\s+(?:steps|algorithm)\.(\w+)\s*;')
LET = re.compile(r'\s*let\s+[\w<>, ]+?\s+(\w+)\s*=')
LOOP = re.compile(r'\bfor\s+each\b[^{;]*\{')


def replay_features(source: str) -> list[dict]:
    """The features of the History strip, in build order: the modules of the algorithm that are not suppressed, points and planes left out."""
    from mtstudio.studio.studio_commands import list_modules
    return [row for row in list_modules(source) if not row['suppressed'] and not NOT_FEATURES.match(row['class'] or '')]


def history_upto(root: Path, source: str, params: dict) -> dict:
    from mtstudio.studio.studio_commands import OUTPUT_LINE, _algorithm, _apply, _line_cut, _method, _ranges, _references, _rows, _shown_port, list_modules
    name = str(params.get('name') or '')
    order = [row['name'] for row in list_modules(source) if not row['suppressed']]
    if name not in order:
        raise ValueError(f"No feature named '{name}' to roll the history to")
    features = [row['name'] for row in replay_features(source)]
    kept_names, later = order[:order.index(name) + 1], set(order[order.index(name) + 1:])
    rows = _rows(source)
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        raise ValueError('The model has no outputs section to show results through')
    masked = mask(source)
    found = list(OUTPUT_LINE.finditer(masked, section['open'], section['end']))
    dropped = [m for m in found if m.group(4) in later]
    edits = [(*_line_cut(source, start, end), '') for module in later for start, end in _ranges(source, rows[module])]
    edits += [(*_line_cut(source, m.start(), m.end()), '') for m in dropped]
    # A statement of its own that reads a later module goes with it: `append blackPawn8.solid to black;` would otherwise read a module the
    # copy no longer has (2026-12-07: every roll-back preview of ChessSet failed). Cut whole, from the end of the statement before.
    algorithm, cuts = _algorithm(source), set()
    # a module inside a `for each` is made once per round, so it cannot be one output; its pieces show through the list they are appended to
    loops = []
    for m in LOOP.finditer(masked, algorithm['open'], algorithm['end']):
        depth, at = 0, m.end() - 1
        for at in range(m.end() - 1, algorithm['end']):
            depth += {'{': 1, '}': -1}.get(masked[at], 0)
            if depth == 0:
                break
        loops.append((m.start(), at))
    whole = set()
    for module in later:
        for start, end in _references(source, module, rows).get('(other statement)', []):
            # `for each item in armrest.parts { append item to bodies; }`: a loop over a later module goes whole, its closing bracket too.
            # Cut at the first `;` it left the bracket behind, the copy could not be read and the 3D view stayed as it was (2026-12-24).
            loop = next(((first, last + 1) for first, last in loops if first <= start < masked.index('{', first)), None)
            if loop:
                whole.add(loop)
                continue
            begin = max(masked.rfind(';', algorithm['open'], start), masked.rfind('{', algorithm['open'], start)) + 1
            while begin < start and masked[begin].isspace():
                begin += 1
            stop = masked.find(';', end)
            if stop != -1:
                cuts.add((begin, stop + 1))
    # a `let` cut that way (`let List<Solid> boardParts = [board.solid];`) takes its variable with it: the outputs and the appends that read it go too
    gone = {m.group(1) for begin, stop in cuts for m in [LET.match(masked, begin)] if m}
    for variable in gone:
        for m in re.finditer(r'(?<![\w.])append\b[^;]*\bto\s+' + re.escape(variable) + r'\s*;', masked[:algorithm['end']]):
            if m.start() > algorithm['open']:
                cuts.add((m.start(), m.end()))
    edits += [(*_line_cut(source, begin, stop), '') for begin, stop in sorted(cuts)]
    outer = [span for span in whole if not any(other != span and other[0] <= span[0] and span[1] <= other[1] for other in whole)]
    edits = [edit for edit in edits if not any(first <= edit[0] and edit[1] <= last for first, last in (_line_cut(source, *span) for span in outer))]
    edits += [(*_line_cut(source, *span), '') for span in sorted(outer)]
    # outputs that read a variable (a list the kept pieces were appended to) still show those pieces
    listed = list(OUTPUT_VARIABLE.finditer(masked, section['open'], section['end']))
    edits += [(*_line_cut(source, m.start(), m.end()), '') for m in listed if m.group(1) in gone]
    variables = {m.group(1) for m in listed} - set(rows) - gone
    exposed = {m.group(4) for m in found if m.group(4) not in later}
    taken = {m.group(1) for m in OUTPUT_NAME.finditer(masked[section['open']:section['end']])}
    lines, shown = [], []
    for module in kept_names:
        row = rows.get(module)
        if not row or NOT_FEATURES.match(row['class']) or module in exposed:
            continue
        if any(start <= row['span'][0] < end for start, end in loops):
            continue
        # a kept module reads it: its result is part of that one. A plane or point on it (a sketch's face plane) and a sketch that reads it
        # (Face edges, Include) only rest on it: the body is still the newest result (sketch pass 7: editing the sketch on the top face
        # showed 0 bodies and no face outline, as the face plane read extrude1)
        if any(key not in later and key != '(model output)' and not RESTS_ON.match((rows.get(key) or {}).get('class') or '')
               for key in _references(source, module, rows)):
            continue
        try:
            method = _method(root, row['class'])
        except ValueError:
            continue
        outputs = [o for o in method.get('outputs', []) if not o.get('generated')]
        port = _shown_port(method) or next((o for kind in SHOWN_TYPES for o in outputs if o['type'] == kind), None)   # a sub-assembly: its `parts` (HA-07)
        if not port:
            continue
        label, count = module, 2
        while label in taken:
            label, count = f'{module}{count}', count + 1
        taken.add(label)
        lines.append(f"output {port['type']} {label} source steps.{module}.{port['name']};")
        shown.append(module)
    if not exposed and not lines and not variables:
        raise ValueError(f"Nothing to show in 3D yet at '{name}'")
    if lines:
        statements = [m for m in OUTPUT_STATEMENT.finditer(masked, section['open'], section['end'])
                      if not any(m.start() <= o.start() < m.end() for o in dropped + [v for v in listed if v.group(1) in gone])]
        if statements:
            last = statements[-1]
            indent = source[source.rfind('\n', 0, last.start()) + 1:last.start()]
            indent = indent if not indent.strip() else '    '      # an output that shares its line with other text
            from mtstudio.studio.studio_commands import past_comment
            at = past_comment(source, last.end())
            edits.append((at, at, ''.join('\n' + indent + line for line in lines)))
        else:                                          # every output read a later module: the new ones go just before the signature closes
            close = section['end'] - 1
            edits.append((close, close, ''.join('\n    ' + line for line in lines) + '\n  '))
    changed = _apply(source, edits)
    return {'replay_source': changed, 'feature': name, 'index': features.index(name) + 1 if name in features else None, 'count': len(features),
            'features': features, 'shown': sorted(exposed | set(shown))}

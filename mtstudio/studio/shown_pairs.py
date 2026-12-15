"""Classes that give back the parts they work on, each in an output of its own (audit TR-102 and TR-047, 2026-12-13).

A branch cuts its header and a tab and slot changes both of its parts. The result of each comes out of a port of its own, so inserting one has to show it in
the place of the part it was made from; with one output this happens by itself (studio_commands._retarget_output). Deleting it puts the part back.
"""
from __future__ import annotations

import re

from mtstudio.language.mt_source_document import mask, sections

# class -> {output port: the input whose place it takes}
PAIRS = {
    'Geometry.Pipes.PipeBranch': {'header': 'header'},
    'Geometry.Pipes.PipeTee': {'header': 'header'},
    'Geometry.Pipes.FlangeJoint': {'header': 'header'}, 'Geometry.Pipes.PipeValve': {'header': 'header'}, 'Geometry.Pipes.PipeInline': {'header': 'header'},
    'Geometry.Hardware.KeyJoint': {'shaft': 'shaft', 'hub': 'hub'}, 'Geometry.Hardware.SplineJoint': {'shaft': 'shaft', 'hub': 'hub'}, 'Geometry.Hardware.RingGroove': {'solid': 'solid'}, 'Geometry.Hardware.ORingGroove': {'solid': 'solid'},
    'Geometry.Weldments.GrooveWeld': {'plate': 'solid', 'otherPlate': 'other'}, 'Geometry.Weldments.PlugWeld': {'plate': 'solid'},      # cut takes the groove out of them
    'Geometry.SheetMetal.ClinchFasteners': {'solid': 'solid'}, 'Geometry.Hardware.Rivets': {'sheets': 'joined'},
    **{f'Geometry.Weldments.{name}Strength': {'joint': 'joint'} for name in ('Weld', 'Bolt', 'Rivet', 'Bond', 'Point')},      # a check gives the joint back as it was
    'Geometry.SheetMetal.SheetCorner': {'first': 'solid', 'second': 'other'},
    'Geometry.Weldments.EndPlateJoint': {'member': 'member', 'support': 'support'}, 'Geometry.Weldments.ClipAngleJoint': {'member': 'member', 'support': 'support'},
    'Geometry.Weldments.SpliceJoint': {'member': 'member', 'other': 'other'},
    # the two halves of a case, and the mould half a side core comes out of (audit TR-132, TR-136, TR-142)
    'Geometry.Operations.LipGroovePair': {'lip': 'lipPart', 'groove': 'groovePart'}, 'Geometry.Operations.BossPair': {'thread': 'threadPart', 'head': 'headPart'},
    'Geometry.Operations.SideCore': {'half': 'half'}, 'Geometry.Operations.MouldLifter': {'half': 'half'}, 'Geometry.Operations.AnglePin': {'half': 'half', 'other': 'other', 'slider': 'slider'},
    'Geometry.SheetMetal.TabAndSlot': {'tabPart': 'tabPart', 'slotPart': 'slotPart'},
}
# class -> (the output that takes the member's place, the output drawn beside it, the switch that keeps it a body of its own): audit TR-011
BESIDE = {'Geometry.Weldments.EndCap': ('solid', 'plate', 'separate'), 'Geometry.Weldments.BasePlate': ('solid', 'plate', 'separate')}
# class -> the outputs that are all drawn when it is put in: no one of them is the result (audit TR-122, TR-142)
TOGETHER = {'Geometry.Cables.Harness': ('bundles', 'wireEnds'), 'Geometry.Operations.ShutOffMould': ('core', 'cavity'), 'Geometry.Operations.CoreCavity': ('core', 'cavity'),
            'Geometry.Operations.PlyDrape': ('solid', 'net')}
# class -> (the switch, the input that becomes part of the result while it is on): an edge flange joined to the sheet it reaches (audit TR-049)
MERGED = {'Geometry.SheetMetal.EdgeFlange': ('merge', 'upToSolid')}
OUTPUT = r'(output\s+)([\w<>]+)(\s+\w+\s+source\s+(?:steps|algorithm)\.)({})(\s*;)'
REFERENCE = r'[A-Za-z_]\w*\.[A-Za-z_]\w*'
PIPES = {'Geometry.Pipes.PipeRun': 'solid', 'Geometry.Pipes.PipeFittings': 'pieces'}
ON_ROUTE = ('PipeBranch', 'FlangeJoint', 'PipeValve', 'PipeInline')      # they stand at a distance along a route, so the pipe they cut is the one laid on it
OWN = ('solid', 'parts')      # what such a class makes itself


def main_result(method):
    """The output of a class of BESIDE that stands for the member it was given, or None for any other class."""
    port = (BESIDE.get(method.get('qualified_class')) or (None,))[0]
    return next((row for row in method.get('outputs', []) if row['name'] == port), None)


def together(method):
    """The outputs of a class of TOGETHER, in order; none for any other class."""
    rows = {row['name']: row for row in method.get('outputs', [])}
    return [rows[port] for port in TOGETHER.get(method.get('qualified_class'), ()) if port in rows]


def show_beside(source, name):
    """The source with the second body of module `name` (the plate of an end cap) shown when its switch is on and it is drawn itself, and not shown otherwise."""
    from mtstudio.studio.studio_commands import _line_cut, _rows
    row = _rows(source).get(name)
    if row is not None and row['class'] in MERGED:
        return _merged(source, name, row)
    if row is None or row['class'] not in BESIDE:
        return source
    main, port, switch = BESIDE[row['class']]
    span = row['binding_spans'].get(switch)
    wanted = bool(span) and source[slice(*span)].strip().lower() != 'false' and bool(re.search(rf'\b{re.escape(name)}\.{main}\b', mask(source)))
    shown = _outputs(source, f'{name}.{port}')
    if not wanted:
        for found in shown:
            start, end = _line_cut(source, found.start(), found.end())
            source = source[:start] + source[end:]
        return source
    if shown:
        return source
    signature = next(part for part in sections(source) if part['name'] == 'methodSignature')
    lines = [found for found in re.finditer(r'\boutput\b[^;]*;', mask(source)[:signature['end']]) if found.start() > signature['open']]
    if not lines:
        return source
    from mtstudio.studio.studio_commands import past_comment
    taken = set(re.findall(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)', mask(source)[:signature['end']]))
    label = next(text for text in (f'{name}_{port}', *(f'{name}_{port}_{k}' for k in range(2, 99))) if text not in taken)
    indent = re.match(r'\s*', source[source.rfind('\n', 0, lines[-1].start()) + 1:lines[-1].start()]).group(0)
    end = past_comment(source, lines[-1].end())
    return source[:end] + f'\n{indent}output Solid {label} source steps.{name}.{port};' + source[end:]


def _merged(source, name, row):
    """The source with the part a module has joined to its own not drawn beside it while the switch is on, and drawn again once it is off."""
    from mtstudio.studio.studio_commands import _line_cut, _rows
    switch, port = MERGED[row['class']]
    read = lambda key: source[slice(*row['binding_spans'][key])].strip() if key in row['binding_spans'] else ''
    other = read(port)
    if not re.fullmatch(REFERENCE, other) or not read(switch):
        return source
    shown = _outputs(source, other)
    if read(switch).lower() != 'false':
        for found in shown:
            start, end = _line_cut(source, found.start(), found.end())
            source = source[:start] + source[end:]
        return source
    uses = re.compile(r'(?<![\w.])' + re.escape(other) + r'(?!\w)')
    if shown or any(uses.search(source[slice(*span)]) for key, each in _rows(source).items() if key != name for span in each['binding_spans'].values()):
        return source
    own = _outputs(source, f'{name}.solid')
    if not own:
        return source
    taken = set(re.findall(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s*(?:source\b|;)', mask(source)))
    stem = other.split('.')[0]
    label = next(text for text in (stem, *(f'{stem}_{k}' for k in range(2, 99))) if text not in taken)
    indent = re.match(r'\s*', source[source.rfind('\n', 0, own[0].start()) + 1:own[0].start()]).group(0)
    return source[:own[0].end()] + f'\n{indent}output Solid {label} source steps.{other};' + source[own[0].end():]


def own_result(method):
    """The output of such a class that is its own part (the tee), not a part it was given: what insert draws. None when there is none."""
    pairs = PAIRS.get(method.get('qualified_class'))
    own = [row for row in method.get('outputs', []) if pairs is not None and row['name'] not in pairs]
    own = [row for row in own if row['name'] in OWN] or [row for row in own if row['type'] == 'Solid'] or own      # not its length or its list of bolts, nor a lifter's stroke
    return own[0] if len(own) == 1 else None


def fill_header(source, class_name, bindings):
    """`bindings` with the pipe a new branch stands on as its header: the one pipe laid on the same route, as the branches before left it."""
    from mtstudio.studio.studio_commands import _rows
    route = re.match(r'\s*(\w+)\.', str(bindings.get('route') or ''))
    if not class_name.endswith(tuple(f'Geometry.Pipes.{name}' for name in ON_ROUTE)) or str(bindings.get('header') or '').strip() not in ('', '[]') or not route:
        return bindings
    rows = _rows(source)
    text = lambda row, port: source[slice(*row['binding_spans'][port])].strip() if port in row.get('binding_spans', {}) else ''
    laid = [(name, PIPES[row['class']]) for name, row in rows.items() if row['class'] in PIPES and re.match(r'(\w+)\.', text(row, 'route') + '.').group(1) == route.group(1)]
    if len(laid) != 1:
        return bindings
    name, port = laid[0]
    header = f'{name}.{port}' if port == 'pieces' else f'[{name}.{port}]'
    for _ in rows:
        later = next((key for key, row in rows.items() if row['class'] in PAIRS and text(row, 'header').strip('[] ') == header.strip('[] ')), None)
        if later is None:
            break
        header = f'{later}.header'
    return {**bindings, 'header': header}


def _outputs(source, reference):
    """The model outputs that show `reference` (module.port), last first."""
    signature = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if signature is None:
        return []
    return list(re.compile(OUTPUT.format(re.escape(reference))).finditer(mask(source), signature['open'], signature['end']))[::-1]


def take_over(source, name, method, bindings):
    """The source with each part module `name` was given shown as that module gives it back."""
    from mtstudio.studio.studio_commands import _line_cut
    types = {row['name']: row['type'] for row in method.get('outputs', [])}
    for port, given in (PAIRS.get(method.get('qualified_class')) or {}).items():
        references = re.findall(REFERENCE, str(bindings.get(given) or ''))
        shown = sorted((found for reference in references for found in _outputs(source, reference)), key=lambda found: found.start(), reverse=True)
        for found in shown:
            if found is shown[-1]:
                source = source[:found.start(2)] + types[port] + source[found.end(2):found.start(4)] + f'{name}.{port}' + source[found.end(4):]
            else:
                start, end = _line_cut(source, found.start(), found.end())
                source = source[:start] + source[end:]
    return source


def give_back(source, name, rewire=False):
    """The source with the parts that module `name` was given shown as they were; rewire: what read them from it reads what it was given, too."""
    from mtstudio.studio.studio_commands import _rows
    if rewire:
        from mtstudio.studio.line_route import let_go
        source = let_go(source, name)      # the pieces on a slope or a line class
    row = _rows(source).get(name)
    pairs = PAIRS.get(row['class']) if row else None
    for port, given in (pairs or {}).items():
        row = _rows(source)[name]
        if given not in row['binding_spans']:
            continue
        text = source[slice(*row['binding_spans'][given])].strip()
        single = bool(re.fullmatch(REFERENCE, text))
        references = re.findall(REFERENCE, text)
        for found in _outputs(source, f'{name}.{port}'):
            kind = 'List<Solid>' if single and port == 'header' else 'Solid'
            label = found.group(3)
            lines = [f'output {kind}{label}{references[0]};'] if references else []
            stem = label.split()[0]
            lines += [f'output {kind}{label.replace(stem, f"{stem}_{k}", 1)}{reference};' for k, reference in enumerate(references[1:], 2)]
            indent = re.match(r'\s*', source[source.rfind('\n', 0, found.start()) + 1:found.start()]).group(0)
            source = source[:found.start()] + ('\n' + indent).join(lines) + source[found.end():]
        if rewire:
            reads = re.compile(r'(?<![\w.])' + re.escape(f'{name}.{port}') + r'(?!\w)')
            spans = sorted((span for key, other in _rows(source).items() if key != name for span in other['binding_spans'].values() if reads.search(source[slice(*span)])), reverse=True)
            for start, end in spans:
                source = source[:start] + reads.sub(lambda _: text, source[start:end]) + source[end:]
    return source

"""Read and patch MT diagram positions without replacing other annotations."""
from __future__ import annotations

import json
import math
import re

from mtstudio.language.mt_source_document import mask, sections, statements, replace_section

NUMBER = r'-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
PLACE = re.compile(r'\bplace\s+("(?:\\.|[^"\\])*"|[A-Za-z_]\w*(?:\.\w+)*)\s+x\s+(' + NUMBER + r')\s+y\s+(' + NUMBER + r')\s*;')


def _diagram(source):
    annotation = next((row['body'] for row in sections(source) if row['name'] == 'annotation'), '')
    diagram = next((row for row in statements(annotation) if mask(row).strip().startswith('diagram ')), '')
    return annotation, diagram


def diagram_positions(source: str) -> dict:
    _, diagram = _diagram(source)
    clean = mask(diagram)
    result = {}
    for match in PLACE.finditer(diagram):
        if clean[match.start():match.start() + 5] != 'place':
            continue
        key = json.loads(match[1]) if match[1].startswith('"') else match[1]
        result[key] = {'x': float(match[2]), 'y': float(match[3])}
    return result


def patch_diagram(source: str, positions: dict) -> str:
    if not isinstance(positions, dict) or len(positions) > 10000:
        raise ValueError('Diagram positions must be a bounded node-position map')
    for key, value in positions.items():
        if not isinstance(key, str) or not key or len(key) > 1000 or not isinstance(value, dict):
            raise ValueError('Each diagram position needs a valid node identifier')
        if any(type(value.get(axis)) not in {int, float} or not math.isfinite(value[axis]) for axis in ('x', 'y')):
            raise ValueError('Diagram coordinates must be finite numbers')
    annotation, diagram = _diagram(source)
    current = diagram_positions(source)
    if all(current.get(key) == value for key, value in positions.items()):
        return source
    pending = dict(positions)
    if diagram:
        clean = mask(diagram)
        def replace(match):
            if clean[match.start():match.start() + 5] != 'place': return match[0]
            key = json.loads(match[1]) if match[1].startswith('"') else match[1]
            value = pending.pop(key, None)
            if value is None: return match[0]
            return f'place {match[1]} x {value["x"]} y {value["y"]};'
        updated = PLACE.sub(replace, diagram)
    else:
        updated = '\n    diagram {\n    }'
    if pending:
        additions = ''
        for key, value in sorted(pending.items()):
            token = key if re.fullmatch(r'[A-Za-z_]\w*(?:\.\w+)*', key) else json.dumps(key)
            additions += f'      place {token} x {value["x"]} y {value["y"]};\n'
        end = updated.rfind('}')
        updated = updated[:end] + '\n' + additions + '    ' + updated[end:]
    if diagram:
        annotation = annotation.replace(diagram, updated, 1)
    else:
        annotation += updated + '\n'
    return replace_section(source, 'annotation', annotation)


def workspace_positions(source: str, workspace: dict) -> dict:
    from mtstudio.language.mt_model_source import model_symbols
    aliases = {name: key for names in model_symbols(workspace['geometry'], workspace['recipe']).values() for key, name in names.items()}
    for row in workspace['recipe'].get('objects', []):
        aliases.setdefault(row.get('definition', {}).get('mt_symbol') or row.get('label', ''), row['id'])
    return {aliases.get(key, key): value for key, value in diagram_positions(source).items()}


def only_diagram_changed(before: str, after: str) -> bool:
    def model_parts(source):
        rows = sections(source)
        annotation = next((row for row in rows if row['name'] == 'annotation'), None)
        remaining = source
        if annotation:
            start,end=annotation['start'],annotation['end']
            line_start=source.rfind('\n',0,start)+1
            line_end=source.find('\n',end)
            if not source[line_start:start].strip():start=line_start
            if line_end>=0 and not source[end:line_end].strip():end=line_end+1
            remaining = source[:start] + source[end:]
        settings = [item.strip() for item in statements(annotation['body'])
                    if not mask(item).strip().startswith('diagram ')] if annotation else []
        return remaining.strip(), settings
    return model_parts(before) == model_parts(after)

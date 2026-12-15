"""A wiring harness in the parts list (gap audit 2026-12-13, TR-121): one line for the whole harness that weighs what its cable weighs, with its bill beneath it."""
from __future__ import annotations


def harness_of(mesh):
    """The name of the harness a body belongs to (a bundle, or a wire end at a connector), or None."""
    run = mesh.get('run')
    if isinstance(run, dict) and run.get('harness') and run.get('model'):
        return str(run['harness'])
    return (mesh.get('properties') or {}).get('Harness wire end')


def add_to_line(groups, meshes, index, density=None):
    """Put body `index` on the line of its harness. The line's volume is that of all its bodies and its density the one that gives the mass of the cable."""
    mesh = meshes[index]
    name = harness_of(mesh)
    key = next((key for key in groups if key[1] == 'harness' and key[0] == name), None)
    if key is None:
        key = (name, 'harness', 0.0, (), '', ('', f'Harness {name}', ''))
        groups[key] = {'quantity': 1, 'volume': 0.0, 'size': (0.0, 0.0, 0.0), 'density': None, 'parts': [], 'mass': 0.0, 'box': None}
    row, box = groups[key], list(mesh.get('bounds') or [0] * 6)
    volume = mesh.get('volume', 0.0)
    row['volume'] += volume
    row['mass'] += volume * (mesh.get('density') or density or 0.0)
    row['density'] = row['mass'] / row['volume'] if row['volume'] and row['mass'] else None
    row['box'] = box if row['box'] is None else [min(a, b) for a, b in zip(row['box'][:3], box[:3])] + [max(a, b) for a, b in zip(row['box'][3:], box[3:])]
    row['size'] = tuple(round(row['box'][k + 3] - row['box'][k], 6) for k in range(3))
    row['parts'].append(index)


def bill_rows(meshes, number, row):
    """The harness's own bill as rows of the parts list beneath its line: cable by type, connectors with no part of their own, coverings and splices. Their mass is
    in the words only, as the line above has it already."""
    model = next((meshes[k]['run']['model'] for k in row['parts'] if isinstance(meshes[k].get('run'), dict)), None)
    if model is None:
        return []
    lines, by_cable, covers = [], {}, {}
    for w in model['wires']:
        have = by_cable.setdefault(w['cable'], [0, 0.0, 0.0])
        have[0] += 1
        have[1] += w['length']
        have[2] += w['length'] * w['mass']
    for cable, (count, length, mass) in sorted(by_cable.items()):
        lines.append((count, '', f'{cable}, {length:.3f} m in all', f'Length={length:.3f} m; Mass={mass:.4f} kg'))
    for c in model['connectors']:
        if not c.get('isPart'):      # a connector with a part has a line of its own
            lines.append((1, c['part'], f"Connector {c['housing']} at {c['node']}", ''))
    for s in model['segments']:
        if s.get('covering'):
            covers[s['covering']] = covers.get(s['covering'], 0.0) + s['length']
    lines += [(1, '', f'Covering {cover}, {length:.3f} m', f'Length={length:.3f} m') for cover, length in sorted(covers.items())]
    lines += [(1, '', f"Splice at {splice['node']}", 'Wires=' + ', '.join(splice['wires'])) for splice in model.get('splices') or []]
    return [[f'{number}.{k}', model['name'], 'harness item', '', count, '', '', '', '', '', '', '', part, words, others] for k, (count, part, words, others) in enumerate(lines, 1)]

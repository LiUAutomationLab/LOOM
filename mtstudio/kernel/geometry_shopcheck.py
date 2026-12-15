"""The shop check: every check that applies to the model, in one table.

The Fabricate tabs each have a check that reads the built solids (sheet, weld, mould, hole, route and fastener checks). This runs all of them and gives one row for each that applies:
how many of its rows are ok, warnings or failures, and the first thing it found. A check that does not apply (a model with no weld beads has no weld check, a model with no polymer part has no mould check) is left out, not
counted as a pass. The detail of a check is in its own export."""
from __future__ import annotations

import csv
import io

CHECKS = (
    ('sheet', 'Sheet check', 'geometry_sheet', 'sheet_check', 'sheetcheck'),
    ('weld', 'Weld check', 'geometry_frame', 'weld_check', 'weldcheck'),
    ('mould', 'Mould check', 'geometry_moldcheck', 'mold_check', 'moldcheck'),
    ('holes', 'Hole check', 'geometry_holes', 'hole_check', 'holecheck'),
    ('routes', 'Route check', 'geometry_routecheck', 'route_check', 'routecheck'),
    ('fasteners', 'Fit check', 'geometry_fasteners_check', 'fastener_check', 'fastenercheck'),
    ('strength', 'Strength check', 'geometry_strength', 'strength_check', 'strengthcheck'),
)


def shop_check(meshes):
    """CSV: check, status, ok, warnings, failures, first, export. status is fail when any row fails, warn when any warns, else ok; first is the first failure or warning."""
    import importlib
    from mtstudio.kernel import materials
    table = materials.catalog()
    plastic = any(table.get(str(mesh.get('material') or ''), {}).get('category') == 'polymer' for mesh in meshes)   # the mould check is for plastic parts: a metal part has no draft to ask about
    rows = []
    for key, title, module, function, export in CHECKS:
        if key == 'mould' and not plastic:
            continue
        try:
            data = getattr(importlib.import_module(f'mtstudio.kernel.{module}'), function)(meshes)
        except ValueError:
            continue   # the model has nothing of that kind: the check does not apply
        counts, first = {'ok': 0, 'warn': 0, 'fail': 0}, ''
        for row in csv.DictReader(io.StringIO(data.decode('utf-8'))):
            status = str(row.get('status', '')).strip().lower()
            if status not in counts:
                continue   # a summary line such as "all ok" or "1 warnings"
            counts[status] += 1
            if status != 'ok' and not first:
                label = next(iter(row.values()), '')
                first = f"{label}: {row.get('detail', '')}".strip(': ')
        status = 'fail' if counts['fail'] else 'warn' if counts['warn'] else 'ok'
        rows.append([title, status, counts['ok'], counts['warn'], counts['fail'], first, export])
    if not rows:
        raise ValueError('None of the checks applies to this model: it has no sheet metal, welds, plastic walls, holes, pipe or cable runs, fasteners or strength checks')
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['check', 'status', 'ok', 'warnings', 'failures', 'first', 'export'])
    writer.writerows(rows)
    worst = 'fail' if any(r[1] == 'fail' for r in rows) else 'warn' if any(r[1] == 'warn' for r in rows) else 'ok'
    writer.writerow(['TOTAL', worst, sum(r[2] for r in rows), sum(r[3] for r in rows), sum(r[4] for r in rows), f'{len(rows)} checks apply', ''])
    return out.getvalue().encode('utf-8')

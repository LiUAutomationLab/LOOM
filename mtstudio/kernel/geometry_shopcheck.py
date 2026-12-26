"""The shop check: every check that applies to the model, in one table.

The Fabricate tabs each have a check that reads the built solids (sheet, weld, mould, hole, route and fastener checks). This runs all of them and gives one row for each that applies:
how many of its rows are ok, warnings or failures, and the first thing it found. A check that does not apply (a model with no weld beads has no weld check, a model with no polymer part has no mould check) is listed last as n/a with
the reason, never counted as a pass. The first row says which parts have no material. The detail of a check is in its own export."""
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
    from mtstudio.kernel.geometry_export import without_flats
    rows, idle = [], []
    parts = without_flats([mesh for mesh in meshes if 'Weld size' not in (mesh.get('properties') or {})])
    bare = [str(mesh.get('label') or mesh.get('output_port') or 'a part') for mesh in parts if not mesh.get('material')]
    rows.append(['Materials', 'warn' if bare else 'ok', len(parts) - len(bare), len(bare), 0,
                 f'{len(bare)} part(s) have no material, so mass, cost and the right checks are unknown: {", ".join(bare[:4])}' if bare else '', 'bom'])
    for key, title, module, function, export in CHECKS:
        try:
            data = getattr(importlib.import_module(f'mtstudio.kernel.{module}'), function)(meshes)
        except ValueError as reason:
            idle.append([title, 'n/a', 0, 0, 0, str(reason).split(':')[0], export])   # the model has nothing of that kind: the check does not apply, and the row says why
            continue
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
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=chr(10))
    writer.writerow(['check', 'status', 'ok', 'warnings', 'failures', 'first', 'export'])
    writer.writerows(rows)
    writer.writerows(idle)      # the checks that do not apply, last (audit PRD-025): a model with none still gets an answer
    worst = 'fail' if any(r[1] == 'fail' for r in rows) else 'warn' if any(r[1] == 'warn' for r in rows) else 'ok'
    writer.writerow(['TOTAL', worst, sum(r[2] for r in rows), sum(r[3] for r in rows), sum(r[4] for r in rows), f'{len(rows)} checks apply, {len(idle)} do not', ''])
    return out.getvalue().encode('utf-8')

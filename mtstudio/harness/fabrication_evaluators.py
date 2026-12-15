"""Fabrication as evaluators: manufacturability, bends, cost and nesting, each a wrapper over an existing Fabricate export.

Asked for by the Fabricate workspace (docs/harness/needs/fabricate.md). Every one reads the built solids of the model or draft being
measured, never the applied model, and returns the count and the text of the failing rows so an agent can see why, not only that.
They are rules of thumb and shop rates, not an analysis of strength or fit: fidelity rule or estimate, said in each note.

  sheet.manufacturability   sheetcheck rows: bend radius, flange length, hole near bend, hole size (warn or ok)
  sheet.bends               bend count, smallest bend radius against the thickness
  fabrication.cost          the cost export: material, laser, bends, welding, with the shop rates stated
  nesting.yield             sheets used and the material yield of a nest
  strength.hand_checks      joints, ladders, stairs and guard rails by hand formulas: how much of the limit is used, what fails and what misses a number

Importing this module registers them.
"""
from __future__ import annotations

import csv
import io

from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, finding, measurement, register, solid_at

SPREAD = 0.3   # the default shop rates are indicative: a stated spread, never a quote


def _rows(data: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(data.decode('utf-8'))))


def _sheet_check(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_sheet import sheet_check
    try:
        rows = [row for row in _rows(sheet_check(meshes)) if row['part'] != 'TOTAL']
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    warnings = [row for row in rows if row['status'] == 'warn']
    names = {row['check']: sum(1 for item in warnings if item['check'] == row['check']) for row in rows}
    return [measurement('sheet_warnings', len(warnings), 'count', note='; '.join(f'{row["part"]}, {row["check"]}: {row["detail"]}' for row in warnings[:4]) or 'No sheet-metal rule is broken.',
                        findings=[finding(f'{row["part"]}, {row["check"]}', row['detail'], solid_at(row['part'])) for row in warnings]),
            measurement('sheet_checks', len(rows), 'count', note='Rules of thumb for press-brake and punch work (radius, flange length, hole to bend, hole size): not a forming simulation.'),
            measurement('bend_radius_warnings', names.get('bend radius', 0), 'count'), measurement('flange_warnings', names.get('flange length', 0), 'count'),
            measurement('hole_to_bend_warnings', names.get('hole to bend', 0), 'count'), measurement('hole_size_warnings', names.get('hole size', 0), 'count')]


def _bends(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_sheet import bend_table
    try:
        rows = _rows(bend_table(meshes))
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    if not rows:
        return [measurement('bend_count', 0, 'count'), measurement('parts', 0, 'count')]
    smallest = min(float(row['inside_radius_mm']) / float(row['thickness_mm']) for row in rows)
    return [measurement('bend_count', len(rows), 'count', note='Every bend of every sheet-metal part, counted once per part (a part used twice counts once).'),
            measurement('parts', len({row['part'] for row in rows}), 'count'),
            measurement('smallest_radius_ratio', smallest, 'ratio', note='The smallest inside radius over the thickness. Below 1 risks cracking.')]


def _cost(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_export import RATES, cost_estimate
    try:
        rows = _rows(cost_estimate(meshes))
    except (ValueError, KeyError) as error:
        raise NotApplicable(str(error)) from error
    parts = [row for row in rows if row['part'] != 'TOTAL']
    if not parts:
        raise NotApplicable('The model has no bill of materials lines to price.')
    total = float(next(row for row in rows if row['part'] == 'TOTAL')['line_total'])
    note = (f'Indicative, never a quote: material {RATES["material_per_kg"]}/kg, laser {RATES["laser_per_m"]}/m, pierce {RATES["pierce"]}, bend {RATES["bend"]}, '
            f'weld {RATES["weld_per_m"]}/m (the shop defaults).')
    biggest = max(parts, key=lambda row: float(row['line_total'] or 0))
    unpriced = [row['part'] for row in parts if float(row['mass_kg'] or 0) == 0.0 and float(row['material_cost'] or 0) == 0.0]
    if unpriced:
        note += f' {len(unpriced)} line(s) have no material or mass, so their material cost is 0: {", ".join(unpriced[:4])}.'
    return [measurement('total_cost', total, 'usd', low=total * (1 - SPREAD), high=total * (1 + SPREAD), note=note),
            measurement('lines', len(parts), 'count'), measurement('bends_priced', sum(int(row['bends'] or 0) * int(row['quantity'] or 1) for row in parts), 'count'),
            measurement('laser_cost', sum(float(row['laser_cost'] or 0) for row in parts), 'usd'), measurement('weld_cost', sum(float(row['weld_cost'] or 0) for row in parts), 'usd'),
            measurement('largest_line', float(biggest['line_total'] or 0), 'usd', note=f'The most expensive line: {biggest["part"]}.')]


def _nest(context, mode):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_nest import nest_csv
    try:
        rows = _rows(nest_csv(meshes, mode))
    except ValueError as error:
        raise NotApplicable(str(error)) from error
    if not rows:
        raise NotApplicable('The model has no flat parts to nest.')
    sheets, areas = {}, {}
    for row in rows:
        sheets[row['sheet']] = float(row['sheet_used_percent'])
        size = [float(number) for number in str(row['stock']).replace(' x ', ' ').split()[:2]]   # the stock reads `width x height x thickness material`
        areas[row['sheet']] = size[0] * size[1] if len(size) == 2 else 1.0
    average = sum(sheets[key] * areas[key] for key in sheets) / sum(areas.values())   # weighted by sheet area: a small offcut sheet and a large one do not count the same
    return [measurement('sheets', len(sheets), 'count', note=f'Stock sheets used, {mode} nesting.'),
            measurement('yield', average / 100.0, 'ratio', note='Mean share of each sheet that parts cover; the last sheet is usually emptier. A nesting heuristic, not an optimum.'),
            measurement('parts_nested', len(rows), 'count')]


def _strength(context):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_strength import checks_of
    from mtstudio.physics.hand_checks import NOTE, passes
    rows = checks_of(meshes)
    if not rows:
        raise NotApplicable('The model has no strength checks: Ladder, StairFlight and Handrail check themselves, and WeldStrength, BoltStrength, RivetStrength, BondStrength and PointStrength check a joint under a load you give.')
    known = [row for row in rows if row[1]['utilisation'] is not None]
    failed, missing = [row for row in rows if row[1]['status'] == 'fail'], [row for row in rows if row[1]['status'] == 'ask']
    out = []
    if known:
        name, worst, _ = max(known, key=lambda row: row[1]['utilisation'])
        out.append(measurement('highest_utilisation', worst['utilisation'], 'ratio', note=f'{name}, {worst["check"]}: {worst["stress"]} against {worst["limit"]} under {worst["load"]}; {worst["formula"]}; {worst["assumption"]}; {worst["source"]}. {NOTE}'))
    say = lambda row: f'{100 * row["utilisation"]:.0f} % used: {row["stress"]} against {row["limit"]} under {row["load"]}' if row['utilisation'] is not None else row['note']
    return out + [measurement('strength_failures', len(failed), 'count', findings=[finding(f'{name}, {row["check"]}', say(row), solid_at(name)) for name, row, _ in failed]),
                  measurement('strength_not_checked', len(missing), 'count', note='Checks that miss a number, such as a strength. They are not passes.', findings=[finding(f'{name}, {row["check"]}', row['note'], solid_at(name)) for name, row, _ in missing]),
                  measurement('strength_checks', len(known), 'count', note=f'table.read strengthcheck lists every formula with its assumption and source. {NOTE}'),
                  measurement('strength_ok', passes([row for _, row, _ in rows]), '', note='Every check was made and holds.')]


def register_fabrication():
    register(Evaluator('strength.hand_checks', 'Strength by hand formulas', 'Welds, bolts, rivets, glued and clinched joints under the load given, and rungs, treads and guard rails under the loads of EN ISO 14122: how much of the limit is used, what fails and what misses a number.',
                       (Output('highest_utilisation', 'ratio', 'number', 'The largest share of a limit that is used; above 1 fails'), Output('strength_failures', 'count', 'number', 'Checks that fail'),
                        Output('strength_not_checked', 'count', 'number', 'Checks that miss a number, such as a strength'), Output('strength_checks', 'count', 'number', 'Checks made'),
                        Output('strength_ok', '', 'bool', 'Every check was made and holds')),
                       _strength, requires=('model', 'solids'), fidelity=2, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('sheet.manufacturability', 'Sheet-metal rules', 'Bend radius, flange length, holes close to a bend and small holes for every sheet-metal part, with the text of each warning.',
                       (Output('sheet_warnings', 'count', 'number', 'Rules broken'), Output('sheet_checks', 'count', 'number', 'Rule checks made'), Output('bend_radius_warnings', 'count', 'number', 'Bends tighter than the thickness'),
                        Output('flange_warnings', 'count', 'number', 'Flanges shorter than 4 x thickness'), Output('hole_to_bend_warnings', 'count', 'number', 'Holes too close to a bend'),
                        Output('hole_size_warnings', 'count', 'number', 'Holes narrower than the thickness')),
                       _sheet_check, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('sheet.bends', 'Bends', 'How many bends the sheet-metal parts have and how tight the tightest is against the thickness.',
                       (Output('bend_count', 'count', 'number', 'Bends'), Output('parts', 'count', 'number', 'Sheet-metal parts with bends'), Output('smallest_radius_ratio', 'ratio', 'number', 'Smallest inside radius over thickness')),
                       _bends, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('fabrication.cost', 'Fabrication cost', 'Material, laser cutting, bending and welding cost from the bill of materials at the shop rates. Indicative only.',
                       (Output('total_cost', 'usd', 'number', 'Total at the shop rates'), Output('lines', 'count', 'number', 'Bill of materials lines'), Output('bends_priced', 'count', 'number', 'Bends priced'),
                        Output('laser_cost', 'usd', 'number', 'Laser cutting share'), Output('weld_cost', 'usd', 'number', 'Welding share'), Output('largest_line', 'usd', 'number', 'The most expensive line')),
                       _cost, requires=('model', 'solids'), fidelity=1, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('nesting.yield', 'Nest yield', 'Sheets needed and the material yield when the flat parts are nested on stock.',
                       (Output('sheets', 'count', 'number', 'Stock sheets used'), Output('yield', 'ratio', 'number', 'Mean sheet coverage, 0 to 1'), Output('parts_nested', 'count', 'number', 'Parts placed')),
                       _nest, requires=('model', 'solids'), fidelity=1, cost={'seconds': 15.0, 'money': 0.0},
                       args={'mode': {'type': 'text', 'default': 'free', 'description': 'free (true shapes) or rect (rectangles)'}}))


register_fabrication()

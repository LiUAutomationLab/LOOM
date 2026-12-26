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


def _sheet_check(context, as_sheet=False):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_sheet import sheet_check
    from mtstudio.studio import fitting_checks
    parts, ask, why = fitting_checks.as_sheet(meshes, True if as_sheet else ())
    if not parts and ask:
        raise NotApplicable(f'{ask[0]["part"]} is not drawn with Sheet Metal, but it looks like a bent sheet: {ask[0]["text"]}. Ask the person whether to check it as sheet metal; on a yes, run this again with as_sheet true.')
    if not parts:
        fit = fitting_checks.fitting(meshes, fitting_checks.source_of(context))
        raise NotApplicable((why or 'The model has no sheet-metal parts.') + fitting_checks.instead(fit, 'sheet-check'))
    meshes = parts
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
    from mtstudio.kernel.geometry_cost import cost_rows
    try:
        rows, shop, notes = cost_rows(meshes, root=context.root)
    except (ValueError, KeyError) as error:
        raise NotApplicable(str(error)) from error
    parts = [row for row in rows if row['part'] != 'TOTAL']
    if not parts:
        raise NotApplicable('The model has no bill of materials lines to price.')
    usd = 1.0 / float(shop.get('usd_rate') or 1.0)   # the evaluator speaks USD whatever the shop's currency
    value = lambda key: sum(float(row[key] or 0) for row in parts) * usd
    total = value('line_total')
    processes = sorted({row['process'] for row in parts if row.get('process')})
    note = (f'Indicative, never a quote: shop {shop["name"]} ({shop.get("currency", "USD")}), processes {", ".join(processes)}; laser {shop["laser_per_m"]}/m, '
            f'bend {shop["bend"]}, weld {shop["weld_per_m"]}/m, machining {shop["machining_per_h"]}/h, overhead {shop["overhead"]:.0%}. ' + ' '.join(notes))
    biggest = max(parts, key=lambda row: float(row['line_total'] or 0))
    return [measurement('total_cost', total, 'usd', low=total * (1 - SPREAD), high=total * (1 + SPREAD), note=note),
            measurement('lines', len(parts), 'count'), measurement('bends_priced', sum(int(row['bends'] or 0) * int(row['quantity'] or 1) for row in parts), 'count'),
            measurement('laser_cost', value('laser_cost'), 'usd'), measurement('weld_cost', value('weld_cost'), 'usd'),
            measurement('largest_line', float(biggest['line_total'] or 0) * usd, 'usd', note=f'The most expensive line: {biggest["part"]} ({biggest.get("process", "")}).')]


def _footprint(context):
    """The material footprint (audit PRD-036): kg CO2e of the material of every part, the share guessed, and the parts left out."""
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_lca import lca_rows
    rows, bare = lca_rows(meshes, root=context.root)
    if not rows:
        raise NotApplicable('No part has a material: give the parts a material first.' if bare else 'The model has no parts.')
    total = sum(row['co2_kg'] for row in rows)
    guessed = sum(row['co2_kg'] for row in rows if row['factor_source'].startswith('guessed'))
    biggest = max(rows, key=lambda row: row['co2_kg'])
    note = 'Material, shaping, 500 km by truck and end of life (Specs/lca.json); use is not counted, recycling credit is apart.' + (f' {len(bare)} part(s) have no material and are left out: {", ".join(bare[:4])}.' if bare else '')
    return [measurement('co2_kg', total, 'kg', low=total * 0.7, high=total * 1.3 + 1e-12, note=note),
            measurement('guessed_share', guessed / total if total else 0.0, 'ratio', note='The share of the total from typical family values, not the materials library.'),
            measurement('parts_left_out', len(bare), 'count'),
            measurement('largest_part', biggest['co2_kg'], 'kg', note=f"The largest part of it: {biggest['part']} ({biggest['material']})."),
            measurement('mass_kg', sum(row['mass_kg'] for row in rows), 'kg'),
            measurement('material_co2_kg', sum(row['material_co2_kg'] for row in rows), 'kg', note='Making the material only (cradle to gate).'),
            measurement('end_of_life_co2_kg', sum(row['end_of_life_co2_kg'] for row in rows), 'kg'),
            measurement('recycling_credit_kg', sum(row['recycling_credit_kg'] for row in rows), 'kg', note='Module D: new material that recycling saves; not in co2_kg.')]


def _nest(context, mode):
    meshes, _ = context.built()
    from mtstudio.kernel.geometry_nest import nest_csv
    try:
        rows = [row for row in _rows(nest_csv(meshes, mode)) if str(row['sheet']).isdigit()]   # REMNANT rows are the offcut left on a sheet, not parts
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
                       _sheet_check, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0},
                       args={'as_sheet': {'type': 'bool', 'default': False, 'description': 'Also check bent plates drawn as plain solids. Only after the person said yes'}}))
    register(Evaluator('sheet.bends', 'Bends', 'How many bends the sheet-metal parts have and how tight the tightest is against the thickness.',
                       (Output('bend_count', 'count', 'number', 'Bends'), Output('parts', 'count', 'number', 'Sheet-metal parts with bends'), Output('smallest_radius_ratio', 'ratio', 'number', 'Smallest inside radius over thickness')),
                       _bends, requires=('model', 'solids'), fidelity=0, cost={'seconds': 4.0, 'money': 0.0}))
    register(Evaluator('fabrication.cost', 'Fabrication cost', 'Cost of every part by its process (sheet, frame, machined, printed, moulded) and of the welds, from the bill of materials, the materials library prices and the shop profile (Specs/shop.json). Indicative only.',
                       (Output('total_cost', 'usd', 'number', 'Total at the shop rates'), Output('lines', 'count', 'number', 'Bill of materials lines'), Output('bends_priced', 'count', 'number', 'Bends priced'),
                        Output('laser_cost', 'usd', 'number', 'Laser cutting share'), Output('weld_cost', 'usd', 'number', 'Welding share'), Output('largest_line', 'usd', 'number', 'The most expensive line')),
                       _cost, requires=('model', 'solids'), fidelity=1, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('lca.material', 'Material footprint', 'kg CO2e of making the material of every part (cradle to gate), from the materials library or a typical family value, with the share that is guessed and the parts with no material.',
                       (Output('co2_kg', 'kg', 'number', 'Total kg CO2e of the material'), Output('guessed_share', 'ratio', 'number', 'Share from typical values'),
                        Output('parts_left_out', 'count', 'number', 'Parts with no material'), Output('largest_part', 'kg', 'number', 'kg CO2e of the largest part'), Output('mass_kg', 'kg', 'number', 'Mass counted')),
                       _footprint, requires=('model', 'solids'), fidelity=1, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('nesting.yield', 'Nest yield', 'Sheets needed and the material yield when the flat parts are nested on stock.',
                       (Output('sheets', 'count', 'number', 'Stock sheets used'), Output('yield', 'ratio', 'number', 'Mean sheet coverage, 0 to 1'), Output('parts_nested', 'count', 'number', 'Parts placed')),
                       _nest, requires=('model', 'solids'), fidelity=1, cost={'seconds': 15.0, 'money': 0.0},
                       args={'mode': {'type': 'text', 'default': 'free', 'description': 'free (true shapes) or rect (rectangles)'}}))


register_fabrication()

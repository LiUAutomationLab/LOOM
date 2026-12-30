"""What-if for the agents (audit EXP-040, 2026-12-18): the same sweep and compare a person runs in Review > What if, as one read-only tool.

    studio.variants   with nothing: what can be varied (parameters with type, value and range; saved configurations; extra measures)
                      with a parameter and values (or from, to, steps): the model rebuilt at each value, with volume, mass, size, warnings
                      with configurations: each saved configuration built, side by side
                      measures: any evaluator output that needs no arguments ("geometry.stability:tip_angle"), measured on every variant

Nothing is changed: the model (the open draft, or a saved file) is rebuilt on copies, as the Gallery does. A value the parameter cannot take
(outside its domain, a fraction for a count) is `refused`, not built. Variants are capped so one call stays well under a minute or two; the
answer says how long each build took, so an agent can choose a smaller range next.
"""
from __future__ import annotations

from mtstudio.harness.tools import Param, Tool, ToolContext, ToolError, register, result, source

TOOLS = ['studio.variants']
MAX_VARIANTS, MAX_MEASURES = 12, 4


def _variants(context: ToolContext, source_path='', parameter='', values=None, start='', end='', steps=5, configurations=None, measures=None, check_fitted=0, best='mass', long=False):
    from mtstudio.harness.studio_tools import subject
    from mtstudio.studio import studio_commands as commands
    model = subject(context, source_path)
    if getattr(model, 'kind', 'model') != 'model':
        raise ToolError(f'{model.source_path} is a drawing: it has no variants to build.', hint='Name a part or assembly model.')
    text, path = model.source, model.source_path
    wanted = [str(item) for item in (measures or [])][:MAX_MEASURES]
    known = {row['id'] for row in commands.sweep_measures()}
    unknown = [item for item in wanted if item not in known]
    if unknown:
        raise ToolError(f'No measure {unknown[0]!r}.', hint='Call studio_variants with no parameter for the list of measures.')
    saved = [row['name'] for row in _saved_configurations(text)]
    if not parameter and not configurations:
        rows = commands.list_parameters(text)
        return result({'source_path': path,
                       'parameters': [{key: row.get(key) for key in ('name', 'type', 'default', 'domain') if row.get(key) is not None} for row in rows if row.get('default')],
                       'configurations': saved,
                       'measures': _grouped(commands.sweep_measures()),
                       'next': 'studio_variants(parameter=..., start=..., end=..., steps=...) or (configurations=[...]); add measures=[...] for more than volume, mass and size.'},
                      [source('model', path)])
    params = {'measures': wanted} if wanted else {}
    if configurations:
        if not saved:
            raise ToolError(f'{path} has no saved configurations.', hint='Vary a parameter instead, or save configurations first (configuration.save).')
        names = saved if configurations in ('all', ['all']) else [str(name) for name in configurations]
        missing = [name for name in names if name not in saved]
        if missing:
            raise ToolError(f'No configuration {missing[0]!r} in {path}.', hint='Saved: ' + (', '.join(saved) or 'none') + '.')
        if not 1 <= len(names) <= MAX_VARIANTS:
            raise ToolError(f'Compare 1 to {MAX_VARIANTS} configurations at a time.')
        params['sets'] = [{'name': name, 'configuration': name} for name in names]
    else:
        params['parameter'] = parameter
        if values:
            params['values'] = [str(value) for value in values][:MAX_VARIANTS]
        elif str(start).strip() and str(end).strip():
            try:
                params.update({'from': float(start), 'to': float(end), 'steps': max(2, min(int(steps or 5), MAX_VARIANTS))})
            except ValueError:
                raise ToolError('start and end are plain numbers in the parameter\'s own unit.', hint='Or give values with their units, such as ["40 mm", "60 mm"].') from None
        else:
            raise ToolError('Give values, or start and end (numbers in the parameter\'s own unit), or configurations.', hint='Call studio_variants with no parameter to see the ranges.')
    try:
        found = commands.sweep_parameter(context.root, {'source': text, 'source_path': path, 'params': params})
    except ValueError as error:
        raise ToolError(str(error), hint='Call studio_variants with no parameter to see what can be varied.') from None
    items = found.get('rows') or found.get('sets') or []
    for item in items:
        item.pop('meshes', None)
    from mtstudio.optimization import fitted_check
    stress = any(fitted_check.quantity_of(name) for name in wanted)
    checked = _checked(context, path, text, parameter, items, int(check_fitted or 0), str(best or 'mass'), long) if check_fitted and stress else None
    if stress:      # the same labels as the pages: a stress by Quick is never a winner's
        rows = {row['design']: row for row in (checked or {}).get('rows') or []}
        for n, item in enumerate(items, 1):
            row = rows.get(n)
            if item.get('ok'):
                item['stress_from'] = 'Checked with Fitted' if row and row['status'] == 'ok' else 'Fitted could not solve it' if row else fitted_check.QUICK_ONLY
                item['winner'] = bool(checked) and checked['winner'] == n
            if row and row['status'] == 'ok':
                item['fitted'] = {name: row['fitted'].get(name) for name in wanted if fitted_check.quantity_of(name)}
    summary = {'built': sum(1 for item in items if item.get('ok')), 'failed': sum(1 for item in items if not item.get('ok') and not item.get('refused')),
               'refused': sum(1 for item in items if item.get('refused')), 'seconds': round(sum(item.get('seconds') or 0 for item in items), 1)}
    return result({'source_path': path, **({'parameter': parameter} if parameter else {}), 'units': 'volume m3, mass kg (of the bodies with a material: weighed of solids), size m',
                   **summary, **({'fitted': 'Design n is the nth variant below. ' + checked['message'] if checked else 'The stresses are by Quick only, not checked. Do not name a winner from them: call again with check_fitted=3.'} if stress else {}), 'variants': items}, [source('model', path)])


def _checked(context, path, text, parameter, items, count, best, long) -> dict:
    """The best variants solved again with Fitted, against the Brief's limits."""
    from mtstudio.studio import studio_commands as commands, sweep_fitted
    rows = [{**item, 'variant': {'configuration': item['configuration']} if item.get('configuration') else {'values': item.get('values') or {parameter: item.get('value')}}} for item in items]
    way, _, response = best.rpartition(' ')
    payload = {'source': text, 'source_path': path, 'params': {'rows': rows, 'limits': commands.brief_limits(context.root, {'source_path': path})['limits'],
                                                               'goal': {'goal': way or 'min', 'response': response}, 'count': count}}
    try:
        ready = sweep_fitted.prepare(context.root, payload)
        if ready.get('long') and not long:
            raise ToolError(f"Checking {count} variants with Fitted takes about {ready['least']:.0f} to {ready['minutes']:.0f} minutes.", hint='Ask the person first, then call again with long=true.')
        return sweep_fitted.check(context.root, payload, ready, context.stop or (lambda: False))
    except ValueError as error:
        raise ToolError(str(error)) from None


def _grouped(measures: list[dict]) -> dict:
    """{'geometry.stability': ['tip_angle (deg)', ...]}: the ~190 measures as one short line per evaluator; the id is evaluator:quantity."""
    out = {}
    for row in measures:
        out.setdefault(row['evaluator'], []).append(f"{row['id'].split(':', 1)[1]}{' (' + row['unit'] + ')' if row.get('unit') else ''}")
    return out


def _saved_configurations(text: str) -> list[dict]:
    from mtstudio.studio.studio_configurations import KEY, configurations_of
    return configurations_of(text).get(KEY) or []


register(Tool('studio.variants', 'What if: build variants of a model', 'Rebuild a model (the open draft, or a saved file) at several values of one parameter, or each saved configuration, and get '
              'volume, mass, size, warnings and any extra measure of each, side by side. Changes nothing. Call it with no parameter first: it lists the parameters with their ranges, '
              'the configurations and the measures. Values outside a parameter\'s range come back refused.',
              (Param('source_path', 'string', 'The model, relative to the library (optional when a draft is open)', False),
               Param('parameter', 'string', 'The parameter to vary (leave out to list what can be varied, or with configurations)', False, default=''),
               Param('values', 'array', 'The values to try, as MT writes them ("40 mm", "6", "15 deg"); at most 12', False, default=[]),
               Param('start', 'string', 'Instead of values: the first value, a number in the parameter\'s own unit', False, default=''),
               Param('end', 'string', 'Instead of values: the last value', False, default=''),
               Param('steps', 'integer', 'Instead of values: how many, 2 to 12 (a count gives whole numbers)', False, default=5),
               Param('configurations', 'array', 'Saved configurations to build side by side, or ["all"]', False, default=[]),
               Param('measures', 'array', 'Extra measures by id, such as "geometry.stability:tip_angle" (at most 4)', False, default=[]),
               Param('check_fitted', 'integer', 'With a structure.solid measure: solve this many of the best variants again with Fitted, and name the winner from those (0: none; the stresses are then by Quick only)', False, default=0),
               Param('best', 'string', 'What best means for that check: mass (usual), volume, or a measure id; "max <measure>" for the largest', False, default='mass'),
               Param('long', 'boolean', 'The person agreed to a check expected to take more than about 10 minutes', False, default=False)),
              _variants, returns='{parameters, configurations, measures} or {built, failed, refused, seconds, variants: [{value|name, ok, volume, mass, weighed, solids, size, warnings, measures, refused, error}]}',
              example='studio_variants(source_path="User Library/Table/TableAssembly.mt", parameter="tableLength", values=["1 m", "1.2 m"], measures=["geometry.stability:tip_angle"])'))

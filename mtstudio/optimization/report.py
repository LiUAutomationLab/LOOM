"""Make a Documents report from an Optimise run (OPT-044): a document file in the model's project (Documents/<Model>Optimisation.mt) that
Documents opens, edits and exports to PDF or Word like any other. It says what was varied, what was asked for, how the run went and which
designs are best, with the chosen design's values and how far each limit is from breaking.
"""
from __future__ import annotations

import math
import re
import time
from pathlib import Path


def _q(text) -> str:
    return '"' + str(text).replace('\\', '/').replace('"', "'") + '"'


def _n(value, digits=4) -> str:
    if value is None or isinstance(value, float) and not math.isfinite(value):
        return '-'
    return f'{value:.{digits}g}'


def _best(designs, study):
    """The feasible designs of the first front, the one nearest the ideal first (as the page's Select best)."""
    good = [d for d in designs if d.get('status') == 'ok' and d.get('feasible') and d.get('pareto_rank') == 0] or \
           [d for d in designs if d.get('status') == 'ok' and d.get('pareto_rank') == 0]
    if not good:
        return []
    vectors = [[v if v is not None else math.inf for v in d.get('objectives') or []] for d in good]
    lows = [min(v[k] for v in vectors) for k in range(len(vectors[0]))]
    highs = [max(v[k] for v in vectors) for k in range(len(vectors[0]))]
    weights = [float(o.get('weight', 1.0)) for o in study['objectives']]

    def distance(v):
        return math.sqrt(sum(w * ((x - lo) / (hi - lo) if hi > lo else 0.0) ** 2 for x, lo, hi, w in zip(v, lows, highs, weights)))
    return [d for _, d in sorted(zip(map(distance, vectors), good), key=lambda pair: pair[0])]


QUICK_RUN = 'The stress here comes from Quick (cubes), because a run solves it for every design. Check the design you choose with Fitted mesh in Solid stress.'


def report_text(study, run, model_name, design=None) -> str:
    designs = run.get('designs') or []
    ok = [d for d in designs if d.get('status') == 'ok']
    feasible = [d for d in ok if d.get('feasible')]
    from mtstudio.optimization import fitted_check
    best, checked = _best(designs, study), run.get('fitted') or {}
    stress, rows = bool(fitted_check.solid_names(study)), {row['design']: row for row in checked.get('rows') or []}
    every = checked.get('mode') == 'every'
    by = lambda d: 'Checked with Fitted' if every or (rows.get(d['id']) or {}).get('status') == 'ok' else 'Fitted could not solve it' if d['id'] in rows else fitted_check.QUICK_ONLY
    winner = next((d for d in designs if d['id'] == checked.get('winner')), None)
    if winner:      # the winner by Fitted first, whatever Quick said of it
        best = [winner, *(d for d in best if d['id'] != winner['id'])]
    chosen = next((d for d in designs if design and d['id'] == design), None) or (winner if checked.get('rows') else best[0] if best else None)
    anchor = re.sub(r'[^A-Za-z0-9]+', '', model_name) or 'Model'
    lines = [f'MT {anchor}Optimisation {{',
             f'  descriptor {{ role Document; id "OPT-{anchor.upper()[:12]}-{run["id"][-6:]}"; title {_q("Optimisation of " + model_name + ": " + study.get("name", "Study"))}; '
             f'revision A; status draft; genre report; origin internal; }}',
             f'  about {{ object {anchor}; summary {_q("Made from Optimise run " + run["id"] + " on " + time.strftime("%Y-%m-%d") + ". The numbers are those the run measured; build the chosen design again before using it.")}; }}',
             '  document {',
             '    section "1 What was varied" {',
             '      table T-1 "Design variables" {',
             '        columns "Variable", "Parameter", "Kind", "From", "To", "Start";']
    for v in study['variables']:
        span = ', '.join(v['options']) if v.get('kind') == 'choice' else ', '.join(_n(x) for x in v['values']) if v.get('kind') == 'set' else None
        lines.append(f"        row {_q(v['name'])}, {_q(v.get('target', ''))}, {_q(v.get('kind', 'real'))}, "
                     f"{_q(span if span else _n(v['low']))}, {_q('' if span else _n(v['high']))}, {_q(_n(v.get('baseline')))};")
    lines += ['      }', '    }', '    section "2 What was asked" {', '      list {']
    for o in study['objectives']:
        goal = {'min': 'as small as possible', 'max': 'as large as possible', 'target': f"as close as possible to {_n(o.get('value'))}"}[o['goal']]
        lines.append(f"        item {_q(o['response'] + ': ' + goal)};")
    for c in study.get('constraints') or []:
        shown = f"{_n(c.get('entered'))} {c['unit']}" if c.get('unit') else _n(c['value'])
        lines.append(f"        item {_q('limit ' + c['response'] + ' ' + c['op'] + ' ' + shown)};")
    algorithm, doe = study['algorithm'], study['doe']
    method = run.get('chosen') or algorithm['method']
    sampling = f"Sampling: {doe['method']} with {doe['samples']} designs. Optimiser: {method}, budget {algorithm['budget']}."
    went = (f"{len(designs)} designs were made: {len(ok)} built, {len(feasible)} met every limit, {len(designs) - len(ok)} failed. "
            f"The run ended as {run.get('state', '?')}. {run.get('message') or ''}").strip()
    lines += ['      }',
              f'      paragraph {_q(sampling)};',
              '    }',
              '    section "3 How the run went" {',
              f'      paragraph {_q(went)};',
              *([f'      paragraph {_q(QUICK_RUN)};'] if stress and not rows else []),
              *([f'      paragraph {_q(checked["message"])};'] if checked.get('message') else []),
              '    }']
    if rows:
        names = fitted_check.solid_names(study)
        lines += ['    section "Checked with Fitted" {', '      table T-3 "The designs solved again with Fitted" {',
                  '        columns ' + ', '.join(_q(x) for x in ['Design', *[f'{n} ({s})' for n in names for s in (('Fitted',) if every else ('Quick', 'Fitted'))], 'Limits']) + ';']
        place = {d: i for i, d in enumerate(checked.get('order') or [])}
        for row in sorted(rows.values(), key=lambda row: place.get(row['design'], 99)):
            cells = [f"{row['design']}{' (start)' if row['start'] else ''}{' (winner)' if row['design'] == checked.get('winner') else ''}",
                     *[_n((row.get('fitted' if s == 'Fitted' else 'quick') or {}).get(n)) for n in names for s in (('Fitted',) if every else ('Quick', 'Fitted'))],
                     row['error'] if row['status'] != 'ok' else 'holds' if row['feasible'] else 'breaks ' + ', '.join(row['broken'])]
            lines.append('        row ' + ', '.join(_q(c) for c in cells) + ';')
        lines += ['      }', '    }']
    if best:
        names = [o['response'] for o in study['objectives']]
        lines += ['    section "4 Best designs" {', '      table T-2 "The best designs, nearest the ideal first" {',
                  '        columns ' + ', '.join(_q(x) for x in ['Design', *[v['name'] for v in study['variables']], *names, *(['Stress from'] if stress else []), 'Meets limits']) + ';']
        for d in best[:10]:
            cells = [str(d['id']), *[(d.get('choices') or {}).get(v['name']) or _n(d['inputs'].get(v['name'])) for v in study['variables']],
                     *[_n(d['outputs'].get(n)) for n in names], *([by(d)] if stress else []), 'yes' if (rows[d['id']]['feasible'] if d['id'] in rows else d.get('feasible')) else 'no']
            lines.append('        row ' + ', '.join(_q(c) for c in cells) + ';')
        lines += ['      }', '    }']
    if chosen:
        lines += [f'    section "5 Chosen design ({chosen["id"]})" {{', '      list {']
        for v in study['variables']:
            value = (chosen.get('choices') or {}).get(v['name']) or _n(chosen['inputs'].get(v['name']))
            lines.append(f"        item {_q(v['name'] + ' = ' + str(value))};")
        solved = (rows.get(chosen['id']) or {}).get('fitted') or chosen['outputs']
        if stress:
            lines.append(f"        item {_q('stress from: ' + by(chosen))};")
        for c in study.get('constraints') or []:
            got = solved.get(c['response'])
            if got is None:
                continue
            margin = (c['value'] - got) if c['op'] == '<=' else (got - c['value']) if c['op'] == '>=' else c.get('tolerance', 0) - abs(got - c['value'])
            lines.append(f"        item {_q(c['response'] + ' = ' + _n(got) + ' (limit ' + c['op'] + ' ' + _n(c['value']) + ', margin ' + _n(margin) + ')')};")
        lines += ['      }', '    }']
    lines += ['  }', '}', '']
    return '\n'.join(lines)


def write_report(library_root, payload: dict) -> dict:
    """Write the report of run `id` of model `path` into the project's Documents folder (or next to a loose model). Never overwrites: a second
    report of the same model gets a number."""
    from mtstudio.documents.parser import parse_document
    from mtstudio.optimization import manager
    path = str(payload.get('path') or '')
    run = manager.snapshot(str(payload.get('id') or ''), path, root=library_root)
    model = Path(path)
    parts = model.parts
    folder = Path(library_root) / Path(*parts[:2]) / 'Documents' if len(parts) > 2 and parts[0] == 'User Library' else (Path(library_root) / path).parent
    folder.mkdir(parents=True, exist_ok=True)
    text = report_text(run['study'], run, model.stem, payload.get('design'))
    parse_document(text)   # the file Documents will read: never write one it cannot
    name, n = f'{model.stem}Optimisation.mt', 1
    while (folder / name).exists():
        n += 1
        name = f'{model.stem}Optimisation{n}.mt'
    (folder / name).write_text(text.replace(f'MT {re.sub(r"[^A-Za-z0-9]+", "", model.stem) or "Model"}Optimisation {{', f'MT {Path(name).stem} {{', 1), encoding='utf-8')
    relative = (folder / name).relative_to(Path(library_root)).as_posix()
    return {'path': relative, 'name': name}

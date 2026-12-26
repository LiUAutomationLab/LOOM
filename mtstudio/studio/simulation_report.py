"""A simulation report from a saved study (audit SIM-031): a SimulationReport document in `<project>/Documents/`.

It writes what a reviewer reads in any simulation report: what was run on which revision of which model, what the study
assumed, the results with their units, the checks a person can make by hand, and what the result means. It is a draft for a
person to finish: the conclusion it writes is the run's own verdict, not an engineering sign-off.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

KIND = {'Simulation.Structural.StaticAnalysis': 'static strength', 'Simulation.Dynamics.MotionStudy': 'motion',
        'Simulation.Fluids.FlightPerformance': 'flight', 'Optimization.Problem.OptimizationProblem': 'optimisation'}


def _text(value) -> str:
    """A string the document grammar takes: no double quotes or line breaks inside."""
    return re.sub(r'\s+', ' ', str(value)).replace('"', "'").strip()


UNITS = {'mpa': 'MPa', 'pa': 'Pa', 'hz': 'Hz', 'n': 'N', 'n m': 'N m', 'nm': 'N m', 'kn': 'kN', 'ratio': '', 'count': ''}


def _unit(unit) -> str:
    return UNITS.get(str(unit or '').strip().lower(), _text(unit or ''))


def _number(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return f'"{_text(value)}"'
    if float(value).is_integer() and abs(value) < 1e9:
        return str(int(value))
    return f'{value:.4g}'


def _quantities(record: dict) -> list[tuple[str, object, str, str]]:
    rows = []
    for part in (record.get('parts') or {}).get('quantity') or []:
        values = part.get('values') or {}
        rows.append((values.get('name', ''), values.get('value'), values.get('unit', ''), values.get('location', '')))
    if rows:
        return rows
    summary = (record.get('data') or {}).get('summary') or {}   # an older study: its summary's plain numbers
    return [(key, value, '', '') for key, value in summary.items() if isinstance(value, (int, float)) and not isinstance(value, bool)]


def _notes(record: dict) -> list[str]:
    data = record.get('data') or {}
    notes = list((data.get('summary') or {}).get('notes') or [])
    why = (data.get('summary') or {}).get('why')
    if why:
        notes.append(why)
    return [_text(note) for note in notes if note]


def source(record: dict, name: str, project: str, study_file: str) -> str:
    about, values = record.get('about') or {}, record.get('values') or {}
    kind = KIND.get(record.get('class'), 'simulation')
    model = Path(str(about.get('model') or '')).stem
    object_line = f'object {model}; ' if re.fullmatch(r'[A-Za-z_]\w*', model) else ''   # the model the study ran on, when it is a name
    title = _text(record.get('title') or f'{project} {kind} study')
    ident = re.sub(r'[^A-Z0-9]+', '-', name.upper()).strip('-')[:20] + '-SIM'
    lines = [f'MT {name} {{',
             f'  descriptor {{ role Document; id "{ident}"; title "{title}"; revision A; status draft; date "{date.today().isoformat()}"; profile narr; genre report; origin internal; }}',
             f'  about {{ {object_line}summary "{_text(f"What the {kind} study found, made from the saved study {study_file}.")}"; }}',
             '  document {']
    setup = [f'Model {about.get("model") or "not recorded"}, revision {about.get("revision") or "not recorded"}.',
             f'Study class {record.get("class")}, saved {record.get("created") or "at an unknown time"}.']
    if about.get('changed_since_run'):
        setup.append('The model was saved again after the run: these results are for the revision above, not the file as it is now.')
    if about.get('parameters'):
        setup.append(f'Parameters at the run: {_text(about["parameters"])}.')
    settings = ', '.join(f'{key} {_text(value)}' for key, value in values.items() if not isinstance(value, (dict, list)))
    lines += ['    section "1 Set-up" {'] + [f'      paragraph "{_text(text)}";' for text in setup]
    if settings:
        lines.append(f'      paragraph "{_text("Settings: " + settings + ".")}";')
    lines.append('    }')
    notes = _notes(record)
    lines.append('    section "2 Assumptions and limits" {')
    if notes:
        lines.append('      list { ' + ' '.join(f'item "{note}";' for note in notes) + ' }')
    else:
        lines.append('      paragraph "The run recorded no notes. Write here what the model leaves out (contact, large movement, material beyond yield).";')
    lines.append('    }')
    rows = _quantities(record)
    lines.append('    section "3 Results" {')
    if rows:
        lines.append('      table T-1 "Results" {')
        lines.append('        columns "Quantity", "Value", "Unit", "Where";')
        for quantity, value, unit, where in rows:
            lines.append(f'        row "{_text(quantity)}", {_number(value)}, "{_unit(unit)}", "{_text(where)}";')
        lines.append('      }')
    else:
        lines.append('      paragraph "The study holds no result quantities.";')
    lines.append('    }')
    checks = (record.get('data') or {}).get('hand_checks') or []
    lines.append('    section "4 Checks by hand" {')
    if checks:
        lines.append('      table T-2 "Hand checks" {')
        lines.append('        columns "Check", "By hand", "Solver", "Agrees";')
        for row in checks:
            agrees = {True: 'yes', False: 'no'}.get(row.get('ok'), '-')
            lines.append(f'        row "{_text(row.get("check", ""))}", "{_text(row.get("hand", ""))}", "{_text(row.get("solver", ""))}", "{agrees}";')
        lines.append('      }')
    else:
        lines.append('      paragraph "No hand check was recorded with this run. Add one: the closest closed-form case, and how far the solver is from it.";')
    lines.append('    }')
    verdict = ((record.get('data') or {}).get('summary') or {}).get('verdict')
    lines += ['    section "5 Conclusion" {',
              f'      paragraph "{_text(("The run says: " + str(verdict) + ". " if verdict else "") + "This is a draft made from the study: a person checks the set-up, the limits and the numbers before it is relied on.")}";',
              '    }', '  }', '}', '']
    return '\n'.join(lines)


def make(root: Path, project: str, study: str, name: str | None = None) -> dict:
    """POST /api/studies/report {project, name (the study file), report?}: write the report and return where it went."""
    from mtstudio.documents.library import new_document_from_source
    from mtstudio.harness.brief import project_folder
    from mtstudio.language import mt_instances
    root = Path(root)
    if not re.fullmatch(r'[^/\\:*?"<>|]+\.instance\.json', str(study or '')):
        raise ValueError('Name a study file of the project, such as glide.instance.json')
    path = project_folder(root, project) / mt_instances.FOLDER / study
    if not path.is_file():
        raise ValueError(f'The project {project} has no study {study}')
    record = mt_instances.read_instance(path)
    base = name or re.sub(r'[^A-Za-z0-9]+', ' ', record.get('title') or study.split('.')[0]).title().replace(' ', '')
    base = (re.sub(r'^[^A-Za-z]+', '', base) or 'Simulation')[:50] + 'Report'
    taken = {p.stem for p in (project_folder(root, project) / 'Documents').glob('*.mt')} if (project_folder(root, project) / 'Documents').is_dir() else set()
    final, n = base, 2
    while final in taken:
        final, n = f'{base}{n}', n + 1
    written = new_document_from_source(root, project, final, source(record, final, project, study))
    return {'report': f'User Library/{project}/Documents/{final}.mt', 'written': written}

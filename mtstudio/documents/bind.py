"""Use a cited value for a model parameter (docs/architecture/MT_DOCUMENTS.md §12.6, step 2e).

A person reading a standard's table, or an agent that looked a value up, says: this cell is the value for that parameter. This module records
the decision *in a document*, never in the model: a `value ... cited ... from "<receipt>" binds Model.parameter;` unit in the model's cited-values
document (`User Library/<project>/Documents/<Model>CitedValues.mt`), created when it is the first. The model is not changed. What it gets:

  - the parameter now has the document as a governing document (backlinks, `doc.references`, the Governing documents view);
  - a check that the model's value still equals the cited one (`drift`), so a hand edit of the model, or a corrected cell in the standard, is noticed;
  - `suggested_edit`: the value to set in the model, which a person (or an agent through a draft the person approves) applies.

Checks before anything is written: the table cell must exist and be a single number with a unit; the parameter must exist in a model of the project;
the units must be the same kind (a length is not a torque). Binding the same cell to the same parameter twice changes nothing. When an agent binds, the
unit says `review extracted`, so it waits for a person; when a person binds, it does not.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from mtstudio.documents import library, links, tables
from mtstudio.documents.adapters.render import mt
from mtstudio.documents.parser import parse_document
from mtstudio.harness import units


def _model_of(index: links.Index, stem: str) -> str:
    models = [path for path in index.models if Path(path).stem.casefold() == stem.casefold()]
    if not models:
        raise ValueError(f'There is no model {stem!r} in this project.')
    if len(models) > 1:
        raise ValueError(f'{stem!r} names more than one model: {", ".join(models)}.')
    return models[0]


def cited_values_path(project: str, model: str) -> str:
    return f'{library.USER}/{project}/Documents/{Path(model).stem}CitedValues.mt'


def _new_document(project: str, model: str, today: str) -> str:
    name = Path(model).stem
    return '\n'.join(['MT ' + name + 'CitedValues {', '  descriptor {', '    role Document;', f'    id {mt(name.upper() + "-CITED")};', f'    title {mt("Cited values for " + name)};', '    revision A;',
                      '    status draft;', f'    date {mt(today)};', '    profile list;', '    genre record;', '    origin internal;', '  }', f'  about {{ object {name}; level type; }}',
                      f'  naturalLanguage {{ summary {mt("Values taken from standards and other documents for parameters of " + name + ", each with where it came from.")}; }}',
                      '  document {', '  }', '}', ''])


def bind(root: Path, project: str, ref: str, element: str, *, proposed: bool = True, dry: bool = False, by: str | None = None) -> dict:
    """One binding at a time per project: the cited-values document is read, extended and written, and two at once would lose one."""
    with library.named_lock(f'cited-values:{Path(root).resolve()}:{project}'):
        return _bind(root, project, ref, element, proposed=proposed, dry=dry, by=by)


def _bind(root: Path, project: str, ref: str, element: str, *, proposed: bool = True, dry: bool = False, by: str | None = None) -> dict:
    """Record `ref` (a table cell, `ISO 273#T-1[M5, Medium]`) as the value for `element` (`Plate.holeD`). See the module docstring.

    `dry` checks everything and writes nothing: the result is the plan (`planned: True`), with the line that would be added. A person applies a plan with
    `dry=False`. Applying a new binding also adds a `cited` record to the project's evidence ledger: the cell, its text, the parameter and who recorded it."""
    root = Path(root).resolve()
    index = links.index_for(root, project)
    found = index.resolve(ref)
    if found['status'] != 'resolved':
        raise ValueError(found['message'] or f'{ref!r} does not resolve.')
    if found.get('typed') is None:
        raise ValueError(f'{ref!r} is not a cell with a number in it. Name a cell: ID#T-1[row, column].')
    typed = found['typed']
    if typed['kind'] != 'quantity':
        raise ValueError(f"{ref!r} is {'a range' if typed['kind'] == 'range' else 'a bound'} ({tables.show(typed)}), not one value. Bind a cell that holds a single number.")
    stem, _, name = element.partition('.')
    if not name:
        raise ValueError('Name the parameter as Model.parameter, for example Plate.span.')
    model = _model_of(index, stem)
    names = links._element_names(root, model)
    if name not in names or names[name]['kind'] != 'parameter':
        raise ValueError(f"{stem} has no parameter {name!r}. It has: {', '.join(sorted(n for n, row in names.items() if row['kind'] == 'parameter'))}.")
    current = library.model_parameters(root, model).get(name)
    if current is not None:
        wanted, have = units.family(current['unit']) if current['unit'] else None, units.family(typed['unit']) if typed.get('unit') else None
        if wanted != have:
            raise ValueError(f"{element} is in {current['unit'] or 'no unit'} ({wanted or 'a plain number'}) and the cell is {typed.get('unit') or 'a plain number'} ({have or 'a plain number'}): they are not the same kind of quantity.")
    receipt = f"{links.ref_text(found['document']['ref'], found['unit']['anchor'])}[{found['parsed']['sub']}]"
    path = cited_values_path(project, model)
    target = library.safe_path(root, path, must_exist=False)
    title = f"{found['unit'].get('title') or found['unit']['anchor']}: {found['parsed']['sub']}"
    today = date.today().isoformat()
    source = target.read_text(encoding='utf-8-sig') if target.is_file() else _new_document(project, model, today)
    parsed = parse_document(source)
    existing = next((unit for unit in parsed['units'] if unit['kind'] == 'parameter_value' and unit.get('from') == receipt and unit.get('binds') == element), None)
    anchor = existing['anchor'] if existing else None
    created = existing is None
    if created:
        numbers = [int(match.group(1)) for unit in parsed['units'] if (match := re.fullmatch(r'V-(\d+)', unit['anchor']))]
        anchor = f'V-{max(numbers, default=0) + 1}'
        unit_text = f"{typed['unit']}".strip()
        line = f"    value {anchor} cited {mt(title)} {typed['value']:g}{' ' + unit_text if unit_text else ''} from {mt(receipt)} binds {element}" + (' confidence 1 review extracted;' if proposed else ';')
        at = parsed['spans']['document_close']
        before = source[:at].rstrip(' ')
        source = before + line + '\n  ' + source[at:]
        if not dry:
            library.write_source(root, path, source, create=not target.is_file())
            _cite(root, project, element, typed, found, receipt, path, by, proposed)
    drift = None
    if current is not None:
        drift = {'model_value': f"{current['value']:g} {current['unit']}".strip(), 'matches': links._same({'value': typed['value'], 'unit': typed.get('unit') or ''}, current)}
    unit_ref = links.ref_text(_ref_of(root, path), anchor) if not (dry and not target.is_file()) else f'{element.partition(".")[0].upper()}-CITED@A#{anchor}'
    return {'unit': unit_ref, 'path': path, 'planned': dry, 'line': line.strip() if created else None, 'anchor': anchor, 'created': created, 'element': element, 'model': model, 'receipt': receipt,
            'value': {'value': typed['value'], 'unit': typed.get('unit') or ''}, 'review': 'extracted' if proposed else None, **({'drift': drift} if drift else {}),
            'suggested_edit': None if drift and drift['matches'] else {'parameter': element, 'value': f"{typed['value']:g} {typed.get('unit') or ''}".strip()}}


def _ref_of(root: Path, path: str) -> str:
    parsed = library.parsed_document(root, path)
    descriptor = parsed['descriptor']
    return f"{descriptor.get('id') or parsed['name']}@{descriptor.get('revision')}" if descriptor.get('revision') else descriptor.get('id') or parsed['name']


def _cite(root: Path, project: str, element: str, typed: dict, found: dict, receipt: str, path: str, by: str | None, proposed: bool) -> None:
    """The ledger record of a binding: where the value came from and who bound it. A full or busy ledger does not stop the binding."""
    from mtstudio.documents import evidence
    from mtstudio.harness import ledger
    cell = found.get('value')
    quote = f"{found['unit'].get('title') or found['unit']['anchor']}, {found['parsed']['sub']}: {cell if isinstance(cell, str) else tables.show(typed)}"
    try:
        ledger.append(root, project, {'kind': 'cited', 'quantity': element, 'value': typed['value'], 'unit': typed.get('unit') or '', 'subject': {'source_path': path},
                                      'note': 'proposed by an agent' if proposed else 'bound by a person',
                                      'provenance': {'source': receipt, 'quote': quote, **({} if proposed else {'reviewed_by': evidence.who(by)})}})
    except ValueError:
        pass

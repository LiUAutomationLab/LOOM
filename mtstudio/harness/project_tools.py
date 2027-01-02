"""Read tools for what a project knows about itself: its evidence, and the rules a person has set that the agent may read and not change.

  evidence.read         what is currently known per quantity (computed, cited, asserted) with ids, units, provenance and whether it is stale
  evidence.check_text   the numbers in a text that trace to nothing known: used before an agent writes a number into prose
  project.rules         the protected values, the allowed engagements and the load cases of the project

None of them writes anything. Importing registers them.
"""
from __future__ import annotations

from pathlib import Path

from mtstudio.harness import allowances, ledger, lessons, loadcases, protected, quotes
from mtstudio.harness.tools import Param, Tool, ToolError, model_path, register, result, source


def _project(context, source_path):
    model_path(context, source_path)   # inside the library, a .mt file: nothing else is read or named
    parts = (source_path or '').replace('\\', '/').split('/')
    if len(parts) < 3 or parts[0] != 'User Library':
        raise ToolError('Give the path of a model in a User Library project, such as User Library/Project/Model.mt.')
    return parts[1]


def _known(context, source_path):
    project = _project(context, source_path)
    try:
        rows = ledger.latest(context.root, project, source_path)
    except ValueError as error:
        raise ToolError(str(error)) from error
    return project, rows


def _revision(context, source_path):
    try:
        from mtstudio.harness.draft import fingerprint
        from mtstudio.language.mt_source_document import read_source
        file = model_path(context, source_path)
        return fingerprint(read_source(file)) if file.is_file() else None
    except Exception:   # no revision: nothing is marked stale rather than everything
        return None


def _evidence(context, source_path):
    project, rows = _known(context, source_path)
    revision = _revision(context, source_path)
    known = [{'id': row.get('id'), 'kind': row['kind'], 'quantity': row['quantity'], 'value': row['value'], 'unit': row['unit'], 'status': row['status'],
              'stale': ledger.stale(row, revision), 'provenance': row.get('provenance'), 'note': row.get('note', '')} for row in rows.values()]
    return result({'project': project, 'source_path': source_path, 'known': known, 'chain': ledger.verify_chain(context.root, project),
                   'note': 'Quote these ids and values; a stale value was measured on an earlier version of the model.'}, [source('ledger', f'{project}/harness/evidence.jsonl')])


def _check_text(context, source_path, text):
    _, rows = _known(context, source_path)
    values = [row['value'] for row in rows.values()]
    try:
        from mtstudio.language.mt_descriptor import parse_descriptor
        model = parse_descriptor(model_path(context, source_path).read_text(encoding='utf-8-sig'))
        for parameter in model.get('parameters', []):
            node = parameter.get('default') or {}
            if node.get('kind') == 'number':
                values.append(node['value'])
    except Exception:   # a model that does not parse contributes no values: its numbers will then show as untraced, which is the safe direction
        pass
    untraced = quotes.untraced_numbers(text, values)
    return result({'untraced': untraced, 'ok': not untraced,
                   'note': 'Every number in the text matches a recorded or model value.' if not untraced else 'These numbers match no recorded or model value. Measure them, cite them, or remove them.'},
                  [source('ledger', source_path)])


def _rules(context, source_path):
    project = _project(context, source_path)
    try:
        cases = sorted(loadcases.read(context.root, project)['cases'])
        return result({'protected': protected.read(context.root, project), 'allowed_engagements': allowances.read(context.root, project), 'load_cases': cases,
                       'rejected_before': [{'pattern': row['pattern'], 'reason': row['reason']} for row in lessons.read(context.root, project)],
                       'note': 'A person set these. You may read them; you may not change them, and a step that touches a protected value is undone. rejected_before is what a person turned down earlier: do not propose it again without a new reason.'},
                      [source('project', f'{project}/harness')])
    except ValueError as error:
        raise ToolError(str(error)) from error


def register_tools():
    path = Param('source_path', 'string', 'The model, relative to the library, such as User Library/Project/Model.mt')
    register(Tool('evidence.read', 'Read the evidence', 'What the project currently knows about a model: each measured, cited or asserted value with its unit, where it came from, and whether the model has changed since it was measured.',
                  (path,), _evidence, access='read', returns='{known: [{id, kind, quantity, value, unit, stale, provenance}], chain}', example='evidence_read(source_path="User Library/Project/Model.mt")'))
    register(Tool('evidence.check_text', 'Check numbers in a text', 'Before writing a number into prose, check that every number in the text traces to a recorded or model value. Returns the numbers that do not.',
                  (path, Param('text', 'string', 'The text you intend to write')), _check_text, access='read', returns='{untraced, ok}', example='evidence_check_text(source_path="User Library/Project/Model.mt", text="The bracket weighs 1.2 kg.")'))
    register(Tool('project.rules', 'Read the project rules', 'The protected values, the allowed engagements (overlaps a person accepted) and the load cases of a project. They are a person\'s: read them, do not try to change them.',
                  (path,), _rules, access='read', returns='{protected, allowed_engagements, load_cases}', example='project_rules(source_path="User Library/Project/Model.mt")'))


register_tools()

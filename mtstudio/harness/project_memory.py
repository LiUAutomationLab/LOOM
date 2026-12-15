"""What a project holds for every assistant, in one place: the Brief (what must be true), the person's rules (protected values, allowed
engagements, rejected-before lessons) and the Chat's standing instructions and remembered facts.

The design agent already read the Brief and the rules; the Chat read only its own notes. `prompt_block` is the text both can put in the
model's instructions, so an assistant knows a limit or a protected value before it proposes, not only when a guard refuses it afterwards
(harness/guards.py stays the enforcement). `summary` is what the Agentic Project page shows.
"""
from __future__ import annotations

from mtstudio.harness import brief as briefs
from mtstudio.harness import guards
from mtstudio.harness import project_file

MAX_REQUIREMENTS = 20
MAX_RULES = 12
OP_TEXT = {'<=': 'at most', '<': 'below', '>=': 'at least', '>': 'above', '==': 'equal to', 'between': 'between', 'is_true': 'true', 'is_false': 'false'}


def requirement_text(row: dict) -> str:
    """One requirement in a line: R2 (must) Mass at most 1.2 kg."""
    op = row.get('op')
    if op in ('is_true', 'is_false'):
        limit = f'is {OP_TEXT[op]}'
    elif op == 'between':
        limit = f'between {row.get("limit"):g} and {row.get("limit_high"):g} {row.get("unit") or ""}'.strip()
    else:
        tolerance = f' ± {row["tolerance"]:g}' if row.get('tolerance') else ''
        limit = f'{OP_TEXT.get(op, op)} {row.get("limit"):g}{tolerance} {row.get("unit") or ""}'.strip()
    return f'{row["id"]} ({row.get("priority") or "must"}) {row["title"]}: {row.get("quantity") or ""} {limit}'.replace('  ', ' ')


def summary(root, project: str) -> dict:
    """The project's Brief and rules, read once. A file that cannot be read is named in `problems`, never silently skipped."""
    out = {'project': project, 'requirements': [], 'protected': [], 'allow': [], 'lessons': [], 'problems': []}
    if not project:
        return out
    try:
        brief = briefs.read(root, project)['brief']
        out['requirements'] = [row for row in brief.get('requirements', []) if row.get('status') != 'waived']
    except ValueError as error:
        out['problems'].append(str(error))
    rules = guards.read_rules(root, project)
    out.update(protected=rules['protected'], allow=rules['allow'], lessons=rules['lessons'])
    out['problems'] += rules['damaged']
    return out


def prompt_block(root, project: str) -> str:
    """The Brief, the rules and the project's PROJECT.md (harness/project_file.py) as instructions for a model; '' when the project has none."""
    found = summary(root, project)
    lines = []
    if found['requirements']:
        lines.append('The project\'s Brief (requirements the design is checked against; a change should not break one that passes):')
        lines += [f'- {requirement_text(row)}' for row in found['requirements'][:MAX_REQUIREMENTS]]
    if found['protected']:
        lines.append('Protected values: only the person changes these, and a change that touches one is refused. Make the change another way, or say it needs one of them:')
        lines += [f'- {row["pattern"]}' + (f' (only {", ".join(row["forbid"])} is refused)' if row.get('forbid') else '') + (f': {row["reason"]}' if row.get('reason') else '')
                  for row in found['protected'][:MAX_RULES]]
    if found['allow']:
        lines.append('Parts the person allows to overlap (never name a new part to match these):')
        lines += [f'- {row["a"]} with {row["b"]}' for row in found['allow'][:MAX_RULES]]
    if found['lessons']:
        lines.append('Proposals the person rejected before; do not propose them again unless the message gives a new reason:')
        lines += [f'- {row["pattern"]}' + (f' (because {row["reason"]})' if row.get('reason') else '') for row in list(reversed(found['lessons']))[:MAX_RULES]]
    if found['problems']:
        lines.append('Some project rules could not be read, so changes are refused until a person fixes them: ' + '; '.join(found['problems'])[:300])
    return (('\n\n' + '\n'.join(lines)) if lines else '') + project_file.prompt(root, project)


def project_block(root, source_path: str) -> str:
    return prompt_block(root, guards.project_of(source_path))

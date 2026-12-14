"""A draft of a drawing: the same shape as a model draft, so a run can propose edits to a drawing and a person can apply them.

A drawing is a document (`role Document; profile draw;`), not a model, so the Studio's model commands do not apply to it. The agent gets a small
closed set of drawing commands instead, each an edit of the drawing's own text, checked by drawing the sheet:

  sheet.set    one layout setting of the sheet block: size, orientation, projection, scale, spacing, hidden, iso
  views.add    one view statement: view, section, detail, auxiliary or broken, in the form the drawing language reads
  views.remove one view, section, detail, auxiliary or broken statement by its id

Dimension values, tolerances, notes, the descriptor (title, revision, status) and the part block are not reachable: values come from the model and
the status, above all `released`, is a person's. The evaluators drawing.redraw and drawing.layout judge every step, so an edit that breaks the
drawing is refused and an edit that makes it worse is seen.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from mtstudio.harness import evaluators

FORMS = ('view V5 back', 'section A of V1 at x 30 mm', 'detail B of V1 at (30 mm, 12 mm, 5 mm) radius 6 mm scale 5:1', 'auxiliary C of V1 normal (0, 1, 1)', 'broken x from 40 mm to 160 mm')   # the forms the drawing language reads
COMMANDS = {'sheet.set': {'summary': 'Set one layout setting of the sheet', 'params': 'key: size|orientation|projection|scale|spacing|hidden|iso; value'},
            'views.add': {'summary': 'Add a view, section, detail, auxiliary or broken view', 'params': 'statement, one of the forms: ' + '; '.join(FORMS)},
            'views.remove': {'summary': 'Remove a view by its id', 'params': 'id: for example V4 or A'}}
SHEET_KEYS = {'size', 'orientation', 'projection', 'scale', 'spacing', 'hidden', 'iso'}
KINDS = ('view', 'section', 'detail', 'auxiliary', 'broken')
STATEMENT = re.compile(r'(?P<kind>' + '|'.join(KINDS) + r')\s+(?P<id>[A-Za-z0-9][A-Za-z0-9_-]{0,23})\s+[^;{}]{1,240}')


def fingerprint(source: str) -> str:
    return hashlib.sha1(source.encode('utf-8')).hexdigest()[:12]


def is_drawing_source(source: str) -> bool:
    from mtstudio.studio.studio_drawings import is_drawing
    try:
        return bool(is_drawing(source))
    except Exception:   # not parseable as anything: not a drawing
        return False


def _block(source: str, name: str) -> dict:
    from mtstudio.language.mt_source_document import sections
    for row in sections(source):
        if row['name'] == name:
            return row
    raise ValueError(f'The drawing has no {name} block.')


def _statements(source: str) -> dict:
    """{id: statement text} of the views block."""
    body = _block(source, 'views')['body']
    return {found.group('id'): found.group(0).strip() for found in (STATEMENT.fullmatch(part.strip()) for part in body.split(';')) if found}


def _settings(source: str) -> dict:
    body = _block(source, 'sheet')['body']
    return {match.group(1): match.group(2).strip() for match in re.finditer(r'\b(\w+)\s+([^;]+);', body)}


class DrawingDraft:
    kind = 'drawing'

    def __init__(self, root, source_path: str, source: str | None = None):
        self.root, self.source_path = Path(root), source_path
        if source is None:
            file = self.root / source_path
            if not file.is_file():
                raise ValueError(f'There is no drawing at {source_path}.')
            source = file.read_text(encoding='utf-8-sig')
        if not is_drawing_source(source):
            raise ValueError('That is not a drawing: its descriptor must say role Document; profile draw;')
        self.base = self.source = source
        self.script: list[dict] = []
        self.modules: list = []
        self.parameters: list = []

    def refresh(self) -> None:
        return None

    @property
    def revision(self) -> str:
        return fingerprint(self.source)

    # -- commands ----------------------------------------------------------------------------------------------------------------
    def _checked(self, text: str) -> str:
        """The text if the drawing still parses and draws; otherwise the reason, as an error."""
        from mtstudio.studio import studio_drawings
        parsed = studio_drawings.parse_drawing(text)
        if parsed['problems']:
            raise ValueError('The drawing would no longer read: ' + '; '.join(parsed['problems'][:2]))
        reply = studio_drawings.render_drawing(self.root, self.source_path, source=text)
        if reply['problems']:
            raise ValueError('The drawing would no longer draw: ' + '; '.join(reply['problems'][:2]))
        return text

    def apply(self, command: str, params: dict | None = None) -> dict:
        params = params or {}
        if command not in COMMANDS:
            raise ValueError(f'{command!r} is not a drawing command. Drawing commands: {", ".join(sorted(COMMANDS))}.')
        if command == 'sheet.set':
            key, value = str(params.get('key', '')), str(params.get('value', '')).strip()
            if key not in SHEET_KEYS:
                raise ValueError(f'{key or "(none)"} is not a sheet setting an agent may change. Allowed: {", ".join(sorted(SHEET_KEYS))}.')
            if not value or any(char in value for char in ';{}'):
                raise ValueError(f'The value for {key} must be a plain value such as A3 or 1.4.')
            from mtstudio.studio.studio_drawings import set_block_field
            text, summary = set_block_field(self.source, 'sheet', key, value), f'Sheet {key} {value}'
        elif command == 'views.add':
            statement = str(params.get('statement', '')).strip().rstrip(';').strip()
            found = STATEMENT.fullmatch(statement)
            if not found:
                raise ValueError(f'A view statement starts with {", ".join(KINDS)}, then an id, then what the language reads, with no ; or braces. For example: section A of front at x 30 mm')
            if found.group('id') in _statements(self.source):
                raise ValueError(f'There is already a view called {found.group("id")}.')
            block = _block(self.source, 'views')
            body = block['body'].rstrip()
            text = self.source[:block['open'] + 1] + body + f'\n    {statement};\n  ' + self.source[block['end'] - 1:]
            summary = f'Added {found.group("kind")} {found.group("id")}'
        else:
            view = str(params.get('id', '')).strip()
            block = _block(self.source, 'views')
            existing = _statements(self.source)
            if view not in existing:
                raise ValueError(f'There is no view called {view!r}. Views: {", ".join(sorted(existing)) or "none"}.')
            body = re.sub(r'[ \t]*' + re.escape(existing[view]) + r'\s*;[ \t]*\r?\n?', '', block['body'], count=1)
            text = self.source[:block['open'] + 1] + body + self.source[block['end'] - 1:]
            summary = f'Removed {view}'
        self.source = self._checked(text)
        step = {'command': command, 'params': params, 'summary': summary, 'revision': self.revision}
        self.script.append(step)
        return step

    def undo(self) -> dict | None:
        if not self.script:
            return None
        removed, rest = self.script[-1], self.script[:-1]
        fresh = DrawingDraft(self.root, self.source_path, self.base)
        for step in rest:
            fresh.apply(step['command'], step['params'])
        self.source, self.script = fresh.source, fresh.script
        return removed

    # -- what a person and the harness read ----------------------------------------------------------------------------------------
    def diff(self) -> dict:
        """The change in the vocabulary the harness already reads: settings as bindings, views as added or removed objects."""
        before, after = _settings(self.base), _settings(self.source)
        views_before, views_after = _statements(self.base), _statements(self.source)
        bindings = [{'slot': f'sheet.{key}', 'before': before.get(key), 'after': after.get(key)} for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)]
        label = lambda name, text: {'symbol': f'views.{name}', 'kind': 'View', 'type': text.split()[0], 'section': 'views'}
        added = [label(name, views_after[name]) for name in sorted(set(views_after) - set(views_before))]
        removed = [label(name, views_before[name]) for name in sorted(set(views_before) - set(views_after))]
        changed = [{**label(name, views_after[name]), 'fields': [{'field': 'expression_text', 'before': views_before[name], 'after': views_after[name]}]} for name in sorted(set(views_before) & set(views_after)) if views_before[name] != views_after[name]]
        parts = [f'{verb} {", ".join(row["symbol"].split(".", 1)[1] for row in rows)}' for verb, rows in (('added', added), ('removed', removed), ('changed', changed)) if rows]
        if bindings:
            parts.append(', '.join(f'sheet {row["slot"].split(".", 1)[1]} {row["before"]} -> {row["after"]}' for row in bindings))
        return {'added': added, 'removed': removed, 'changed': changed, 'bindings': bindings, 'parameters_changed': [], 'summary': '; '.join(parts) or 'No change to the sheet or its views.', 'errors': {}}

    def context(self) -> evaluators.Context:
        """An evaluator context that measures this draft's text: no model is built, the drawing evaluators draw the sheet from the source."""
        return evaluators.Context(self.root, self.source_path, loader=lambda context: ([], []), revision=self.revision, source=self.source)

    def proposal(self) -> dict:
        return {'source_path': self.source_path, 'base_revision': fingerprint(self.base), 'revision': self.revision,
                'script': [{key: step[key] for key in ('command', 'params', 'summary')} for step in self.script], 'diff': self.diff() if self.script else None, 'changed': self.source != self.base}

    @classmethod
    def replay(cls, root, source_path: str, base: str, script: list[dict]) -> tuple['DrawingDraft', list[dict]]:
        draft, failed = cls(root, source_path, base), []
        for step in script:
            try:
                draft.apply(step['command'], step.get('params'))
            except ValueError as error:
                failed.append({**{key: step[key] for key in ('command', 'params', 'summary') if key in step}, 'error': str(error)})
        return draft, failed

    def description(self) -> str:
        """What the agent is shown instead of a module and parameter list."""
        settings = _settings(self.source)
        views = _statements(self.source)
        return ('Forms of a view statement (views_add): ' + '; '.join(FORMS) + '\n\nSheet settings:\n' + '\n'.join(f'- {key} {value}' for key, value in settings.items()) + '\n\nViews:\n' + '\n'.join(f'- {text}' for text in views.values()))


def open_draft(root, source_path: str, source: str | None = None):
    """The right draft for a file: a drawing draft for a drawing, a model draft for anything else."""
    from mtstudio.harness.draft import Draft
    if source is None:
        file = Path(root) / source_path
        text = file.read_text(encoding='utf-8-sig') if file.is_file() else ''
    else:
        text = source
    if text and is_drawing_source(text):
        return DrawingDraft(root, source_path, source)
    return Draft(root, source_path, source)

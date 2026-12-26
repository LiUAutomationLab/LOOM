"""A draft: a model being changed in memory by the same commands the buttons run, and never written to disk.

Every action in the Studio (a ribbon button, a dialog, the palette) is a named command in `studio_commands.COMMANDS`: a pure
function from MT source text to new source text, compiled before it returns, editing only the spans it touches. A draft applies
those commands one at a time to a copy of the source and keeps the list. That list is the **edit script**, and it is what makes a
proposal different from a text diff:

  * it is **reviewable** in the words of the app ("insert Extrude as ribs", "set width to 40 mm"), not as changed lines;
  * it is **replayable**: applied to a newer base it re-does the same edits, which is a semantic merge;
  * it is **checkable** at every step, because each command either gives valid source or raises;
  * it is **the agent's whole vocabulary**: an agent cannot write text, only call commands, so it cannot produce a malformed file.

Nothing here saves. A person approves a proposal; only then does the same script run against the real file.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from mtstudio.harness import evaluators

NOT_DRAFTABLE = {'module.extract', 'component.make_subassembly', 'component.move_level', 'component.new_part', 'component.from_block', 'component.pose', 'component.save_out', 'component.link', 'links.keep', 'component.reach', 'component.tab_slot'}   # writes a new class file into the library: not offered as a plain draft command
FILE_STEPS = {'module.extract', 'component.make_subassembly'}      # ...but file_extract_part and assembly_group take them (harness/file_tools.py, assembly_tools.py), and a proposal with it replays (the class is then there, same text)
READ_ONLY = {'commands.list', 'module.describe', 'module.catalog', 'module.symbols', 'module.list', 'draft.lists', 'parameter.list', 'document.get', 'inspect.sweep', 'pick.words'}


def fingerprint(source: str) -> str:
    return hashlib.sha1(source.encode('utf-8')).hexdigest()[:12]


def editing_commands() -> dict:
    """The commands that change a model: id -> (summary, parameters). Read-only commands are not offered for drafting."""
    from mtstudio.studio.studio_commands import COMMANDS
    return {key: {'summary': row[0], 'params': row[1]} for key, row in COMMANDS.items() if key not in READ_ONLY and key not in NOT_DRAFTABLE and row[2] is not None}


def inside_library(root, source_path: str) -> str:
    """The path as given, once it is known to stay inside the library: no '..' and no absolute path that leaves it (TL-002)."""
    text = str(source_path or '').replace('\\', '/')
    base = Path(root).resolve()
    try:
        (base / text).resolve().relative_to(base)
    except ValueError:
        raise ValueError(f'{source_path} is outside the model library.') from None
    if any(part == '..' for part in Path(text).parts):
        raise ValueError(f'{source_path} goes up a folder (..): use the path from the library root.')
    return source_path


class Draft:
    kind = 'model'
    only = None      # "change only this": what refuses an edit outside the marked part (change_only.hold)

    def __init__(self, root, source_path: str, source: str | None = None):
        self.root = Path(root)
        self.source_path = source_path
        if source is None:
            file = self.root / inside_library(self.root, source_path)
            if not file.is_file():
                raise ValueError(f'There is no model at {source_path}.')
            from mtstudio.language.mt_source_document import read_source
            source = read_source(file)   # exactly as on disk, line endings included: the commands and the save's content hash both expect that
        self.base = self.source = source
        self.script: list[dict] = []
        self._before: list[tuple] = []      # (a step, the draft as it was before it, the source it left): what undo goes back to
        self.refresh()

    def refresh(self) -> None:
        """Read the modules and parameters from the source as it is now."""
        from mtstudio.studio.studio_commands import list_modules, list_parameters
        self.modules, self.parameters = list_modules(self.source), list_parameters(self.source)

    @property
    def revision(self) -> str:
        return fingerprint(self.source)

    def apply(self, command: str, params: dict | None = None) -> dict:
        """Run one editing command on the draft. Raises ValueError (with the compiler's reason) if the result would not be valid."""
        if command not in editing_commands() and command not in FILE_STEPS:
            raise ValueError(f'{command!r} is not an editing command. Editing commands: {", ".join(sorted(editing_commands()))}.')
        from mtstudio.studio.studio_commands import run_command
        result = run_command(self.root, {'command': command, 'params': params or {}, 'source': self.source, 'source_path': self.source_path})
        if result['source'] == self.source and command not in FILE_STEPS:   # it changed nothing: no step, so no empty proposal or undo (TL-021)
            return {'command': command, 'params': params or {}, 'summary': f'No change: {result.get("summary") or command} left the draft as it was.',
                    'revision': self.revision, 'unchanged': True}
        refused = self.only.refuse(result['source']) if self.only is not None else ''
        if refused:
            raise ValueError(refused)
        was = (self.source, self.modules, self.parameters)
        self.source = result['source']
        self.modules, self.parameters = result.get('modules', []), result.get('parameters', [])
        step = {'command': command, 'params': params or {}, 'summary': result.get('summary', ''), 'revision': self.revision}
        self.script.append(step)
        self._before.append((step, was, self.source))
        return step

    def undo(self) -> dict | None:
        """Take the last command back: the draft as it was before it, or, when that was not kept, the rest replayed on the base. Replaying for every step of a batch
        that failed took the agent of a pen's barrel 105 s (2026-12-17)."""
        if not self.script:
            return None
        if self._before and self._before[-1][0] is self.script[-1] and self._before[-1][2] == self.source:
            self.script = self.script[:-1]
            step, (self.source, self.modules, self.parameters), _ = self._before.pop()
            return step
        removed, rest = self.script[-1], self.script[:-1]
        fresh = Draft(self.root, self.source_path, self.base)
        for step in rest:
            fresh.apply(step['command'], step['params'])
        self.source, self.script, self._before = fresh.source, fresh.script, fresh._before
        self.refresh()
        return removed

    def diff(self) -> dict:
        from mtstudio.studio.studio_versions import semantic_diff
        return semantic_diff(self.root, self.source_path, self.base, self.source)

    def context(self) -> evaluators.Context:
        """An evaluator context that measures this draft, not the file on disk."""
        def build(context):
            from mtstudio.studio.studio_library_workspace import evaluate_library_workspace
            result = evaluate_library_workspace(self.root, {'source_path': self.source_path, 'source': self.source})
            wireframe = result.get('wireframe', {})
            context.port_results = wireframe.get('port_results')
            context.program_trace = wireframe.get('program_trace')
            return wireframe.get('meshes', []), result.get('warnings', [])
        return evaluators.Context(self.root, self.source_path, loader=build, revision=self.revision, source=self.source)

    def proposal(self) -> dict:
        """What a person reviews: the base it applies to, the edit script, and the model-level diff."""
        return {'source_path': self.source_path, 'base_revision': fingerprint(self.base), 'revision': self.revision,
                'script': [{key: step[key] for key in ('command', 'params', 'summary')} for step in self.script], 'diff': self.diff() if self.script else None,
                'changed': self.source != self.base}

    @classmethod
    def replay(cls, root, source_path: str, base: str, script: list[dict]) -> tuple['Draft', list[dict]]:
        """Apply an edit script to a base (often a newer one than it was made on). Returns the draft and the steps that no longer apply."""
        draft, failed = cls(root, source_path, base), []
        for step in script:
            try:
                draft.apply(step['command'], step.get('params'))
            except ValueError as error:
                failed.append({**{key: step[key] for key in ('command', 'params', 'summary') if key in step}, 'error': str(error)})
        return draft, failed

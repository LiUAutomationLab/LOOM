"""A part renamed in its assembly gives its output the new name too, so the 3D label and an export say what the Browser says (gap audit AS-100)."""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask, sections
from mtstudio.language.path_scope import mt_files

OUTPUT = re.compile(r'\boutput\s+[\w<>, ]+?\s+(\w+)\s+source\s+(?:steps|algorithm)\.(\w+)\b')


def _made_from(source: str, step: str, name: str) -> bool:
    """Whether `step` is the part `name`, or reads it through mates, places and materials."""
    from mtstudio.studio.studio_commands import _rows
    rows, seen, todo = _rows(source), set(), [step]
    while todo:
        key = todo.pop()
        if key == name:
            return True
        if key not in seen and key in rows:
            seen.add(key)
            todo += [word for start, end in rows[key]['binding_spans'].values() for word in re.findall(r'(?<![\w.])([A-Za-z_]\w*)(?=\.)', source[start:end])]
    return False


def readers(root, path: str, output: str) -> list[str]:
    """The other files of the library that use this file's class and read that output by name."""
    from mtstudio.studio.workspace_cache import qualified_name
    if not path.startswith('User Library/'):
        return []
    cls, found = qualified_name(path), []
    used = re.compile(r'\bmodule\s+' + re.escape(cls) + r'(?:\.Variant_\w+)?\s+(\w+)')
    for file in sorted(mt_files((Path(root) / 'User Library'))):
        relative = file.relative_to(root).as_posix()
        if relative == path:
            continue
        try:
            text = file.read_text(encoding='utf-8-sig')
        except (OSError, UnicodeDecodeError):
            continue
        if cls in text and any(re.search(r'(?<![\w.])' + re.escape(name) + r'\.' + re.escape(output) + r'\b', mask(text)) for name in used.findall(text)):
            found.append(relative)
    return found


def rename_output(root, path: str, source: str, old: str, new: str) -> tuple[str, str]:
    """(source, what to add to the message): the output called `old` that shows the part now called `new` takes its name. An output another file reads
    keeps its name, and so does one when the new name is taken."""
    section = next((row for row in sections(source) if row['name'] == 'methodSignature'), None)
    if not section:
        return source, ''
    found = list(OUTPUT.finditer(mask(source), section['open'], section['end']))
    mine = next((row for row in found if row[1] == old and _made_from(source, row[2], new)), None)
    if not mine:
        return source, ''
    if any(row[1] == new for row in found):
        return source, f'. Its output is still called {old}: another output is called {new}'
    used = readers(root, path, old)
    if used:
        return source, f'. Its output is still called {old}: {", ".join(used)} read{"s" if len(used) == 1 else ""} it by that name'
    return source[:mine.start(1)] + new + source[mine.end(1):], ''

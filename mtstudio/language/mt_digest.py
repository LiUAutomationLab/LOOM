"""A compact reading of an MT file, for a language model (or anyone reading fast).

An MT file repeats itself: `module Geometry.Hardware.HoleWizard hole2;` and then `hole2.solid = ...;`, `hole2.at = ...;` one line each, the instance name on every
line and the full class path on every module. The digest says the same thing once per module:

    hole2: HoleWizard(solid=hole1.solid, at=Pick(40 mm, 10 mm, 6 mm, 0, 0, 1))

Nothing is invented and nothing is dropped that carries a value: every binding is listed, in order, and an input a module does not bind is simply not
listed (the class default applies). Statements that are not modules or their bindings (let, for, if, append, output lines) are kept, collapsed to one line.
The descriptor, signature and configuration are kept as they are. The file itself is unchanged; this is a view.

`module_text(source, name)` gives the exact original lines of one module, for when the digest is not enough.
"""
from __future__ import annotations

import re

from mtstudio.language.mt_source_document import mask, sections, statements

MODULE = re.compile(r'^\s*module\s+([\w.]+(?:\s*<[^>]*>)?)\s+([A-Za-z_]\w*)\s*;\s*$', re.DOTALL)
ASSIGNMENT = re.compile(r'^\s*([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*=\s*(.+?)\s*;\s*$', re.DOTALL)
KEEP = ('descriptor', 'naturalLanguage', 'methodSignature', 'configuration')
LEGEND = ('Compact view of the MT source. `name: Class(port=value, ...)` is `module <full class> name;` followed by its `name.port = value;` lines; '
          'a port that is not listed is not set, so the class default applies. Other statements are kept as written, on one line.')


def _squash(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()


def _short(full: str) -> str:
    return re.sub(r'<.*>$', '', full).split('.')[-1] + ('<' + full.split('<', 1)[1] if '<' in full else '')


def digest_algorithm(body: str) -> tuple[list[str], dict[str, str]]:
    """The algorithm's lines in compact form, and the classes they name: {short: full}."""
    order: list[str] = []          # module names and other statements, in file order
    modules: dict[str, dict] = {}
    for text in statements(body):
        stripped = re.sub(r'^(\s*//[^\n]*\n)+', '', text)               # a comment above a statement stays with the statement's neighbours, not the digest
        comments = [line.strip() for line in text.split('\n') if line.strip().startswith('//')] if stripped != text else []
        found = MODULE.match(mask(stripped)) and MODULE.match(stripped)
        if found:
            name = found.group(2)
            modules[name] = {'class': found.group(1).strip(), 'bindings': []}
            order.extend(('# ' + comment) for comment in comments)
            order.append(name)
            continue
        bound = ASSIGNMENT.match(stripped)
        if bound and bound.group(1) in modules and '{' not in mask(stripped):
            modules[bound.group(1)]['bindings'].append(f'{bound.group(2)}={_squash(bound.group(3))}')
            continue
        order.extend(('# ' + comment) for comment in comments)
        order.append(_squash(stripped))
    classes: dict[str, str] = {}
    clash: set[str] = set()
    for row in modules.values():
        short = _short(row['class'])
        if short in classes and classes[short] != row['class']:
            clash.add(short)
        classes.setdefault(short, row['class'])
    lines = []
    for item in order:
        if item.startswith('# '):
            lines.append('  ' + item[2:])
        elif item in modules:
            row = modules[item]
            label = row['class'] if _short(row['class']) in clash else _short(row['class'])
            lines.append(f"  {item}: {label}({', '.join(row['bindings'])})")
        else:
            lines.append('  ' + item)
    return lines, {short: full for short, full in classes.items() if short not in clash and '.' in full}


def digest(source: str) -> str | None:
    """The compact reading of a whole file, or None when it cannot be split into sections."""
    try:
        rows = sections(source)
    except ValueError:
        return None
    if not rows:
        return None
    parts, classes = [], {}
    for row in rows:
        if row['name'] in KEEP:
            parts.append(source[row['start']:row['end']].strip())
        elif row['name'] == 'algorithm':
            lines, found = digest_algorithm(row['body'])
            classes.update(found)
            parts.append('algorithm {\n' + '\n'.join(lines) + '\n  }')
        else:
            parts.append(_squash(source[row['start']:row['end']]))
    pieces = [source[:rows[0]['start']].rstrip()]
    if classes:
        pieces.append('// Classes: ' + '; '.join(f'{short} = {full}' for short, full in sorted(classes.items())))
    pieces.append('\n\n'.join(parts))
    return '\n'.join(pieces) + '\n}'


def module_text(source: str, name: str) -> str | None:
    """The original lines of one module: its `module` statement and every `name.port = value;` that follows it, as written."""
    try:
        rows = sections(source)
    except ValueError:
        return None
    for row in rows:
        if row['name'] != 'algorithm':
            continue
        out, active = [], False
        for text in statements(row['body']):
            stripped = re.sub(r'^(\s*//[^\n]*\n)+', '', text)
            found = MODULE.match(stripped)
            if found:
                active = found.group(2) == name
            bound = ASSIGNMENT.match(stripped)
            if active and (found or (bound and bound.group(1) == name)):
                out.append(stripped.strip())
        return '\n'.join(out) if out else None
    return None

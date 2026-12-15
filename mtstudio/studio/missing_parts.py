"""An assembly whose part file is gone, or does not read, still opens (gap audit 2026-12-13, AS-103): the rest is drawn, and the window asks where
the part is. Until 2026-12-13 one missing file stopped the whole build ("Unavailable or ambiguous method class Asm.Gone").

`without` gives the text the build uses instead: the part, what is made from it and its outputs are blanked (the lines stay where they are), and a
part that was only mated to it stands where its own place puts it. The result keeps an evaluation_error, as an assembly with a bad mate does, so a
check, an export or an agent never takes it for the whole assembly.

  component.missing    read: [{name, class, why, suggestions: [class]}] of the parts whose file is not there
  component.find_part  {name, class}: every part of that missing class uses the class given"""
from __future__ import annotations

import re
from pathlib import Path

from mtstudio.language.mt_source_document import mask, sections

BARE = r'(?<![\w.])'


def _bare_class(name: str) -> str:
    return re.sub(r'\.Variant_\w+$', '', str(name).split('<')[0])


def missing_in(source: str, catalog: dict, root: Path) -> list[dict]:
    """The steps of an assembly whose class is a library file that is not there or does not read: [{name, class, why, suggestions}]."""
    if not re.search(r'\brole\s+"?Assembly\b', source):
        return []
    from mtstudio.studio.studio_commands import _rows
    known = {method.get('qualified_class') for method in catalog.get('methods', [])}
    standard = {path.name for path in (Path(root) / 'Standard Library').iterdir() if path.is_dir()} if (Path(root) / 'Standard Library').is_dir() else set()
    by_class = {method.get('qualified_class'): method for method in catalog.get('methods', [])}
    found = []
    for name, row in _rows(source).items():
        cls = _bare_class(row['class'])
        first = cls.split('.')[0]
        if '.' not in cls or first in standard:
            continue
        if cls in known:
            lost = _lost_inside(root, cls, by_class, known, standard, set())
            if lost:
                found.append({'name': name, 'class': cls, 'why': f'{lost[1]}, a part in it, is not there', 'inside': lost[0], 'suggestions': []})
            continue      # a Standard Library class that is not there is a slip in the text, not a lost file
        problem = next((text for text in catalog.get('problems', []) if text.split(': ', 1)[0].endswith('/' + cls.rsplit('.', 1)[-1] + '.mt')
                        and text.startswith(f'User Library/{first}/')), '')
        short = cls.rsplit('.', 1)[-1].lower()
        near = sorted(other for other in known if other and not other.startswith(tuple(f'{folder}.' for folder in standard)) and other.rsplit('.', 1)[-1].lower() == short)
        found.append({'name': name, 'class': cls, 'why': f'its file does not read ({problem.split(": ", 1)[-1]})' if problem else 'its file is not there', 'suggestions': near[:5]})
    return found


def _lost_inside(root, cls, by_class, known, standard, seen) -> tuple[str, str] | None:
    """(file, class) of a missing part in a sub-assembly, or in one of its own sub-assemblies."""
    method = by_class.get(cls) or {}
    if cls in seen or not (method.get('method_signature') or {}).get('assembly'):
        return None
    seen.add(cls)
    try:
        text = mask((Path(root) / method['source_path']).read_text(encoding='utf-8-sig'))
    except (OSError, KeyError):
        return None
    for match in re.finditer(r'\bmodule\s+([A-Za-z_]\w*(?:\.\w+)+)', text):
        inner = _bare_class(match[1])
        if inner.split('.')[0] in standard:
            continue
        if inner not in known:
            return method['source_path'], inner
        if deeper := _lost_inside(root, inner, by_class, known, standard, seen):
            return deeper
    return None


def without(source: str, names: list[str]) -> tuple[str, list[str], list[str]]:
    """(the text with those steps blanked, the other steps left out with them, the mates that hold nothing until they are back)."""
    from mtstudio.studio.assembly_mates import is_mate
    from mtstudio.studio.studio_commands import OUTPUT_LINE, _ranges, _rows
    rows, gone, stands = _rows(source), list(names), {}
    values, shorter = _values(source), {}      # `let x = ...;` lines: one that reads a missing part goes too, and a list only loses that part
    added = [(match[1], match[2], match.span()) for match in re.finditer(r'\bappend\s+([^;]+?)\s+to\s+(\w+)\s*;', mask(source))]      # `append x.solid to list;`
    fed = lambda key: any(into == key and not any(reads(text, name) for name in gone) for text, into, _span in added)
    reads = lambda text, name: re.search(BARE + re.escape(name) + (r'\b' if name in values else r'\.'), mask(text))
    changed = True
    while changed:
        changed = False
        for key, (start, end) in values.items():
            text = shorter.get(key, source[start:end])
            if key not in gone and shorter.get(key) == '[]' and not fed(key):
                gone.append(key)
                changed = True
                continue
            if key in gone or not any(reads(text, name) for name in gone if name != key):
                continue
            changed = True
            items = _items(text)
            kept = [item for item in items or [] if not any(reads(item, name) for name in gone)]
            if kept or (items and fed(key)):      # a list that steps add to stays, empty, for the ones that are left
                shorter[key] = '[' + ', '.join(kept) + ']'
            else:
                gone.append(key)
        for key, row in rows.items():
            if key in gone or key in stands:
                continue
            texts = {port: source[a:b].strip() for port, (a, b) in row['binding_spans'].items()}
            hit = {port for port, text in texts.items() if any(reads(text, name) for name in gone)}
            if not hit:
                continue
            changed = True
            if is_mate({'class': row['class']}) and 'solid' in texts and not hit & {'solid', 'solids', 'others'}:
                stands[key] = {'solid': texts['solid'], **({'solids': texts['solids']} if 'solids' in texts else {})}      # what it moved stays where it was before it
            else:
                gone.append(key)
    blank = lambda text: re.sub(r'[^\r\n]', ' ', text)
    cuts = [span for key in [*gone, *stands] if key in rows for span in _ranges(source, rows[key])]
    cuts += [(source.rindex('let', 0, values[key][0]), values[key][1] + 1) for key in gone if key in values]
    cuts += [span for text, into, span in added if into in gone or any(reads(text, name) for name in gone)]
    signature = next(row for row in sections(source) if row['name'] == 'methodSignature')
    quiet = mask(source)
    for match in OUTPUT_LINE.finditer(quiet, signature['open'], signature['end']):
        if match.group(4) in gone:
            cuts.append((match.start(), match.end()))
    for match in re.finditer(r'\boutput\s+[^;]*\b(?:steps|algorithm)\.(\w+)[^;]*;', quiet[:signature['end']]):
        if match[1] in gone and (match.start(), match.end()) not in cuts:
            cuts.append((match.start(), match.end()))
    out = source
    changes = [(start, end, blank(source[start:end])) for start, end in set(cuts)] + [(*values[key], text) for key, text in shorter.items() if key not in gone]
    for start, end, text in sorted(changes, reverse=True):
        out = out[:start] + text + out[end:]
    for key in reversed(list(stands)):      # the mate written last first: its own `solid` may be an earlier mate's
        for port, text in stands[key].items():
            out = re.sub(BARE + r'((?:steps|algorithm)\.)?' + re.escape(f'{key}.{port}') + r'\b', lambda match: (match[1] or '') + text, out)
    return out, [key for key in gone if key not in names and key not in values], list(stands)


def _values(source: str) -> dict[str, tuple[int, int]]:
    """{name: where its expression stands} of the `let` lines."""
    return {match[1]: match.span(2) for match in re.finditer(r'\blet\s+[\w<>, .]+?\s+(\w+)\s*=\s*([^;]*)(?=;)', mask(source))}


def _items(text: str) -> list[str] | None:
    """The items of a list literal, or None for any other expression."""
    text = text.strip()
    if not (text.startswith('[') and text.endswith(']')):
        return None
    inner, items, depth, start = text[1:-1], [], 0, 0
    quiet = mask(inner)
    for index, char in enumerate(quiet):
        depth += (char in '([{') - (char in ')]}')
        if depth < 0:
            return None      # `[a] + [b]`: not one list
        if char == ',' and depth == 0:
            items.append(inner[start:index].strip())
            start = index + 1
    items.append(inner[start:].strip())
    return [item for item in items if item]


def words(rows: list[dict], more: list[str], loose: list[str]) -> str:
    first = rows[0]
    text = f'{first["name"]} is left out: {first["why"]} ({first["class"]})' if len(rows) == 1 else \
        f'{len(rows)} parts are left out, their files are not there or do not read: {", ".join(f"{row["name"]} ({row["class"]})" for row in rows)}'
    return text + (f'. Left out with {"it" if len(rows) == 1 else "them"}: {", ".join(more)}' if more else '') + (f'. Off until then: {", ".join(loose)}' if loose else '')


def built_without(root, source: str, catalog: dict, build) -> dict | None:
    """The workspace of the assembly with its missing parts left out, or None when that is not what is wrong. build(text) makes a workspace."""
    try:
        rows = missing_in(source, catalog, Path(root))
        if not rows:
            return None
        text, more, loose = without(source, [row['name'] for row in rows])
        result = build(text)
    except (ValueError, KeyError, StopIteration):
        return None
    if result.get('definition_only') or result.get('compilation_error'):
        return None
    said = words(rows, more, loose)
    also = result.get('evaluation_error')
    return {**result, 'source': source, 'missing_parts': rows, 'evaluation_error': said + (f'. Also: {also}' if also else ''), 'warnings': [said, *(result.get('warnings') or [])]}


def still_allowed(root, result: dict, before: str) -> bool:
    """An edit of an assembly with missing parts is kept when nothing else is wrong and it misses no part it did not miss before."""
    rows = result.get('missing_parts')
    if not rows or '. Also: ' in str(result.get('evaluation_error')):
        return False
    from mtstudio.studio.studio_commands import _current_catalog
    known = {row['class'] for row in missing_in(before, _current_catalog(Path(root)), Path(root))}
    return all(row['class'] in known for row in rows)


def component_missing(root, payload: dict) -> dict:
    from mtstudio.studio.studio_commands import _current_catalog
    return {'missing': missing_in(payload['source'], _current_catalog(Path(root)), Path(root))}


def find_part(root, source: str, params: dict) -> tuple[str, str, dict]:
    from mtstudio.studio.studio_commands import _apply, _method, _row, _rows
    name, wanted = str(params.get('name') or ''), str(params.get('class') or '').strip()
    old = _bare_class(_row(source, name)['class'])
    if not wanted:
        raise ValueError(f'Say which part {name} is (class)')
    _method(root, wanted)
    edits, names = [], []
    for key, row in _rows(source).items():
        if _bare_class(row['class']) == old:
            match = re.compile(BARE + re.escape(old) + r'(?![\w])').search(source, row['span'][0], row['span'][1])
            edits.append((match.start(), match.end(), wanted))
            names.append(key)
    return _apply(source, edits), f'{", ".join(names)} {"is" if len(names) == 1 else "are"} {wanted} now', {'names': names}


READ_COMMANDS = {'component.missing': ('The parts of this assembly whose file is not there, with parts of the same name elsewhere', '', component_missing)}
EDIT_COMMANDS = {'component.find_part': ('Say where a missing part is: every part of that class uses the class given', 'name; class', find_part)}

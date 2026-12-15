"""Write a table compactly, and say how it is to be read (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

A table printed as rows repeats itself: the same label down a block, the same value under two columns, the same dash everywhere a combination is not allowed. This module
looks at a table as a function from dimensions to values and proposes the short form:

    table T "Torque" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" {     the table as a function, declared once after its title
      Steel.* = "3.4 - 4.8";                      * stands for every member of that axis, so one line replaces several rows
    rest = "-" means none;                      what every combination not stated holds, and what the symbol means

It only proposes: the text it returns is not written anywhere. The proposal expands back to exactly the rows it came from (`expand_check`), so nothing is lost, and when
the table has nothing to gain (no text key columns, rows that repeat a combination) it says so instead of guessing.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from mtstudio.documents import looks, tables

PLAIN_NUMBER = re.compile(r'^[-+]?\d+(?:\.\d+)?$')
MEANING = {'-': 'none', '–': 'none', '—': 'none', 'n/a': 'none', 'na': 'none', 'not allowed': 'forbidden', 'not recommended': 'discouraged', 'none': 'none', 'x': 'none', '×': 'none'}
ABSENCE_WORDS = {'-', '–', '—', 'n/a', 'na', 'not allowed', 'not recommended', 'none', 'x', '×'}


IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
RESERVED = {'columns', 'row', 'axis', 'values', 'cell', 'rest', 'read', 'grid', 'view', 'look', 'mark', 'means', 'applies', 'review', 'at', 'confidence', 'all', 'by', 'from', 'default', 'when', 'key', 'absent', 'between', 'on',
            'verifies', 'derivedFrom', 'about', 'quotes', 'binds', 'controls', 'limit', 'verify'}


def _m(word: str) -> str:
    """A name or member written bare when it is one plain word (Steel, M5, 12), in double quotes otherwise (\"Single fault\", \"Non-isolated\")."""
    return word if (IDENT.match(word) or word.isdigit()) and word not in RESERVED else json.dumps(word, ensure_ascii=False)


def _text(value: str) -> str:
    return value if PLAIN_NUMBER.match(value) else json.dumps(value, ensure_ascii=False)


def _tail(row: dict) -> str:
    words = ''.join(f' mark {json.dumps(marker)}' for marker in row.get('marks') or [])
    for condition in row.get('applies') or []:
        words += f" applies when {json.dumps(condition['text'])}" if condition.get('kind') == 'text' else f" applies when {condition['text']}"
    if row.get('review'):
        words += f" review {row['review']}"
    return words


def propose(table: dict) -> dict:
    """The compact form of a parsed table: {'source', 'axes', 'lines_before', 'lines_after', 'notes'} or {'source': None, 'reason'}."""
    if table.get('axes'):
        return {'source': None, 'reason': 'The table is already written with axes.'}
    columns, rows = table.get('columns') or [], table.get('rows') or []
    names = table.get('column_names') or columns
    if not rows:
        return {'source': None, 'reason': 'The table has no rows.'}
    def is_key(i):   # a column of plain text with no unit in its heading
        return columns[i] == names[i] and all(not row['cells'][i].get('typed') and (row['cells'][i].get('text') or '').strip() for row in rows)
    key_columns = []
    for i in range(len(columns)):   # the leading run of text columns are the axes; the first column that holds numbers starts the values
        if not is_key(i):
            break
        key_columns.append(i)
    value_columns = [i for i in range(len(columns)) if i not in key_columns]
    if not key_columns or not value_columns:
        return {'source': None, 'reason': 'No leading text columns to use as axes, or no value column: the table is already as short as it can be written.'}
    combos = [tuple(row['cells'][i]['text'].strip() for i in key_columns) for row in rows]
    plain = [row for row in rows if not (row.get('marks') or row.get('applies') or row.get('review'))]
    repeated = [row for combo, row in zip(combos, rows) if combos.count(combo) > 1]
    if repeated and not all(row.get('applies') for row in repeated):
        return {'source': None, 'reason': 'Some combinations of the key columns appear in more than one row and no condition tells them apart: say which rows hold in which situation first.'}
    axes = []
    for position, i in enumerate(key_columns):
        members = list(dict.fromkeys(combo[position] for combo in combos))
        axes.append({'name': columns[i], 'members': members})
    value_signature = lambda row: tuple((row['cells'][i].get('text') or '').strip() for i in value_columns)
    # one statement for each row; rows that carry marks, conditions or a review stay as they are, the others may merge into `all` lines
    free = {combo: row for combo, row in zip(combos, rows) if row in plain}
    kept = [(combo, row) for combo, row in zip(combos, rows) if row not in plain]
    statements = [(list(combo), value_signature(row), '') for combo, row in free.items()]
    changed = True
    while changed:   # merge, axis by axis, the lines that agree on everything else and cover every member of that axis
        changed = False
        for position in range(len(axes) - 1, -1, -1):
            members = axes[position]['members']
            if len(members) < 2:
                continue
            groups = {}
            for k, (key, signature, _) in enumerate(statements):
                groups.setdefault((tuple(key[:position]), tuple(key[position + 1:]), signature), []).append(k)
            for (before, after, signature), ids in groups.items():
                if {statements[k][0][position] for k in ids} == set(members) and len(ids) == len(members) and None not in {statements[k][0][position] for k in ids}:
                    first = min(ids)
                    statements[first] = ([*before, None, *after], signature, '')
                    for k in sorted(ids, reverse=True):
                        if k != first:
                            del statements[k]
                    changed = True
                    break
            if changed:
                break
    rest, rest_note = None, None
    candidates = Counter(sig for _, sig, _ in statements if len(sig) == 1 and sig[0].casefold() in ABSENCE_WORDS)
    if candidates:   # the same absence symbol on several lines becomes `rest` when the lines that state it are more than the other lines would save
        signature, count = candidates.most_common(1)[0]
        if count >= 2:
            rest = signature
            statements = [item for item in statements if item[1] != signature]
    meaning_of = MEANING
    old = table.get('read') or {}
    meanings = {**{k: v for k, v in meaning_of.items()}, **{k.casefold(): v for k, v in (old.get('absent') or {}).items()}}
    # the table as a function, written once after its title: the axes with their members, then what a cell holds
    out = ['(' + '; '.join(f'{_m(axis["name"])} = ' + ', '.join(_m(member) for member in axis['members']) for axis in axes) + ') -> ' + ', '.join(_m(columns[i]) for i in value_columns)]
    means_done, marks_done = set(), set()

    def means_tail(signature):   # `means forbidden` beside the first line that prints a symbol, when that line holds nothing else that is text
        texts = {v for v in signature if v and not PLAIN_NUMBER.match(v) and not tables.parse_value(v)}
        if len(texts) == 1:
            symbol = next(iter(texts))
            if symbol.casefold() in ABSENCE_WORDS and symbol not in means_done:
                means_done.add(symbol)
                return f' means {meanings.get(symbol.casefold(), "none")}'
        return ''

    def marks_tail(row):
        words = ''
        for marker in row.get('marks') or []:
            text = (old.get('marks') or {}).get(marker, {}).get('text')
            if text and marker not in marks_done:
                marks_done.add(marker)
                words += f' mark {_m(marker)} {json.dumps(text, ensure_ascii=False)}'
            else:
                words += f' mark {_m(marker)}'
        for condition in row.get('applies') or []:
            words += f" applies when {json.dumps(condition['text'])}" if condition.get('kind') == 'text' else f" applies when {condition['text']}"
        if row.get('review'):
            words += f" review {row['review']}"
        return words

    lines = []
    for key, signature, _ in statements:
        lines.append('.'.join('*' if m is None else _m(m) for m in key) + ' = ' + ', '.join(_text(v) for v in signature) + means_tail(signature) + ';')
    for combo, row in kept:
        signature = tuple((row['cells'][i].get('text') or '').strip() for i in value_columns)
        lines.append('.'.join(_m(m) for m in combo) + ' = ' + ', '.join(_text(v) for v in signature) + marks_tail(row) + means_tail(signature) + ';')
    if rest is not None:
        lines.append('rest = ' + ', '.join(_text(v) for v in rest) + means_tail(rest) + ';')
    cells_by_combo = {tuple(combo): value_signature(row) for combo, row in free.items()}
    dense = len(axes) == 2 and len(value_columns) == 1 and not kept and rest is None and len(cells_by_combo) == len(axes[0]['members']) * len(axes[1]['members'])
    if dense and len(axes[0]['members']) <= len(lines):   # a matrix says it in a line for each member of the first axis
        grid = ['grid {'] + ['  ' + _m(first) + ': ' + ', '.join(_text(cells_by_combo[(first, second)][0]) for second in axes[1]['members']) + ';' for first in axes[0]['members']] + ['}']
        lines = [chr(10).join(grid)]
        means_done.clear()   # the cell lines are gone, and so is what was written beside them: the read block says what the symbols mean
        counted = len(axes[0]['members'])
    else:
        counted = len(lines)
    out += lines
    out += looks.statements(table.get('look'))   # how the table is drawn is not part of what it holds, and a rewrite must not lose it
    absent = [symbol for symbol in {(row['cells'][i].get('text') or '').strip() for row in rows for i in value_columns} if symbol.casefold() in ABSENCE_WORDS and symbol not in means_done]
    read = []
    if old.get('key') and list(old['key']) != [axis['name'] for axis in axes]:
        read.append('key ' + ', '.join(json.dumps(name, ensure_ascii=False) for name in old['key']))   # only a key that differs from "every axis" needs saying
    read += [f'absent {json.dumps(symbol, ensure_ascii=False)} = {meanings.get(symbol.casefold(), "none")}' for symbol in sorted(absent)]
    if old.get('between') and old['between'] != 'refuse':
        read.append('between ' + old['between'] + (f' {json.dumps(old["interpolate"])}' if old.get('interpolate') else ''))
    if read:
        out.append('read { ' + '; '.join(read) + '; }')
    source = chr(10).join(out)
    before, after = len(rows), counted
    return {'source': source, 'axes': [{'name': a['name'], 'members': a['members']} for a in axes], 'lines_before': before, 'lines_after': after,
            'notes': ([f'{before} rows become {after} cell lines.'] if after < before else ['The table is already about as short as it can be written; the axes still make its dimensions explicit.'])
                     + (['Absence symbols found: ' + ', '.join(sorted(absent | means_done if False else set(absent) | means_done)) + '. Check what each means against the standard.'] if (absent or means_done) else [])}


def expand_check(table: dict, source: str, parse) -> list[str]:
    """Problems found when a proposal is expanded and compared with the rows it came from; empty means the same table. `parse` turns MT table lines into a table unit."""
    proposed = parse(source)
    problems = []
    got = {tuple((c.get('text') or '').strip() for c in row['cells']) for row in proposed['rows']}
    want = {tuple((c.get('text') or '').strip() for c in row['cells']) for row in table['rows']}
    if got != want:
        problems.append(f'The compact form expands to {len(got)} rows, not the {len(want)} the table has; first difference: {sorted(got ^ want)[:1]}')
    return problems


GUIDE = """Writing a table in MT (short form). A table is a function: its inputs are axes, its outputs are what a cell holds. Declare both once, after the title, then write only the cells.
  table T-1 "Torque" (Material = Steel, Aluminium; Size = M5, M6) -> "Torque [Nm]" { ... }     inputs with their members, then the output; a unit may end an output name; a word with a space or a hyphen is quoted
  table T-2 "Rows" (Size, Fit) -> "Torque [Nm]" { row M5, tight, 3; }     no members: a table of rows whose first columns are the inputs (a question names them)
  Steel.M5 = 3.4;                      a cell: one member for each input in order, joined by dots; * = every member (a header over several columns, a value spanning two)
  Steel.* = 3.4 mark a "Tested cold";  a footnote marker and its text, written where it is first used; later uses: mark a
  rest = "-" means none;               every combination no line states, and what the symbol means (none, forbidden, discouraged, or words of your own such as not applicable)
  grid { Steel: 3.4, 5.9; Aluminium: 2.0, 3.5; }     two inputs, every cell stated: a line for each member of the first, a value for each member of the second
  table T-3 "Tol" (Measure = Tol1, Tol2; "Load [%]") -> "Tol [mm]" { Tol1 = 0.105 - 0.07 * Load; Tol2 = 0.5 * Tol1; }     an input with no members is a variable (a measurement, unit in its name); a cell may be an expression over variables and members (Axis.Member when a name is in two axes); a lookup gives the variables in where
  Flange = 0.5 applies when "wet";     two lines for one cell are allowed only when each has `applies when`
  view across Size down Material;      how it is drawn: inputs across become column headings (the first outermost, merged over the rest), inputs down become row labels; one clause is enough
  read { key "A"; absent "-" = none; between interpolate "Size"; }     only what the short form cannot say: a key that is not every input, a meaning apart from the value, interpolation along one input
Older forms still parse (axis ...; values ...; columns ...; cell "A", all = 1;) but a signature makes them unnecessary: with one, axis, values and columns lines are refused.
How it is read, by default: a question must name every input (a lookup that leaves one out and would get different answers asks for it); a value between two rows is never worked out; a
symbol means what `means` or `absent` says. doc.lookup returns `reading`, `marks` (the footnotes that govern the column asked for) and `means` (what a printed symbol stands for).
Numbers are written bare (0.1) or with a unit ("5 mm"); ranges and bounds are text ("3.4 - 4.8", "<= 25 mm").
To bring in a table from a page, a markdown table or a CSV, call doc.table_import: it reads merged headings into axes, checks that the result expands to the grid, and returns what a person must confirm.
A table may carry golden lookups: check Steel.M5 expect 3.4; or check Tol2 in "Tol" where dT = 10 expect 0.0844; doc.table_check runs them (against a newer revision too).
When a standard has a new revision, doc.table_diff says what changed cell by cell and which values a model cites from the old table it touches.
Before you read or change a complex table, call doc.table_card: a few lines that say what a question names, what each axis holds, how the table is drawn and what governs it.
When you write or change a table in a document, call doc.table_compact_apply on it right after: it rewrites the table in the short form (signature, `*` lines, grid) only when that loses nothing, and leaves it alone otherwise. doc.table_compact shows the proposal without writing it. To make a table easier to read, choose its arrangement with doc.table_arrange (the `view` line): put the comparison the reader cares about side by side and keep the number of columns small. The cells never change."""


def _word(name: str) -> str:
    return _m(name)


def arrange(root, project, ref: str, across: list | None = None, down: list | None = None) -> dict:
    """Write the `view` line of a table: which axes are drawn across (column headings, the first outermost) and which down (row labels). The cells are not touched, so nothing is lost
    and the table means the same; only where it is drawn changes. Without `across` and `down` the line is removed and the table is drawn in the default way (the last axis across)."""
    from mtstudio.documents import library, links
    from mtstudio.documents.parser import DocumentError, parse_document
    index = links.index_for(root, project)
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(f'{ref!r} is not a table. Use a reference such as MTS-SHOWCASE#T-1.')
    path = found['document']['path']
    anchor = found['unit']['anchor']
    table = index.unit_of(path, anchor)
    if not table.get('axes'):
        return {'applied': False, 'reason': 'The table is written with columns and rows, not axes. Propose its short form with doc.table_compact first; a view arranges axes.'}
    across, down = list(across or []), list(down or [])
    with library.locked(root, path):
        text = library.safe_path(root, path).read_text(encoding='utf-8-sig')
        match = re.compile(r'\btable\s+' + re.escape(anchor) + r'\s+"').search(text)
        if match is None:
            raise ValueError('The table could not be found in the file to rewrite it.')
        opening = text.index('{', match.end())
        closing = _block_end(text, opening)
        inner = text[opening + 1:closing]
        lines = [line for line in inner.split(chr(10)) if not re.match(r'\s*view\b', line)]
        if across or down:
            clause = ' '.join(part for part in (('across ' + ', '.join(_word(a) for a in across)) if across else '', ('down ' + ', '.join(_word(d) for d in down)) if down else '') if part)
            indent = '        '
            at = max((k for k, line in enumerate(lines) if re.match(r'\s*values\b', line)), default=max((k for k, line in enumerate(lines) if re.match(r'\s*axis\b', line)), default=0))
            lines.insert(at + 1, f'{indent}view {clause};')
        new_text = text[:opening + 1] + chr(10).join(lines) + text[closing:]
        try:
            after = next(unit for unit in parse_document(new_text)['units'] if unit['kind'] == 'table' and unit['anchor'] == anchor)
        except DocumentError as error:
            return {'applied': False, 'reason': str(error)}
        if after['rows'] != table['rows'] and {tuple((c.get('text') or '').strip() for c in r['cells']) for r in after['rows']} != {tuple((c.get('text') or '').strip() for c in r['cells']) for r in table['rows']}:
            return {'applied': False, 'reason': 'The rewritten table did not match the original, so nothing was written.'}
        library.write_source(root, path, new_text)
    return {'applied': True, 'path': path, 'view': after.get('view'), 'default': not (across or down)}


def parse_lines(source: str) -> dict:
    """The table unit a block of compact lines makes, by parsing it inside a minimal document. A first line that starts with ( is the signature, which belongs after the title."""
    from mtstudio.documents.parser import parse_document
    signature = ''
    if source.startswith('('):
        signature, _, source = source.partition(chr(10))
        signature = ' ' + signature
    text = ('MT Probe {\n  descriptor { role Document; id "PROBE"; title "probe"; revision A; status draft; profile norm; genre specification; origin internal; }\n'
            '  document { section "1 Probe" {\n    table T-1 "Probe"' + signature + ' {\n' + source + '\n    }\n  } }\n}\n')
    return next(unit for unit in parse_document(text)['units'] if unit['kind'] == 'table')


def set_look(root, project, ref: str, statements: list | None = None, reset: bool = False) -> dict:
    """Write the `look` lines of a table: a preset and rules for lines, shading and text (looks.py). The cells are not touched. `statements` are lines such as `grid`, `line groups heavy`,
    `shade groups alternate soft`, `text heading caps` (the word `look` and the semicolon are optional); they replace the table's look. With `reset` (or none) the look lines are removed
    and the table is drawn with the default preset."""
    from mtstudio.documents import library, links
    from mtstudio.documents.parser import DocumentError, parse_document
    index = links.index_for(root, project)
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(f'{ref!r} is not a table. Use a reference such as MTS-SHOWCASE#T-1.')
    path, anchor = found['document']['path'], found['unit']['anchor']
    table = index.unit_of(path, anchor)
    wanted = [] if reset else [re.sub(r'^\s*look\s+', '', str(item)).strip().rstrip(';').strip() for item in (statements or []) if str(item).strip()]
    with library.locked(root, path):
        text = library.safe_path(root, path).read_text(encoding='utf-8-sig')
        match = re.compile(r'\btable\s+' + re.escape(anchor) + r'\s+"').search(text)
        if match is None:
            raise ValueError('The table could not be found in the file to rewrite it.')
        opening = text.index('{', match.end())
        closing = _block_end(text, opening)
        lines = [line for line in text[opening + 1:closing].split(chr(10)) if not re.match(r'\s*look\b', line)]
        if wanted:
            at = max((k for k, line in enumerate(lines) if re.match(r'\s*view\b', line)), default=max((k for k, line in enumerate(lines) if re.match(r'\s*(values|axis|columns)\b', line)), default=0))
            for offset, item in enumerate(wanted):
                lines.insert(at + 1 + offset, f'        look {item};')
        new_text = text[:opening + 1] + chr(10).join(lines) + text[closing:]
        try:
            after = next(unit for unit in parse_document(new_text)['units'] if unit['kind'] == 'table' and unit['anchor'] == anchor)
        except DocumentError as error:
            return {'applied': False, 'reason': str(error)}
        if [[(c.get('text') or '').strip() for c in r['cells']] for r in after['rows']] != [[(c.get('text') or '').strip() for c in r['cells']] for r in table['rows']]:
            return {'applied': False, 'reason': 'The rewritten table did not match the original, so nothing was written.'}
        library.write_source(root, path, new_text)
    return {'applied': True, 'path': path, 'look': after.get('look'), 'resolved': after['look_resolved'], 'default': not wanted}


def _block_end(text: str, open_at: int) -> int:
    """The index of the brace that closes the one at `open_at`, with strings respected."""
    depth, i, in_string = 0, open_at, False
    while i < len(text):
        c = text[i]
        if in_string:
            if c == chr(92):
                i += 1
            elif c == '"':
                in_string = False
        elif c == '"':
            in_string = True
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError('A block is not closed')


def _reading_differs(before: dict | None, after: dict | None) -> bool:
    """Does the rewritten table say something different about how it is read? The key, what the symbols mean, which column a footnote governs and the policy between rows must survive."""
    before, after = before or {}, after or {}
    if (before.get('absent') or {}) != {k: v for k, v in (after.get('absent') or {}).items() if k in (before.get('absent') or {})} or any(k not in (after.get('absent') or {}) for k in (before.get('absent') or {})):
        return True
    if (before.get('marks') or {}) != {k: v for k, v in (after.get('marks') or {}).items() if k in (before.get('marks') or {})}:
        return True
    if (before.get('between') or 'refuse') != (after.get('between') or 'refuse') or before.get('interpolate') != after.get('interpolate'):
        return True
    return bool(before.get('key')) and list(before['key']) != list(after.get('key') or [])


def apply(root, project, ref: str, *, by: str | None = None) -> dict:
    """Rewrite a table of a document in its compact form, in place. Lossless by construction and by check: the table must expand to exactly the rows it had, or nothing is written.

    Refused (nothing written) when the table carries what the compact form cannot hold: page locators or a confidence below 1 on a row, which came from an import. A read block the
    table already has is kept; the proposal's own is used only when there is none. The old text is returned, so the change can be undone by putting it back."""
    from mtstudio.documents import library, links
    from mtstudio.documents.parser import parse_document
    index = links.index_for(root, project)
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(f'{ref!r} is not a table. Use a reference such as MTS-SHOWCASE#T-1.')
    path = found['document']['path']
    table = index.unit_of(path, found['unit']['anchor'])
    if any(set(row['locator']) - {'mt_line'} or row.get('confidence', 1.0) != 1.0 for row in table['rows']):
        return {'applied': False, 'reason': 'Rows of this table carry a page locator or a confidence from an import; the compact form cannot hold them, so the table is left as it is.'}
    proposal = propose(table)
    if not proposal.get('source'):
        return {'applied': False, 'reason': proposal['reason']}
    if proposal['lines_after'] >= proposal['lines_before']:
        return {'applied': False, 'reason': 'The table is already about as short as it can be written; it was left as it is.'}
    problems = expand_check(table, proposal['source'], parse_lines)
    if problems:
        return {'applied': False, 'reason': 'The proposal does not expand back to the table: ' + problems[0]}
    with library.locked(root, path):
        text = library.safe_path(root, path).read_text(encoding='utf-8-sig')
        pattern = re.compile(r'\btable\s+' + re.escape(found['unit']['anchor']) + r'\s+"')
        match = pattern.search(text)
        if match is None:
            raise ValueError('The table could not be found in the file to rewrite it.')
        opening = text.index('{', match.end())
        closing = _block_end(text, opening)
        inner = text[opening + 1:closing]
        signature, _, body = proposal['source'].partition(chr(10))   # the signature goes after the title, the rest inside the block
        lines = body.split(chr(10)) if body else []
        title_end = match.end()
        while text[title_end] != '"':   # the closing quote of the title
            title_end += 2 if text[title_end] == chr(92) else 1
        title_end += 1
        kept_checks = [line.strip() for line in text[opening + 1:closing].split(chr(10)) if line.strip().startswith('check ')]   # golden lookups are not cells: they stay as written
        lines = lines + kept_checks
        indent = '        '
        new_inner = '\n' + '\n'.join(indent + line for line in lines) + '\n      '
        between = text[title_end:opening]   # attributes written after the title stay where they are
        if table.get('signature'):   # a table of rows that already has a signature: the new one replaces it, when nothing else sits between the title and the block
            if re.search(r'\b(at|confidence|review|applies|from)\b', between):
                return {'applied': False, 'reason': 'The table has attributes after its signature; compact it by hand.'}
            between = ''
        new_text = text[:title_end] + ' ' + signature + (between if between.strip() else ' ') + text[opening:opening + 1] + new_inner + text[closing:]
        after = next(unit for unit in parse_document(new_text)['units'] if unit['kind'] == 'table' and unit['anchor'] == found['unit']['anchor'])
        if _reading_differs(table.get('read'), after.get('read')) or expand_check(table, proposal['source'], parse_lines) or {tuple((c.get('text') or '').strip() for c in r['cells']) for r in after['rows']} != {tuple((c.get('text') or '').strip() for c in r['cells']) for r in table['rows']}:
            return {'applied': False, 'reason': 'The rewritten table did not match the original, so nothing was written.'}
        library.write_source(root, path, new_text)
    return {'applied': True, 'path': path, 'lines_before': proposal['lines_before'], 'lines_after': proposal['lines_after'], 'before': text[opening + 1:closing].strip('\n'),
            'after': '\n'.join(lines), 'by': by}

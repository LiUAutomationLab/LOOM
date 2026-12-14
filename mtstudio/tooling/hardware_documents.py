"""The hardware tables MT Studio ships, as documents, and the check that code and documents still agree (docs/architecture/MT_DOCUMENTS.md §15).

The hole wizard and the fasteners hold standard dimensions as constants (`mtstudio/kernel/geometry_hardware.py`): clearance holes, socket head cap
screws, hex bolts, hex nuts, plain washers. A constant has no citation, no revision and nobody to review it. This module writes each table as an MT
document in the shared `Standards` collection, with typed columns (`Fine [mm]`), so the values can be looked up (`doc.lookup`), cited, and reviewed
against a licensed copy of the standard by a person. Until then every transcribed row says `review extracted`: nobody has checked it against the
original. The values chosen by MT Studio itself (tap drills, counterbore and countersink sizes) are a separate, internal document with no review state.

    python -m mtstudio.tooling.hardware_documents write [--root model_library] [--force]     write the documents (never over an existing one without --force)
    python -m mtstudio.tooling.hardware_documents audit [--root model_library]               compare the code's constants with the documents' cells

The code stays the source the geometry reads. The audit is what keeps a reviewed correction in a document, or an edit of a constant, from going unnoticed.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

RIGHTS = ('Values only, transcribed for MT Studio. The text of the standard is not held here; check each row against your licensed copy and mark it reviewed.')


def _specs() -> list[dict]:
    """The tables, as the code holds them. `rows` are (size, value, value, ...) in the order of `columns`."""
    from mtstudio.kernel import geometry_hardware as hw
    sizes = tuple(size for size in hw.SIZES if size not in hw.INCH)   # the ISO documents and the metric hole table list metric sizes only
    return [
        {'folder': 'ISO-273', 'name': 'ISO273', 'id': 'ISO 273', 'title': 'Clearance holes for bolts and screws', 'origin': 'external', 'review': 'extracted',
         'table': 'Clearance hole diameters, fine and medium series', 'columns': ['Size', 'Fine [mm]', 'Medium [mm]'],
         'rows': [(s, hw.HOLES[s][3], hw.HOLES[s][4]) for s in sizes], 'note': "MT Studio's hole wizard calls the fine series 'close' and the medium series 'normal'."},
        {'folder': 'ISO-4762', 'name': 'ISO4762', 'id': 'ISO 4762', 'title': 'Hexagon socket head cap screws', 'origin': 'external', 'review': 'extracted',
         'table': 'Head diameter, head height and socket width', 'columns': ['Size', 'Head diameter dk [mm]', 'Head height k [mm]', 'Socket width s [mm]'],
         'rows': [(s, *hw.SCREWS[s]) for s in sizes]},
        {'folder': 'ISO-4017', 'name': 'ISO4017', 'id': 'ISO 4017', 'title': 'Hexagon head bolts, product grades A and B', 'origin': 'external', 'review': 'extracted',
         'table': 'Width across flats and head height', 'columns': ['Size', 'Width across flats s [mm]', 'Head height k [mm]'], 'rows': [(s, *hw.BOLTS[s]) for s in sizes]},
        {'folder': 'ISO-4032', 'name': 'ISO4032', 'id': 'ISO 4032', 'title': 'Hexagon regular nuts, style 1', 'origin': 'external', 'review': 'extracted',
         'table': 'Width across flats and nut height', 'columns': ['Size', 'Width across flats s [mm]', 'Nut height m [mm]'], 'rows': [(s, *hw.NUTS[s]) for s in sizes]},
        {'folder': 'ISO-7089', 'name': 'ISO7089', 'id': 'ISO 7089', 'title': 'Plain washers, normal series, product grade A', 'origin': 'external', 'review': 'extracted',
         'table': 'Inside diameter, outside diameter and thickness', 'columns': ['Size', 'Inside diameter d1 [mm]', 'Outside diameter d2 [mm]', 'Thickness h [mm]'],
         'rows': [(s, *hw.WASHERS[s]) for s in sizes]},
        {'folder': 'MTS-HOLES', 'name': 'MTSHoles', 'id': 'MTS-HOLES', 'title': 'Hole wizard sizes of MT Studio', 'origin': 'internal', 'review': None,
         'table': 'Thread size, pitch, tap drill, counterbore and countersink sizes',
         'columns': ['Size', 'Nominal diameter [mm]', 'Pitch [mm]', 'Tap drill [mm]', 'Counterbore diameter [mm]', 'Counterbore depth [mm]', 'Countersink diameter [mm]'],
         'rows': [(s, hw.HOLES[s][0], hw.HOLES[s][1], hw.HOLES[s][2], hw.HOLES[s][5], hw.HOLES[s][6], hw.HOLES[s][7]) for s in sizes],
         'note': 'Pitches are the ISO 261 coarse pitches. The tap drills, counterbore and countersink sizes are the values MT Studio chose for its hole wizard; they are not taken from one standard.'},
    ]


def _mt(text) -> str:
    return json.dumps(str(text), ensure_ascii=False)


def render(spec: dict, today: str | None = None) -> str:
    """One table document, as MT source."""
    today = today or date.today().isoformat()
    external = spec['origin'] == 'external'
    intro = ('These values were transcribed into MT Studio by its developers and drive the hole wizard and the fasteners. The text of the standard is not held here. '
             'Check each row against your licensed copy of the standard and mark it reviewed.') if external else \
        'These are the values the hole wizard of MT Studio uses.'
    tail = f" review {spec['review']}" if spec['review'] else ''
    lines = ['MT ' + spec['name'] + ' {', '  descriptor {', '    role Document;', f"    id {_mt(spec['id'])};", f"    title {_mt(spec['title'])};", '    revision "snapshot";', '    status draft;',
             f'    date {_mt(today)};', '    profile norm;', '    genre specification;' if external else '    genre description;', f"    origin {spec['origin']};",
             *([f'    rights {_mt(RIGHTS)};'] if external else []), '  }',
             f"  naturalLanguage {{ summary {_mt(spec['title'] + ': the values MT Studio uses, as a typed table.')}; }}", '  document {', '    section "1 Values used by MT Studio" {',
             f'      paragraph {_mt(intro)};', f"      table T-1 {_mt(spec['table'])} {{", '        columns ' + ', '.join(_mt(column) for column in spec['columns']) + ';']
    for size, *values in spec['rows']:
        lines.append(f'        row {_mt(size)}, ' + ', '.join(f'{value:g}' for value in values) + f'{tail};')
    lines.append('      }')
    if spec.get('note'):
        lines.append(f"      note {_mt(spec['note'])};")
    lines += ['    }', '  }', '}', '']
    return '\n'.join(lines)


def write(root: Path, *, force: bool = False) -> list[str]:
    """Write every table document under `root/Standards`. An existing file is left alone (a person may have reviewed it) unless `force`."""
    written = []
    for spec in _specs():
        path = Path(root) / 'Standards' / spec['folder'] / f"{spec['name']}.mt"
        if path.exists() and not force:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(spec), encoding='utf-8', newline='\n')
        written.append(path.relative_to(root).as_posix())
    return written


def audit(root: Path) -> list[str]:
    """Differences between the code's constants and the cells of the documents. An empty list means they agree."""
    from mtstudio.documents import links, packs, tables
    index = links.index_for(Path(root), None)
    problems = []
    for spec in _specs():
        found = index.resolve(f"{spec['id']}#T-1")
        if found['status'] != 'resolved':
            problems.append(f"{spec['id']}: {found['message'] or 'not in the library'}")
            continue
        doc = index.docs[found['document']['path']]
        table = index.unit_of(doc['path'], 'T-1')
        names = table['column_names']
        want = [links.id_key(tables.split_heading(column)[0]) for column in spec['columns']]
        if [links.id_key(name) for name in names] != want:
            problems.append(f"{spec['id']}: the columns are {names}, the code expects {[tables.split_heading(c)[0] for c in spec['columns']]}")
            continue
        printed = {row['cells'][0]['text']: row for row in table['rows']}
        for size, *values in spec['rows']:
            row = printed.get(size)
            if row is None:
                problems.append(f"{spec['id']}: no row {size}")
                continue
            for name, value, cell in zip(names[1:], values, row['cells'][1:]):
                typed = cell.get('typed')
                if not typed or abs(typed['value'] - value) > 1e-9:
                    problems.append(f"{spec['id']} {size} {name}: the code has {value:g}, the document has {cell.get('text')!r}")
        pack = Path(root) / 'User Library' / 'Specs' / f"{packs.pack_name(spec['id'])}.json"
        if pack.is_file():   # a compiled pack must still say what its document says
            problems += [f"{spec['id']} pack: {line}" for line in packs.audit(index, f"{spec['id']}#T-1", json.loads(pack.read_text(encoding='utf-8')))]
        extra = sorted(set(printed) - {size for size, *_ in spec['rows']})
        if extra:
            problems.append(f"{spec['id']}: rows the code does not have: {', '.join(extra)}")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('command', choices=['write', 'audit', 'compile', 'sheet'])
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[2] / 'model_library'))
    parser.add_argument('--force', action='store_true', help='overwrite documents that exist (reviews in them are lost)')
    arguments = parser.parse_args(argv)
    root = Path(arguments.root)
    if arguments.command == 'write':
        done = write(root, force=arguments.force)
        print('\n'.join(done) if done else 'Nothing written: the documents exist already (use --force to rewrite them).')
        return 0
    if arguments.command == 'sheet':   # a checklist to hold against a licensed copy: every value, with a box for the person who checks it
        print('Generated by `python -m mtstudio.tooling.hardware_documents sheet` (docs/architecture/HARDWARE_REVIEW_SHEET.md); do not edit by hand.')
        print()
        for spec in _specs():
            if spec['review'] is None:
                continue
            print(f"## {spec['id']}: {spec['title']}")
            print()
            print(f"Table: {spec['table']}. Check each row against your licensed copy; then mark the rows reviewed in the Documents workspace.")
            print()
            print('| ' + ' | '.join(spec['columns']) + ' | Checked |')
            print('|' + '---|' * (len(spec['columns']) + 1))
            for row in spec['rows']:
                print('| ' + ' | '.join(str(cell) for cell in row) + ' | [ ] |')
            print()
        return 0
    if arguments.command == 'compile':   # the reviewed rows of each table into a user pack the geometry reads
        from mtstudio.documents import packs
        for spec in _specs():
            try:
                done = packs.compile_and_write(root, f"{spec['id']}#T-1")
                print(f"{spec['id']}: {done['entries']} rows into {done['path']}" + (f", {len(done['skipped'])} unreviewed rows keep the built-in values" if done['skipped'] else ''))
            except ValueError as error:
                print(f"{spec['id']}: {error}")
        return 0
    problems = audit(root)
    print('\n'.join(problems) if problems else 'The code and the documents agree.')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())

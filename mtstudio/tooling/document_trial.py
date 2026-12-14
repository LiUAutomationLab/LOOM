"""Try the document pipeline on your own files without touching your library (docs/architecture/MT_DOCUMENTS.md §16, "prove it on your own material").

    python -m mtstudio.tooling.document_trial <folder> [--keep] [--json out.json]

Every file of the folder (and its subfolders) is imported into a scratch library, in file-name order, the way the Documents workspace imports a dropped file. Nothing is written
to your library and the folder is only read. The report says, for each file: which adapter read it, how far it got (a record, structured, interpreted), what it
found (sections, tables with typed columns, proposed requirements and how many were dropped because their quote was not in the file), what it could not read, and what a person
would have to look at. Then, for the whole set: documents that require others you did not give (the wanted list), references that do not resolve, statements that disagree,
documents with the same id and revision, and how long it took. `--keep` leaves the scratch library so you can open it in the Studio.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from mtstudio.documents import compare, importer, library, links

MODEL = 'MT Trial {\n  descriptor { usage Template; }\n  methodSignature { value Length span source configuration.span; }\n  configuration { parameter Length span domain [0.05 m, 0.5 m] default 0.12 m; }\n  algorithm { }\n}\n'


def trial(folder: Path, root: Path) -> dict:
    (root / 'User Library' / 'Trial' / 'Documents').mkdir(parents=True)
    (root / 'User Library' / 'Trial' / 'Trial.mt').write_text(MODEL, encoding='utf-8')
    files = sorted(path for path in Path(folder).rglob('*') if path.is_file())
    rows, started = [], time.perf_counter()
    for path in files:
        clock = time.perf_counter()
        row = {'file': path.relative_to(folder).as_posix(), 'bytes': path.stat().st_size}
        try:
            done = importer.import_file(root, path.name, path.read_bytes(), project='Trial', origin='external')
            info = done.get('import') or {}
            parsed = library.parsed_document(root, done['path'])
            kinds: dict = {}
            for unit in parsed['units']:
                kinds[unit['kind']] = kinds.get(unit['kind'], 0) + 1
            tables = [{'title': unit.get('title'), 'rows': len(unit.get('rows', [])), 'typed_columns': sum(1 for unit_ in (unit.get('column_units') or []) if unit_)} for unit in parsed['units'] if unit['kind'] == 'table']
            row.update(status='imported', document=done.get('reference'), adapter=info.get('adapter'), level=library.LEVELS[library.level_of(parsed)], units=kinds, tables=tables,
                       proposals=info.get('proposals', 0), dropped_proposals=info.get('dropped_proposals', 0), skipped=info.get('skipped') or {}, notes=info.get('notes') or [],
                       merged=bool(info.get('merged')), to_review=done['summary_row']['to_review'])
        except Exception as error:   # noqa: BLE001 - a file the pipeline cannot take is a finding, not a crash
            row.update(status='failed', error=f'{type(error).__name__}: {error}')
        row['seconds'] = round(time.perf_counter() - clock, 2)
        rows.append(row)
    index = links.index_for(root, 'Trial')
    issues = [{'document': doc['ref'], **issue} for doc in index.docs.values() for issue in index.issues(doc['path']) if issue['level'] in {'error', 'warning'}]
    conflicts = compare.conflicts(index)
    return {'files': rows, 'documents': len(index.docs), 'unreadable': dict(index.errors), 'wanted': index.wanted(), 'issues': issues[:60], 'issue_count': len(issues),
            'conflicts': len(conflicts['conflicts']), 'statements': conflicts['statements'], 'seconds': round(time.perf_counter() - started, 2)}


def render(report: dict) -> str:
    lines = [f"{len(report['files'])} files, {report['documents']} documents in {report['seconds']} s", '']
    for row in report['files']:
        if row['status'] == 'failed':
            lines.append(f"FAILED  {row['file']}: {row['error']}")
            continue
        units = ', '.join(f'{count} {kind}' for kind, count in sorted(row['units'].items(), key=lambda pair: -pair[1])[:6])
        lines.append(f"{row['file']} -> {row['document']} [{row['adapter']}, {row['level']}] {units}")
        for table in row['tables']:
            lines.append(f"    table {table['title']!r}: {table['rows']} rows, {table['typed_columns']} columns with a unit")
        if row['proposals'] or row['dropped_proposals']:
            lines.append(f"    {row['proposals']} proposed requirements/decisions, {row['dropped_proposals']} dropped (quote not found in the file)")
        for what, count in row['skipped'].items():
            lines.append(f'    left out: {count} {what}')
        for note in row['notes']:
            lines.append(f'    note: {note}')
        if row['to_review']:
            lines.append(f"    {row['to_review']} units wait for review")
    lines.append('')
    if report['unreadable']:
        lines.append('Documents that do not parse: ' + '; '.join(f'{path}: {message}' for path, message in report['unreadable'].items()))
    if report['wanted']:
        lines.append('Wanted (required by what you gave, not in it): ' + '; '.join(f"{row['ref']} (needed by {', '.join(row['needed_by'])})" for row in report['wanted']))
    lines.append(f"{report['issue_count']} issues (broken or outdated references, stale files, duplicates); {report['conflicts']} possibly disagreeing statements among {report['statements']}")
    for issue in report['issues'][:15]:
        lines.append(f"    {issue['document']} {issue['kind']}: {issue['message']}")
    return '\n'.join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('folder')
    parser.add_argument('--keep', action='store_true', help='leave the scratch library and print where it is')
    parser.add_argument('--json', default='', help='also write the full report here')
    arguments = parser.parse_args(argv)
    folder = Path(arguments.folder)
    if not folder.is_dir():
        print(f'{folder} is not a folder.')
        return 2
    root = Path(tempfile.mkdtemp(prefix='mt-doc-trial-'))
    try:
        report = trial(folder, root)
        print(render(report))
        if arguments.json:
            Path(arguments.json).write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
        if arguments.keep:
            print(f'\nScratch library: {root}')
    finally:
        if not arguments.keep:
            shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())

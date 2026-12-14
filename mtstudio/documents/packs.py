"""Documents to spec packs (docs/architecture/MT_DOCUMENTS.md §16.3 step 6).

The fabricate tools and the hole wizard read their tables from spec packs (`Standard Library/Specs`, `User Library/Specs`). A standard held as a typed
table document can be *compiled* into a pack: one entry per row, keyed by the row's first cell, one number per numeric column, each entry naming the
document, revision and row it came from and how far it was reviewed. The kernel reads the pack; the document stays the place a person reviews and
corrects a value. So a corrected cell reaches the geometry only through a compile that someone chose to run, and the pack says which document it
came from.

Only reviewed rows are compiled (`reviewed` or `trusted`, or written in MT rather than extracted): a row nobody has checked against the standard never
overrides what the kernel already has. `allow_unreviewed` is for tests and for a person who has decided to trust a table as it is.

`audit` is the other direction: does a pack still say what its document says? It reports values that differ, rows the document no longer has, and a
pack compiled from another revision.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from mtstudio.documents import library, links, tables
from mtstudio.harness import units

TRUSTED = {None, 'reviewed', 'trusted'}
PREFIX = 'hardware_'


def _columns(table: dict) -> list[tuple[int, str, str | None]]:
    """(index, name, unit) of the numeric columns after the key column."""
    names = table.get('column_names') or table.get('columns') or []
    column_units = table.get('column_units') or [None] * len(names)
    found = []
    for index in range(1, len(names)):
        typed = [(row['cells'][index].get('typed') or {}) for row in table['rows']]
        if typed and all(cell.get('kind') == 'quantity' for cell in typed):
            found.append((index, tables.split_heading(names[index])[0], column_units[index]))
    return found


def compile_table(index: links.Index, ref: str, *, allow_unreviewed: bool = False, require_signoff: bool = False, allow_conditional: bool = False) -> dict:
    """The table `ref` (ID[@REV]#T-1) as pack entries. Raises ValueError when it is not a table with a text key column and numeric columns."""
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(found['message'] or f'{ref!r} is not a table. Use a reference such as ISO 273#T-1.')
    doc = index.docs[found['document']['path']]
    table = index.unit_of(doc['path'], found['unit']['anchor'])
    for row in table['rows']:
        if not row['cells'][0].get('text', '').strip() or row['cells'][0].get('typed'):
            raise ValueError(f"Table {table['anchor']} needs a text key in its first column (a size, a name); row {row['locator'].get('mt_line')} has {row['cells'][0].get('text')!r}.")
    numeric = _columns(table)
    if not numeric:
        raise ValueError(f"Table {table['anchor']} has no column of numbers after its first column.")
    if require_signoff and not allow_unreviewed:   # a project may insist that two people looked at a table before it drives the geometry
        from mtstudio.documents import evidence
        signed = evidence.signatures(index.root, index.project, doc['ref'], table['anchor'], table).get('sign_off')
        if not signed or signed.get('current') is False:
            raise ValueError(f"{links.ref_text(doc['ref'], table['anchor'])} has no current sign-off by a second person. Review it, then have someone else sign it off.")
    from mtstudio.documents import applicability
    entries, skipped = {}, []
    for row in table['rows']:
        key = row['cells'][0].get('text', '').strip()
        conditions = [condition['text'] for condition in applicability.conditions_of_row(doc['parsed'], table, row)]
        if conditions and not allow_conditional:   # a pack is the same for every model; a row that holds only when something about the model is true cannot be one
            raise ValueError(f"{links.ref_text(doc['ref'], table['anchor'])} is conditional ({'; '.join(sorted(set(conditions)))}), and a pack applies to every model. "
                             'Compile it only when you accept that (allow_conditional), or split out the rows that always apply.')
        state = row.get('review') or table.get('review')
        if not key or row['cells'][0].get('typed'):
            raise ValueError(f"Table {table['anchor']} needs a text key in its first column (a size, a name); row {row['locator'].get('mt_line')} has {row['cells'][0].get('text')!r}.")
        if state not in TRUSTED and not allow_unreviewed:
            skipped.append({'key': key, 'review': state})
            continue
        entry = {}
        for column, name, unit in numeric:
            cell = row['cells'][column]['typed']
            entry[name] = cell['value']
        entry['units'] = {name: unit or (row['cells'][column]['typed'].get('unit') or '') for column, name, unit in numeric}
        entry['source'] = f"{links.ref_text(doc['ref'], table['anchor'])}[{key}]"
        entry['review'] = state or 'written'
        if conditions:
            entry['applies_when'] = conditions   # kept, so a reader of the pack can see the row was conditional
        entries[key] = entry
    return {'document': doc['ref'], 'table': links.ref_text(doc['ref'], table['anchor']), 'entries': entries, 'skipped': skipped, 'compiled': date.today().isoformat()}


def pack_name(doc_id: str) -> str:
    """`ISO 273` -> `hardware_iso273`: the pack a hardware document compiles to."""
    return PREFIX + ''.join(ch for ch in doc_id.casefold().replace('-', '_') if ch.isalnum() or ch == '_').replace('_', '')


def write(root: Path, compiled: dict, name: str | None = None) -> dict:
    """Write the compiled entries as `User Library/Specs/<name>.json`, which the kernel merges over its built-in values. An existing file is replaced."""
    if not compiled['entries']:
        raise ValueError('Nothing to write: no row of the table is reviewed. Review the rows against the standard first.')
    name = name or pack_name(compiled['document'].partition('@')[0])
    folder = Path(root).resolve() / library.USER / 'Specs'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{name}.json'
    path.write_text(json.dumps(compiled['entries'], indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return {'pack': name, 'path': path.relative_to(Path(root).resolve()).as_posix(), 'entries': len(compiled['entries']), 'skipped': compiled['skipped'], 'table': compiled['table']}


def compile_and_write(root: Path, ref: str, *, allow_unreviewed: bool = False, require_signoff: bool = False, allow_conditional: bool = False, project: str | None = None) -> dict:
    """Compile a table into its user pack and make the kernel read it now. Nothing is written when no row qualifies."""
    compiled = compile_table(links.index_for(Path(root).resolve(), project), ref, allow_unreviewed=allow_unreviewed, require_signoff=require_signoff, allow_conditional=allow_conditional)
    done = write(root, compiled)
    try:
        from mtstudio.kernel import geometry_hardware
        done['kernel'] = geometry_hardware.reload_packs().get(done['pack'])   # None: the kernel has no table for this pack (it still reads packs by name)
    except Exception as error:   # noqa: BLE001 - the pack is written; the kernel picks it up on the next start
        done['kernel'] = f'not reloaded: {error}'
    return done


def audit(index: links.Index, ref: str, entries: dict) -> list[str]:
    """Differences between a pack's entries and the table they were compiled from. An empty list means the pack still says what the document says."""
    compiled = compile_table(index, ref, allow_unreviewed=True, allow_conditional=True)
    problems = []
    for key, entry in entries.items():
        want = compiled['entries'].get(key)
        if want is None:
            problems.append(f'{key}: the document has no such row now')
            continue
        origin = str(entry.get('source', '')).partition('[')[0]
        if origin and origin != compiled['table']:
            problems.append(f"{key}: compiled from {origin}, the table is now {compiled['table']}")
        for name, value in want.items():
            if name in {'units', 'source', 'review'}:
                continue
            have = entry.get(name)
            if have is None:
                problems.append(f'{key} {name}: missing in the pack')
            else:
                unit_have, unit_want = (entry.get('units') or {}).get(name), want['units'].get(name)
                if unit_have and unit_want and unit_have != unit_want:
                    have = units.convert(have, unit_have, unit_want)
                if abs(have - value) > 1e-9 * max(1.0, abs(value)):
                    problems.append(f"{key} {name}: the pack has {have:g} {unit_want}, the document has {value:g} {unit_want}")
    return problems

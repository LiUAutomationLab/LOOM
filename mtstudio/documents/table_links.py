"""Tables in the knowledge graph, at table level (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

The app's knowledge graph is a map of the library: classes, and which class uses which. A table of a standard belongs on that map as one node, labelled with its signature (`ISO-273 T-1
(Size, Fit) -> Clearance`), linked to the models that take values from it (a `value ... from "ID#T-1[...]" binds Model.parameter`, or the model a document is about). Its cells are not nodes:
they are in the document, in the card, and in `table_graph.py` for whoever digs into one table. This keeps the map the size of the library and still lets someone start at a parameter and
see which table its number comes from.

`knowledge(index)` returns entries shaped like the library's (so the explorer's groups, filters and network view take them as they are) and links from a model to a table.
"""
from __future__ import annotations

from mtstudio.documents import links, table_card


def knowledge(index: links.Index) -> dict:
    """{'entries': [...], 'links': [...]}: every table of every readable document as a library entry of kind Table, and the model -> table links."""
    from mtstudio.documents import bind
    entries, tables_of = [], {}
    for path, doc in sorted(index.docs.items()):
        parsed = doc.get('parsed')
        if doc.get('error') or not parsed:
            continue
        shared = path.startswith('Standards/')
        for unit in parsed['units']:
            if unit['kind'] != 'table':
                continue
            inputs, outputs = table_card._signature(unit)
            ref = links.ref_text(doc['ref'], unit['anchor'])
            tables_of.setdefault(path, []).append(f'{path}#{unit["anchor"]}')
            entries.append({'source_path': f'{path}#{unit["anchor"]}', 'source_absolute_path': '', 'name': f'{doc["id"]} {unit["anchor"]}', 'qualified_name': ref, 'namespace': doc['id'],
                            'category': 'Tables', 'library_group': 'Standard Library' if shared else 'User Library', 'project': None if shared else doc.get('project'),
                            'kind': 'Table', 'summary': f'{unit.get("title") or unit["anchor"]}: ({", ".join(inputs)}) -> {", ".join(outputs) or "?"}', 'parameters': [], 'table': {'path': path, 'anchor': unit['anchor'], 'ref': ref}})
    counts: dict = {}
    for path, doc in index.docs.items():   # the model a document is about uses the tables of that document
        if doc.get('model') and tables_of.get(path):
            for table in tables_of[path]:
                counts[(doc['model'], table)] = counts.get((doc['model'], table), 0) + 1
    for doc in index.docs.values():   # and a model that cites a cell of a table uses that table
        for unit in (doc.get('parsed') or {}).get('units', []):
            if unit['kind'] != 'parameter_value' or not unit.get('binds') or not unit.get('from'):
                continue
            found = index.resolve(unit['from'])
            if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
                continue
            try:
                model = bind._model_of(index, unit['binds'].partition('.')[0])
            except ValueError:
                continue
            key = (model, f'{found["document"]["path"]}#{found["unit"]["anchor"]}')
            counts[key] = counts.get(key, 0) + 1
    known = {entry['source_path'] for entry in entries}
    return {'entries': entries, 'links': [{'source_path': model, 'target_path': table, 'count': count} for (model, table), count in sorted(counts.items()) if table in known]}

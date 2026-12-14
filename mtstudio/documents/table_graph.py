"""A table as a graph: nodes and edges derived from the table's MT source, never stored (docs/architecture/MT_DOCUMENT_GRAMMAR.md, Tables).

The table is written as axes, values, cells, a view and a read block. This module projects what that says onto a property graph an agent can walk and a person can look at. The
vocabulary is a table knowledge graph, cut to the types this language can say (a type exists here only when the source has something that produces it):

  nodes   Document, Table, Header (an axis, a member of an axis, a value column, a column of a flat table), Cell, Value, Interval, Constraint, Unit, Footnote, Legend (what a symbol
          means), Condition (`applies when`), Group (the cells one line states, for example a `*` line), Provenance (the source line), ReviewDecision, Rule (what a question must name),
          RenderingHint (the view), Parameter (a model parameter that cites a cell)
  edges   BELONGS_TO_DOCUMENT, BELONGS_TO_TABLE, HEADER_CHILD_OF, HAS_COLUMN_HEADER, HAS_ROW_HEADER, AT_MEMBER (a cell sits at a member of an axis; neutral about where the axis is drawn),
          HAS_VALUE, HAS_INTERVAL, CONSTRAINED_BY, HAS_UNIT, HAS_FOOTNOTE, GOVERNS, APPLIES_TO, CONTAINS, EXTRACTED_FROM, REVIEWED_BY, HAS_RENDERING_HINT, SOURCED_FROM

Three levels of detail: `structure` (the headers, groups, footnotes, legends, rules and the view: a table of any size is a few dozen nodes), `cells` (and every cell, with the members it
sits at) and `values` (and the typed value, interval or constraint of each cell with its unit). A table with more cells than `limit` is given at `structure` and says so.
"""
from __future__ import annotations

from mtstudio.documents import links, lookup, tables

NODE_KINDS = ('Document', 'Table', 'Header', 'Cell', 'Value', 'Interval', 'Constraint', 'Formula', 'Unit', 'Footnote', 'Legend', 'Condition', 'Group', 'Provenance', 'ReviewDecision', 'Rule', 'RenderingHint', 'Parameter')
EDGE_TYPES = ('BELONGS_TO_DOCUMENT', 'BELONGS_TO_TABLE', 'HEADER_CHILD_OF', 'HAS_COLUMN_HEADER', 'HAS_ROW_HEADER', 'AT_MEMBER', 'HAS_VALUE', 'HAS_INTERVAL', 'CONSTRAINED_BY', 'HAS_FORMULA', 'USES_VARIABLE', 'COMPUTED_FROM', 'HAS_UNIT',
              'HAS_FOOTNOTE', 'GOVERNS', 'APPLIES_TO', 'CONTAINS', 'EXTRACTED_FROM', 'REVIEWED_BY', 'HAS_RENDERING_HINT', 'SOURCED_FROM')
DETAILS = ('structure', 'cells', 'values')


class Graph:
    def __init__(self):
        self.nodes, self.edges, self._ids, self._edges = [], [], set(), set()

    def node(self, ident: str, kind: str, label: str, **props) -> str:
        if ident not in self._ids:
            self._ids.add(ident)
            self.nodes.append({'id': ident, 'kind': kind, 'label': label, **{k: v for k, v in props.items() if v is not None}})
        return ident

    def edge(self, source: str, target: str, kind: str, **props):
        key = (source, target, kind, tuple(sorted(props.items())))
        if key not in self._edges:
            self._edges.add(key)
            self.edges.append({'id': f'e{len(self.edges)}', 'source': source, 'target': target, 'type': kind, **props})


def _clean(text: str) -> str:
    return (text or '').strip()


def table_graph(index: links.Index, ref: str, detail: str = 'cells', limit: int = 400) -> dict:
    """The graph of one table. Raises ValueError for a reference that is not a table or a detail that is not one of structure, cells, values."""
    if detail not in DETAILS:
        raise ValueError(f'detail is one of {", ".join(DETAILS)}')
    found = index.resolve(ref)
    if found['status'] != 'resolved' or not found['unit'] or found['unit']['kind'] != 'table':
        raise ValueError(found['message'] or f'{ref!r} is not a table. Use a reference such as ISO-273#T-1.')
    doc = index.docs[found['document']['path']]
    table = index.unit_of(doc['path'], found['unit']['anchor'])
    table_ref = links.ref_text(doc['ref'], table['anchor'])
    rows, columns = table.get('rows') or [], table.get('column_names') or table.get('columns') or []
    units_of = table.get('column_units') or [None] * len(columns)
    read = table.get('read') or {}
    axes = table.get('axes') or []
    notes = []
    cells_wanted = detail != 'structure'
    if cells_wanted and len(rows) * max(len(columns), 1) > limit:
        detail, cells_wanted = 'structure', False
        notes.append(f'The table has more than {limit} cells, so only its structure is given.')
    g = Graph()
    document = g.node(f'doc:{doc["ref"]}', 'Document', doc.get('title') or doc['id'], ref=doc['ref'])
    root = g.node(f'table:{table["anchor"]}', 'Table', table.get('title') or table['anchor'], ref=table_ref, rows=len(rows), review=table.get('review'), authored=table.get('authored'))
    g.edge(root, document, 'BELONGS_TO_DOCUMENT')

    def unit_node(symbol: str | None) -> str | None:
        return g.node(f'unit:{symbol}', 'Unit', symbol) if symbol else None

    # headers
    header_of: dict = {}   # column index -> header id
    member_of: dict = {}   # (axis name, member) -> header id
    if axes:
        for axis in axes:
            axis_id = g.node(f'axis:{axis["name"]}', 'Header', axis['name'], role='axis', members=len(axis['members']))
            g.edge(axis_id, root, 'BELONGS_TO_TABLE')
            for member in axis['members']:
                member_of[(axis['name'], member)] = g.node(f'member:{axis["name"]}/{member}', 'Header', member, role='member', axis=axis['name'])
                g.edge(member_of[(axis['name'], member)], axis_id, 'HEADER_CHILD_OF')
        for position in range(len(axes), len(columns)):
            header_of[position] = g.node(f'value:{columns[position]}', 'Header', columns[position], role='value', unit=units_of[position])
            g.edge(header_of[position], root, 'BELONGS_TO_TABLE')
            if unit_node(units_of[position]):
                g.edge(header_of[position], unit_node(units_of[position]), 'HAS_UNIT')
    else:
        for position, name in enumerate(columns):
            header_of[position] = g.node(f'column:{position}', 'Header', name, role='column', unit=units_of[position])
            g.edge(header_of[position], root, 'BELONGS_TO_TABLE')
            if unit_node(units_of[position]):
                g.edge(header_of[position], unit_node(units_of[position]), 'HAS_UNIT')
    for variable in table.get('variables') or []:   # a measurement the value may depend on: an input that is not a list of members
        node_id = g.node(f'variable:{variable["name"]}', 'Header', variable['name'], role='variable', unit=variable.get('unit'))
        g.edge(node_id, root, 'BELONGS_TO_TABLE')
        if unit_node(variable.get('unit')):
            g.edge(node_id, unit_node(variable['unit']), 'HAS_UNIT')
    value_columns = list(range(len(axes), len(columns))) if axes else list(range(len(columns)))

    # how the table is drawn and how it is read
    if table.get('view'):
        view = table['view']
        hint = g.node('view', 'RenderingHint', 'across ' + (', '.join(view['across']) or 'nothing') + (' down ' + ', '.join(view['down']) if view['down'] else ''), across=view['across'], down=view['down'])
        g.edge(root, hint, 'HAS_RENDERING_HINT')
    if read.get('key'):
        rule = g.node('rule:key', 'Rule', 'a question names ' + ', '.join(read['key']), role='key', axes=read['key'])
        g.edge(rule, root, 'GOVERNS')
    if read.get('between') and read['between'] != 'refuse':
        rule = g.node('rule:between', 'Rule', f"between rows: {read['between']}" + (f" along {read['interpolate']}" if read.get('interpolate') else ''), role='between')
        g.edge(rule, root, 'GOVERNS')
    legends = {symbol: g.node(f'legend:{symbol}', 'Legend', f'"{symbol}" = {meaning}', symbol=symbol, meaning=meaning) for symbol, meaning in (read.get('absent') or {}).items()}
    for legend in legends.values():
        g.edge(legend, root, 'GOVERNS')
    footnotes = {}
    for marker, mark in (read.get('marks') or {}).items():
        footnotes[marker] = g.node(f'footnote:{marker}', 'Footnote', mark.get('text') or marker, marker=marker, on=mark.get('on'))
        governed = next((header_of[i] for i in header_of if columns[i] == mark.get('on')), None)
        if governed:
            g.edge(footnotes[marker], governed, 'GOVERNS')

    # cells
    cell_ids: dict = {}
    if cells_wanted:
        by_line: dict = {}
        for r, row in enumerate(rows):
            by_line.setdefault(row['locator'].get('mt_line'), []).append(r)
        for r, row in enumerate(rows):
            line = row['locator'].get('mt_line')
            labels = [_clean(cell.get('text')) for cell in row['cells'][:len(axes)]] if axes else []
            for c in (value_columns if axes else range(len(row['cells']))):
                cell = row['cells'][c]
                text = lookup.shown(cell)
                ident = f'cell:{r}:{c}'
                typed = cell.get('typed')
                cell_ids[(r, c)] = g.node(ident, 'Cell', text or '(empty)', row=r, column=c, text=_clean(cell.get('text')), line=line, review=row.get('review'), reads=typed['kind'] if typed else 'text')
                g.edge(ident, root, 'BELONGS_TO_TABLE')
                if axes:
                    for axis, label in zip(axes, labels):
                        g.edge(ident, member_of[(axis['name'], label)], 'AT_MEMBER', axis=axis['name'])
                    g.edge(ident, header_of[c], 'HAS_COLUMN_HEADER')
                else:
                    g.edge(ident, header_of[c], 'HAS_COLUMN_HEADER')
                    if c >= 1 and (r, 0) in cell_ids and not row['cells'][0].get('typed'):   # the first cell of a flat row, when it is a label, names the row
                        g.edge(ident, cell_ids[(r, 0)], 'HAS_ROW_HEADER')
                for marker in row.get('marks') or []:
                    if marker not in footnotes:
                        footnotes[marker] = g.node(f'footnote:{marker}', 'Footnote', marker, marker=marker)
                    if c == (value_columns[-1] if axes else len(row['cells']) - 1) or (read.get('marks') or {}).get(marker, {}).get('on') == columns[c]:
                        g.edge(ident, footnotes[marker], 'HAS_FOOTNOTE')
                if _clean(cell.get('text')) in legends:
                    g.edge(legends[_clean(cell.get('text'))], ident, 'GOVERNS')
                for condition in row.get('applies') or []:
                    cond = g.node(f'condition:{condition["text"]}', 'Condition', 'when ' + condition['text'], how=condition.get('kind'))
                    g.edge(cond, ident, 'APPLIES_TO')
                if row.get('review'):
                    review = g.node(f'review:{row["review"]}', 'ReviewDecision', f'review {row["review"]}', state=row['review'])
                    g.edge(ident, review, 'REVIEWED_BY')
                source = g.node(f'line:{line}', 'Provenance', f'line {line}', line=line)
                g.edge(ident, source, 'EXTRACTED_FROM')
                if typed and (detail == 'values' or typed['kind'] == 'formula'):   # a formula says how a value depends on others, so it is structure
                    _typed(g, ident, typed, r, c, unit_node)
        for line, member_rows in by_line.items():   # one line states several rows: a `*` line, or a grid line
            if axes and len(member_rows) > 1:
                group = g.node(f'group:{line}', 'Group', f'line {line}: {len(member_rows) * len(value_columns)} cells', line=line, cells=len(member_rows) * len(value_columns))
                g.edge(group, root, 'BELONGS_TO_TABLE')
                for member_row in member_rows:
                    for c in value_columns:
                        g.edge(group, cell_ids[(member_row, c)], 'CONTAINS')
        # the model parameters that cite a cell of this table
        for other in index.docs.values():
            for unit in other['parsed']['units']:
                if unit['kind'] != 'parameter_value' or not unit.get('binds') or not unit.get('from'):
                    continue
                for (r, c), ident in cell_ids.items():
                    if unit['from'].replace(' ', '') == f"{table_ref}[{lookup.row_key(rows[r])}, {columns[c]}]".replace(' ', ''):
                        param = g.node(f'param:{unit["binds"]}', 'Parameter', unit['binds'], by=links.ref_text(other['ref'], unit['anchor']))
                        g.edge(param, ident, 'SOURCED_FROM')
    counts = {}
    for item in g.nodes:
        counts[item['kind']] = counts.get(item['kind'], 0) + 1
    return {'ref': table_ref, 'detail': detail, 'nodes': g.nodes, 'edges': g.edges, 'counts': counts, 'edge_counts': {t: sum(1 for e in g.edges if e['type'] == t) for t in EDGE_TYPES if any(e['type'] == t for e in g.edges)},
            'view': table.get('view'), 'notes': notes}


def _typed(g: Graph, cell: str, typed: dict, r: int, c: int, unit_node):
    unit = typed.get('unit') or ''
    if typed['kind'] == 'formula':
        node = g.node(f'formula:{r}:{c}', 'Formula', typed['expression'], unit=unit)
        g.edge(cell, node, 'HAS_FORMULA')
        for name in typed['variables']:
            g.edge(node, f'variable:{name}', 'USES_VARIABLE')
        for ref in typed['refs']:
            g.edge(node, f'cell:{ref["row"]}:{ref["column"]}', 'COMPUTED_FROM')
        return
    if typed['kind'] == 'quantity':
        node = g.node(f'value:{r}:{c}', 'Value', tables.show(typed), value=typed['value'], unit=unit)
        g.edge(cell, node, 'HAS_VALUE')
    elif typed['kind'] == 'range':
        node = g.node(f'interval:{r}:{c}', 'Interval', tables.show(typed), low=typed['low'], high=typed['high'], unit=unit)
        g.edge(cell, node, 'HAS_INTERVAL')
    else:
        node = g.node(f'constraint:{r}:{c}', 'Constraint', tables.show(typed), op=typed['op'], value=typed['value'], unit=unit)
        g.edge(cell, node, 'CONSTRAINED_BY')
    if unit_node(unit):
        g.edge(node, unit_node(unit), 'HAS_UNIT')

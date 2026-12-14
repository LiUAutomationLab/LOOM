// What a table graph (mtstudio/documents/table_graph.py) says about one cell, for the Unit panel. Pure: the graph is derived from the MT source on the server and is never edited here;
// clicking a cell only reads its neighbours. The document shows the table itself; the graph is not drawn.

const into = (graph, id, type) => graph.edges.filter(edge => edge.target === id && edge.type === type);
const out = (graph, id, type) => graph.edges.filter(edge => edge.source === id && edge.type === type);

export function cellStructure(graph, row, column) {
  const cell = graph?.nodes.find(node => node.kind === 'Cell' && node.row === row && node.column === column);
  if (!cell) return null;
  const node = id => graph.nodes.find(item => item.id === id);
  const header = out(graph, cell.id, 'HAS_COLUMN_HEADER').map(edge => node(edge.target))[0];
  const typed = [...out(graph, cell.id, 'HAS_VALUE'), ...out(graph, cell.id, 'HAS_INTERVAL'), ...out(graph, cell.id, 'CONSTRAINED_BY')].map(edge => node(edge.target))[0];
  const formula = out(graph, cell.id, 'HAS_FORMULA').map(edge => node(edge.target))[0];
  const unitOf = holder => out(graph, holder?.id, 'HAS_UNIT').map(edge => node(edge.target)?.label)[0] || '';
  const group = into(graph, cell.id, 'CONTAINS').map(edge => node(edge.source))[0];
  return {
    id: cell.id,
    text: cell.label,
    reads: cell.reads,   // quantity, range, bound or text
    at: out(graph, cell.id, 'AT_MEMBER').map(edge => ({ axis: edge.axis, member: node(edge.target)?.label })),   // the member of each axis the cell sits at
    rowLabel: out(graph, cell.id, 'HAS_ROW_HEADER').map(edge => node(edge.target)?.label)[0] || null,
    column: header ? { name: header.label, unit: header.unit || unitOf(header) } : null,
    typed: typed ? { kind: typed.kind, label: typed.label, unit: typed.unit || unitOf(typed) } : null,
    formula: formula ? { expression: formula.label, variables: out(graph, formula.id, 'USES_VARIABLE').map(edge => node(edge.target)?.label),   // what it needs and which cells it is computed from
      from: out(graph, formula.id, 'COMPUTED_FROM').map(edge => node(edge.target)?.label) } : null,
    footnotes: out(graph, cell.id, 'HAS_FOOTNOTE').map(edge => node(edge.target)).map(item => ({ marker: item.marker, text: item.label })),
    means: into(graph, cell.id, 'GOVERNS').map(edge => node(edge.source)).filter(item => item.kind === 'Legend').map(item => ({ symbol: item.symbol, meaning: item.meaning })),
    conditions: into(graph, cell.id, 'APPLIES_TO').map(edge => node(edge.source).label),
    group: group ? { label: group.label, cells: group.cells, line: group.line } : null,   // the cells one source line states together
    line: cell.line,
    review: out(graph, cell.id, 'REVIEWED_BY').map(edge => node(edge.target).state)[0] || null,
    citedBy: into(graph, cell.id, 'SOURCED_FROM').map(edge => node(edge.source)).map(item => ({ parameter: item.label, by: item.by })),
  };
}

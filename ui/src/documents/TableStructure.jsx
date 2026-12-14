import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../model.js';
import { cellStructure } from './tableStructure.js';

// Which cell of which table a person clicked. The paper sets it, the Unit panel and the node view read it.
export const PickContext = createContext({ pick: null, setPick: () => {} });
export const usePick = () => useContext(PickContext);

const cache = new Map();

// The graph of a table, derived by the server from its MT source. One fetch for each version of the document.
export function useTableGraph(doc, unit, project) {
  const [state, setState] = useState({ graph: null, error: '' });
  const key = `${doc?.path}|${doc?.content_hash || ''}|${unit?.anchor}`;
  useEffect(() => {
    if (!doc?.path || !unit?.anchor) return undefined;
    if (cache.has(key)) { setState({ graph: cache.get(key), error: '' }); return undefined; }
    let live = true;
    setState({ graph: null, error: '' });
    api(`/api/docs/table-graph?${new URLSearchParams({ path: doc.path, anchor: unit.anchor, detail: 'values', project: project || '' })}`)
      .then(graph => { cache.set(key, graph); if (live) setState({ graph, error: '' }); })
      .catch(error => { if (live) setState({ graph: null, error: error.message }); });
    return () => { live = false; };
  }, [key, project]);   // eslint-disable-line react-hooks/exhaustive-deps
  return state;
}

// The side panel: what the clicked cell is made of, read from its neighbours in the graph.
export function CellStructure({ unit, doc, project }) {
  const { pick } = usePick();
  const { graph, error } = useTableGraph(doc, unit, project);
  const mine = pick && pick.anchor === unit.anchor ? pick : null;
  const structure = useMemo(() => (graph && mine ? cellStructure(graph, mine.row, mine.column) : null), [graph, mine?.row, mine?.column]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (error) return <p className="dc-error" role="alert">{error}</p>;
  if (!graph) return null;
  return <div className="dc-structure"><h4>Structure of this table</h4>
    <p className="dc-muted">{Object.entries(graph.counts).filter(([kind]) => ['Header', 'Cell', 'Group', 'Footnote', 'Legend', 'Condition'].includes(kind)).map(([kind, count]) => `${count} ${kind.toLowerCase()}${count === 1 ? '' : 's'}`).join(' · ')}</p>
    {!structure && <p className="dc-muted">Click a cell on the paper to see what it is made of.</p>}
    {structure && <dl className="dc-cell-structure">
      <dt>Cell</dt><dd><b>{structure.text}</b> <span className="dc-muted">({structure.reads})</span></dd>
      {structure.at.length > 0 && <><dt>At</dt><dd>{structure.at.map(item => <div key={item.axis}>{item.axis} = <b>{item.member}</b></div>)}</dd></>}
      {structure.rowLabel && <><dt>Row</dt><dd>{structure.rowLabel}</dd></>}
      {structure.column && <><dt>Column</dt><dd>{structure.column.name}{structure.column.unit ? ` [${structure.column.unit}]` : ''}</dd></>}
      {structure.typed && <><dt>Reads as</dt><dd>{structure.typed.kind} {structure.typed.label}</dd></>}
      {structure.formula && <><dt>Formula</dt><dd><code>{structure.formula.expression}</code>{structure.formula.variables.length > 0 && <div>needs {structure.formula.variables.join(', ')}</div>}{structure.formula.from.length > 0 && <div>computed from {structure.formula.from.join(', ')}</div>}</dd></>}
      {structure.means.map(item => <React.Fragment key={item.symbol}><dt>Means</dt><dd>“{item.symbol}” stands for <b>{item.meaning}</b></dd></React.Fragment>)}
      {structure.footnotes.map(item => <React.Fragment key={item.marker}><dt>Footnote {item.marker}</dt><dd>{item.text}</dd></React.Fragment>)}
      {structure.conditions.map(item => <React.Fragment key={item}><dt>Holds</dt><dd>{item}</dd></React.Fragment>)}
      {structure.group && <><dt>Stated with</dt><dd>{structure.group.cells - 1} other cell{structure.group.cells === 2 ? '' : 's'} on line {structure.group.line}</dd></>}
      <dt>Source</dt><dd>line {structure.line}{structure.review ? `, review ${structure.review}` : ''}</dd>
      {structure.citedBy.map(item => <React.Fragment key={item.parameter}><dt>Cited by</dt><dd>{item.parameter} <span className="dc-muted">({item.by})</span></dd></React.Fragment>)}
    </dl>}</div>;
}

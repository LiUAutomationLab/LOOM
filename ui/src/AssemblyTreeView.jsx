import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, Position, ReactFlow } from '@xyflow/react';
import { ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown } from 'lucide-react';
import { api } from './model.js';
import { KINDS, ROW, foldable, foldedAtFirst, treeItems, treePlaces } from './assemblyGraph.js';
import TablerIcon from './TablerIcon.jsx';
import { t } from './i18n/index.js';

const openModel = path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path } }));
const stem = path => path.split('/').pop().replace(/\.mt$/, '');
const said = count => count === null ? '?' : count;

function TreeItem({ data: { item, from, top, here, onFold } }) {
  const look = KINDS[item.kind] || KINDS.part;
  const facts = [item.path, from && (item.count === null ? t('The code does not say how many') : t('{count} in {name}', { count: item.count, name: from.name })),
    from && from.parent && item.total !== null && t('{count} in all of {name}', { count: item.total, name: top })].filter(Boolean).join('\n');
  return <div className={`kg-tree-item ${item.kind}${here ? ' open-now' : ''}`} data-tree-item={item.key}>
    <Handle type="target" position={Position.Left} />
    <button type="button" className="kg-tree-name nodrag" title={facts} aria-label={t('Open {name}', { name: item.name })} onClick={() => openModel(item.path)}>
      <TablerIcon name={look.icon} size={14} title={t(look.label)} /><span>{item.name}</span></button>
    {from && item.count !== 1 && <span className="kg-tree-times" title={facts}>× {said(item.count)}</span>}
    {item.more && <button type="button" className="kg-tree-fold nodrag" aria-expanded={item.open} aria-label={`${item.open ? t('Hide parts') : t('Show parts')}: ${item.name}`} title={item.open ? t('Hide parts') : t('Show parts')} onClick={() => onFold(item.key)}>
      {item.open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</button>}
    <Handle type="source" position={Position.Right} />
  </div>;
}

const nodeTypes = { item: TreeItem };

/** The open project as its main assembly is put together, with how many there are of each part. Read from the code; what the code does not say is
    counted in the built model, at once when that model is the one that is open (it is built already), and otherwise when asked for. */
export default function AssemblyTreeView({ project, sourcePath }) {
  const [found, setFound] = useState(null), [error, setError] = useState(''), [counting, setCounting] = useState(false), [folded, setClosed] = useState(null);   // null: as it opens
  const canvas = useRef(null), asked = useRef(0);
  const at = `/api/library/structure?project=${encodeURIComponent(project)}`;
  const unsure = result => Object.values(result.parts).some(part => part.uses.some(use => use.count === null));
  const count = () => {
    const turn = asked.current;
    setCounting(true); setError('');
    api(`${at}&counted=1`).then(result => { if (turn === asked.current) setFound(result); }).catch(failure => { if (turn === asked.current) setError(failure.message); })
      .finally(() => { if (turn === asked.current) setCounting(false); });
  };
  useEffect(() => {
    const read = () => {
      const turn = ++asked.current;
      setCounting(false);
      api(at).then(result => { if (turn !== asked.current) return; setFound(result); setError(''); if (result.main === sourcePath && unsure(result)) count(); })
        .catch(failure => { if (turn === asked.current) setError(failure.message); });
    };
    read(); window.addEventListener('mt-library-changed', read);
    return () => { asked.current += 1; window.removeEventListener('mt-library-changed', read); };
  }, [at, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  const closed = useMemo(() => folded || new Set(found ? foldedAtFirst(found) : []), [folded, found]);
  const items = useMemo(() => found ? treeItems(found, closed) : [], [found, closed]);
  const drawing = useMemo(() => {
    const places = treePlaces(items), byKey = new Map(items.map(item => [item.key, item]));
    const onFold = key => setClosed(now => { const next = new Set(now || closed); if (!next.delete(key)) next.add(key); return next; });
    return {
      nodes: items.map(item => ({ id: item.key, type: 'item', position: places[item.key], draggable: false, focusable: false, initialWidth: 210, initialHeight: 30,
        data: { item, from: byKey.get(item.parent), top: items[0].name, here: item.path === sourcePath, onFold } })),
      edges: items.filter(item => item.parent).map(item => ({ id: `in:${item.key}`, source: item.parent, target: item.key, type: 'smoothstep', focusable: false })),
    };
  }, [items, sourcePath, closed]);
  // all of it when that can be read, and otherwise the main assembly at the left at a size that can
  const frame = flow => {
    const height = canvas.current?.clientHeight || 600, width = canvas.current?.clientWidth || 800, top = drawing.nodes[0]?.position.y || 0;
    const right = Math.max(...drawing.nodes.map(node => node.position.x)) + 210, bottom = Math.max(...drawing.nodes.map(node => node.position.y)) + ROW;
    const zoom = Math.max(0.75, Math.min(1.1, (height - 40) / bottom, (width - 40) / right)), whole = bottom * zoom <= height - 40;
    flow.setViewport({ x: 20, y: whole ? (height - bottom * zoom) / 2 : height / 2 - (top + 15) * zoom, zoom });
  };
  const folds = found ? foldable(found) : [], missing = found ? Object.values(found.missing).flat() : [], some = items.some(item => item.count === null);
  return <>
    <div className="kg-atlas-filters kg-current-filters">
      <strong>{found?.main ? stem(found.main) : project}</strong>
      {folds.length > 0 && <>
        <button type="button" className="icon-button" title={t('Show all parts')} aria-label={t('Show all parts')} onClick={() => setClosed(new Set())}><ChevronsUpDown size={16} /></button>
        <button type="button" className="icon-button" title={t('Fold to the top level')} aria-label={t('Fold to the top level')} onClick={() => setClosed(new Set(folds))}><ChevronsDownUp size={16} /></button></>}
    </div>
    <div className="kg-stage"><div className="kg-canvas" ref={canvas}>
      {!found ? <p className="kg-message" role={error ? 'alert' : 'status'}>{error || t('Reading the assembly…')}</p>
        : !found.main ? <p className="kg-message">{t('This project has no main assembly. In the Library, right-click an assembly and choose Set as main assembly.')}</p>
          : <ReactFlow key={found.main} nodes={drawing.nodes} edges={drawing.edges} nodeTypes={nodeTypes} minZoom={0.15} maxZoom={2} nodesConnectable={false} elementsSelectable={false} zoomOnDoubleClick={false} onInit={frame}>
            <Background gap={24} size={1} color="#dce6e3" /><Controls showInteractive={false} />
          </ReactFlow>}
    </div></div>
    {found?.main && (some || counting || error || missing.length > 0 || found.unused.length > 0 || items.length === 1) && <div className="kg-tree-notes">
      {items.length === 1 && <span>{t('Its parts are drawn in this file, not in files of their own.')}</span>}
      {counting ? <span role="status">{t('Building the assembly to count the rest…')}</span>
        : some && <span>{found.counted ? t('× ?: not a part of its own in the built model, so it cannot be counted.') : t('× ?: the code does not say how many (a pattern or a loop).')} {!found.counted && <button type="button" title={t('Builds the main assembly and counts what is in it')} onClick={count}>{t('Count them')}</button>}</span>}
      {error && <span role="alert">{error}</span>}
      {missing.length > 0 && <span role="alert">{t('Not found:')} {missing.join(', ')}</span>}
      {found.unused.length > 0 && <details><summary>{t('Not in the main assembly ({count})', { count: found.unused.length })}</summary><div className="kg-tree-rest">{found.unused.map(path =>
        <button key={path} type="button" title={path} onClick={() => openModel(path)}>{stem(path)}</button>)}</div></details>}
    </div>}
    <div className="kg-footer"><span>{t('Click a part to open it. × is how many one of the assembly holds.')}</span></div>
  </>;
}

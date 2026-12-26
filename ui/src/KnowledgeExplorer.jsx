import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow } from '@xyflow/react';
import { ArrowLeft, ArrowUpRight, GitBranch, Layers3, PanelLeft, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import { AFTER_NEW_FILE_MS } from './libraryLists.js';
import { fileNeighbourhood, neighbourhoodLayout } from './fileNeighbourhood.js';
import TablerIcon from './TablerIcon.jsx';
import { libraryIconFor } from './libraryIcons.js';
import CurrentMtView from './CurrentMtView.jsx';
import AssemblyTreeView from './AssemblyTreeView.jsx';
import './tableCard.css';
import { t } from './i18n/index.js';

function sideHandles(width, height) {
  return [
    { type: 'target', position: Position.Left, x: 0, y: height / 2, width: 1, height: 1 },
    { type: 'source', position: Position.Right, x: width, y: height / 2, width: 1, height: 1 },
  ];
}

function SignatureNode({ data }) {
  return <><Handle type="target" position={Position.Left} />{data.label}<Handle type="source" position={Position.Right} /></>;
}

const signatureNodeTypes = { signature: SignatureNode };

function methodDrawing(entry) {
  const signature = entry?.method_signature;
  if (!signature) return { nodes: [], edges: [] };
  const inputs = [
    ...(signature.geometry_inputs || []).map(port => ({ ...port, category: 'Geometry input', detail: `${port.type} · ${port.minimum}..${port.maximum ?? '*'}` })),
    ...(signature.value_inputs || []).map(port => ({ ...port, category: 'Value input', detail: `${port.type}${port.optional ? ' · optional' : ''}${port.source ? ` · ${port.source}` : ''}` })),
  ];
  const outputs = [
    ...(signature.outputs || (signature.output ? [signature.output] : [])).map(port => ({ ...port, category: 'Result' })),
    ...(signature.output_ports || []).map(port => ({ ...port, category: 'Exposed output', detail: `${port.type}${port.source ? ` · ${port.source}` : ''}` })),
  ];
  const spacing = 92;
  const height = Math.max(inputs.length, outputs.length, 1) * spacing;
  const portNode = (port, side, index, count) => {
    const id = `${side}:${index}`;
    const x = side === 'input' ? 0 : 710;
    const y = (height - count * spacing) / 2 + index * spacing + 10;
    return { id, type: 'signature', position: { x, y }, draggable: false, initialWidth: 210, initialHeight: 68,
      handles: sideHandles(210, 68),
      className: `kg-signature-node kg-signature-${side}${port.category === 'Geometry input' ? ' kg-signature-geometry' : ''}`,
      data: { label: <><small>{port.category}</small><strong>{port.name}</strong><span title={port.detail || port.type}>{port.detail || port.type}</span></> },
      ariaLabel: `${port.category} ${port.name}, ${port.detail || port.type}` };
  };
  const nodes = [
    ...inputs.map((port, index) => portNode(port, 'input', index, inputs.length)),
    { id: 'method', type: 'signature', position: { x: 340, y: height / 2 - 40 }, draggable: false, initialWidth: 240, initialHeight: 80,
      handles: sideHandles(240, 80), className: 'kg-signature-node kg-signature-method',
      data: { label: <><small>{t('MT METHOD')}</small><strong>{entry.name}</strong><span>{entry.qualified_name}</span></> },
      ariaLabel: `MT method ${entry.name}` },
    ...outputs.map((port, index) => portNode(port, 'output', index, outputs.length)),
  ];
  const edges = [
    ...inputs.map((port, index) => ({ id: `input:${index}`, source: `input:${index}`, target: 'method', className: 'kg-signature-edge-input',
      type: 'smoothstep', markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12 } })),
    ...outputs.map((port, index) => ({ id: `output:${index}`, source: 'method', target: `output:${index}`, className: 'kg-signature-edge-output',
      type: 'smoothstep', markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12 } })),
  ];
  return { nodes, edges };
}

// One file among its neighbours (fileNeighbourhood.js): what it uses on the left, what uses it on the right, and the
// models it ends up in beyond those. Its internals are the Nodes view's: the file's own card opens it there.
const ROLE_NOTE = { uses: 'it uses this', usedBy: 'uses it', endsIn: 'ends up in' };
function neighbourhoodDrawing(neighbourhood) {
  const layout = neighbourhoodLayout(neighbourhood);
  const nodes = layout.nodes.map(row => {
    if (row.more) return { id: row.id, position: { x: row.x, y: row.y }, draggable: false, selectable: false, initialWidth: 210, initialHeight: 52,
      handles: sideHandles(210, 52), className: 'kg-node kg-more', data: { label: <><strong>{t('+{more} more', { more: row.more })}</strong><small>{t('listed in the panel')}</small></> } };
    const entry = row.entry, standard = entry.library_group === 'Standard Library';
    const where = standard ? `Standard · ${entry.category || ''}` : entry.project || entry.kind;
    const note = row.role === 'center' ? `${entry.kind} · ${where}` : row.role === 'endsIn'
      ? `${where} · ${row.steps} step${row.steps === 1 ? '' : 's'} up` : `${where}${row.count > 1 ? ` · ×${row.count}` : ''}`;
    return { id: row.id, position: { x: row.x, y: row.y }, draggable: false, initialWidth: 210, initialHeight: 60, handles: sideHandles(210, 60),
      className: `kg-node kg-${row.role === 'center' ? 'class kg-focused kg-center' : standard ? 'standard' : 'user'}${entry.missing ? ' kg-missing' : ''}${entry.parse_error ? ' kg-broken' : ''}`,
      data: { path: row.path, label: <><strong>{entry.name}</strong><small>{entry.parse_error ? 'does not read · ' : ''}{note}</small></> } };
  });
  const edges = layout.edges.map(edge => ({ id: edge.id, source: edge.source, target: edge.target, type: 'smoothstep',
    className: edge.kind === 'reach' ? 'kg-reach-edge' : 'kg-use-edge', ...(edge.count > 1 ? { label: `×${edge.count}` } : {}),
    style: edge.kind === 'reach' ? { strokeDasharray: '5 4' } : undefined, markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12 } }));
  return { nodes, edges };
}

function NeighbourList({ title, part, note, onChoose }) {
  if (!part.total) return null;
  return <div className="kg-neighbor-list"><strong>{title} ({part.total})</strong>{part.all.map(row =>
    <button key={row.entry.source_path} onClick={() => onChoose(row.entry.source_path)} title={row.entry.source_path}>{row.entry.name}<small>{note(row)}</small></button>)}</div>;
}

export default function KnowledgeExplorer({ sourcePath, onOpenSource, onSelectSymbol, reviewSelectedSymbols = [], reusePlan, planFocus }) {
  const [entries, setEntries] = useState([]), [libraryLinks, setLibraryLinks] = useState([]);
  const [selectedPath, setSelectedPath] = useState(sourcePath), [view, setView] = useState('atlas');
  const [browserOpen, setBrowserOpen] = useState(false), [methodPath, setMethodPath] = useState(null);
  const [chosen, setChosen] = useState(null);   // Assembly tree or Current MT, as the person chose; null: the tree for the project's main assembly, Current MT for any other file
  const [main, setMain] = useState(undefined);      // the project's main model; undefined while it is asked for
  const [error, setError] = useState('');

  useEffect(() => { setSelectedPath(sourcePath); }, [sourcePath]);
  useEffect(() => {
    let live = true;
    const project = /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1];
    setChosen(null); setMain(undefined);
    if (project) api(`/api/library/structure?project=${encodeURIComponent(project)}`).then(found => { if (live) setMain(found.main || null); }).catch(() => { if (live) setMain(null); });
    return () => { live = false; };
  }, [sourcePath]);
  // Only the open project's files and what they use are read (/api/knowledge/library-map?project=), never the whole library.
  const openProject = /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
  const asking = !chosen && !reusePlan && Boolean(openProject) && main === undefined;
  const shown = openProject && (chosen ? chosen === 'assembly' : !reusePlan && main === sourcePath) ? 'assembly' : 'current';
  useEffect(() => {
    let cancelled = false;
    const mapUrl = openProject ? `/api/knowledge/library-map?project=${encodeURIComponent(openProject)}`
      : sourcePath ? `/api/knowledge/library-map?path=${encodeURIComponent(sourcePath)}` : '';
    const refresh = () => Promise.all([mapUrl ? api(mapUrl) : Promise.resolve({ links: [], entries: [] }), api('/api/knowledge/tables').catch(() => ({ entries: [], links: [] }))])
      .then(([map, tables]) => {   // a table of a standard is one node on the map (kind Table), linked to the models that use it; its cells are not nodes
        if (!cancelled) { setEntries([...(map.entries || []), ...(tables.entries || [])]); setLibraryLinks([...(map.links || []), ...(tables.links || [])]); setError(''); }
      }).catch(failure => { if (!cancelled) setError(failure.message); });
    // a new file from File > New MT file (`added`) is read a little later, not while the new model opens (libraryLists.js says why)
    let later = null;
    const changed = event => { clearTimeout(later); if (event?.detail?.added) later = setTimeout(refresh, AFTER_NEW_FILE_MS); else refresh(); };
    refresh(); window.addEventListener('mt-library-changed', changed);
    return () => { cancelled = true; clearTimeout(later); window.removeEventListener('mt-library-changed', changed); };
  }, [openProject, sourcePath]);
  const currentEntry = entries.find(entry => entry.source_path === sourcePath);
  const currentPaths = useMemo(() => {
    if (!currentEntry) return new Set();
    const paths = new Set(entries.filter(entry => currentEntry.project
      ? entry.project === currentEntry.project : entry.source_path === sourcePath).map(entry => entry.source_path));
    let changed = true;
    while (changed) {
      changed = false;
      libraryLinks.forEach(link => {
        if (paths.has(link.source_path) && !paths.has(link.target_path)) { paths.add(link.target_path); changed = true; }
      });
    }
    return paths;
  }, [entries, libraryLinks, currentEntry?.source_path, currentEntry?.project, sourcePath]);
  const filtered = useMemo(() => entries.filter(entry => currentPaths.has(entry.source_path)), [entries, currentPaths]);
  const selectedEntry = entries.find(entry => entry.source_path === selectedPath);
  const methodEntry = entries.find(entry => entry.source_path === methodPath);
  const neighbourhood = useMemo(() => view === 'class' ? fileNeighbourhood(entries, libraryLinks, selectedPath) : null, [view, entries, libraryLinks, selectedPath]);
  const drawing = useMemo(() => view === 'method' ? methodDrawing(methodEntry)
    : neighbourhood ? neighbourhoodDrawing(neighbourhood) : { nodes: [], edges: [] }, [view, methodEntry, neighbourhood]);
  const [tableCard, setTableCard] = useState(null);   // the card of the table chosen on the map: a few lines of MT; the table itself is read in Documents
  const chooseClass = path => {
    const table = entries.find(entry => entry.source_path === path && entry.kind === 'Table');
    if (table) {
      setTableCard({ entry: table, text: 'Reading the table…' });
      api(`/api/docs/table-card?${new URLSearchParams({ path: table.table.path, anchor: table.table.anchor })}`)
        .then(answer => setTableCard({ entry: table, text: answer.card })).catch(failure => setTableCard({ entry: table, text: failure.message }));
      return;
    }
    setSelectedPath(path); setView('class'); setBrowserOpen(false);
  };
  // In a file's connections a click moves to the clicked file, but only once it is clear the click is not the first half of a
  // double-click (which opens the file in Nodes): moving at once redraws the graph and the second click would be lost.
  const moveTimer = useRef(0);
  useEffect(() => () => clearTimeout(moveTimer.current), []);
  const moveSoon = path => { clearTimeout(moveTimer.current); moveTimer.current = setTimeout(() => chooseClass(path), 260); };
  const chooseMethod = path => { setMethodPath(path); setView('method'); };

  return <section className={`kg-explorer${browserOpen ? '' : ' browser-hidden'}`} aria-label={t('Knowledge graph explorer')}>
    {browserOpen && <aside className="kg-browser">
      <div className="kg-browser-heading"><Layers3 size={17} /><strong>{t('Model Library')}</strong><span>{t('{length} classes', { length: filtered.length })}</span></div>
      <div className="kg-class-list" aria-label={t('MT classes')}>
        {filtered.map(entry => <button key={entry.source_path} className={selectedPath === entry.source_path ? 'selected' : ''} onClick={() => chooseClass(entry.source_path)} title={entry.source_path}>
          <TablerIcon name={libraryIconFor(entry)} size={14} className="entry-icon" />
          <span>{entry.name}<small>{entry.library_group === 'Standard Library' ? t('Standard · {category}', { category: entry.category }) : t('User · {project}', { project: entry.project })}</small></span><em>{entry.kind}</em>
        </button>)}
        {!filtered.length && <p>{t('No files to show.')}</p>}
      </div>
    </aside>}
    <div className="kg-main">
      {tableCard && <aside className="kg-table-card" aria-label={t('Table card')}>
        <div className="kg-inspector-heading"><strong>{tableCard.entry.qualified_name}</strong><button className="icon-button" title={t('Close')} onClick={() => setTableCard(null)}><X size={14} /></button></div>
        <small>{t('Table · {summary}', { summary: tableCard.entry.summary })}</small>
        <pre>{tableCard.text}</pre>
        <small>{t('The table is read in Documents; its cells are not nodes of this map.')}</small>
      </aside>}
      <div className="kg-toolbar">
        <button className="icon-button" title={browserOpen ? t('Hide class list') : t('Show class list')} onClick={() => setBrowserOpen(value => !value)}><PanelLeft size={17} /></button>
        {view === 'class' && <button className="icon-button" title={t('Back')} onClick={() => { setView('atlas'); setBrowserOpen(true); }}><ArrowLeft size={17} /></button>}
        {view === 'method' && <button className="icon-button" title={t('Back')} aria-label={t('Back')} onClick={() => setView('atlas')}><ArrowLeft size={17} /></button>}
        <strong title={view === 'class' ? selectedPath : view === 'method' ? methodEntry?.qualified_name : undefined}>{view === 'class' ? selectedEntry?.qualified_name || t('Connections')
          : view === 'method' ? methodEntry?.name || t('Method signature')
          : currentEntry?.project || currentEntry?.name || (shown === 'assembly' ? openProject : t('Current MT'))}</strong>
        <span className="kg-graph-count">{view !== 'atlas' ? t('{length} nodes · {length2} links', { length: drawing.nodes.length, length2: drawing.edges.length })
          : shown === 'assembly' ? null : t('{length} MT files', { length: entries.filter(entry => entry.project === currentEntry?.project && entry.library_group !== 'Standard Library').length })}</span>
        {view === 'class' && selectedEntry && <button className="kg-open-nodes" title={t('Open this file in the Nodes view, where its internals are drawn and edited')} onClick={() => onOpenSource?.(selectedPath)}>{t('Open in Nodes')} <ArrowUpRight size={14} /></button>}
        {view === 'method' && methodEntry && <button className="icon-button" title={t('Open MT method in modeller')} onClick={() => onOpenSource?.(methodPath)}><ArrowUpRight size={17} /></button>}
      </div>
      {view === 'atlas' && openProject && <div className="kg-atlas-filters">
        <div className="kg-segments" role="group" aria-label={t('What the graph shows')}>{[['assembly', t('Assembly tree'), t('The main assembly of this project, down to its parts, with how many of each')], ['current', t('Current MT'), t('How the open file works inside, and what it uses')]].map(([id, label, title]) =>
          <button key={id} className={!asking && shown === id ? 'active' : ''} aria-pressed={!asking && shown === id} title={title} onClick={() => setChosen(id)}>{label}</button>)}</div>
      </div>}
      {view === 'atlas' && asking ? <p className="kg-message" role="status">{t('Loading…')}</p> : view === 'atlas' && shown === 'assembly' ? <AssemblyTreeView key={openProject} project={openProject} sourcePath={sourcePath} />
        : view === 'atlas' ? <CurrentMtView entries={entries} sourcePath={sourcePath} onOpenSource={onOpenSource} onSelectSymbol={onSelectSymbol} reviewSelectedSymbols={reviewSelectedSymbols} reusePlan={reusePlan} planFocus={planFocus} /> : <>
      <div className={`kg-stage${view === 'class' && neighbourhood ? ' has-inspector' : ''}`}>
        <div className={`kg-canvas${view === 'method' ? ' kg-method-canvas' : ''}`}>
          {error ? <p className="kg-message" role="alert">{error}</p>
              : !drawing.nodes.length ? <p className="kg-message">{t('There is nothing to show for this file.')}</p>
                : <ReactFlow key={`${view}:${selectedPath}:${drawing.nodes.length}`}
                    nodes={drawing.nodes} edges={drawing.edges} nodeTypes={signatureNodeTypes} zoomOnDoubleClick={false} fitView fitViewOptions={{ padding: 0.24, maxZoom: 1.1 }} minZoom={0.08} maxZoom={2.5}
                    nodesDraggable={false} nodesConnectable={false} elementsSelectable
                    onNodeClick={(_, node) => { if (view === 'class' && node.data?.path && node.id !== 'center') moveSoon(node.data.path); }}
                    onNodeDoubleClick={(_, node) => { if (view === 'class' && node.data?.path) { clearTimeout(moveTimer.current); onOpenSource?.(node.data.path); } }}>
                    <Background gap={24} size={1} color="#dce6e3" /><Controls showInteractive={false} />
                    <MiniMap pannable zoomable nodeColor={node => node.className?.includes('method') ? '#bb8643' : '#5d9c85'} />
                  </ReactFlow>}
          {view === 'class' && neighbourhood?.standalone && <p className="kg-limit">{t('No file of this project uses this one, and it uses no other file.')}</p>}
        </div>
        {view === 'class' && neighbourhood && <aside className="kg-inspector" aria-label={t('File connections')}>
          <div className="kg-inspector-heading"><strong>{neighbourhood.center.name}</strong></div>
          <small>{neighbourhood.center.kind} · {neighbourhood.center.library_group === 'Standard Library' ? t('Standard Library · {category}', { category: neighbourhood.center.category }) : neighbourhood.center.project}</small>
          <code>{neighbourhood.center.qualified_name || neighbourhood.center.source_path}</code>
          {neighbourhood.center.parse_error && <p className="kg-broken-note" role="alert">{t('This file does not read: {parse_error}', { parse_error: neighbourhood.center.parse_error })}</p>}
          {neighbourhood.center.summary && <p>{neighbourhood.center.summary}</p>}
          <button className="kg-open-class" onClick={() => onOpenSource?.(neighbourhood.center.source_path)}>{t('Open in Nodes')} <ArrowUpRight size={14} /></button>
          {neighbourhood.center.kind === 'Method' && neighbourhood.center.method_signature &&
            <button className="kg-open-class" onClick={() => chooseMethod(neighbourhood.center.source_path)}>{t('Inputs and outputs')} <ArrowUpRight size={14} /></button>}
          <NeighbourList title={t('Uses')} part={neighbourhood.uses} note={row => row.count > 1 ? `×${row.count}` : ''} onChoose={chooseClass} />
          <NeighbourList title={t('Used by')} part={neighbourhood.usedBy} note={row => row.count > 1 ? `×${row.count}` : ''} onChoose={chooseClass} />
          <NeighbourList title={t('Ends up in')} part={neighbourhood.endsIn} note={row => `${row.steps} step${row.steps === 1 ? '' : 's'} up`} onChoose={chooseClass} />
        </aside>}
      </div>
      <div className="kg-footer"><GitBranch size={13} /><span>{view === 'method' ? <>{t('The inputs and outputs of the method.')} <InfoTip about={t('this view')}>{t('The method as the MT library declares it. The lines show the inputs it needs and the outputs it gives.')}</InfoTip></>
          : <>{t('Click a file to see what uses it.')} <InfoTip about={t('this view')}>{t('Where the file sits in the project: what it uses, what uses it, and the models it ends up in. Double-click a file to open it in Nodes.')}</InfoTip></>}</span></div>
      </>}
    </div>
  </section>;
}

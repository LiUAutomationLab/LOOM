import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, MarkerType, Position, ReactFlow } from '@xyflow/react';
import { ArrowLeft, ArrowUpRight, Box, ChevronRight, CircleDot, EyeOff, FileCode2, Focus, Layers3, RotateCcw, Search, Wrench, X } from 'lucide-react';
import { api } from './model.js';
import { currentMtGraph } from './currentMtGraph.js';
import { mtExploration, mtNeighbors } from './mtExploration.js';

function GraphNode({ data }) {
  const Icon = data.kind === 'project' || data.kind === 'section' ? Layers3 : data.kind === 'file' ? FileCode2
    : data.kind === 'plan' || data.element?.construction_name ? Wrench : data.element?.kind === 'GeometryObject' ? CircleDot : Box;
  return <><Handle type="target" position={Position.Top} /><Icon size={data.kind === 'project' ? 29 : data.kind === 'file' ? 21 : 15} />
    <span className="kg-current-label">{data.label}</span>{data.kind === 'section' && <small>{data.count}</small>}
    <Handle type="source" position={Position.Bottom} /></>;
}

function PortNode({ data }) {
  return <><Handle type="target" position={Position.Left} /><span className="kg-current-port-label">{data.label}<small>{data.type}</small></span><Handle type="source" position={Position.Right} /></>;
}

const nodeTypes = { instance: GraphNode, port: PortNode };

export default function CurrentMtView({ entries, sourcePath, onOpenSource, onSelectSymbol, reviewSelectedSymbols = [], reusePlan, planFocus }) {
  const [activePath, setActivePath] = useState(sourcePath), [mode, setMode] = useState('detail');
  const [graph, setGraph] = useState(null), [loading, setLoading] = useState(false), [error, setError] = useState('');
  const [search, setSearch] = useState(''), [kind, setKind] = useState('all');
  const [pages, setPages] = useState({}), [expanded, setExpanded] = useState({});
  const [pinned, setPinned] = useState([]), [hidden, setHidden] = useState([]);
  const [direction, setDirection] = useState('both'), [showAllLinks, setShowAllLinks] = useState(false);
  const [selected, setSelected] = useState(null), [selectedEdge, setSelectedEdge] = useState(null);
  const [focusOnly, setFocusOnly] = useState(false), [menu, setMenu] = useState(null);
  const [positions, setPositions] = useState({}), [zoom, setZoom] = useState(0.6);
  const [viewCenter, setViewCenter] = useState({ x: 0, y: 0 }), [revealId, setRevealId] = useState(null);
  const flow = useRef(null), canvas = useRef(null), revealStage = useRef('');

  useEffect(() => {
    setActivePath(sourcePath); setMode('detail'); setSelected(null); setSelectedEdge(null);
    setPages({}); setExpanded({}); setPinned([]); setHidden([]); setFocusOnly(false); setPositions({});
    setViewCenter({ x: 0, y: 0 });
    revealStage.current = '';
  }, [sourcePath]);
  useEffect(() => {
    if (!activePath) { setGraph(null); return; }
    const controller = new AbortController();
    setLoading(true); setError(''); setGraph(null);
    api(`/api/knowledge/visualization?path=${encodeURIComponent(activePath)}`, { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setGraph(value); })
      .catch(failure => { if (!controller.signal.aborted) setError(failure.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [activePath]);

  const model = useMemo(() => currentMtGraph(entries, sourcePath, activePath, graph,
    { kind, limit: graph?.nodes.length || 0 }), [entries, sourcePath, activePath, graph, kind]);
  const activePlan = reusePlan?.source_path === activePath ? reusePlan : null;
  const planSymbols = new Set(activePlan?.steps.flatMap(step => step.symbols) || []);
  const focusSymbols = new Set(planFocus?.symbols || []);
  const planPins = activePlan ? model.nodes.filter(node => node.kind === 'instance' && planSymbols.has(node.element.symbol_path)).map(node => node.id) : [];
  const exploration = useMemo(() => mtExploration(model, activePath,
    { pages, expanded, pinned: [...pinned, ...planPins], hidden, direction, showAllLinks: showAllLinks || Boolean(activePlan), selected,
      focusOnly: focusOnly && !activePlan, zoom, center: viewCenter }),
  [model, activePath, pages, expanded, pinned, planPins.join(','), hidden, direction, showAllLinks, selected, focusOnly, activePlan, zoom, viewCenter]);
  const activeEntry = entries.find(entry => entry.source_path === activePath);
  const planView = useMemo(() => {
    if (!activePlan) return null;
    const source = new Map(model.nodes.filter(node => node.kind === 'instance').map(node => [node.element.symbol_path, node]));
    const providers = activePlan.preserved_symbols.map(symbol => source.get(symbol)).filter(Boolean);
    const rails = activePlan.removed_symbols.map(symbol => source.get(symbol)).filter(Boolean);
    const consumerSymbols = [...new Set(activePlan.output_map.flatMap(output => output.consumers.map(consumer => consumer.target)))];
    const consumers = consumerSymbols.map(symbol => source.get(symbol)).filter(Boolean);
    const place = (rows, x, spread) => rows.map((node, index) => ({ ...node,
      position: { x, y: (index - (rows.length - 1) / 2) * spread } }));
    const file = model.nodes.find(node => node.id === `file:${activePath}`);
    const nodes = [file && { ...file, position: { x: 0, y: -320 } },
      ...place(providers, -420, 180), ...place(rails, -140, 120), ...place(consumers, 620, 160)].filter(Boolean);
    const ids = new Set(nodes.map(node => node.id));
    return { nodes, edges: model.edges.filter(edge => edge.kind === 'dependency' && ids.has(edge.source) && ids.has(edge.target)) };
  }, [activePlan, model, activePath]);
  const displayed = mode === 'overview' ? model.nodes.filter(node => node.kind !== 'instance') : planView?.nodes || exploration.nodes;
  const displayedIds = new Set(displayed.map(node => node.id));
  const displayedEdges = mode === 'overview' ? model.edges.filter(edge => edge.kind === 'contains' && displayedIds.has(edge.target)) : planView?.edges || exploration.edges;
  const selectedNode = displayed.find(node => node.id === selected);
  const selectedSection = exploration.sections.find(section => section.id === selected);
  const matchQuery = search.trim().toLowerCase();
  const matches = useMemo(() => matchQuery ? model.nodes.filter(node => node.kind === 'instance' &&
    `${node.label} ${node.element.symbol_path} ${node.element.construction_name || ''}`.toLowerCase().includes(matchQuery)).slice(0, 16) : [],
  [model, matchQuery]);
  const kinds = useMemo(() => [...new Set((graph?.nodes || []).map(node => node.kind))]
    .filter(value => ['Parameter', 'Module', 'GeometryObject', 'Frame', 'Port', 'Operation', 'Product', 'Component', 'Function', 'Interface', 'Relationship', 'Constraint'].includes(value)).sort(), [graph]);
  const connections = selectedNode?.kind === 'instance' ? mtNeighbors(model, selectedNode.id, direction) : [];
  const zoomLevel = zoom >= 1.3 ? 3 : zoom >= 1.05 ? 2 : zoom >= 0.82 ? 1 : 0;

  useEffect(() => {
    if (mode !== 'detail' || activePlan || !graph || !exploration.sections.length || selected || focusOnly) return;
    const key = `${activePath}:${zoomLevel}:${exploration.automaticSection || ''}`;
    if (revealStage.current === key) return;
    revealStage.current = key;
    if (!zoomLevel) { flow.current?.setCenter(0, 0, { zoom }); return; }
    const index = exploration.sections.findIndex(section => section.name === exploration.automaticSection);
    if (index < 0) return;
    const angle = -Math.PI / 2 + 2 * Math.PI * index / exploration.sections.length;
    const distance = [0, 265, 330, 520][zoomLevel];
    flow.current?.setCenter(Math.cos(angle) * distance, Math.sin(angle) * distance, { zoom });
  }, [mode, activePath, graph, zoomLevel, zoom, exploration.automaticSection, exploration.sections, selected, focusOnly, activePlan]);
  useEffect(() => {
    if (!activePlan || !planView || mode !== 'detail') return;
    const frame = requestAnimationFrame(() => flow.current?.fitView({ padding: 0.17, maxZoom: 0.95, duration: 220 }));
    return () => cancelAnimationFrame(frame);
  }, [activePlan?.plan_id, planView, mode]);

  const openFile = path => {
    setActivePath(path); setMode('detail'); setSelected(null); setSelectedEdge(null);
    setPages({}); setExpanded({}); setPinned([]); setHidden([]); setFocusOnly(false); setPositions({}); setMenu(null);
    revealStage.current = '';
  };
  const expandSection = name => setPages(value => ({ ...value,
    [name]: Math.max(value[name] || 0, exploration.shownPages[name] || 0) + exploration.pageSize }));
  const collapseSection = name => setPages(value => ({ ...value, [name]: 0 }));
  const expandInstance = id => setExpanded(value => ({ ...value, [id]: (value[id] || 0) + 8 }));
  const collapseInstance = id => setExpanded(value => ({ ...value, [id]: 0 }));
  const hideInstance = id => { setHidden(value => [...new Set([...value, id])]); setSelected(null); setFocusOnly(false); setMenu(null); };
  const reset = () => {
    setPages({}); setExpanded({}); setPinned([]); setHidden([]); setSelected(null); setSelectedEdge(null);
    setFocusOnly(false); setPositions({}); setMenu(null);
    setViewCenter({ x: 0, y: 0 });
    flow.current?.setCenter(0, 0, { zoom: 0.65, duration: 180 });
  };
  const selectInstance = node => {
    if (activePath === sourcePath && node?.kind === 'instance' &&
        ['GeometryObject', 'Module', 'Method'].includes(node.element?.kind) &&
        node.element?.symbol_path?.startsWith('geometry.')) {
      onSelectSymbol?.(node.element.symbol_path);
    }
  };
  const reveal = id => {
    selectInstance(model.nodes.find(node => node.id === id));
    setMode('detail'); setPinned(value => [...new Set([...value, id])]);
    setHidden(value => value.filter(item => item !== id)); setFocusOnly(false);
    setSelected(id); setSelectedEdge(null); setSearch(''); setRevealId(id);
  };
  useEffect(() => {
    if (!revealId || mode !== 'detail') return;
    const node = exploration.nodes.find(item => item.id === revealId);
    if (!node) return;
    requestAnimationFrame(() => flow.current?.setCenter(node.position.x, node.position.y, { zoom: 0.95, duration: 220 }));
    setRevealId(null);
  }, [revealId, mode, exploration]);

  const drawing = useMemo(() => {
    const reviewSymbols = new Set(reviewSelectedSymbols);
    const nodes = displayed.map(node => {
      const size = node.size || 38, place = positions[node.id] || node.position;
      const position = mode === 'overview' ? place : { x: place.x - size / 2, y: place.y - size / 2 };
      return { id: node.id, type: 'instance', position, draggable: mode === 'detail',
        initialWidth: size, initialHeight: size, style: { width: size, height: size },
        handles: [{ type: 'target', position: Position.Top, x: size / 2, y: 0, width: 1, height: 1 },
          { type: 'source', position: Position.Bottom, x: size / 2, y: size, width: 1, height: 1 }],
        className: `kg-current-node kg-current-${node.kind}${selected === node.id ? ' kg-current-selected' : ''}${node.element && reviewSymbols.has(node.element.symbol_path) ? ' kg-review-selected' : ''}${node.kind === 'instance' && node.element.construction_name ? ' kg-current-method' : ''}${node.element && focusSymbols.has(node.element.symbol_path) ? ` kg-plan-affected plan-${planFocus.effect}` : ''}`,
        data: node, ariaLabel: `${node.kind === 'section' ? 'MT section' : node.kind === 'instance' ? node.element.kind : node.kind} ${node.label}` };
    });
    const edges = displayedEdges.map(edge => ({ ...edge, type: edge.kind === 'dependency' ? 'default' : 'smoothstep',
      className: `kg-current-edge kg-current-${edge.kind}${selected && (edge.source === selected || edge.target === selected) ? ' kg-current-related' : ''}${focusSymbols.size && [edge.source, edge.target].some(id => focusSymbols.has(displayed.find(node => node.id === id)?.element?.symbol_path)) ? ' kg-plan-connection' : ''}`,
      markerEnd: edge.kind === 'dependency' ? { type: MarkerType.ArrowClosed, width: 9, height: 9 } : undefined, data: edge }));
    if (mode === 'detail' && activePlan) {
      const id = `plan:${activePlan.candidate_id}`, size = 52;
      nodes.push({ id, type: 'instance', position: { x: 170 - size / 2, y: -size / 2 }, draggable: false,
        initialWidth: size, initialHeight: size, style: { width: size, height: size },
        className: `kg-current-node kg-current-plan${focusSymbols.has(`geometry.${activePlan.candidate_id}`) ? ' kg-plan-affected plan-add' : ''}`,
        data: { id, kind: 'plan', label: activePlan.candidate_id, size }, ariaLabel: `Planned MT instance ${activePlan.candidate_id}` });
      activePlan.output_map.forEach((output, index) => {
        const outputId = `plan-output:${output.replacement_reference}`, outputSize = 30;
        nodes.push({ id: outputId, type: 'instance', position: { x: 370 - outputSize / 2, y: (index - (activePlan.output_map.length - 1) / 2) * 120 - outputSize / 2 },
          draggable: false, initialWidth: outputSize, initialHeight: outputSize,
          style: { width: outputSize, height: outputSize },
          className: `kg-current-node kg-current-plan-output${focusSymbols.has(output.replacement_reference) ? ' kg-plan-affected plan-add' : ''}`,
          data: { id: outputId, kind: 'plan-output', label: output.old_symbol.split('_').slice(1).join('_'), size: outputSize },
          ariaLabel: `Planned output ${output.replacement_reference}` });
        edges.push({ id: `plan-expose:${outputId}`, source: id, target: outputId, type: 'smoothstep',
          className: `kg-current-edge kg-plan-proposed-edge${['instance', 'rewire', 'verify'].includes(planFocus?.id) ? ' active' : ' muted'}` });
      });
      const providerIds = new Set(activePlan.preserved_symbols.flatMap(symbol => nodes.filter(node => node.data.element?.symbol_path === symbol).map(node => node.id)));
      const consumerSymbols = new Set(activePlan.output_map.flatMap(output => output.consumers.map(consumer => consumer.target)));
      const consumerIds = new Set(nodes.filter(node => consumerSymbols.has(node.data.element?.symbol_path)).map(node => node.id));
      [...providerIds].forEach(provider => edges.push({ id: `plan-input:${provider}`, source: provider, target: id,
        type: 'smoothstep', className: `kg-current-edge kg-plan-proposed-edge${['inputs', 'instance', 'verify'].includes(planFocus?.id) ? ' active' : ' muted'}` }));
      activePlan.output_map.forEach(output => output.consumers.forEach(consumer => {
        const consumerId = nodes.find(node => node.data.element?.symbol_path === consumer.target)?.id;
        if (consumerId && consumerIds.has(consumerId)) edges.push({ id: `plan-consumer:${output.old_symbol}:${consumer.binding_id}`,
          source: `plan-output:${output.replacement_reference}`, target: consumerId, type: 'smoothstep',
          className: `kg-current-edge kg-plan-proposed-edge${['rewire', 'verify'].includes(planFocus?.id) ? ' active' : ' muted'}` });
      }));
    }
    if (mode === 'detail' && selectedNode?.element?.construction_name && zoom >= 1.4) {
      const method = nodes.find(node => node.id === selected);
      const signature = entries.find(entry => entry.qualified_name === selectedNode.element.construction_name)?.method_signature;
      if (method && signature) {
        const inputs = [...(signature.geometry_inputs || []), ...(signature.value_inputs || [])];
        const outputs = [...(signature.output ? [signature.output] : []), ...(signature.output_ports || [])];
        const add = (port, index, side, count) => {
          const id = `port:${selected}:${side}:${index}`;
          const x = method.position.x + (side === 'input' ? -78 : method.data.size + 66);
          const y = method.position.y + method.data.size / 2 - 7 + (index - (count - 1) / 2) * 34;
          nodes.push({ id, type: 'port', position: { x, y }, draggable: false, initialWidth: 14, initialHeight: 14,
            className: `kg-current-port kg-current-port-${side} kg-current-port-focused`,
            data: { label: port.name, type: port.type, parentId: selected },
            ariaLabel: `${selectedNode.label} ${side} ${port.name}, ${port.type}` });
          edges.push({ id: `signature:${id}`, source: side === 'input' ? id : selected,
            target: side === 'input' ? selected : id, type: 'straight', className: `kg-current-edge kg-current-signature-${side}` });
        };
        inputs.forEach((port, index) => add(port, index, 'input', inputs.length));
        outputs.forEach((port, index) => add(port, index, 'output', outputs.length));
      }
    }
    return { nodes, edges };
  }, [displayed, displayedEdges, positions, mode, selected, selectedNode, entries, zoom, activePlan, planFocus, reviewSelectedSymbols]);

  return <>
    <div className="kg-atlas-filters kg-current-filters">
      {mode === 'detail' && <button className="icon-button" title="Project overview" aria-label="Project overview" onClick={() => { setMode('overview'); setSelected(null); setFocusOnly(false); setMenu(null); }}><ArrowLeft size={16} /></button>}
      <strong>{mode === 'overview' ? model.nodes[0]?.label || 'Current MT' : activeEntry?.name || 'MT file'}</strong>
      <label className="kg-search"><Search size={15} /><input aria-label="Search MT instances" placeholder="Find an instance" value={search} onChange={event => setSearch(event.target.value)} /></label>
      {mode === 'detail' && <>
        <select aria-label="Expand direction" value={direction} onChange={event => setDirection(event.target.value)}>
          <option value="both">Inputs + consumers</option><option value="inputs">Inputs only</option><option value="consumers">Consumers only</option>
        </select>
        <select aria-label="Filter MT instance kind" value={kind} onChange={event => { setKind(event.target.value); reset(); }}>
          <option value="all">All kinds</option>{kinds.map(value => <option key={value}>{value}</option>)}
        </select>
        <label className="kg-current-check"><input type="checkbox" checked={showAllLinks} onChange={event => setShowAllLinks(event.target.checked)} />All visible links</label>
        <button className="icon-button" title="Reset exploration" aria-label="Reset exploration" onClick={reset}><RotateCcw size={16} /></button>
      </>}
      {activeEntry && <button className="icon-button" title="Open selected MT source" onClick={() => onOpenSource?.(activePath)}><ArrowUpRight size={15} /></button>}
      <span className="kg-current-count">{mode === 'overview' ? `${model.files.length} MT files` : `${exploration.nodes.filter(node => node.kind === 'instance').length} / ${exploration.total} instances`}</span>
    </div>
    {matches.length > 0 && <div className="kg-results kg-current-results" aria-label="Matching MT instances">{matches.map(node =>
      <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div>}
    <div className={`kg-stage kg-current-stage kg-explore-stage${selectedNode || selectedEdge ? ' has-inspector' : ''}`}>
      {planFocus && <div className={`kg-plan-status plan-${planFocus.effect}`} role="status">{planFocus.title}</div>}
      <div ref={canvas} style={{ '--kg-label-scale': mode === 'detail' ? 1 / zoom : 1 }} className={`kg-canvas kg-current-canvas${mode === 'overview' ? ' kg-current-overview' : ` kg-current-explore kg-current-zoom-${zoom < 0.72 ? 'overview' : zoom < 1.25 ? 'context' : 'detail'}`}`}>
        {error ? <p className="kg-message" role="alert">{error}</p>
          : !drawing.nodes.length ? <p className="kg-message">Select an MT file to explore it.</p>
            : <ReactFlow key={`${sourcePath}:${activePath}:${mode}:${focusOnly}`} nodes={drawing.nodes} edges={drawing.edges} nodeTypes={nodeTypes}
                fitView={false} minZoom={0.12} maxZoom={2.5} nodesDraggable={mode === 'detail'} nodesConnectable={false}
                onInit={instance => { flow.current = instance;
                  const height = canvas.current?.clientHeight || 420;
                  const initialZoom = mode === 'overview' ? Math.max(0.36, Math.min(0.82, (height - 65) / 670))
                    : focusOnly ? 0.95 : Math.max(0.5, Math.min(0.72, (height - 75) / 430));
                  instance.setCenter(0, 0, { zoom: initialZoom }); }}
                onMove={(_, viewport) => {
                  setZoom(value => Math.abs(value - viewport.zoom) < 0.02 ? value : viewport.zoom);
                  if (mode === 'detail') {
                    const center = { x: ((canvas.current?.clientWidth || 0) / 2 - viewport.x) / viewport.zoom,
                      y: ((canvas.current?.clientHeight || 0) / 2 - viewport.y) / viewport.zoom };
                    setViewCenter(value => Math.hypot(value.x - center.x, value.y - center.y) < 30 ? value : center);
                  }
                }}
                onNodesChange={mode === 'detail' ? changes => setPositions(value => {
                  const moved = changes.filter(change => change.type === 'position' && change.position);
                  if (!moved.length) return value;
                  return { ...value, ...Object.fromEntries(moved.map(change => {
                    const size = drawing.nodes.find(node => node.id === change.id)?.data.size || 38;
                    return [change.id, { x: change.position.x + size / 2, y: change.position.y + size / 2 }];
                  })) };
                }) : undefined}
                onNodeClick={(_, node) => {
                  setMenu(null); setSelectedEdge(null);
                  selectInstance(node.data);
                  if (node.data.kind === 'file' && mode === 'overview') openFile(node.data.path);
                  else if (node.data.kind === 'section') {
                    setSelected(node.id);
                    flow.current?.setCenter(node.data.position.x * 1.5, node.data.position.y * 1.5, { zoom: 0.82, duration: 220 });
                  } else setSelected(node.data.parentId || node.id);
                }}
                onNodeDoubleClick={(_, node) => {
                  if (node.data.kind === 'section') pages[node.data.section] ? collapseSection(node.data.section) : expandSection(node.data.section);
                  else if (node.data.kind === 'instance') expanded[node.id] ? collapseInstance(node.id) : expandInstance(node.id);
                }}
                onNodeContextMenu={(event, node) => {
                  event.preventDefault();
                  const box = canvas.current.getBoundingClientRect();
                  setMenu({ id: node.id, x: Math.max(4, Math.min(box.width - 165, event.clientX - box.left)),
                    y: Math.max(4, Math.min(box.height - 145, event.clientY - box.top)) });
                }}
                onPaneClick={() => { setMenu(null); setSelected(null); setSelectedEdge(null); }}
                onEdgeClick={(_, edge) => { setSelectedEdge(edge.data); setSelected(null); setMenu(null); }}>
                <Background gap={24} size={1} color="#dce6e3" /><Controls showInteractive={false} />
              </ReactFlow>}
        {loading && <span className="kg-current-loading" role="status">Loading MT instances...</span>}
        <div className="kg-network-legend">{mode === 'overview' ? <><span className="kg-legend-hub" /> Project <span className="kg-legend-type" /> MT file</>
          : <><span className="kg-legend-type" /> MT file <span className="kg-legend-hub" /> Section <span className="kg-legend-dot" /> Instance
            <span className="kg-legend-use" /> Dependency</>}</div>
        {menu && <div className="kg-current-menu" style={{ left: menu.x, top: menu.y }} role="menu">
          {menu.id.startsWith('section:') ? <>
            <button role="menuitem" onClick={() => { expandSection(menu.id.slice(8)); setMenu(null); }}>Show more instances</button>
            <button role="menuitem" onClick={() => { collapseSection(menu.id.slice(8)); setMenu(null); }}>Collapse section</button>
          </> : menu.id.startsWith('instance:') ? <>
            <button role="menuitem" onClick={() => { expandInstance(menu.id); setMenu(null); }}>Expand neighbors</button>
            <button role="menuitem" onClick={() => { collapseInstance(menu.id); setMenu(null); }}>Collapse neighbors</button>
            <button role="menuitem" onClick={() => hideInstance(menu.id)}>Hide instance</button>
          </> : <button role="menuitem" onClick={() => { setMenu(null); setMode('overview'); }}>Project overview</button>}
        </div>}
      </div>
      {(selectedNode || selectedEdge) && <aside className="kg-inspector" aria-label="MT instance details">
        <div className="kg-inspector-heading"><strong>{selectedNode?.label || 'Relationship'}</strong><button className="icon-button" title="Close details" onClick={() => { setSelected(null); setSelectedEdge(null); }}><X size={15} /></button></div>
        {selectedEdge ? <><small>{selectedEdge.kind}</small><p>{exploration.nodes.find(node => node.id === selectedEdge.source)?.label || selectedEdge.source} → {exploration.nodes.find(node => node.id === selectedEdge.target)?.label || selectedEdge.target}</p>
          {selectedEdge.bindings?.map(binding => <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}</>
          : <><small>{selectedNode.kind === 'section' ? `MT section · ${selectedNode.count} instances` : selectedNode.element?.kind || selectedNode.kind}</small>
            {selectedNode.element && <><code>{selectedNode.element.symbol_path}</code>
              {selectedNode.element.construction_name && <p>Method: {selectedNode.element.construction_name}</p>}
              <div className="kg-current-actions">
                <button onClick={() => expandInstance(selectedNode.id)}><ChevronRight size={14} /> Expand {direction === 'both' ? 'neighbors' : direction}</button>
                {expanded[selectedNode.id] > 0 && <button onClick={() => collapseInstance(selectedNode.id)}>Collapse</button>}
                <button title="Show only this instance and its direct relationships" onClick={() => setFocusOnly(value => !value)}><Focus size={14} />{focusOnly ? 'Exit focus' : 'Focus'}</button>
                <button title="Hide this instance from the exploration" onClick={() => hideInstance(selectedNode.id)}><EyeOff size={14} /> Hide</button>
              </div>
              <div className="kg-neighbor-list"><strong>Connected instances ({connections.length})</strong>{connections.slice(0, 16).map(node =>
                <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div>
              {graph?.bindings.filter(binding => binding.target_element_id === selectedNode.element.element_id && !binding.source_element_id).slice(0, 8).map(binding =>
                <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}
            </>}
            {selectedSection && <><button className="kg-open-class" disabled={(exploration.shownPages[selectedSection.name] || 0) >= selectedSection.nodes.length} onClick={() => expandSection(selectedSection.name)}>Show more instances</button>
              {(pages[selectedSection.name] || 0) > 0 && <button className="kg-open-class" onClick={() => collapseSection(selectedSection.name)}>Reset section</button>}
              <div className="kg-neighbor-list"><strong>Instances</strong>{selectedSection.nodes.slice(0, 16).map(node =>
                <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div></>}
          </>}
      </aside>}
    </div>
    <div className="kg-footer"><span>{mode === 'overview' ? `${model.files.length} MT files in ${model.nodes[0]?.label || 'project'}`
      : `${exploration.total} authored instances · ${model.edges.filter(edge => edge.kind === 'dependency').length} dependencies`}</span></div>
  </>;
}

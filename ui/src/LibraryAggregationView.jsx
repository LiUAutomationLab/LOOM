import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, MarkerType, Position, ReactFlow } from '@xyflow/react';
import { ArrowUpRight, Minus, Plus, RotateCcw, X } from 'lucide-react';
import LibraryCurveEdge from './LibraryCurveEdge.jsx';
import { aggregateLibrary, categoryId, groupId } from './libraryAggregation.js';
import { layoutLibraryGraph } from './libraryForceLayout.js';
import TablerIcon from './TablerIcon.jsx';
import { libraryIconFor } from './libraryIcons.js';
import { groupFor } from './knowledgeGraphModel.js';

function ClusterNode({ data }) {
  return <><Handle type="target" position={Position.Top} />
    {data.kind === 'class' ? <TablerIcon name={libraryIconFor(data.entry)} size={17} /> : data.expanded ? <Minus size={23} /> : <Plus size={23} />}
    <span className="kg-aggregate-label kg-network-label">{data.label}</span>
    {data.kind !== 'class' && <span className="kg-aggregate-count">{data.count}</span>}
    <Handle type="source" position={Position.Bottom} /></>;
}

const nodeTypes = { aggregate: ClusterNode };
const edgeTypes = { curve: LibraryCurveEdge };
const emptyOpen = () => ({ groups: [], pages: [], categories: [], batches: [] });
const toggle = (items, id) => items.includes(id) ? items.filter(item => item !== id) : [...items, id];
const sizeFor = node => node.kind === 'group' ? Math.min(100, 65 + Math.sqrt(node.count) * 4)
  : node.kind === 'category' || node.kind === 'category-page' ? Math.min(82, 50 + Math.sqrt(node.count) * 4)
    : node.kind === 'batch' ? 52 : 34;

export default function LibraryAggregationView({ entries, links, connection = 'all', outputType = '',
  group, layoutKey, onGroupChange, onChooseClass, onChooseMethod }) {
  const [open, setOpen] = useState(emptyOpen);
  const [selected, setSelected] = useState(''), [selectedEdge, setSelectedEdge] = useState(null);
  const [originalOnly, setOriginalOnly] = useState(false);
  const [referencesVisible, setReferencesVisible] = useState(true);
  const [zoomLevel, setZoomLevel] = useState('context');
  const [dragged, setDragged] = useState({ key: '', positions: {} });
  const dragSession = useRef(null), previousPositions = useRef({});
  const renderedPositions = useRef({});
  const [animatedPositions, setAnimatedPositions] = useState({});
  const savedPositions = useMemo(() => {
    try { return JSON.parse(window.localStorage.getItem(layoutKey) || '{}'); } catch { return {}; }
  }, [layoutKey]);
  const manualPositions = dragged.key === layoutKey ? dragged.positions : savedPositions;
  const scoped = useMemo(() => outputType ? entries.filter(entry =>
    entry.kind === 'Method' && entry.method_signature?.output?.type === outputType) : entries,
  [entries, outputType]);
  const single = scoped.length === 1 ? scoped[0] : null;
  const autoGroup = single ? groupFor(single) : '';
  const autoCategory = single ? categoryId(autoGroup,
    single.kind === 'Method' && single.method_signature?.output?.type || single.kind) : '';
  useEffect(() => {
    if (group) setOpen(value => value.groups.includes(group) ? value
      : { ...value, groups: [...value.groups, group] });
  }, [group]);
  const graph = useMemo(() => aggregateLibrary(scoped, links, {
    openGroups: [...new Set([...open.groups, ...(autoGroup ? [autoGroup] : [])])],
    openPages: open.pages,
    openCategories: [...new Set([...open.categories, ...(autoCategory ? [autoCategory] : [])])],
    openBatches: open.batches, originalOnly,
  }), [scoped, links, open, autoGroup, autoCategory, originalOnly]);
  const manualCenters = Object.fromEntries(graph.nodes.filter(node => manualPositions[node.id])
    .map(node => [node.id, { x: manualPositions[node.id].x + sizeFor(node) / 2,
      y: manualPositions[node.id].y + sizeFor(node) / 2 }]));
  // A search or filter changes which classes are shown: fit the view to them once they have glided into place, or the one group
  // that matches sits off screen (the view kept the frame of the whole library and fitted the start of the glide). Opening a group or dragging keeps the frame.
  const flow = useRef(null), canvasRef = useRef(null), fitAfterGlide = useRef(true), lastShown = useRef(''), shown = scoped.map(entry => entry.source_path).join('|');
  if (lastShown.current !== shown) { lastShown.current = shown; fitAfterGlide.current = true; }
  const layout = useMemo(() => {
    const result = layoutLibraryGraph(graph, previousPositions.current, manualCenters);
    previousPositions.current = result;
    return result;
  }, [graph, layoutKey]);
  useEffect(() => {
    const start = Object.fromEntries(graph.nodes.map(node => {
      const parent = renderedPositions.current[node.parentId];
      return [node.id, renderedPositions.current[node.id] ||
        (parent ? { x: parent.x, y: parent.y } : layout[node.id])];
    }));
    const began = performance.now();
    let frame;
    const step = now => {
      const t = Math.min(1, (now - began) / 520);
      const eased = 1 - Math.pow(1 - t, 3);
      const next = Object.fromEntries(graph.nodes.map(node => {
        const from = start[node.id], to = layout[node.id];
        return [node.id, { x: from.x + (to.x - from.x) * eased,
          y: from.y + (to.y - from.y) * eased }];
      }));
      renderedPositions.current = next;
      setAnimatedPositions(next);
      if (t < 1) frame = requestAnimationFrame(step);
      else if (fitAfterGlide.current && flow.current && graph.nodes.length) {
        // frame the final layout itself: the flow's own fitView read node positions from before the last glide step
        fitAfterGlide.current = false;
        const boxes = graph.nodes.map(node => ({ center: layout[node.id] || node.position, half: sizeFor(node) / 2 }));
        const left = Math.min(...boxes.map(box => box.center.x - box.half)), right = Math.max(...boxes.map(box => box.center.x + box.half));
        const top = Math.min(...boxes.map(box => box.center.y - box.half)), bottom = Math.max(...boxes.map(box => box.center.y + box.half));
        const width = canvasRef.current?.clientWidth || 800, height = canvasRef.current?.clientHeight || 500;
        const zoom = Math.max(0.12, Math.min(1.05, width / ((right - left) * 1.44), height / ((bottom - top) * 1.44)));
        flow.current.setCenter((left + right) / 2, (top + bottom) / 2, { zoom, duration: 200 });
      }
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [graph, layout]);
  const selectedNode = graph.nodes.find(node => node.id === selected);
  const centerOf = node => {
    const manual = manualPositions[node.id];
    return manual ? { x: manual.x + sizeFor(node) / 2, y: manual.y + sizeFor(node) / 2 }
      : animatedPositions[node.id] || renderedPositions.current[node.parentId] || layout[node.id] || node.position;
  };
  const nodes = graph.nodes.map(node => {
    const size = sizeFor(node), center = centerOf(node);
    return { id: node.id, type: 'aggregate', position: { x: center.x - size / 2, y: center.y - size / 2 },
      initialWidth: size, initialHeight: size, style: { width: size, height: size }, draggable: true,
      handles: [{ type: 'target', position: Position.Top, x: size / 2, y: 0, width: 1, height: 1 },
        { type: 'source', position: Position.Bottom, x: size / 2, y: size, width: 1, height: 1 }],
      className: `kg-library-aggregate kg-library-${node.kind}${selected === node.id ? ' selected' : ''}${node.entry?.kind === 'Method' ? ' kg-network-method' : ''}`,
      data: node, ariaLabel: `${node.kind} ${node.label}${node.count ? `, ${node.count} classes` : ''}` };
  });
  const byId = new Map(graph.nodes.map(node => [node.id, node]));
  const edges = graph.edges.filter(edge => (referencesVisible || edge.kind !== 'use') &&
    (connection === 'all' || connection === 'signature' ||
      connection === 'output-type' && edge.kind === 'membership' ||
      connection === 'membership' && edge.kind === 'membership' ||
      connection === 'use' && edge.kind === 'use')).map(edge => {
    const source = byId.get(edge.source), target = byId.get(edge.target);
    const related = edge.source === selected || edge.target === selected || selectedEdge?.id === edge.id;
    return { ...edge, type: 'curve',
      className: `kg-library-aggregate-edge kg-library-${edge.kind}${selected && !related ? ' muted' : ''}`,
      markerEnd: edge.kind === 'use' ? { type: MarkerType.ArrowClosed, width: 9, height: 9 } : undefined,
      data: { ...edge, route: { source: centerOf(source), target: centerOf(target),
        sourceParent: source.parentId && byId.has(source.parentId) ? centerOf(byId.get(source.parentId)) : null,
        targetParent: target.parentId && byId.has(target.parentId) ? centerOf(byId.get(target.parentId)) : null,
        sourceRadius: sizeFor(source) / 2, targetRadius: sizeFor(target) / 2,
        kind: edge.kind, count: edge.count, showLabels: zoomLevel === 'ports',
        dimmed: Boolean(selected) && !related } } };
  });
  const selectNode = node => {
    setSelected(node.id); setSelectedEdge(null); setOriginalOnly(false);
    const key = node.kind === 'group' ? 'groups' : node.kind === 'category-page' ? 'pages'
      : node.kind === 'category' ? 'categories' : node.kind === 'batch' ? 'batches' : null;
    if (key) setOpen(value => ({ ...value, [key]: toggle(value[key], key === 'groups' ? node.group : node.id) }));
  };
  const startDrag = (_, node) => {
    const children = new Set([node.id]);
    let changed = true;
    while (changed) {
      changed = false;
      graph.edges.filter(edge => edge.kind === 'membership' && children.has(edge.source)).forEach(edge => {
        if (!children.has(edge.target)) { children.add(edge.target); changed = true; }
      });
    }
    const affected = new Map([...children].map(id => [id, 1]));
    graph.edges.filter(edge => edge.kind === 'use').forEach(edge => {
      const other = edge.source === node.id ? edge.target : edge.target === node.id ? edge.source : null;
      if (other && !affected.has(other)) affected.set(other, 0.3);
    });
    dragSession.current = { id: node.id, origin: node.position, affected,
      positions: new Map(nodes.map(item => [item.id, item.position])) };
  };
  const movedPositions = position => {
    const session = dragSession.current;
    if (!session) return manualPositions;
    const dx = position.x - session.origin.x, dy = position.y - session.origin.y;
    const next = { ...manualPositions };
    session.affected.forEach((factor, id) => {
      const start = session.positions.get(id);
      if (start) next[id] = { x: start.x + dx * factor, y: start.y + dy * factor };
    });
    return next;
  };
  return <div className={`kg-stage kg-library-aggregation-stage${selectedNode || selectedEdge ? ' has-inspector' : ''}`}>
    <div ref={canvasRef} className={`kg-canvas kg-network-canvas kg-library-aggregation-canvas kg-zoom-${zoomLevel}`}>
      {nodes.length ? <ReactFlow key={layoutKey} nodes={nodes} edges={edges}
        nodeTypes={nodeTypes} edgeTypes={edgeTypes} fitView fitViewOptions={{ padding: 0.22, maxZoom: 1.05 }} onInit={instance => { flow.current = instance; }}
        minZoom={0.12} maxZoom={2.5} nodesDraggable nodesConnectable={false}
        onNodeDragStart={startDrag}
        onNodesChange={changes => {
          const session = dragSession.current;
          const moved = changes.findLast(change => change.type === 'position' &&
            change.id === session?.id && change.position);
          if (moved) setDragged({ key: layoutKey, positions: movedPositions(moved.position) });
        }}
        onNodeDragStop={(_, node) => {
          const positions = movedPositions(node.position);
          dragSession.current = null;
          setDragged({ key: layoutKey, positions });
          graph.nodes.forEach(item => {
            if (positions[item.id]) previousPositions.current[item.id] = {
              x: positions[item.id].x + sizeFor(item) / 2, y: positions[item.id].y + sizeFor(item) / 2 };
          });
          renderedPositions.current = { ...renderedPositions.current, ...previousPositions.current };
          try { window.localStorage.setItem(layoutKey, JSON.stringify(positions)); } catch { /* Storage may be unavailable. */ }
        }}
        onMove={(_, viewport) => setZoomLevel(viewport.zoom < 0.48 ? 'overview'
          : viewport.zoom < 0.95 ? 'context' : viewport.zoom < 1.4 ? 'detail' : 'ports')}
        onNodeClick={(_, node) => selectNode(node.data)}
        onNodeDoubleClick={(_, node) => {
          if (node.data.kind === 'class') {
            if (node.data.entry.kind === 'Method' && node.data.entry.method_signature) onChooseMethod(node.data.entry.source_path);
            else onChooseClass(node.data.entry.source_path);
          }
        }}
        onEdgeClick={(_, edge) => { setSelectedEdge(edge.data); setSelected(''); }}
        onPaneClick={() => { setSelected(''); setSelectedEdge(null); }}>
        <Background gap={24} size={1} color="#dce6e3" /><Controls showInteractive={false} />
      </ReactFlow> : <p className="kg-message">No library classes match these filters.</p>}
      <div className="kg-network-legend"><span className="kg-legend-hub" /> Cluster
        <span className="kg-legend-dot" /> MT class <span className="kg-legend-use" /> Indexed reference</div>
      <div className="kg-aggregate-tools">
        <span>{graph.originalCount} / {graph.total} classes · {graph.aggregateCount} clusters · {graph.referenceCount} references</span>
        <label><input type="checkbox" checked={referencesVisible}
          onChange={event => setReferencesVisible(event.target.checked)} /> References</label>
        <label><input type="checkbox" checked={originalOnly} disabled={!graph.originalCount}
          onChange={event => setOriginalOnly(event.target.checked)} /> Original only</label>
        <button className="icon-button" title="Reset aggregation" aria-label="Reset aggregation"
          onClick={() => { setOpen(emptyOpen()); onGroupChange(''); setOriginalOnly(false);
            setReferencesVisible(true); setSelected(''); setSelectedEdge(null); }}><RotateCcw size={16} /></button>
        <button className="icon-button" title="Reset node positions" aria-label="Reset node positions"
          disabled={!Object.keys(manualPositions).length} onClick={() => {
            try { window.localStorage.removeItem(layoutKey); } catch { /* Storage may be unavailable. */ }
            setDragged({ key: layoutKey, positions: {} });
            previousPositions.current = {};
            setOpen(value => ({ ...value }));
          }}><RotateCcw size={16} /></button>
      </div>
    </div>
    {(selectedNode || selectedEdge) && <aside className="kg-inspector" aria-label="Network details">
      <div className="kg-inspector-heading"><strong>{selectedNode?.label || 'Module reference'}</strong>
        <button className="icon-button" title="Close details" onClick={() => { setSelected(''); setSelectedEdge(null); }}><X size={15} /></button></div>
      {selectedNode?.kind === 'class' ? <><small>{selectedNode.entry.kind} · {groupFor(selectedNode.entry)}</small>
        <code>{selectedNode.entry.qualified_name}</code>
        {selectedNode.entry.kind === 'Method' && selectedNode.entry.method_signature &&
          <button className="kg-open-class" onClick={() => onChooseMethod(selectedNode.entry.source_path)}>
            Inspect method inputs and outputs <ArrowUpRight size={14} /></button>}
        <button className="kg-open-class" onClick={() => onChooseClass(selectedNode.entry.source_path)}>
          Open class graph <ArrowUpRight size={14} /></button></>
        : selectedNode && <><small>{selectedNode.group || 'Aggregated classes'}</small>
          <p>{selectedNode.count} MT classes. Click to {selectedNode.expanded ? 'collapse' : 'expand'} this cluster.</p></>}
      {selectedEdge && <><small>{selectedEdge.kind === 'use' ? 'Authored module references' : 'Classification'}</small>
        <p>{selectedEdge.count} connection{selectedEdge.count === 1 ? '' : 's'} represented by this edge.</p></>}
    </aside>}
  </div>;
}

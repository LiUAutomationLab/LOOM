import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow } from '@xyflow/react';
import { ArrowLeft, ArrowUpRight, Box, ChevronDown, CircleDot, FileCode2, GitBranch, Layers3, Minus, PanelLeft, RotateCcw, Search, Wrench, X } from 'lucide-react';
import { api } from './model.js';
import { classNodeId, groupFor, libraryView, preferredFocus, selectNeighborhood, semanticGraph } from './knowledgeGraphModel.js';
import { focusLibraryNetwork, focusLibraryNetworkType, layoutLibraryNetwork, libraryNetwork, networkDragMembers } from './libraryNetwork.js';
import CurrentMtView from './CurrentMtView.jsx';
import LibraryAggregationView from './LibraryAggregationView.jsx';

const RELATIONS = [['data', 'All bindings'], ['Dependency', 'Dependencies'], ['Assignment', 'Assignments'],
  ['Property', 'Properties'], ['Membership', 'Membership'], ['structure', 'Containment'], ['all', 'Everything']];
const KINDS = [['all', 'All nodes'], ['geometry', 'Geometry'], ['methods', 'Methods'],
  ['parameters', 'Parameters'], ['ports', 'Ports'], ['architecture', 'Architecture'], ['logic', 'Algorithm / logic']];

function fixedHandles(width, height) {
  // Declared handle bounds keep edges resolvable when popup re-renders discard measurements.
  return [
    { type: 'target', position: Position.Top, x: width / 2, y: 0, width: 1, height: 1 },
    { type: 'source', position: Position.Bottom, x: width / 2, y: height, width: 1, height: 1 },
  ];
}

function sideHandles(width, height) {
  return [
    { type: 'target', position: Position.Left, x: 0, y: height / 2, width: 1, height: 1 },
    { type: 'source', position: Position.Right, x: width, y: height / 2, width: 1, height: 1 },
  ];
}

function networkMethodHandles(size) {
  return [
    { id: 'network-target', type: 'target', position: Position.Top, x: size / 2, y: 0, width: 1, height: 1 },
    { id: 'port-target', type: 'target', position: Position.Left, x: 0, y: size / 2, width: 1, height: 1 },
    { id: 'network-source', type: 'source', position: Position.Bottom, x: size / 2, y: size, width: 1, height: 1 },
    { id: 'port-source', type: 'source', position: Position.Right, x: size, y: size / 2, width: 1, height: 1 },
  ];
}

function zoomLevel(zoom) {
  return zoom < 0.48 ? 'overview' : zoom < 0.95 ? 'context' : zoom < 1.4 ? 'detail'
    : zoom < 2.1 ? 'ports' : 'port-labels';
}

function visibleMethodLabels(network, positions, viewport, canvas) {
  if (!canvas || viewport.zoom < 2.1) return [];
  const visible = network.nodes.filter(node => node.kind === 'class' && node.entry.kind === 'Method' && node.entry.method_signature)
    .filter(node => {
      const point = positions.get(node.id);
      if (!point) return false;
      const x = point.x * viewport.zoom + viewport.x;
      const y = point.y * viewport.zoom + viewport.y;
      return x > 0 && x < canvas.clientWidth - 40 && y > 0 && y < canvas.clientHeight - 40;
    });
  return visible.length <= 2 ? visible.map(node => node.id) : [];
}

function SignatureNode({ data }) {
  return <><Handle type="target" position={Position.Left} />{data.label}<Handle type="source" position={Position.Right} /></>;
}

function NetworkMethodNode({ data }) {
  return <><Handle id="network-target" type="target" position={Position.Top} />
    <Handle id="port-target" type="target" position={Position.Left} />{data.label}
    <Handle id="network-source" type="source" position={Position.Bottom} />
    <Handle id="port-source" type="source" position={Position.Right} /></>;
}

function NetworkPortNode({ data }) {
  return <><Handle type="target" position={Position.Left} /><span className="kg-port-dot" title={data.tooltip} />
    {data.label}<Handle type="source" position={Position.Right} /></>;
}

const signatureNodeTypes = { signature: SignatureNode, networkMethod: NetworkMethodNode, networkPort: NetworkPortNode };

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
      data: { label: <><small>MT METHOD</small><strong>{entry.display_name || entry.name}</strong><span>{entry.qualified_name}</span></> },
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

function flowNode(id, title, subtitle, x, y, tone, focused = false) {
  return { id, position: { x, y }, draggable: false, initialWidth: 186, initialHeight: 64,
    handles: fixedHandles(186, 64),
    className: `kg-node kg-${tone}${focused ? ' kg-focused' : ''}`,
    data: { label: <><strong>{title}</strong><small>{subtitle}</small></> } };
}

function toneFor(node) {
  if (node.kind === 'Module' || node.kind === 'Operation') return 'method';
  if (node.kind === 'GeometryObject' || node.kind === 'Frame') return 'object';
  if (node.kind === 'Parameter') return 'parameter';
  if (node.kind === 'Port') return 'port';
  return 'class';
}

function atlasDrawing(data, expandedGroup) {
  if (data.mode === 'groups') {
    let standard = 0, user = 0;
    const nodes = data.groups.map(row => {
      const shared = row.group.startsWith('Standard Library/');
      const index = shared ? standard++ : user++;
      return flowNode(`group:${row.group}`, row.label,
        `${shared ? 'Standard' : 'User'} · ${row.count} classes`, shared ? 0 : 365, index * 90,
        shared ? 'standard' : 'user', row.group === expandedGroup);
    });
    const edges = data.links.map((link, index) => ({ id: `uses:${index}`, source: `group:${link.source}`,
      target: `group:${link.target}`, type: 'smoothstep', className: 'kg-edge-uses',
      markerEnd: { type: MarkerType.ArrowClosed }, data: link,
      label: link.count > 1 ? String(link.count) : undefined }));
    return { nodes, edges };
  }
  let primary = 0, external = 0;
  const byPath = new Map(data.entries.map(entry => [entry.source_path, entry]));
  const nodes = data.entries.map(entry => {
    const local = groupFor(entry) === expandedGroup;
    const index = local ? primary++ : external++;
    return flowNode(classNodeId(entry), entry.display_name || entry.name,
      `${entry.kind} · ${local ? 'Selected group' : groupFor(entry).split('/').at(-1)}`,
      local ? 0 : 365, index * 90, entry.kind === 'Method' ? 'method' : local ? 'user' : 'standard');
  });
  const edges = data.links.map((link, index) => ({ id: `uses:${index}`, source: classNodeId(byPath.get(link.source_path)),
    target: classNodeId(byPath.get(link.target_path)), type: 'smoothstep', className: 'kg-edge-uses',
    markerEnd: { type: MarkerType.ArrowClosed }, data: link,
    label: link.kind || (link.count > 1 ? String(link.count) : undefined) }));
  return { nodes, edges };
}

function networkDrawing(network, positions, focusId, linkMode, showPorts, autoLabelIds) {
  const byId = new Map(network.nodes.map(node => [node.id, node]));
  const adjacent = new Set([focusId]);
  network.edges.forEach(edge => {
    if (edge.source === focusId) adjacent.add(edge.target);
    if (edge.target === focusId) adjacent.add(edge.source);
  });
  const nodes = network.nodes.map(node => {
    const Icon = node.kind === 'group' ? Layers3 : node.kind === 'type'
      ? node.label === 'Point' ? CircleDot : node.label === 'Line' ? Minus : Box
        : node.entry.kind === 'Method' ? Wrench : FileCode2;
    const size = node.kind === 'group' ? Math.min(130, 86 + Math.sqrt(node.count) * 6)
      : node.kind === 'type' ? Math.min(108, 72 + Math.sqrt(node.count) * 7)
        : Math.min(46, 27 + Math.sqrt(node.degree) * 3);
    const anchor = positions.get(node.kind === 'class' && node.outputType && byId.has(`type:${node.outputType}`)
      ? `type:${node.outputType}` : `group:${node.group}`);
    const labelSide = node.kind === 'class' && anchor && positions.get(node.id).x < anchor.x ? ' kg-label-left' : '';
    const method = node.kind === 'class' && node.entry.kind === 'Method';
    return { id: node.id, type: method ? 'networkMethod' : undefined,
      position: positions.get(node.id), draggable: true, width: size, height: size,
      handles: method ? networkMethodHandles(size) : fixedHandles(size, size),
      className: `kg-network-node kg-network-${node.kind}${node.kind === 'class' && node.entry.kind === 'Method' ? ' kg-network-method' : ''}${labelSide}${node.id === focusId ? ' kg-network-selected' : ''}${focusId && !adjacent.has(node.id) ? ' kg-network-muted' : ''}`,
      style: { '--kg-color': node.color },
      data: { label: <><span className="kg-network-icon" aria-hidden="true"><Icon size={node.kind === 'group' ? 29 : node.kind === 'type' ? 23 : 14} /></span>
        <span className="kg-network-label">{node.label}</span>{node.kind !== 'class' && <small className="kg-network-count">{node.count}</small>}</> },
      ariaLabel: `${node.label}, ${node.kind === 'type' ? `${node.count} producing methods` : node.kind === 'group' ? `${node.count} classes` : `${node.entry.kind}, ${node.degree} module references`}` };
  });
  const edges = network.edges.filter(edge => linkMode === 'all' || edge.kind === linkMode).map(edge => ({
    ...edge, type: edge.kind === 'membership' ? 'straight' : 'default',
    sourceHandle: byId.get(edge.source)?.entry?.kind === 'Method' ? 'network-source' : undefined,
    targetHandle: byId.get(edge.target)?.entry?.kind === 'Method' ? 'network-target' : undefined,
    className: `kg-network-edge kg-network-${edge.kind}${focusId && edge.source !== focusId && edge.target !== focusId ? ' kg-network-muted' : ''}`,
    selectable: edge.kind === 'use', data: edge,
    style: edge.kind === 'use' ? { stroke: byId.get(edge.source)?.color, strokeWidth: Math.min(3.2, 1.5 + Math.log2(edge.count + 1) * 0.4) }
      : edge.kind === 'output-type' ? { stroke: byId.get(edge.source)?.color, strokeWidth: 1.8 } : undefined,
    markerEnd: edge.kind === 'use' ? { type: MarkerType.ArrowClosed, width: 8, height: 8 } : undefined,
  }));
  if (!showPorts || (linkMode !== 'all' && linkMode !== 'signature')) return { nodes, edges };
  const ports = [], portEdges = [];
  nodes.forEach(methodNode => {
    if (methodNode.type !== 'networkMethod') return;
    const signature = byId.get(methodNode.id).entry.method_signature;
    if (!signature) return;
    const inputs = [
      ...(signature.geometry_inputs || []).map(port => ({ ...port, detail: `${port.type} [${port.minimum}..${port.maximum ?? '*'}]`, category: 'geometry' })),
      ...(signature.value_inputs || []).map(port => ({ ...port, detail: `${port.type}${port.optional ? ' · optional' : ''}`, category: 'value' })),
    ];
    const outputs = [
      ...(signature.outputs || (signature.output ? [signature.output] : [])).map(port => ({ ...port, category: 'result' })),
      ...(signature.output_ports || []).map(port => ({ ...port, category: 'exposed' })),
    ];
    const addPorts = (items, side) => items.forEach((port, index) => {
      const id = `port:${methodNode.id}:${side}:${index}`;
      const detail = port.detail || port.type;
      const y = methodNode.position.y + methodNode.height / 2 - 9 + (index - (items.length - 1) / 2) * 30;
      const x = side === 'input' ? methodNode.position.x - 76 : methodNode.position.x + methodNode.width + 58;
      ports.push({ id, type: 'networkPort', position: { x, y }, draggable: false,
        width: 18, height: 18, initialWidth: 18, initialHeight: 18, handles: sideHandles(18, 18),
        className: `kg-network-port kg-network-port-${side}${focusId === methodNode.id ? ' kg-network-port-focused' : ''}${autoLabelIds.includes(methodNode.id) ? ' kg-network-port-auto-label' : ''}`,
        data: { parentId: methodNode.id, tooltip: `${port.category}: ${port.name} · ${detail}${port.source ? ` · ${port.source}` : ''}`,
          label: <span className="kg-port-label">
          <strong>{port.name}</strong><small>{detail}</small></span> },
        ariaLabel: `${byId.get(methodNode.id).label} ${port.category} ${port.name}, ${detail}` });
      portEdges.push({ id: `signature:${id}`, source: side === 'input' ? id : methodNode.id,
        target: side === 'input' ? methodNode.id : id,
        sourceHandle: side === 'output' ? 'port-source' : undefined,
        targetHandle: side === 'input' ? 'port-target' : undefined,
        type: 'straight', className: `kg-network-edge kg-network-signature-${side}`,
        selectable: false });
    });
    addPorts(inputs, 'input');
    addPorts(outputs, 'output');
  });
  return { nodes: [...nodes, ...ports], edges: [...edges, ...portEdges] };
}

function readNetworkPositions(key) {
  try {
    const saved = JSON.parse(window.localStorage.getItem(key) || '{}');
    if (!saved || typeof saved !== 'object' || Array.isArray(saved)) return {};
    return Object.fromEntries(Object.entries(saved).filter(([, position]) =>
      position && Number.isFinite(position.x) && Number.isFinite(position.y) &&
      Math.abs(position.x) < 1000000 && Math.abs(position.y) < 1000000));
  } catch { return {}; }
}

function saveNetworkPositions(key, positions) {
  try { window.localStorage.setItem(key, JSON.stringify(positions)); } catch { /* Storage may be unavailable. */ }
}

function movedClusterPositions(session, point) {
  const dx = point.x - session.origin.x, dy = point.y - session.origin.y;
  const positions = { ...session.positions };
  session.members.forEach((start, id) => { positions[id] = { x: start.x + dx, y: start.y + dy }; });
  return positions;
}

function frameNetwork(instance, group, type, positions, canvas) {
  if (type) { instance.fitView({ padding: 0.3, maxZoom: 0.82, duration: 180 }); return; }
  const hub = positions.get(`group:${group}`);
  if (hub && canvas?.clientWidth > 520) instance.setCenter(hub.x + 55, hub.y + 55, { zoom: 0.9, duration: 180 });
  else instance.fitView({ padding: 0.2, maxZoom: 1.1, duration: 180 });
}

function classDrawing(neighborhood, layout) {
  const columns = new Map();
  neighborhood.nodes.forEach(node => {
    const state = neighborhood.distance.get(node.element_id);
    const column = state.side * state.level;
    if (!columns.has(column)) columns.set(column, []);
    columns.get(column).push(node);
  });
  const position = new Map();
  if (layout === 'radial') {
    const rings = new Map();
    neighborhood.nodes.forEach(node => {
      const level = neighborhood.distance.get(node.element_id).level;
      if (!rings.has(level)) rings.set(level, []);
      rings.get(level).push(node);
    });
    rings.forEach((items, level) => items.sort((a, b) => a.symbol_path.localeCompare(b.symbol_path))
      .forEach((node, index) => {
        const angle = -Math.PI / 2 + 2 * Math.PI * index / items.length;
        position.set(node.element_id, { x: Math.cos(angle) * level * 285, y: Math.sin(angle) * level * 285 });
      }));
  } else {
    columns.forEach((items, column) => {
      items.sort((a, b) => a.symbol_path.localeCompare(b.symbol_path));
      const rows = column === 0 ? items.length : Math.min(4, items.length);
      items.forEach((node, index) => {
        const wrap = column === 0 ? 0 : Math.floor(index / 4);
        position.set(node.element_id, {
          x: column * 270 + Math.sign(column) * wrap * 220,
          y: ((index % rows) - (rows - 1) / 2) * 88,
        });
      });
    });
  }
  const nodes = neighborhood.nodes.map(node => {
    const { x, y } = position.get(node.element_id);
    return flowNode(node.element_id, node.display_name || node.symbol_path,
      `${node.kind}${node.mt_type ? ` · ${node.mt_type}` : ''}`, x, y, toneFor(node), node.element_id === neighborhood.focus);
  });
  const edges = neighborhood.edges.map((edge, index) => ({ id: `relation:${index}`, source: edge.source,
    target: edge.target, type: 'smoothstep', className: edge.kind === 'Structure' ? 'kg-edge-structure' : 'kg-edge-binding',
    markerEnd: edge.kind === 'Structure' ? undefined : { type: MarkerType.ArrowClosed }, data: edge }));
  return { nodes, edges };
}

function RelationshipMatrix({ groups, entries, filtered, links, onSelect }) {
  const byPath = new Map(entries.map(entry => [entry.source_path, entry]));
  const sourcePaths = new Set(filtered.map(entry => entry.source_path));
  const columns = [...new Set(entries.filter(entry => entry.library_group === 'Standard Library').map(groupFor))].sort();
  const rows = groups.filter(row => row.group.startsWith('User Library/'));
  const displayRows = rows.length ? rows : groups;
  const counts = new Map();
  links.forEach(link => {
    const source = byPath.get(link.source_path), target = byPath.get(link.target_path);
    if (!source || !target || !sourcePaths.has(link.source_path)) return;
    const key = `${groupFor(source)}\u0000${groupFor(target)}`;
    counts.set(key, (counts.get(key) || 0) + link.count);
  });
  return <div className="kg-matrix-wrap"><div className="kg-matrix-heading"><strong>Library use matrix</strong><span>Rows reference classes in columns · counts are authored module instances</span></div>
    <div className="kg-matrix-scroll"><table className="kg-matrix"><thead><tr><th scope="col">Library group</th>{columns.map(column => <th key={column} scope="col">{column.split('/').at(-1)}</th>)}<th scope="col">Total</th></tr></thead>
      <tbody>{displayRows.map(row => {
        const total = columns.reduce((sum, column) => sum + (counts.get(`${row.group}\u0000${column}`) || 0), 0);
        return <tr key={row.group}><th scope="row"><button onClick={() => onSelect(row.group)}>{row.group.split('/').at(-1)}<small>{row.count} classes</small></button></th>
          {columns.map(column => {
            const count = counts.get(`${row.group}\u0000${column}`) || 0;
            return <td key={column}><button disabled={!count} className={count ? 'has-links' : ''} style={count ? { '--kg-intensity': Math.min(0.83, 0.15 + Math.log1p(count) / 5) } : undefined}
              title={`${row.group} references ${column}: ${count} instances`} onClick={() => onSelect(row.group)}>{count || '·'}</button></td>;
          })}<td className="kg-matrix-total">{total}</td></tr>;
      })}</tbody></table></div>
  </div>;
}

function GroupUseMatrix({ data, group, onSelect }) {
  const rows = data.entries.filter(entry => groupFor(entry) === group);
  const localPaths = new Set(rows.map(entry => entry.source_path));
  const standard = group.startsWith('Standard Library/');
  const columnPaths = new Set(data.links.filter(link => standard ? localPaths.has(link.target_path) : localPaths.has(link.source_path))
    .map(link => standard ? link.source_path : link.target_path));
  const columns = data.entries.filter(entry => columnPaths.has(entry.source_path));
  const counts = new Map();
  data.links.forEach(link => {
    const key = `${link.source_path}\u0000${link.target_path}`;
    counts.set(key, (counts.get(key) || 0) + link.count);
  });
  const countBetween = (row, column) => counts.get(standard ? `${column}\u0000${row}` : `${row}\u0000${column}`) || 0;
  return <div className="kg-matrix-wrap"><div className="kg-matrix-heading"><strong>{group.split('/').at(-1)} relationships</strong><span>{standard ? 'Library classes and their consumers' : 'Classes and the definitions they use'}</span></div>
    <div className="kg-matrix-scroll"><table className="kg-matrix"><thead><tr><th scope="col">Class</th>{columns.map(column => <th key={column.source_path} scope="col"><button title={column.source_path} onClick={() => onSelect(column.source_path)}>{column.name}</button></th>)}<th scope="col">Total</th></tr></thead>
      <tbody>{rows.map(row => {
        const total = columns.reduce((sum, column) => sum + countBetween(row.source_path, column.source_path), 0);
        return <tr key={row.source_path}><th scope="row"><button title={row.source_path} onClick={() => onSelect(row.source_path)}>{row.name}<small>{row.kind}</small></button></th>
          {columns.map(column => {
            const count = countBetween(row.source_path, column.source_path);
            return <td key={column.source_path}><button disabled={!count} className={count ? 'has-links' : ''} style={count ? { '--kg-intensity': Math.min(0.83, 0.15 + Math.log1p(count) / 5) } : undefined}
              title={`${standard ? column.name : row.name} references ${standard ? row.name : column.name}: ${count} instances`} onClick={() => onSelect(row.source_path)}>{count || '·'}</button></td>;
          })}<td className="kg-matrix-total">{total}</td></tr>;
      })}</tbody></table></div>
  </div>;
}

export default function KnowledgeExplorer({ sourcePath, onOpenSource, onSelectSymbol, reviewSelectedSymbols = [], reusePlan, planFocus }) {
  const flowRef = useRef(null), canvasRef = useRef(null), networkDragRef = useRef(null);
  const [entries, setEntries] = useState([]), [projects, setProjects] = useState([]), [libraryLinks, setLibraryLinks] = useState([]);
  const [selectedPath, setSelectedPath] = useState(sourcePath), [view, setView] = useState('atlas');
  const [expandedGroup, setExpandedGroup] = useState(''), [browserOpen, setBrowserOpen] = useState(false);
  const [atlasStyle, setAtlasStyle] = useState('network'), [networkFocus, setNetworkFocus] = useState(null);
  const [methodPath, setMethodPath] = useState(null), [networkZoomLevel, setNetworkZoomLevel] = useState('context');
  const [autoLabelIds, setAutoLabelIds] = useState([]);
  const [networkGroup, setNetworkGroup] = useState('');
  const [networkType, setNetworkType] = useState('');
  const [networkEdge, setNetworkEdge] = useState(null), [networkLinks, setNetworkLinks] = useState('all');
  const [draggedNetwork, setDraggedNetwork] = useState({ key: '', positions: {} });
  const [scope, setScope] = useState('current'), [project, setProject] = useState('all');
  const [kind, setKind] = useState('all'), [search, setSearch] = useState('');
  const [section, setSection] = useState('all'), [nodeKind, setNodeKind] = useState('all');
  const [relation, setRelation] = useState('data'), [depth, setDepth] = useState(1), [layout, setLayout] = useState('flow');
  const [nodeSearch, setNodeSearch] = useState(''), [focusId, setFocusId] = useState(null), [selectedEdge, setSelectedEdge] = useState(null);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [graph, setGraph] = useState(null), [loading, setLoading] = useState(false), [error, setError] = useState('');

  useEffect(() => { setSelectedPath(sourcePath); setFocusId(null); }, [sourcePath]);
  useEffect(() => { setExpandedGroup(''); }, [scope, project, kind, search]);
  useEffect(() => { setNetworkGroup(''); setNetworkType(''); setNetworkFocus(null); setNetworkEdge(null); }, [scope, project, kind, search, sourcePath]);
  useEffect(() => {
    let cancelled = false;
    const refresh = () => Promise.all([api('/api/library'), api('/api/knowledge/projects'), api('/api/knowledge/library-map')])
      .then(([library, knowledge, map]) => {
        if (!cancelled) { setEntries(library.entries || []); setProjects(knowledge.projects || []); setLibraryLinks(map.links || []); setError(''); }
      }).catch(failure => { if (!cancelled) setError(failure.message); });
    refresh(); window.addEventListener('mt-library-changed', refresh);
    return () => { cancelled = true; window.removeEventListener('mt-library-changed', refresh); };
  }, []);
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
  const filtered = useMemo(() => entries.filter(entry =>
    (scope === 'all' || scope === 'current' && currentPaths.has(entry.source_path) ||
      scope === 'standard' && entry.library_group === 'Standard Library' ||
      scope === 'user' && entry.library_group !== 'Standard Library') &&
    (scope === 'current' || project === 'all' || entry.project_id === project || (scope !== 'user' && entry.library_group === 'Standard Library')) &&
    (kind === 'all' || entry.kind === kind) &&
    (!search.trim() || `${entry.display_name} ${entry.project_display_name} ${entry.qualified_name} ${entry.summary} ${entry.kind} ${entry.method_signature?.output?.type || ''}`.toLowerCase().includes(search.trim().toLowerCase()))
  ), [entries, scope, currentPaths, project, kind, search]);
  const selectedEntry = entries.find(entry => entry.source_path === selectedPath);
  const methodEntry = entries.find(entry => entry.source_path === methodPath);
  const indexedProject = selectedEntry?.library_group === 'Standard Library'
    ? projects.find(row => row.enabled)?.project_id
    : projects.find(row => row.project_id === selectedEntry?.project_id && row.enabled)?.project_id;
  useEffect(() => {
    if (view !== 'class' || !selectedEntry) { setGraph(null); return; }
    const controller = new AbortController();
    setLoading(true); setError(''); setGraph(null);
    const endpoint = indexedProject
      ? `/api/knowledge/graph?project=${encodeURIComponent(indexedProject)}&path=${encodeURIComponent(selectedPath)}`
      : `/api/knowledge/visualization?path=${encodeURIComponent(selectedPath)}`;
    api(endpoint, { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setGraph(value); })
      .catch(failure => { if (!controller.signal.aborted) setError(failure.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [view, selectedPath, indexedProject, selectedEntry?.source_path, selectedEntry?.display_name]);
  const mapEntries = useMemo(() => scope === 'user'
    ? [...filtered, ...entries.filter(entry => entry.library_group === 'Standard Library')]
    : filtered, [filtered, entries, scope]);
  const atlas = useMemo(() => libraryView(mapEntries, libraryLinks, expandedGroup), [mapEntries, libraryLinks, expandedGroup]);
  const fullNetwork = useMemo(() => libraryNetwork(mapEntries, libraryLinks), [mapEntries, libraryLinks]);
  const network = useMemo(() => focusLibraryNetworkType(focusLibraryNetwork(fullNetwork, networkGroup), networkType), [fullNetwork, networkGroup, networkType]);
  const networkLayoutKey = useMemo(() => `kg-network-layout:v2:${JSON.stringify([scope, scope === 'current' ? currentEntry?.project_id || sourcePath : project,
    kind, search.trim().toLowerCase(), networkGroup, networkType])}`,
    [scope, currentEntry?.project_id, sourcePath, project, kind, search, networkGroup, networkType]);
  const manualPositions = useMemo(() => draggedNetwork.key === networkLayoutKey
    ? draggedNetwork.positions : readNetworkPositions(networkLayoutKey), [draggedNetwork, networkLayoutKey]);
  const automaticPositions = useMemo(() => view === 'atlas' && atlasStyle === 'network' && scope !== 'current'
    ? new Map() : layoutLibraryNetwork(network), [network, view, atlasStyle, scope]);
  const networkPositions = useMemo(() => new Map(network.nodes.map(node =>
    [node.id, manualPositions[node.id] || automaticPositions.get(node.id)])), [network, manualPositions, automaticPositions]);
  const networkById = useMemo(() => new Map(network.nodes.map(node => [node.id, node])), [network]);
  const selectedNetworkNode = networkById.get(networkFocus);
  const networkNeighbors = useMemo(() => network.edges.filter(edge => edge.kind === 'use' &&
    (edge.source === networkFocus || edge.target === networkFocus)), [network, networkFocus]);
  const model = useMemo(() => graph ? semanticGraph(graph) : null, [graph]);
  const neighborhood = useMemo(() => model ? selectNeighborhood(model, {
    focusId: focusId || preferredFocus(model), depth, kind: nodeKind, section, relation,
  }) : null, [model, focusId, depth, nodeKind, section, relation]);
  const showNetworkPorts = networkZoomLevel === 'ports' || networkZoomLevel === 'port-labels';
  const drawing = useMemo(() => view === 'method' ? methodDrawing(methodEntry)
    : view === 'atlas' ? atlasStyle === 'network'
      ? scope !== 'current' ? { nodes: [], edges: [] }
        : networkDrawing(network, networkPositions, networkFocus, networkLinks, showNetworkPorts, autoLabelIds)
      : atlasDrawing(atlas, expandedGroup)
      : neighborhood ? classDrawing(neighborhood, layout) : { nodes: [], edges: [] },
  [view, methodEntry, atlas, atlasStyle, scope, expandedGroup, neighborhood, layout, network, networkPositions, networkFocus, networkLinks, showNetworkPorts, autoLabelIds]);
  const kinds = [...new Set(entries.map(entry => entry.kind))].sort();
  const sections = [...new Set((model?.nodes || []).map(node => node.section).filter(Boolean))].sort();
  const focusedNode = model?.byId.get(neighborhood?.focus);
  const nodeMatches = model?.nodes.filter(node => nodeSearch.trim() &&
    `${node.display_name} ${node.symbol_path} ${node.kind} ${node.mt_type || ''}`.toLowerCase().includes(nodeSearch.trim().toLowerCase())).slice(0, 14) || [];
  const incoming = model?.bindings.filter(edge => edge.target === neighborhood?.focus) || [];
  const outgoing = model?.bindings.filter(edge => edge.source === neighborhood?.focus) || [];
  const literals = graph?.bindings.filter(binding => binding.target_element_id === neighborhood?.focus && !binding.source_element_id).slice(0, 5) || [];
  const chooseClass = path => {
    setSelectedPath(path); setView('class'); setBrowserOpen(false); setSection('all');
    setNodeKind('all'); setRelation('data'); setDepth(1); setFocusId(null); setSelectedEdge(null); setInspectorOpen(false); setNodeSearch('');
  };
  const chooseMethod = path => { setMethodPath(path); setView('method'); setNetworkFocus(null); setNetworkEdge(null); };
  const chooseNode = id => { setFocusId(id); setSelectedEdge(null); setInspectorOpen(true); setNodeSearch(''); };
  const chooseAtlasNode = node => {
    if (node.id.startsWith('class:')) {
      const entry = entries.find(item => classNodeId(item) === node.id);
      if (entry) chooseClass(entry.source_path);
    }
    else if (node.id.startsWith('group:')) setExpandedGroup(current => current === node.id.slice(6) ? '' : node.id.slice(6));
  };
  const chooseNetworkNode = node => { setNetworkFocus(current => current === node.id ? null : node.id); setNetworkEdge(null); };
  const startNetworkDrag = (_, node) => {
    const members = networkDragMembers(network, entries, node.id);
    networkDragRef.current = { key: networkLayoutKey, id: node.id, origin: node.position,
      positions: manualPositions, members: new Map(members.map(id => [id, networkPositions.get(id)])) };
  };
  const updateNetworkPositions = changes => {
    const session = networkDragRef.current;
    if (!session || session.key !== networkLayoutKey) return;
    const moved = changes.findLast(change => change.type === 'position' && change.id === session.id && change.position);
    if (moved) setDraggedNetwork({ key: networkLayoutKey, positions: movedClusterPositions(session, moved.position) });
  };
  const finishNetworkDrag = (_, node) => {
    const session = networkDragRef.current;
    networkDragRef.current = null;
    if (!session || session.key !== networkLayoutKey) return;
    const positions = movedClusterPositions(session, node.position);
    setDraggedNetwork({ key: networkLayoutKey, positions });
    saveNetworkPositions(networkLayoutKey, positions);
  };
  const resetNetworkLayout = () => {
    networkDragRef.current = null;
    try { window.localStorage.removeItem(networkLayoutKey); } catch { /* Storage may be unavailable. */ }
    setDraggedNetwork({ key: networkLayoutKey, positions: {} });
    requestAnimationFrame(() => { if (flowRef.current) frameNetwork(flowRef.current, networkGroup, networkType, automaticPositions, canvasRef.current); });
  };

  return <section className={`kg-explorer${browserOpen ? '' : ' browser-hidden'}`} aria-label="Knowledge graph explorer">
    {browserOpen && <aside className="kg-browser">
      <div className="kg-browser-heading"><Layers3 size={17} /><strong>Model Library</strong><span>{filtered.length} classes</span></div>
      <div className="kg-class-list" aria-label="MT classes">
        {filtered.map(entry => <button key={entry.source_path} className={selectedPath === entry.source_path ? 'selected' : ''} onClick={() => chooseClass(entry.source_path)} title={entry.source_path}>
          <span>{entry.display_name || entry.name}<small>{entry.library_group === 'Standard Library' ? `Standard · ${entry.category}` : `User · ${entry.project_display_name || entry.project}`}</small></span><em>{entry.kind}</em>
        </button>)}
        {!filtered.length && <p>No classes match these filters.</p>}
      </div>
    </aside>}
    <div className="kg-main">
      <div className="kg-toolbar">
        <button className="icon-button" title={browserOpen ? 'Hide class list' : 'Show class list'} onClick={() => setBrowserOpen(value => !value)}><PanelLeft size={17} /></button>
        {view === 'class' && <button className="icon-button" title="Back to library map" onClick={() => { setView('atlas'); setBrowserOpen(true); setSelectedEdge(null); }}><ArrowLeft size={17} /></button>}
        {view === 'method' && <button className="icon-button" title="Back to network" aria-label="Back to network" onClick={() => setView('atlas')}><ArrowLeft size={17} /></button>}
        <strong title={view === 'class' ? selectedPath : view === 'method' ? methodEntry?.qualified_name : undefined}>{view === 'class' ? selectedEntry?.qualified_name || 'Class graph'
          : view === 'method' ? methodEntry?.name || 'Method signature'
          : scope === 'current' ? currentEntry?.project_display_name || currentEntry?.display_name || 'Current MT'
          : atlasStyle === 'network' && networkGroup ? networkGroup.split('/').at(-1) : expandedGroup ? expandedGroup.split('/').at(-1) : 'Library relationships'}</strong>
        {view === 'atlas' && scope !== 'current' && (atlasStyle === 'network' ? networkGroup : expandedGroup) && <button className="kg-clear-group" onClick={() => {
          if (atlasStyle === 'network') { setNetworkGroup(''); setNetworkFocus(null); } else setExpandedGroup('');
        }}>All groups <ChevronDown size={13} /></button>}
        <span className="kg-graph-count">{view === 'atlas' && scope === 'current' ? `${entries.filter(entry => entry.project === currentEntry?.project && entry.library_group !== 'Standard Library').length} MT files`
          : view === 'atlas' && atlasStyle === 'network' ? `${network.groups} groups · ${network.types} types · ${network.classes} classes · ${network.uses} references${showNetworkPorts ? ` · ${drawing.nodes.length - network.nodes.length} ports` : ''}`
          : view === 'atlas' && atlasStyle === 'matrix' && atlas.mode === 'groups' ? `${atlas.groups.length} groups · ${atlas.links.length} relationships` : `${drawing.nodes.length} nodes · ${drawing.edges.length} links`}</span>
        {view === 'class' && selectedEntry && <button className="icon-button" title="Open MT class in modeller" onClick={() => onOpenSource?.(selectedPath)}><ArrowUpRight size={17} /></button>}
        {view === 'method' && methodEntry && <button className="icon-button" title="Open MT method in modeller" onClick={() => onOpenSource?.(methodPath)}><ArrowUpRight size={17} /></button>}
      </div>
      {view === 'atlas' && <div className="kg-atlas-filters">
        <div className="kg-segments" role="group" aria-label="Library scope">{[['current', 'Current MT'], ['all', 'All'], ['standard', 'Standard'], ['user', 'User']].map(([id, label]) =>
          <button key={id} className={scope === id ? 'active' : ''} aria-pressed={scope === id} onClick={() => setScope(id)}>{label}</button>)}</div>
        {scope !== 'current' && <>
        <label className="kg-search"><Search size={15} /><input aria-label="Search library classes" placeholder="Search classes" value={search} onChange={event => setSearch(event.target.value)} /></label>
        <select aria-label="Filter project" value={scope === 'current' ? 'current' : project} disabled={scope === 'current'} onChange={event => setProject(event.target.value)}>{scope === 'current' ? <option value="current">{currentEntry?.project_display_name || currentEntry?.display_name || 'No MT selected'}</option> : <><option value="all">All projects</option>{projects.map(row => <option key={row.project_id} value={row.project_id}>
          {row.display_name}{projects.some(other => other !== row && other.display_name === row.display_name) ? ` · ${row.name}` : ''}{row.enabled ? '' : ' (view only)'}
        </option>)}</>}</select>
        <select aria-label="Filter class kind" value={kind} onChange={event => setKind(event.target.value)}><option value="all">All kinds</option>{kinds.map(value => <option key={value}>{value}</option>)}</select>
        <div className="kg-segments" role="group" aria-label="Library visualization">{[['matrix', 'Matrix'], ['network', 'Network']].map(([id, label]) => <button key={id} className={atlasStyle === id ? 'active' : ''} aria-pressed={atlasStyle === id} onClick={() => {
          if (id === 'network' && atlasStyle !== 'network' && !networkGroup && selectedEntry && scope !== 'current') setNetworkGroup(groupFor(selectedEntry));
          setAtlasStyle(id);
        }}>{label}</button>)}</div>
        {atlasStyle === 'network' && <select aria-label="Filter network connections" value={networkLinks} onChange={event => {
          setNetworkLinks(event.target.value);
          if (event.target.value === 'signature') flowRef.current?.zoomTo(1.6, { duration: 180 });
        }}>
          <option value="all">All connections</option><option value="use">Module references</option><option value="output-type">Output types</option><option value="membership">Membership</option><option value="signature">Method ports</option>
        </select>}
        {atlasStyle === 'network' && <select aria-label="Focus output type" value={networkType} onChange={event => { setNetworkType(event.target.value); setNetworkFocus(null); setNetworkEdge(null); }}>
          <option value="">All output types</option>{fullNetwork.nodes.filter(node => node.kind === 'type').map(node => <option key={node.id} value={node.label}>{node.label} ({node.count})</option>)}
        </select>}</>}
      </div>}
      {view === 'atlas' && scope === 'current' ? <CurrentMtView entries={entries} sourcePath={sourcePath} onOpenSource={onOpenSource} onSelectSymbol={onSelectSymbol} reviewSelectedSymbols={reviewSelectedSymbols} reusePlan={reusePlan} planFocus={planFocus} /> : <>
      {view === 'class' && <div className="kg-controls">
        <label className="kg-search kg-node-search"><Search size={15} /><input aria-label="Find graph node" placeholder="Find node" value={nodeSearch} onChange={event => setNodeSearch(event.target.value)} /></label>
        <label>Relationship<select aria-label="Filter relationship" value={relation} onChange={event => { setRelation(event.target.value); setSelectedEdge(null); }}>
          {RELATIONS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select></label>
        <label>Node type<select aria-label="Filter graph node type" value={nodeKind} onChange={event => { setNodeKind(event.target.value); setFocusId(null); }}>
          {KINDS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select></label>
        <label>Section<select aria-label="Filter graph section" value={section} onChange={event => { setSection(event.target.value); setFocusId(null); }}><option value="all">All sections</option>{sections.map(value => <option key={value}>{value}</option>)}</select></label>
        <div className="kg-segments" role="group" aria-label="Neighborhood depth">{[1, 2, 3].map(value => <button key={value} className={depth === value ? 'active' : ''} aria-pressed={depth === value} title={`${value} relationship hops`} onClick={() => setDepth(value)}>{value}</button>)}</div>
        <div className="kg-segments" role="group" aria-label="Graph layout">{[['flow', 'Flow'], ['radial', 'Radial']].map(([id, label]) => <button key={id} className={layout === id ? 'active' : ''} aria-pressed={layout === id} onClick={() => setLayout(id)}>{label}</button>)}</div>
      </div>}
      {view === 'atlas' && search.trim() && <div className="kg-results" aria-label="Matching library classes">{filtered.slice(0, 12).map(entry =>
        <button key={entry.source_path} onClick={() => chooseClass(entry.source_path)}>{entry.display_name || entry.name}<small>{entry.kind}</small></button>)}</div>}
      {nodeMatches.length > 0 && view === 'class' && <div className="kg-results" aria-label="Matching graph nodes">{nodeMatches.map(node => <button key={node.element_id} onClick={() => chooseNode(node.element_id)}>{node.display_name}<small>{node.kind}</small></button>)}</div>}
      {view === 'atlas' && atlasStyle === 'network' && scope !== 'current'
        ? <LibraryAggregationView entries={mapEntries} links={libraryLinks} connection={networkLinks}
            layoutKey={networkLayoutKey}
            outputType={networkType} group={networkGroup} onGroupChange={setNetworkGroup}
            onChooseClass={chooseClass} onChooseMethod={chooseMethod} />
        : <div className={`kg-stage${(view === 'class' && inspectorOpen && (focusedNode || selectedEdge)) ||
        (view === 'atlas' && atlasStyle === 'network' && (selectedNetworkNode || networkEdge)) ? ' has-inspector' : ''}`}>
        {view === 'atlas' && atlasStyle === 'matrix' && !error && entries.length > 0
          ? atlas.mode === 'groups'
            ? <RelationshipMatrix groups={atlas.groups} entries={entries} filtered={filtered} links={libraryLinks} onSelect={setExpandedGroup} />
            : <GroupUseMatrix data={atlas} group={expandedGroup} onSelect={chooseClass} />
          : <div className={`kg-canvas${view === 'atlas' && atlasStyle === 'network' ? ` kg-network-canvas kg-zoom-${networkZoomLevel}` : ''}${view === 'method' ? ' kg-method-canvas' : ''}`} ref={canvasRef}>
          {error ? <p className="kg-message" role="alert">{error}</p>
            : loading ? <p className="kg-message" role="status">Loading graph...</p>
              : !drawing.nodes.length ? <p className="kg-message">No nodes match these filters.</p>
                : <ReactFlow key={view === 'atlas' && atlasStyle === 'network' ? networkLayoutKey : `${view}:${selectedPath}:${expandedGroup}:${scope}:${project}:${kind}:${search}:${neighborhood?.focus}:${depth}:${section}:${nodeKind}:${relation}:${layout}:${drawing.nodes.length}`}
                    nodes={drawing.nodes} edges={drawing.edges} nodeTypes={signatureNodeTypes} fitView fitViewOptions={{ padding: 0.24, maxZoom: 1.1 }} minZoom={0.08} maxZoom={2.5}
                    onInit={instance => { flowRef.current = instance; if (view === 'atlas' && atlasStyle === 'network') requestAnimationFrame(() => frameNetwork(instance, networkGroup, networkType, networkPositions, canvasRef.current)); }}
                    onMove={view === 'atlas' && atlasStyle === 'network' ? (_, viewport) => {
                      setNetworkZoomLevel(current => { const next = zoomLevel(viewport.zoom); return next === current ? current : next; });
                      const visible = visibleMethodLabels(network, networkPositions, viewport, canvasRef.current);
                      setAutoLabelIds(current => current.length === visible.length && current.every((id, index) => id === visible[index]) ? current : visible);
                    } : undefined}
                    nodesDraggable={view === 'atlas' && atlasStyle === 'network'} nodesConnectable={false} elementsSelectable
                    onNodesChange={view === 'atlas' && atlasStyle === 'network' ? updateNetworkPositions : undefined}
                    onNodeDragStart={view === 'atlas' && atlasStyle === 'network' ? startNetworkDrag : undefined}
                    onNodeDragStop={view === 'atlas' && atlasStyle === 'network' ? finishNetworkDrag : undefined}
                    onNodeClick={(_, node) => view === 'atlas' ? atlasStyle === 'network'
                      ? chooseNetworkNode(node.type === 'networkPort' ? { id: node.data.parentId } : node)
                      : chooseAtlasNode(node) : view === 'class' ? chooseNode(node.id) : undefined}
                    onNodeDoubleClick={(_, node) => { if (view === 'atlas' && atlasStyle === 'network' && node.id.startsWith('class:')) {
                      const entry = entries.find(item => classNodeId(item) === node.id);
                      if (entry?.kind === 'Method' && entry.method_signature) chooseMethod(entry.source_path);
                      else if (entry) chooseClass(entry.source_path);
                    } }}
                    onEdgeClick={(_, edge) => { if (view === 'atlas' && atlasStyle === 'network') { setNetworkEdge(edge.data); setNetworkFocus(null); }
                      else { setSelectedEdge(edge.data); setInspectorOpen(true); } }}>
                    <Background gap={24} size={1} color="#dce6e3" /><Controls showInteractive={false} />
                    {(view !== 'atlas' || atlasStyle !== 'network') && <MiniMap pannable zoomable nodeColor={node => node.className?.includes('method') ? '#bb8643' : '#5d9c85'} />}
                  </ReactFlow>}
          {view === 'atlas' && atlasStyle === 'network' && <div className="kg-network-legend"><span className="kg-legend-hub" /> Library group <span className="kg-legend-type" /> Output type <span className="kg-legend-dot" /> MT class <span className="kg-legend-use" /> Reference <span className="kg-legend-member" /> Classification{showNetworkPorts && <><span className="kg-legend-input" /> Input <span className="kg-legend-output" /> Output</>}</div>}
          {view === 'atlas' && atlasStyle === 'matrix' && atlas.mode === 'classes' && atlas.entries.length < atlas.total && <p className="kg-limit">Showing {atlas.entries.length} of {atlas.total} connected or local classes. Use library filters to narrow.</p>}
          {view === 'class' && neighborhood?.hidden > 0 && <p className="kg-limit">{neighborhood.nodes.length} of {neighborhood.total} nodes shown · increase hops or select another node</p>}
        </div>}
        {view === 'atlas' && atlasStyle === 'network' && (selectedNetworkNode || networkEdge) && <aside className="kg-inspector" aria-label="Network details">
          <div className="kg-inspector-heading"><strong>{selectedNetworkNode?.label || 'Module reference'}</strong><button className="icon-button" title="Close details" onClick={() => { setNetworkFocus(null); setNetworkEdge(null); }}><X size={15} /></button></div>
          {selectedNetworkNode?.kind === 'group' && <><small>{selectedNetworkNode.group}</small><p>{network.nodes.filter(node => node.kind === 'class' && node.group === selectedNetworkNode.group).length} of {selectedNetworkNode.count} MT classes visible</p>
            <button className="kg-open-class" onClick={() => { setNetworkGroup(selectedNetworkNode.group); setNetworkFocus(null); }}>Focus group and references <ArrowUpRight size={14} /></button>
            <div className="kg-neighbor-list"><strong>Classes</strong>{network.nodes.filter(node => node.kind === 'class' && node.group === selectedNetworkNode.group).map(node =>
              <button key={node.id} onClick={() => setNetworkFocus(node.id)}>{node.label}<small>{node.degree} refs</small></button>)}</div></>}
          {selectedNetworkNode?.kind === 'type' && <><small>Declared method output type</small><p>{selectedNetworkNode.count} producing methods</p>
            <div className="kg-neighbor-list"><strong>Methods</strong>{network.nodes.filter(node => node.kind === 'class' && node.outputType === selectedNetworkNode.label).map(node =>
              <button key={node.id} onClick={() => setNetworkFocus(node.id)}>{node.label}<small>{node.group.split('/').at(-1)}</small></button>)}</div></>}
          {selectedNetworkNode?.kind === 'class' && <><small>{selectedNetworkNode.entry.kind} · {selectedNetworkNode.group}</small><code>{selectedNetworkNode.entry.qualified_name}</code>
            {selectedNetworkNode.entry.kind === 'Method' && selectedNetworkNode.entry.method_signature &&
              <button className="kg-open-class" onClick={() => chooseMethod(selectedNetworkNode.entry.source_path)}>Inspect method inputs and outputs <ArrowUpRight size={14} /></button>}
            <button className="kg-open-class" onClick={() => chooseClass(selectedNetworkNode.entry.source_path)}>Open class graph <ArrowUpRight size={14} /></button>
            <div className="kg-neighbor-list"><strong>Module references ({networkNeighbors.length})</strong>{networkNeighbors.map(edge => {
              const other = networkById.get(edge.source === selectedNetworkNode.id ? edge.target : edge.source);
              return <button key={edge.id} onClick={() => setNetworkFocus(other.id)}>{other.label}<small>{edge.count}</small></button>;
            })}</div></>}
          {networkEdge && <><small>{networkById.get(networkEdge.source)?.label} → {networkById.get(networkEdge.target)?.label}</small><p>{networkEdge.count} authored module instance{networkEdge.count === 1 ? '' : 's'}</p></>}
        </aside>}
        {view === 'class' && inspectorOpen && (focusedNode || selectedEdge) && <aside className="kg-inspector" aria-label="Graph details">
          <div className="kg-inspector-heading"><strong>{selectedEdge ? selectedEdge.kind || 'Uses' : focusedNode?.display_name}</strong><button className="icon-button" title="Close details" onClick={() => { setSelectedEdge(null); setInspectorOpen(false); }}><X size={15} /></button></div>
          {selectedEdge ? <><small>{model?.byId.get(selectedEdge.source)?.display_name || selectedEdge.source_path} → {model?.byId.get(selectedEdge.target)?.display_name || selectedEdge.target_path}</small>
            {selectedEdge.bindings?.map(binding => <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}
            {selectedEdge.count && <p>{selectedEdge.count} method use{selectedEdge.count === 1 ? '' : 's'}</p>}</>
            : <><small>{focusedNode?.kind}{focusedNode?.mt_type ? ` · ${focusedNode.mt_type}` : ''}</small><code>{focusedNode?.symbol_path}</code>
              {focusedNode?.construction_name && <p>Method: {focusedNode.construction_name}</p>}
              {focusedNode?.value_number != null && <p>Value: {focusedNode.value_number} {focusedNode.unit || ''}</p>}
              {focusedNode?.expression_text && <p>{focusedNode.expression_text}</p>}
              {incoming.length > 0 && <div className="kg-neighbor-list"><strong>Inputs</strong>{incoming.slice(0, 12).map((edge, index) => <button key={`${edge.source}:${index}`} onClick={() => chooseNode(edge.source)}>{model.byId.get(edge.source)?.display_name || 'Source'}<small>{edge.kind} · {edge.bindings.length}</small></button>)}</div>}
              {outgoing.length > 0 && <div className="kg-neighbor-list"><strong>Consumers</strong>{outgoing.slice(0, 12).map((edge, index) => <button key={`${edge.target}:${index}`} onClick={() => chooseNode(edge.target)}>{model.byId.get(edge.target)?.display_name || 'Target'}<small>{edge.kind} · {edge.bindings.length}</small></button>)}</div>}
              {literals.length > 0 && <div className="kg-neighbor-list"><strong>Values</strong>{literals.map(binding => <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}</div>}
            </>}
        </aside>}
      </div>}
      <div className="kg-footer"><GitBranch size={13} /><span>{view === 'atlas'
        ? atlasStyle === 'matrix'
          ? atlas.mode === 'groups' ? 'Select a project row or a use count to inspect its class relationships.' : 'Select a class to inspect its dependencies and consumers.'
          : 'Aggregate nodes summarize MT classes and their indexed references. Open a cluster to inspect its members and direct links.'
        : view === 'method' ? 'Declared method signature from the MT library. Connections show required inputs and available outputs.'
          : graph ? `${graph.revision.index_status} · ${graph.visualization_only ? 'View only; not in chat index' : 'Indexed revision'} · ${neighborhood?.edges.length || 0} visible relationships`
          : 'MT source is the authority for this graph.'}</span></div>
      </>}
    </div>
  </section>;
}

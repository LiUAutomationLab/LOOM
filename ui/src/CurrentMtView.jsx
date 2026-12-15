import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Background, Controls, Handle, MarkerType, Position, ReactFlow } from '@xyflow/react';
import { ArrowLeft, ArrowUpRight, Box, ChevronRight, ChevronsDownUp, ChevronsUpDown, CircleDot, EyeOff, FileCode2, Focus, LayoutGrid, Layers3, Minus, Network, Plus, RotateCcw, Search, Shrink, Wrench, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { wordOf } from './mtWords.js';
import { api } from './model.js';
import MtCode from './MtCode.jsx';
import { currentMtGraph, INSTANCE_KINDS } from './currentMtGraph.js';
import { mtExploration, mtNeighbors } from './mtExploration.js';
import { aggregateMtGraph } from './mtAggregation.js';
import { layoutLibraryGraph } from './libraryForceLayout.js';
import LibraryCurveEdge from './LibraryCurveEdge.jsx';

function GraphNode({ data }) {
  const Icon = data.kind === 'project' || data.kind === 'section' ? Layers3 : data.kind === 'file' ? FileCode2
    : data.kind === 'plan' || data.element?.construction_name ? Wrench : data.element?.kind === 'GeometryObject' ? CircleDot : Box;
  const aggregate = data.kind === 'section' || data.kind === 'aggregate';
  return <><Handle type="target" position={Position.Top} />{aggregate
    ? data.expanded ? <Minus size={22} /> : <Plus size={22} />
    : <Icon size={data.kind === 'project' ? 29 : data.kind === 'file' ? 21 : 15} />}
    <span className="kg-current-label">{data.label}{data.broken && <small className="kg-broken-tag">does not read</small>}</span>{aggregate && <small>{data.count}</small>}
    <Handle type="source" position={Position.Bottom} /></>;
}

function PortNode({ data }) {
  return <><Handle type="target" position={Position.Left} /><span className="kg-current-port-label">{data.label}<small>{data.type}</small></span><Handle type="source" position={Position.Right} /></>;
}

const nodeTypes = { instance: GraphNode, port: PortNode };
const edgeTypes = { curve: LibraryCurveEdge };

export default function CurrentMtView({ entries, sourcePath, onOpenSource, onSelectSymbol, reviewSelectedSymbols = [], reusePlan, planFocus }) {
  const [activePath, setActivePath] = useState(sourcePath), [mode, setMode] = useState('detail');
  const [graph, setGraph] = useState(null), [loading, setLoading] = useState(false), [error, setError] = useState('');
  const [search, setSearch] = useState(''), [kind, setKind] = useState('all');
  const [expanded, setExpanded] = useState({});
  const [pinned, setPinned] = useState([]), [hidden, setHidden] = useState([]);
  const [direction, setDirection] = useState('both'), [originalOnly, setOriginalOnly] = useState(false);
  const [activeSection, setActiveSection] = useState(''), [activeCategory, setActiveCategory] = useState(''), [activeBatch, setActiveBatch] = useState('');
  const [openSections, setOpenSections] = useState([]), [openCategories, setOpenCategories] = useState([]);
  const [openBatches, setOpenBatches] = useState([]);
  const [selected, setSelected] = useState(null), [selectedEdge, setSelectedEdge] = useState(null);
  const [focusOnly, setFocusOnly] = useState(false), [menu, setMenu] = useState(null);
  const [positions, setPositions] = useState({}), [zoom, setZoom] = useState(0.6);
  const [animatedCenters, setAnimatedCenters] = useState({});
  const [viewCenter, setViewCenter] = useState({ x: 0, y: 0 });
  const flow = useRef(null), canvas = useRef(null), revealFrame = useRef(null);
  const previousCenters = useRef({}), renderedCenters = useRef({}), initialFit = useRef(true);

  useEffect(() => {
    if (revealFrame.current) window.clearTimeout(revealFrame.current);
    setActivePath(sourcePath); setMode('detail'); setSelected(null); setSelectedEdge(null);
    setExpanded({}); setPinned([]); setHidden([]); setFocusOnly(false); setPositions({});
    setActiveSection(''); setActiveCategory(''); setActiveBatch(''); setOriginalOnly(false);
    setOpenSections([]); setOpenCategories([]); setOpenBatches([]);
    previousCenters.current = {}; renderedCenters.current = {}; initialFit.current = true;
    setAnimatedCenters({});
    setViewCenter({ x: 0, y: 0 });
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
  const rawExploration = useMemo(() => focusOnly && !activePlan
    ? mtExploration(model, activePath, { selected, focusOnly: true, direction, hidden })
    : aggregateMtGraph(model, activePath, { sections: openSections, categories: openCategories,
      batches: openBatches, pinned: [...pinned, ...planPins], hidden, originalOnly: originalOnly && !activePlan }),
  [model, activePath, openSections, openCategories, openBatches, pinned, planPins.join(','), hidden, direction,
    selected, focusOnly, activePlan, originalOnly]);
  const forcePositions = useMemo(() => {
    if (focusOnly || activePlan || !rawExploration.nodes.length) return null;
    const network = { nodes: rawExploration.nodes.map(node => ({ ...node,
      kind: node.kind === 'file' || node.kind === 'section' ? 'group'
        : node.kind === 'instance' ? 'class' : 'category' })),
      edges: rawExploration.edges.map(edge => ({ ...edge,
        kind: edge.kind === 'dependency' ? 'use' : 'membership' })) };
    const next = layoutLibraryGraph(network, previousCenters.current);
    previousCenters.current = next;
    return next;
  }, [rawExploration, focusOnly, activePlan]);
  const exploration = useMemo(() => forcePositions ? { ...rawExploration,
    nodes: rawExploration.nodes.map(node => ({ ...node, position: forcePositions[node.id] || node.position })) }
    : rawExploration, [rawExploration, forcePositions]);
  useEffect(() => {
    if (!forcePositions) return;
    const initial = Object.fromEntries(exploration.nodes.map(node => [node.id,
      renderedCenters.current[node.id] || renderedCenters.current[node.parentId] || node.position]));
    const began = performance.now();
    let frame;
    const step = now => {
      const t = Math.min(1, (now - began) / 520);
      const eased = 1 - Math.pow(1 - t, 3);
      const next = Object.fromEntries(exploration.nodes.map(node => {
        const from = initial[node.id], to = node.position;
        return [node.id, { x: from.x + (to.x - from.x) * eased,
          y: from.y + (to.y - from.y) * eased }];
      }));
      renderedCenters.current = next;
      setAnimatedCenters(next);
      if (t < 1) frame = requestAnimationFrame(step);
      else if (initialFit.current) {
        initialFit.current = false;
        frame = requestAnimationFrame(() => requestAnimationFrame(() => flow.current?.fitView({
          padding: 0.34, maxZoom: 0.9, duration: 220,
        })));
      }
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [exploration, forcePositions]);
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
    .filter(value => INSTANCE_KINDS.has(value)).sort(), [graph]);
  const connections = selectedNode?.kind === 'instance' ? mtNeighbors(model, selectedNode.id, direction) : [];
  useEffect(() => {
    if (mode !== 'detail' || activePlan || focusOnly || selected?.startsWith('instance:') || !graph || !exploration.tree) return;
    if (zoom >= 0.88 && !openSections.length && exploration.sections.length) {
      const nearest = exploration.nodes.filter(node => node.kind === 'section').sort((a, b) =>
        Math.hypot(a.position.x - viewCenter.x, a.position.y - viewCenter.y) -
        Math.hypot(b.position.x - viewCenter.x, b.position.y - viewCenter.y))[0];
      if (nearest) expandSection(nearest.section);
    } else if (zoom >= 1.3 && activeSection && !openCategories.length) {
      const categories = exploration.nodes.filter(node => node.kind === 'aggregate' && node.id.startsWith('category:'));
      const nearest = categories.sort((a, b) =>
        Math.hypot(a.position.x - viewCenter.x, a.position.y - viewCenter.y) -
        Math.hypot(b.position.x - viewCenter.x, b.position.y - viewCenter.y))[0];
      if (nearest) { setOpenCategories(value => [...value, nearest.id]); setActiveCategory(nearest.id); }
    } else if (zoom >= 1.8 && activeCategory && !openBatches.length) {
      const batches = exploration.nodes.filter(node => node.kind === 'aggregate' && node.id.startsWith('batch:'));
      const nearest = batches.sort((a, b) =>
        Math.hypot(a.position.x - viewCenter.x, a.position.y - viewCenter.y) -
        Math.hypot(b.position.x - viewCenter.x, b.position.y - viewCenter.y))[0];
      if (nearest) { setOpenBatches(value => [...value, nearest.id]); setActiveBatch(nearest.id); }
    }
  }, [mode, activePlan, focusOnly, selected, graph, zoom, viewCenter, activeSection, activeCategory, activeBatch,
    openSections, openCategories, openBatches, exploration]);
  useEffect(() => {
    if (!activePlan || !planView || mode !== 'detail') return;
    const frame = requestAnimationFrame(() => flow.current?.fitView({ padding: 0.17, maxZoom: 0.95, duration: 220 }));
    return () => cancelAnimationFrame(frame);
  }, [activePlan?.plan_id, planView, mode]);
  const openFile = path => {
    if (revealFrame.current) window.clearTimeout(revealFrame.current);
    setActivePath(path); setMode('detail'); setSelected(null); setSelectedEdge(null);
    setExpanded({}); setPinned([]); setHidden([]); setFocusOnly(false); setPositions({}); setMenu(null);
    setActiveSection(''); setActiveCategory(''); setActiveBatch(''); setOriginalOnly(false);
    setOpenSections([]); setOpenCategories([]); setOpenBatches([]);
    previousCenters.current = {}; renderedCenters.current = {}; initialFit.current = true;
  };
  const expandSection = name => {
    const id = `section:${name}`;
    setOpenSections(value => value.includes(id) ? value : [...value, id]);
    setActiveSection(id); setOriginalOnly(false);
  };
  const collapseSection = id => {
    const target = id || activeSection;
    setOpenSections(value => value.filter(item => item !== target));
    if (activeSection === target) { setActiveSection(''); setActiveCategory(''); setActiveBatch(''); }
    setSelected(null);
  };
  const expandInstance = id => {
    const neighbors = mtNeighbors(model, id, direction).slice(0, 12).map(node => node.id);
    setPinned(value => [...new Set([...value, id, ...neighbors])]);
    setExpanded(value => ({ ...value, [id]: neighbors }));
  };
  const collapseInstance = id => {
    setPinned(value => value.filter(item => !(expanded[id] || []).includes(item)));
    setExpanded(value => ({ ...value, [id]: [] }));
  };
  const hideInstance = id => { setHidden(value => [...new Set([...value, id])]); setSelected(null); setFocusOnly(false); setMenu(null); };
  const reset = () => {
    setExpanded({}); setPinned([]); setHidden([]); setSelected(null); setSelectedEdge(null);
    setActiveSection(''); setActiveCategory(''); setActiveBatch(''); setOriginalOnly(false);
    setOpenSections([]); setOpenCategories([]); setOpenBatches([]);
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
  // Opening a section or group adds its items, which glide out from it for 520 ms and can end beyond the edge of the view.
  // Once they stop moving, bring the group and its items into view: pan, and zoom out only if they do not fit. Nothing moves when
  // they are all in view already. Positions are read from the drawn nodes (fitView skips nodes React Flow has not measured).
  const frameOpened = id => {
    if (revealFrame.current) window.clearTimeout(revealFrame.current);
    let last = '', still = 0, tries = 0;
    const settle = () => {
      const shown = flow.current?.getNodes().filter(node => node.id === id || node.data?.parentId === id) || [];
      const at = shown.map(node => `${Math.round(node.position.x)},${Math.round(node.position.y)}`).join(';');
      still = at && at === last ? still + 1 : 0; last = at; tries += 1;
      if (still >= 4) { bringIntoView(shown); return; }
      if (tries < 40) revealFrame.current = window.setTimeout(settle, 120);
    };
    revealFrame.current = window.setTimeout(settle, 120);
  };
  const bringIntoView = shown => {
    if (shown.length < 2 || !flow.current || !canvas.current) return;   // the group alone: nothing opened
    const size = node => node.style?.width || node.data?.size || 38;
    const left = Math.min(...shown.map(node => node.position.x)), right = Math.max(...shown.map(node => node.position.x + size(node)));
    const top = Math.min(...shown.map(node => node.position.y)), bottom = Math.max(...shown.map(node => node.position.y + size(node)));
    const { x, y, zoom: now } = flow.current.getViewport(), width = canvas.current.clientWidth, height = canvas.current.clientHeight;
    const margin = 24 / now;
    const inView = left - margin >= -x / now && right + margin <= (width - x) / now && top - margin >= -y / now && bottom + margin <= (height - y) / now;
    if (inView) return;
    const fit = Math.max(0.12, Math.min(now, width / ((right - left) * 1.2 + 48), height / ((bottom - top) * 1.2 + 48)));
    flow.current.setCenter((left + right) / 2, (top + bottom) / 2, { zoom: fit, duration: 220 });
  };
  const reveal = id => {
    if (revealFrame.current) window.clearTimeout(revealFrame.current);
    selectInstance(model.nodes.find(node => node.id === id));
    const path = exploration.tree?.pathByInstance.get(id) || aggregateMtGraph(model, activePath).tree.pathByInstance.get(id);
    if (path) {
      setOpenSections(value => value.includes(path.section) ? value : [...value, path.section]);
      setOpenCategories(value => value.includes(path.category) ? value : [...value, path.category]);
      if (path.batch) setOpenBatches(value => value.includes(path.batch) ? value : [...value, path.batch]);
      setActiveSection(path.section); setActiveCategory(path.category); setActiveBatch(path.batch || '');
    }
    setMode('detail'); setPinned(value => [...new Set([...value, id])]);
    setHidden(value => value.filter(item => item !== id)); setFocusOnly(false);
    setSelected(id); setSelectedEdge(null); setSearch('');
    const target = aggregateMtGraph(model, activePath, { sections: path ? [...new Set([...openSections, path.section])] : openSections,
      categories: path ? [...new Set([...openCategories, path.category])] : openCategories,
      batches: path?.batch ? [...new Set([...openBatches, path.batch])] : openBatches,
      pinned: [id], hidden: hidden.filter(item => item !== id) }).nodes.find(node => node.id === id);
    // Frame the node where it is drawn, once it stops moving: the force layout and its 520 ms glide move it away from the
    // aggregate's position (centring on that left a searched rail off screen), and zooming in can open a nearby batch, which
    // moves it again: so after framing it, look once more and frame it again if it moved (at most three times).
    if (!target) return;
    let last = '', still = 0, framed = 0, tries = 0;
    const settle = () => {
      const drawn = flow.current?.getNode(id), at = drawn ? `${Math.round(drawn.position.x)},${Math.round(drawn.position.y)}` : '';
      still = at && at === last ? still + 1 : 0;
      last = at; tries += 1;
      if (still >= 4 && framed === 0 || still === 1 && framed > 0 && at !== framedAt) {
        if (framed >= 3) return;
        const size = drawn.data?.size || 38;   // centre on it: fitView skips a node React Flow has not measured, and these often are not
        flow.current.setCenter(drawn.position.x + size / 2, drawn.position.y + size / 2, { zoom: 1.05, duration: 160 });
        framed += 1; framedAt = at; still = 0;
      } else if (framed > 0 && still >= 6) return;   // it stayed where it was framed
      if (tries < 60) revealFrame.current = window.setTimeout(settle, 120);
    };
    let framedAt = '';
    revealFrame.current = window.setTimeout(settle, 120);
  };

  const brokenFiles = useMemo(() => new Set(entries.filter(entry => entry.parse_error).map(entry => `file:${entry.source_path}`)), [entries]);
  const drawing = useMemo(() => {
    const reviewSymbols = new Set(reviewSelectedSymbols);
    const nodes = displayed.map(node => {
      const broken = node.kind === 'file' && brokenFiles.has(node.id);   // a file the reader refuses: marked, so an empty file view is explained
      const size = node.size || 38;
      const place = positions[node.id] || (mode === 'detail' && !focusOnly && !activePlan
        ? animatedCenters[node.id] || renderedCenters.current[node.parentId] || node.position : node.position);
      const position = mode === 'overview' ? place : { x: place.x - size / 2, y: place.y - size / 2 };
      return { id: node.id, type: 'instance', position, draggable: mode === 'detail' && node.kind === 'instance',
        initialWidth: size, initialHeight: size, style: { width: size, height: size },
        handles: [{ type: 'target', position: Position.Top, x: size / 2, y: 0, width: 1, height: 1 },
          { type: 'source', position: Position.Bottom, x: size / 2, y: size, width: 1, height: 1 }],
        className: `kg-current-node kg-current-${node.kind}${node.expanded ? ' kg-current-expanded' : ''}${selected === node.id ? ' kg-current-selected' : ''}${node.element && reviewSymbols.has(node.element.symbol_path) ? ' kg-review-selected' : ''}${node.kind === 'instance' && node.element.construction_name ? ' kg-current-method' : ''}${node.element && focusSymbols.has(node.element.symbol_path) ? ` kg-plan-affected plan-${planFocus.effect}` : ''}${broken ? ' kg-broken' : ''}`,
        data: broken ? { ...node, broken } : node, ariaLabel: `${node.kind === 'section' ? 'MT section' : node.kind === 'instance' ? node.element.kind : node.kind} ${node.label}${broken ? ' (does not read)' : ''}` };
    });
    const nodeById = new Map(nodes.map(node => [node.id, node]));
    const centerOfFlowNode = node => node ? {
      x: node.position.x + node.style.width / 2,
      y: node.position.y + node.style.height / 2,
    } : null;
    const edges = displayedEdges.map(edge => ({ ...edge,
      type: mode === 'detail' && !focusOnly && !activePlan ? 'curve'
        : edge.kind === 'dependency' ? 'default' : 'smoothstep',
      label: edge.kind === 'dependency' && edge.count > 1 && zoom >= 1.4 ? String(edge.count) : undefined,
      title: edge.kind === 'dependency' ? `${edge.count || 1} indexed binding${edge.count === 1 ? '' : 's'}` : undefined,
      className: `kg-current-edge kg-current-${edge.kind}${selected && (edge.source === selected || edge.target === selected) ? ' kg-current-related' : ''}${focusSymbols.size && [edge.source, edge.target].some(id => focusSymbols.has(displayed.find(node => node.id === id)?.element?.symbol_path)) ? ' kg-plan-connection' : ''}`,
      markerEnd: edge.kind === 'dependency' ? { type: MarkerType.ArrowClosed, width: 9, height: 9 } : undefined,
      data: { ...edge, route: nodeById.has(edge.source) && nodeById.has(edge.target) ? {
        source: centerOfFlowNode(nodeById.get(edge.source)),
        target: centerOfFlowNode(nodeById.get(edge.target)),
        sourceParent: centerOfFlowNode(nodeById.get(nodeById.get(edge.source).data.parentId)),
        targetParent: centerOfFlowNode(nodeById.get(nodeById.get(edge.target).data.parentId)),
        sourceRadius: nodeById.get(edge.source).style.width / 2,
        targetRadius: nodeById.get(edge.target).style.width / 2,
        kind: edge.kind === 'dependency' ? 'use' : 'membership', count: edge.count || 1,
        showLabels: zoom >= 1.4, dimmed: Boolean(selected) &&
          edge.source !== selected && edge.target !== selected,
      } : null } }));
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
  }, [displayed, displayedEdges, positions, animatedCenters, mode, focusOnly, selected, selectedNode, entries, brokenFiles,
    zoom, activePlan, planFocus, reviewSelectedSymbols]);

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
        <label className="kg-current-check"><input type="checkbox" checked={originalOnly} disabled={!exploration.originalCount || Boolean(activePlan)} onChange={event => setOriginalOnly(event.target.checked)} />Original only</label>
        <button className="icon-button" title="Reset exploration" aria-label="Reset exploration" onClick={reset}><RotateCcw size={16} /></button>
      </>}
      {activeEntry && <button className="icon-button" title="Open selected MT source" onClick={() => onOpenSource?.(activePath)}><ArrowUpRight size={15} /></button>}
      <span className="kg-current-count">{mode === 'overview' ? `${model.files.length} MT files` : `${exploration.originalCount ?? exploration.nodes.filter(node => node.kind === 'instance').length} / ${exploration.total} instances`}</span>
    </div>
    {matches.length > 0 && <div className="kg-results kg-current-results" aria-label="Matching MT instances">{matches.map(node =>
      <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div>}
    <div className={`kg-stage kg-current-stage kg-explore-stage${selectedNode || selectedEdge ? ' has-inspector' : ''}`}>
      {planFocus && <div className={`kg-plan-status plan-${planFocus.effect}`} role="status">{planFocus.title}</div>}
      <div ref={canvas} style={{ '--kg-label-scale': mode === 'detail' ? 1 / zoom : 1 }} className={`kg-canvas kg-current-canvas${mode === 'overview' ? ' kg-current-overview' : ` kg-current-explore kg-current-zoom-${zoom < 0.72 ? 'overview' : zoom < 1.25 ? 'context' : 'detail'}`}`}>
        {error ? <p className="kg-message" role="alert">{error}</p>
          : !drawing.nodes.length ? <p className="kg-message">Select an MT file to explore it.</p>
            : <ReactFlow key={`${sourcePath}:${activePath}:${mode}:${focusOnly}`} nodes={drawing.nodes} edges={drawing.edges}
                nodeTypes={nodeTypes} edgeTypes={edgeTypes}
                fitView={mode === 'detail' && !focusOnly && !activePlan}
                fitViewOptions={{ padding: 0.34, maxZoom: 0.9 }}
                minZoom={0.12} maxZoom={2.5} nodesDraggable={mode === 'detail'} nodesConnectable={false}
                onInit={instance => { flow.current = instance;
                  const height = canvas.current?.clientHeight || 420;
                  const initialZoom = mode === 'overview' ? Math.max(0.36, Math.min(0.82, (height - 65) / 670))
                    : focusOnly ? 0.95 : Math.max(0.5, Math.min(0.72, (height - 75) / 430));
                  if (mode === 'overview' || focusOnly) instance.setCenter(0, 0, { zoom: initialZoom }); }}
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
                    if (openSections.includes(node.id)) collapseSection(node.id);
                    else { expandSection(node.data.section); frameOpened(node.id); }
                  } else if (node.data.kind === 'aggregate') {
                    setSelected(node.id); setOriginalOnly(false);
                    if (!openCategories.includes(node.id) && !openBatches.includes(node.id)) frameOpened(node.id);
                    if (node.id.startsWith('category:')) {
                      setOpenCategories(value => value.includes(node.id)
                        ? value.filter(item => item !== node.id) : [...value, node.id]);
                      setActiveCategory(value => value === node.id ? '' : node.id);
                    } else if (node.id.startsWith('batch:')) {
                      setOpenBatches(value => value.includes(node.id)
                        ? value.filter(item => item !== node.id) : [...value, node.id]);
                      setActiveBatch(value => value === node.id ? '' : node.id);
                    }
                  } else setSelected(node.type === 'port' ? node.data.parentId : node.id);
                }}
                onNodeDoubleClick={(_, node) => {
                  if (node.data.kind === 'instance') expanded[node.id]?.length ? collapseInstance(node.id) : expandInstance(node.id);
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
        {mode === 'detail' && activeEntry?.parse_error && <p className="kg-broken-note kg-current-broken" role="alert">This file does not read, so it has no instances to show: {activeEntry.parse_error}</p>}
        <div className="kg-network-legend">{mode === 'overview' ? <><span className="kg-legend-hub" /> Project <span className="kg-legend-type" /> MT file</>
          : <><span className="kg-legend-type" /> MT file <span className="kg-legend-hub" /> Section <span className="kg-legend-dot" /> Instance
            <span className="kg-legend-use" /> Dependency</>}</div>
        {menu && <div className="kg-current-menu" style={{ left: menu.x, top: menu.y }} role="menu">
          {menu.id.startsWith('section:') ? <>
            <button role="menuitem" onClick={() => { expandSection(menu.id.slice(8)); setMenu(null); }}><ChevronsUpDown size={14} />Expand section</button>
            <button role="menuitem" onClick={() => { collapseSection(menu.id); setMenu(null); }}><ChevronsDownUp size={14} />Collapse section</button>
          </> : menu.id.startsWith('category:') || menu.id.startsWith('batch:') ? <>
            <button role="menuitem" onClick={() => {
              if (menu.id.startsWith('category:')) {
                setOpenCategories(value => value.includes(menu.id) ? value : [...value, menu.id]);
                setActiveCategory(menu.id);
              } else {
                setOpenBatches(value => value.includes(menu.id) ? value : [...value, menu.id]);
                setActiveBatch(menu.id);
              }
              setMenu(null);
            }}><ChevronsUpDown size={14} />Expand cluster</button>
            <button role="menuitem" onClick={() => {
              if (menu.id.startsWith('category:')) {
                setOpenCategories(value => value.filter(item => item !== menu.id));
                if (activeCategory === menu.id) setActiveCategory('');
              } else {
                setOpenBatches(value => value.filter(item => item !== menu.id));
                if (activeBatch === menu.id) setActiveBatch('');
              }
              setMenu(null);
            }}><ChevronsDownUp size={14} />Collapse cluster</button>
          </> : menu.id.startsWith('instance:') ? <>
            <button role="menuitem" onClick={() => { expandInstance(menu.id); setMenu(null); }}><Network size={14} />Expand neighbors</button>
            <button role="menuitem" onClick={() => { collapseInstance(menu.id); setMenu(null); }}><Shrink size={14} />Collapse neighbors</button>
            <button role="menuitem" onClick={() => hideInstance(menu.id)}><EyeOff size={14} />Hide instance</button>
          </> : <button role="menuitem" onClick={() => { setMenu(null); setMode('overview'); }}><LayoutGrid size={14} />Project overview</button>}
        </div>}
      </div>
      {(selectedNode || selectedEdge) && <aside className="kg-inspector" aria-label="MT instance details">
        <div className="kg-inspector-heading"><strong>{selectedNode?.label || 'Relationship'}</strong><button className="icon-button" title="Close details" onClick={() => { setSelected(null); setSelectedEdge(null); }}><X size={15} /></button></div>
        {selectedEdge ? <><small>{selectedEdge.kind}</small><p>{exploration.nodes.find(node => node.id === selectedEdge.source)?.label || selectedEdge.source} → {exploration.nodes.find(node => node.id === selectedEdge.target)?.label || selectedEdge.target}</p>
          {selectedEdge.bindings?.map(binding => <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}</>
          : <><small>{selectedNode.kind === 'section' ? `MT section · ${selectedNode.count} instances` : selectedNode.element?.kind || selectedNode.kind}</small>
            {selectedNode.element && <><code>{wordOf(selectedNode.element.symbol_path)}</code>
              {selectedNode.element.source_text && <details><summary>MT source</summary><MtCode wrap className="mt-code-panel" text={selectedNode.element.source_text} />{selectedNode.element.source_truncated && <small>Excerpt · open the MT file for the full body.</small>}</details>}
              {selectedNode.element.construction_name && <p>Method: {selectedNode.element.construction_name}</p>}
              <div className="kg-current-actions">
                <button onClick={() => expandInstance(selectedNode.id)}><ChevronRight size={14} /> Expand {direction === 'both' ? 'neighbors' : direction}</button>
                {expanded[selectedNode.id]?.length > 0 && <button onClick={() => collapseInstance(selectedNode.id)}>Collapse</button>}
                <button title="Show only this instance and its direct relationships" onClick={() => setFocusOnly(value => !value)}><Focus size={14} />{focusOnly ? 'Exit focus' : 'Focus'}</button>
                <button title="Hide this instance from the exploration" onClick={() => hideInstance(selectedNode.id)}><EyeOff size={14} /> Hide</button>
              </div>
              <div className="kg-neighbor-list"><strong>Connected instances ({connections.length})</strong>{connections.slice(0, 16).map(node =>
                <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div>
              {graph?.bindings.filter(binding => binding.target_element_id === selectedNode.element.element_id && !binding.source_element_id).slice(0, 8).map(binding =>
                <p key={binding.binding_id}><code>{binding.target_slot}</code> ← {binding.expression_text}</p>)}
            </>}
            {selectedSection && <><p>{selectedSection.nodes.length} authored instances</p>
              <button className="kg-open-class" onClick={() => openSections.includes(selectedSection.id)
                ? collapseSection(selectedSection.id) : expandSection(selectedSection.name)}>
                {openSections.includes(selectedSection.id) ? 'Collapse section' : 'Explore section'}</button>
              <div className="kg-neighbor-list"><strong>Groups</strong>{selectedSection.categories?.map(item =>
                <button key={item.id} onClick={() => {
                  setOpenSections(value => value.includes(selectedSection.id) ? value : [...value, selectedSection.id]);
                  setOpenCategories(value => value.includes(item.id) ? value : [...value, item.id]);
                  setActiveSection(selectedSection.id); setActiveCategory(item.id); setSelected(item.id);
                }}>
                  {item.label}<small>{item.members.length} instances</small></button>)}</div></>}
            {selectedNode.kind === 'aggregate' && <><p>{selectedNode.count} authored instances in this cluster</p>
              <button className="kg-open-class" onClick={() => {
                if (selectedNode.id.startsWith('category:')) {
                  setOpenCategories(value => value.includes(selectedNode.id) ? value : [...value, selectedNode.id]);
                  setActiveCategory(selectedNode.id);
                } else {
                  setOpenBatches(value => value.includes(selectedNode.id) ? value : [...value, selectedNode.id]);
                  setActiveBatch(selectedNode.id);
                }
              }}>Explore cluster</button>
              <div className="kg-neighbor-list"><strong>Instances</strong>{(selectedNode.members || exploration.tree?.sections.flatMap(item => item.categories)
                .find(item => item.id === selectedNode.id)?.members || []).slice(0, 24).map(node =>
                <button key={node.id} onClick={() => reveal(node.id)}>{node.label}<small>{node.element.construction_name || node.element.kind}</small></button>)}</div></>}
          </>}
      </aside>}
    </div>
    <div className="kg-footer"><span>{mode === 'overview' ? `${model.files.length} MT files in ${model.nodes[0]?.label || 'project'}`
      : <>{exploration.originalCount ?? 0} of {exploration.total} shown <InfoTip about="this map">{exploration.visibleOriginalEdges ?? 0} of {exploration.dependencyTotal ?? model.edges.filter(edge => edge.kind === 'dependency').length} direct dependencies are shown. Click + to expand a node, − to collapse it.</InfoTip></>}</span></div>
  </>;
}

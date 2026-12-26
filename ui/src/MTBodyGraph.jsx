import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { ReactFlow, ReactFlowProvider, Handle, Position, Controls, Background, MiniMap, MarkerType, useUpdateNodeInternals } from '@xyflow/react';
import { Box, Check, ChevronDown, ChevronRight, FunctionSquare, GitBranch, HelpCircle, Layers, ListPlus, Plus, Repeat, Search, SlidersHorizontal, Target } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { wordOf } from './mtWords.js';
import './graphEditor.css';

// Wires are smooth horizontal S-curves, as in other node editors; they fan out of a socket instead of running together.
const EDGE_DEFAULTS = { type: 'default', pathOptions: { curvature: 0.5 } };
import { isValueType } from './portRules.js';
import { api } from './model.js';
import { bodyRegionGraph, modellingProjection, readableFormula, visibleBinding, bodyNodePositions, movedBodyPositions, bodyProducerForGeometry, wireTypesFit } from './mtInstanceGraph.js';
import { autoGroups, collapseGroups, groupFrames, layeredLayout, searchNodes } from './graphLayout.js';
import { quickAddOptions } from './quickAdd.js';
import { moduleBuildStatus } from './mtBuildStatus.js';
import { ParameterControl } from './TypedConfiguration.jsx';
import MtCode from './MtCode.jsx';
import MtTextArea from './MtTextArea.jsx';
import { collectionSummary, shortType } from './collectionShape.js';
import { t } from './i18n/index.js';

function ParameterValue({ parameter, name, onChange, locked }) {
  const [value, setValue] = useState(String(parameter.default_value));
  useEffect(() => setValue(String(parameter.default_value)), [parameter.default_value]);
  const commit = () => {
    if (!value.trim() || !Number.isFinite(Number(value))) { setValue(String(parameter.default_value)); return; }
    if (Number(value) !== parameter.default_value) onChange(parameter.id, Number(value));
  };
  return <input className="body-parameter nodrag nopan" type="number" step={parameter.type === 'Integer' ? 1 : 'any'}
    aria-label={'MT input ' + name} value={value} disabled={locked} onChange={e => setValue(e.target.value)}
    onBlur={commit} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur(); }} />;
}

// The icon in a node's header says what kind of step it is.
const NODE_ICONS = { RepeatedModule: Repeat, Expression: FunctionSquare, LanguageInputs: SlidersHorizontal, LanguageOutputs: Target, Loop: Repeat, Conditional: GitBranch, Append: ListPlus };
const nodeIcon = data => data.kind === 'Module' && String(data.class_name || '').startsWith('Collections.') ? Layers : NODE_ICONS[data.kind] || Box;

const scopeOf = data => data.kind === 'Module' ? (data.class_name.startsWith('Collections.') ? 'collections' : data.class_name.startsWith('Geometry.') ? 'geometry' : data.scope) : 'language';
const kindPill = data => data.kind === 'Module' ? 'Module' : data.kind === 'Expression' ? 'Formula' : data.kind === 'LanguageInputs' ? 'Inputs' : data.kind === 'LanguageOutputs' ? 'Outputs' : data.kind === 'RepeatedModule' ? 'Repeated' : data.kind;

// A card with many parameters shows only the ports that have a wire (and editable inputs); the rest open in a panel laid over the
// graph while the pointer is on the card, or stay open once the "+N more" bar is clicked. The panel floats, so the card keeps its size
// and nothing around it moves.
const COLLAPSE_AFTER = 6, OPEN_DELAY = 220, CLOSE_DELAY = 180;
function splitPorts(data) {
  const connected = data.connected;
  if (!connected || data.inputs.length + data.outputs.length <= COLLAPSE_AFTER) return null;
  const keepIn = port => connected.in.has(port.name) || Boolean(data.inputTags?.[port.name]), keepOut = port => connected.out.has(port.name) || !!port.parameter;
  const hiddenIn = data.inputs.filter(port => !keepIn(port)), hiddenOut = data.outputs.filter(port => !keepOut(port));
  if (!hiddenIn.length && !hiddenOut.length) return null;
  return { shownIn: data.inputs.filter(keepIn), shownOut: data.outputs.filter(keepOut), hiddenIn, hiddenOut };
}

function useHoverOpen() {
  const [hover, setHover] = useState(false), [pinned, setPinned] = useState(false), timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  const set = (value, delay) => { clearTimeout(timer.current); timer.current = setTimeout(() => setHover(value), delay); };
  return { open: hover || pinned, pinned, togglePin: () => setPinned(value => !value),
    handlers: { onMouseEnter: () => set(true, OPEN_DELAY), onMouseLeave: () => set(false, CLOSE_DELAY) } };
}

function MorePorts({ id, count, open, pinned, onToggle, children }) {
  const update = useUpdateNodeInternals();
  useEffect(() => { update(id); }, [open]);   // the handles in the panel exist only while it is open
  return <div className="node-more">
    <button type="button" className="node-more-toggle nodrag nopan" aria-expanded={open} title={pinned ? t('Click to close') : t('Hover to see them, click to keep them open')}
      onClick={event => { event.stopPropagation(); onToggle(); }}>{open ? '▾' : '▸'} +{count} more{pinned ? ' · pinned' : ''}</button>
    {open && <div className="node-more-panel nowheel nopan">{children}</div>}
  </div>;
}

// The build result of a module, as the code view's gutter shows it (mtBuildStatus): failed, not built, slow, warning.
function StatusBadge({ status }) {
  if (!status || status.state === 'built' && !status.slow && !status.ms) return null;
  const text = status.state === 'failed' ? 'failed' : status.state === 'blocked' ? 'not built' : status.state === 'warning' ? 'warning'
    : status.state === 'suppressed' ? 'suppressed' : status.ms;
  return text ? <span className={'node-status ' + status.state + (status.slow ? ' slow' : '')} title={status.title}>{text}</span> : null;
}

function BodyNode({ data }) {
  const split = splitPorts(data), hover = useHoverOpen();
  const inputs = split ? split.shownIn : data.inputs, outputs = split ? split.shownOut : data.outputs;
  const tag = port => data.inputTags?.[port.name] && <code className="input-tag" title={'From the class input ' + data.inputTags[port.name] + ' (input wires are hidden; hover to see them)'}>← {data.inputTags[port.name]}</code>;
  const compactIn = port=><div className="node-port-row" key={'in:'+port.name} title={port.type+(data.bindings?.[port.name]?' · '+data.bindings[port.name]:'')}>
      {!port.static && <Handle type="target" position={Position.Left} id={'in:'+port.name} className={'typed-handle '+(isValueType(port.type)?'value-input-handle':'input-handle')}/>}
      <span>{readableFormula(port.label || port.name)}</span><small>{shortType(port.type)}</small>{tag(port)}
      {(port.inline_formula || data.bindings?.[port.name] && visibleBinding(data.bindings[port.name])) && <code className="mt-modelling-binding">{port.script_source_id && 'Script: '}{readableFormula(port.inline_formula || data.bindings[port.name])}</code>}
      {port.source_ref && <code className="mt-modelling-binding">{wordOf(port.source_ref)}</code>}
    </div>;
  const compactOut = port=>{const value=data.evaluated_outputs?.[port.name];return <div className="node-port-row output-port-row" key={'out:'+port.name} title={port.type}>
      <span>{readableFormula(port.label || (data.kind==='Expression'&&port.name==='value'?data.label:port.name))}</span>
      <small>{shortType(port.type)}{Array.isArray(value)?' · '+collectionSummary(value):''}</small>
      <Handle type="source" position={Position.Right} id={'out:'+port.name} className="typed-handle output-handle" isConnectable={data.kind!=='RepeatedModule'}/>
    </div>;};
  const fullIn = port => <div className="node-port-row" key={'in:' + port.name}>
      {!port.static && <Handle className={'typed-handle ' + (isValueType(port.type) ? 'value-input-handle' : 'input-handle')} type="target" position={Position.Left} id={'in:' + port.name} />}
      <span>{port.label || port.name}{data.bindings?.[port.name] && <code className="body-binding-expression">{data.bindings[port.name]}</code>}</span><small>{port.type}{port.static ? ' · static' : ''}{port.scope ? ' · ' + port.scope : ''}</small>{tag(port)}
    </div>;
  const fullOut = port => <div className="node-port-row output-port-row" key={'out:' + port.name}>
      <span>{port.label || port.name}</span><small>{port.type}{port.scope ? ' · ' + port.scope : ''}</small>
      {port.parameter && <ParameterValue name={port.name} parameter={port.parameter} onChange={data.onParameterChange} locked={data.locked} />}
      <Handle className="typed-handle output-handle" type="source" position={Position.Right} id={'out:' + port.name} isConnectable={data.kind !== 'RepeatedModule'} />
    </div>;
  const statusClass = data.status ? ' status-' + data.status.state + (data.status.slow ? ' status-slow' : '') : '';
  if(data.compact) return <div className={'mt-modelling-node'+statusClass} {...hover.handlers} data-scope={scopeOf(data)} data-body-kind={data.kind}
    role="button" tabIndex={0} aria-label={'Inspect '+data.label} onClick={e=>{if(!e.target.closest('.react-flow__handle'))data.onInspect();}}
    onKeyDown={e=>{if(e.target===e.currentTarget && ['Enter',' '].includes(e.key)){e.preventDefault();data.onInspect();}}}>
    <header className="mt-node-head"><span className="mt-node-icon" aria-hidden="true">{React.createElement(nodeIcon(data), { size: 15 })}</span><strong title={data.label}>{data.label}</strong>
      <StatusBadge status={data.status} />
      <div className="mt-modelling-kind">{data.kind==='Module' ? data.class_name.split('.').pop() : kindPill(data)}</div></header>
    <div className="mt-node-body">
    {data.kind==='Expression' && <code className="mt-modelling-formula">{readableFormula(data.expression)}</code>}
    {inputs.map(compactIn)}
    {outputs.map(compactOut)}
    {split && <MorePorts id={data.id} count={split.hiddenIn.length + split.hiddenOut.length} open={hover.open} pinned={hover.pinned} onToggle={hover.togglePin}>
      {split.hiddenIn.map(compactIn)}{split.hiddenOut.map(compactOut)}
    </MorePorts>}
    {data.regions && <div className="mt-modelling-regions">{Object.keys(data.regions).map(branch=><button type="button" className="nodrag nopan" key={branch} onClick={e=>{e.stopPropagation();data.onRegion(branch);}}>{t('Open {branch}', { branch: branch })}</button>)}</div>}
    </div>
  </div>;
  // The implementation card: what the step is and what it computed. Its actions are on the right-click menu (and a double-click
  // does the main one), so the card stays as small as its ports.
  return <div className={'recipe-node constructed mt-body-node'+statusClass} {...hover.handlers} data-body-kind={data.kind} data-scope={scopeOf(data)}>
    <header className="mt-node-head"><span className="mt-node-icon" aria-hidden="true">{React.createElement(nodeIcon(data), { size: 15 })}</span><div className="node-label" title={data.label}>{data.label}</div>
      <StatusBadge status={data.status} />
      <div className="node-type" title={data.kind === 'RepeatedModule' ? t('Repeated MT module') : ['Loop','Conditional','Expression','Append','LanguageInputs','LanguageOutputs'].includes(data.kind) ? 'MT language · '+data.kind : data.kind}>{kindPill(data)}</div></header>
    {data.class_name && <div className="mt-node-meta"><code className="body-class-name">{data.class_name}</code><small>{wordOf(data.scope)}.{data.instance_symbol}</small></div>}
    {data.source_order && <small className="body-source-order">{t('Source step {source_order}', { source_order: data.source_order })}</small>}
    {data.iteration && <div className="body-iteration-control">{data.kind==='RepeatedModule'&&<Handle type="target" position={Position.Left} id="iteration:sequence" className="typed-handle value-input-handle" />}<strong>{t('Ordered repetition · {sequence_type}', { sequence_type: data.iteration.sequence_type })}</strong><code>{data.iteration.sequence}</code><small>{t('Each {item_type} is bound as {variable}.', { item_type: data.iteration.item_type, variable: data.iteration.variable })}</small></div>}
    {data.execution && <small className="body-execution">{!data.execution.observed ? t('Execution unresolved or branch not reached') : data.kind==='Loop' ? t('{iterations} observed iterations', { iterations: data.execution.iterations }) : t('Then: {then} · Else: {else}', { then: data.execution.then, else: data.execution.else })} {t('· bounded trace')}</small>}
    {data.regions && Object.keys(data.regions).map(branch=><button type="button" className="mt-body-source nodrag nopan" key={branch} onClick={()=>data.onRegion(branch)}>{t('Expand')} {branch==='body'?'loop':branch+' branch'}</button>)}
    {inputs.map(fullIn)}
    {outputs.map(fullOut)}
    {split && <MorePorts id={data.id} count={split.hiddenIn.length + split.hiddenOut.length} open={hover.open} pinned={hover.pinned} onToggle={hover.togglePin}>
      {split.hiddenIn.map(fullIn)}{split.hiddenOut.map(fullOut)}
    </MorePorts>}
    {data.editable && <MtCode className="body-expression-preview" wrap text={data.expression} />}
    {data.result !== undefined && <details className="body-result nodrag nopan"><summary>{Array.isArray(data.result) ? t('{length} values', { length: data.result.length }) : t('Evaluated value')}{data.locked ? ' · last valid' : ''}</summary><pre>{JSON.stringify(Array.isArray(data.result) ? data.result.slice(0,100) : data.result, null, 2)}</pre>{Array.isArray(data.result) && data.result.length > 100 && <small>{t('Showing the first 100 values.')}</small>}</details>}
    {data.evaluated_outputs && Object.entries(data.evaluated_outputs).map(([name,value]) => <details key={name} className="body-result nodrag nopan"><summary>{name} · {Array.isArray(value) ? t('{length} values', { length: value.length }) : t('Evaluated value')}</summary><pre>{JSON.stringify(Array.isArray(value) ? value.slice(0,100) : value,null,2)}</pre></details>)}
    {data.parameter_control && <details className="body-input-control nodrag nopan" open={data.parameter_control.editor==='number'}><summary>{t('Edit input value')}</summary><ParameterControl compact parameter={{...data.parameter_control,node_id:data.id}} onEdit={data.onParameterEdit} locked={data.locked}/></details>}
    {data.runtime_calls?.length > 0 && <details className="body-call-trace"><summary>{t('MT calls · {length}', { length: data.runtime_calls.length })}</summary><ol>{data.runtime_calls.slice(0,100).map(call => <li key={call.instance_path}><strong>{call.class}</strong><code>{call.instance_path}</code><small>{call.source_path}</small></li>)}</ol></details>}
  </div>;
}

// A group's frame, drawn behind its members; its title collapses the group to one card.
function GroupFrame({ data }) {
  return <div className="graph-group-frame" style={{ width: data.width, height: data.height }}>
    <button type="button" className="graph-group-title nodrag nopan" title={'Collapse ' + data.label + ' to one card'} onClick={data.onToggle}>▾ {data.label}{data.first ? ' · ' + data.count : ''}</button>
  </div>;
}

// A collapsed group: one card standing for its members. Wires to any member arrive here.
function GroupCard({ data }) {
  return <div className="graph-group-card" role="button" tabIndex={0} aria-label={'Expand group ' + data.label} onDoubleClick={data.onToggle}
    onKeyDown={e => { if (e.key === 'Enter') data.onToggle(); }}>
    <Handle type="target" position={Position.Left} id="in:@group" className="typed-handle input-handle" isConnectable={false} />
    <header className="mt-node-head"><span className="mt-node-icon" aria-hidden="true"><Layers size={15} /></span><strong>{data.label}</strong><span className="node-type">{t('Group')}</span></header>
    <small>{data.members.join(', ')}</small>
    {data.failed > 0 && <span className="node-status failed">{t('{failed} failed', { failed: data.failed })}</span>}
    <button type="button" className="nodrag nopan" onClick={data.onToggle}>{t('▸ Expand {count}', { count: data.count })}</button>
    <Handle type="source" position={Position.Right} id="out:@group" className="typed-handle output-handle" isConnectable={false} />
  </div>;
}
const nodeTypes = { body: BodyNode, groupFrame: GroupFrame, groupCard: GroupCard };

// Per-viewer conveniences, remembered per file: which groups are collapsed, whether class-input wires are drawn.
const remembered = (key, fallback) => { try { const value = window.localStorage.getItem(key); return value === null ? fallback : JSON.parse(value); } catch { return fallback; } };
const remember = (key, value) => { try { window.localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage may be blocked; the default still works */ } };

function QuickAdd({ catalog, sourcePath, at, from, onChoose, onClose }) {
  const [query, setQuery] = useState(''), [active, setActive] = useState(0);
  const options = useMemo(() => quickAddOptions(catalog?.methods, { query, fromType: from?.type, sourcePath }), [catalog, query, from, sourcePath]);
  useEffect(() => setActive(0), [query]);
  const choose = row => row && onChoose(row);
  return <><div className="scene-context-shield" onPointerDown={onClose} />
    <div className="graph-quick-add" role="dialog" aria-label={t('Add a node')} style={{ left: at.x, top: at.y }}>
      <input autoFocus aria-label={t('Search MT methods')} placeholder={from ? t('A method that takes {type}…', { type: from.type }) : t('Search MT methods…')} value={query}
        onChange={e => setQuery(e.target.value)} onKeyDown={e => {
          if (e.key === 'Escape') onClose();
          else if (e.key === 'ArrowDown') { e.preventDefault(); setActive(i => Math.min(i + 1, options.length - 1)); }
          else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(i => Math.max(i - 1, 0)); }
          else if (e.key === 'Enter') { e.preventDefault(); choose(options[active]); }
        }} />
      {from && <small className="graph-quick-add-from">{t('Wire from {label}.{port} · {type}', { label: from.label, port: from.port, type: from.type })}</small>}
      <ol role="listbox">{options.map((row, index) => <li key={row.className} role="option" aria-selected={index === active}>
        <button type="button" className={row.needs.length ? 'needs' : ''} onMouseEnter={() => setActive(index)} onClick={() => choose(row)}
          title={row.needs.length ? 'Still needs ' + row.needs.join(', ') + ' (wire them, or set them in the source)' : row.summary}>
          <strong>{row.className.split('.').pop()}</strong><small>{row.className}{row.target ? ' · into ' + row.target : ''}</small>
          {row.needs.length > 0 && <small className="needs-note">needs {row.needs.join(', ')}</small>}
        </button></li>)}
        {!options.length && <li className="muted-copy">{t('No typed MT method')} {from ? 'takes ' + from.type : 'matches'}.</li>}</ol>
    </div></>;
}

export default function MTBodyGraph({ graph:rootGraph, onSource, source, sourcePath, onSourceEdit, onDefinition, signature, parameters = [], onParameterChange, onParameterEdit, layoutPositions = {}, onLayoutChange, selectedGeometry, locked = false,
  catalog = null, evaluation = null, preview = false, onHoverNode, beside3d = null }) {
  const container = useRef(null), flow = useRef(null);
  const [editor, setEditor] = useState(null), [expression, setExpression] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [bindings, setBindings] = useState({}), [sequence, setSequence] = useState('');
  const [insertScope,setInsertScope]=useState('geometry');
  const [implementation,setImplementation]=useState(false),[inspected,setInspected]=useState(null);
  const [toolMenu, setToolMenu] = useState(null), [classOpen, setClassOpen] = useState(false);
  const [showMiniMap, setShowMiniMap] = useState(() => remembered('mt-graph-minimap', true));
  const [regionPath,setRegionPath]=useState([]);
  const [dragPositions,setDragPositions]=useState({});
  const [placed, setPlaced] = useState({}), pendingPlace = useRef(null);   // where a quick-added node was asked for
  const [hoverId,setHoverId]=useState(null),[pinId,setPinId]=useState(null);   // the card under the pointer, or the one picked by a click: its wires light up and the rest fade
  const [menu, setMenu] = useState(null), [adding, setAdding] = useState(null);
  const [query, setQuery] = useState(''), [searchOpen, setSearchOpen] = useState(false), searchRef = useRef(null);
  const [far, setFar] = useState(false);   // zoomed out: cards show only their titles
  const [showInputWires, setShowInputWires] = useState(() => remembered('mt-graph-input-wires', false));
  const [collapsed, setCollapsed] = useState(() => new Set(remembered('mt-graph-collapsed:' + sourcePath, [])));
  useEffect(() => setCollapsed(new Set(remembered('mt-graph-collapsed:' + sourcePath, []))), [sourcePath]);
  const editable = !locked && !busy && !preview && Boolean(onSourceEdit);
  const focusId=hoverId||pinId;
  useEffect(()=>{
    const producer=bodyProducerForGeometry(rootGraph,selectedGeometry);
    if(producer){setRegionPath([]);setImplementation(false);setInspected(producer);}
  },[selectedGeometry?.id,rootGraph]);
  useEffect(()=>{setRegionPath([]);setDragPositions({});setPlaced({});},[sourcePath]);
  const rawGraph=bodyRegionGraph(rootGraph,regionPath);
  const graph=useMemo(()=>modellingProjection(rawGraph),[rawGraph]);
  const inspectedNode=graph.nodes.find(n=>n.id===inspected);
  const controlGraph=graph.basis==='MT source control flow';
  const instanceGraph = graph.basis === 'MT module instances' || controlGraph;
  const hubs = useMemo(() => new Set(graph.nodes.filter(n => n.kind === 'LanguageInputs').map(n => n.id)), [graph]);
  const groups = useMemo(() => instanceGraph ? autoGroups(graph.nodes) : [], [graph, instanceGraph]);
  const groupOf = useMemo(() => new Map(groups.flatMap(g => g.members.map(id => [id, g]))), [groups]);
  const toggleGroup = useCallback(id => setCollapsed(current => {
    const next = new Set(current); if (next.has(id)) next.delete(id); else next.add(id);
    remember('mt-graph-collapsed:' + sourcePath, [...next]);
    return next;
  }), [sourcePath]);
  const statuses = useMemo(() => {
    const modules = graph.nodes.filter(n => n.instance_symbol).map(n => ({ name: n.instance_symbol }));
    const result = moduleBuildStatus({ modules, evaluation, sourcePath, source });
    const timings = evaluation?.module_timings || {};
    const format = ms => ms >= 1000 ? (ms / 1000).toFixed(1) + ' s' : Math.round(ms) + ' ms';
    for (const [name, status] of result) if (timings[name] >= 50) result.set(name, { ...status, ms: format(timings[name]) });
    return result;
  }, [graph, evaluation, sourcePath, source]);
  // A node quick-added from the canvas lands where it was asked for, once the rebuilt graph has it.
  useEffect(() => {
    const want = pendingPlace.current;
    const node = want && graph.nodes.find(n => n.instance_symbol === want.symbol);
    if (node) { setPlaced(current => ({ ...current, [node.id]: want.position })); pendingPlace.current = null; setPinId(node.id); }
  }, [graph]);
  const [measurements,setMeasurements]=useState({});
  const arranged=useRef(false);   // the user has moved a node: keep the view where they left it
  useEffect(()=>{arranged.current=false;fitted.current='';setMeasurements({});},[graph.source_path]);
  const positions=useMemo(()=>instanceGraph?layeredLayout(graph.nodes,graph.edges,measurements,{compact:!implementation,groups,hubs:[...hubs]}):{},[graph,measurements,instanceGraph,implementation,groups,hubs]);
  const displayedPositions=useMemo(()=>bodyNodePositions(graph.nodes,positions,layoutPositions,{...placed,...dragPositions}),[graph.nodes,positions,layoutPositions,dragPositions,placed]);
  // Fit the view when the graph first has all its measurements (or a different set of nodes), not each time one node's size
  // updates: that refit the whole view on every drag.
  const measuredCount=Object.keys(measurements).length;
  const fitted = useRef('');   // fitted once per file and view: an edit that adds a node must not throw away the user's zoom
  useEffect(()=>{
    const key = graph.source_path + '|' + implementation + '|' + regionPath.length;
    if (fitted.current === key || arranged.current || measuredCount < Math.min(graph.nodes.length, 1)) return undefined;
    const frame=requestAnimationFrame(()=>{ flow.current?.fitView({padding:0.15,duration:0}); if (measuredCount >= graph.nodes.length) fitted.current = key; });
    return()=>cancelAnimationFrame(frame);
  },[measuredCount, graph.source_path, implementation, regionPath.length]);
  const openEditor = row => { setEditor(row); setExpression(row.expression); setError(''); };
  const insertStatement=()=>{
    const scope=graph.sections.includes('algorithm')?'algorithm':graph.sections.includes('expressions')?'expressions':graph.sections.includes('geometry')?'geometry':'collections';setInsertScope(scope);
    openEditor({id:'@insert',label:'new MT statement',expression:'let Integer newValue = 0;',
      edit_target:{field:'insert',scope,...(graph.region_info || {})},inserting:!graph.region_info});
  };
  const editBindings = row => { setEditor({...row, bindingEditor:true}); setBindings(['components','algorithm'].includes(row.scope)?Object.fromEntries(row.inputs.map(p=>[p.name,row.bindings[p.name] || ''])):row.bindings); setSequence(row.iteration?.sequence || ''); setError(''); };
  const applyBindings = async edit => {
    const result = await api('/api/library/module', {method:'POST', body:JSON.stringify({source_path:sourcePath, source, ...edit})});
    onSourceEdit(result.source);
  };
  const statementEditor = row => openEditor({...row,expression:source.slice(...row.source_span),edit_target:{node_id:row.edit_target?.node_id || row.source_node_id || row.id,field:'statement'}});
  // What a node offers, for its right-click menu; the first is what a double-click does.
  const actionsOf = row => [
    row.editable && { label: 'Edit formula', run: () => openEditor(row), edits: true },
    ['Module','RepeatedModule'].includes(row.kind) && { label: row.iteration ? 'Edit repeated instance bindings' : 'Edit instance bindings', run: () => editBindings(row), edits: true },
    ...Object.keys(row.regions || {}).map(branch => ({ label: branch === 'body' ? 'Open loop' : 'Open ' + branch + ' branch', run: () => setRegionPath([...regionPath, { node: row.id, branch }]) })),
    row.source_span && !row.boundary_kind && { label: 'Edit MT statement', run: () => statementEditor(row), edits: true },
    row.class_source_path && onDefinition && { label: 'Open MT definition', run: () => onDefinition(row.class_source_path) },
    row.line && { label: 'Open MT source · line ' + row.line, run: () => onSource(row.id) },
    groupOf.has(row.id) && { label: 'Collapse group ' + groupOf.get(row.id).label, run: () => toggleGroup(groupOf.get(row.id).id) },
  ].filter(Boolean).filter(action => !action.edits || editable);
  const submit = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      if (editor.bindingEditor) await applyBindings({scope:editor.scope, symbol:editor.instance_symbol, ...(editor.source_node_id ? {node_id:editor.source_node_id}:{}),bindings:['components','algorithm'].includes(editor.scope)?Object.fromEntries(Object.entries(bindings).filter(([,v])=>v.trim())):bindings, ...(editor.kind==='RepeatedModule' ? {sequence} : {})});
      else {
        const result = await api('/api/library/expression', { method:'POST', body:JSON.stringify({source_path:sourcePath, source, node_id:editor.id,...editor.edit_target,...(editor.inserting?{scope:insertScope}:{}),expression}) });
        onSourceEdit(result.source);
      }
      setEditor(null);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  // A finished wire goes to the server, which owns the rules: it answers with the source edit or the reason it was refused.
  const connect = async connection => {
    if (!editable) return;
    setBusy(true); setError('');
    try {
      const result = await api('/api/library/connect', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, region_path: regionPath, connection }) });
      onSourceEdit(result.source);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const explainRefusal = async connection => {
    try { await api('/api/library/connect', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, region_path: regionPath, connection, check_only: true }) }); }
    catch (failure) { setError(failure.message); }
  };
  const openQuickAdd = (event, from = null) => {
    if (!editable || !catalog) return;
    const box = container.current.getBoundingClientRect();
    const position = flow.current?.screenToFlowPosition({ x: event.clientX, y: event.clientY }) || { x: 0, y: 0 };
    setAdding({ at: { x: Math.min(event.clientX - box.left, box.width - 340), y: Math.min(event.clientY - box.top, box.height - 300) }, position, from });
  };
  const addNode = async row => {
    const request = adding; setAdding(null); setBusy(true); setError('');
    try {
      const result = await api('/api/library/graph/add', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, class_name: row.className, region_path: regionPath,
        ...(request.from ? { from: { node: request.from.node, port: request.from.port } } : {}) }) });
      pendingPlace.current = { symbol: result.added_symbol, position: request.position };
      onSourceEdit(result.source);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  useEffect(() => {
    let frame;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      if (arranged.current) return;
      frame = requestAnimationFrame(() => flow.current?.fitView({ padding: 0.15, duration: 0 }));
    });
    if (container.current) observer.observe(container.current);
    const canvas = container.current?.querySelector('.react-flow');
    if (canvas) observer.observe(canvas);
    return () => { observer.disconnect(); cancelAnimationFrame(frame); };
  }, []);
  // Nodes -> 3D: the card under the pointer lights up its bodies in the 3D view, as a module line in the Code view does
  // (mt-code-hover; ThreeWireframe listens). A group card lights up all of its members.
  useEffect(() => {
    const group = groups.find(g => g.id === hoverId);
    const ids = group ? group.members : hoverId ? [hoverId] : [];
    const modules = ids.map(id => graph.nodes.find(n => n.id === id)?.instance_symbol).filter(Boolean);
    window.dispatchEvent(new CustomEvent('mt-code-hover', { detail: { modules } }));
    onHoverNode?.(hoverId ? graph.nodes.find(n => n.id === hoverId) || null : null);
  }, [hoverId]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-code-hover', { detail: { modules: [] } })), []);
  // Wires from the class inputs reach almost every card. They are drawn only for the card in focus (or when asked for);
  // each port they feed says which input it reads instead.
  const visibleEdges = useMemo(() => collapseGroups(graph.edges, groups, collapsed).filter(e =>
    showInputWires || !hubs.has(e.source) || e.source === focusId || e.target === focusId), [graph, groups, collapsed, showInputWires, hubs, focusId]);
  const inputTags = useMemo(() => {
    const tags = new Map();
    if (showInputWires) return tags;
    for (const e of graph.edges) if (hubs.has(e.source)) {
      if (!tags.has(e.target)) tags.set(e.target, {});
      tags.get(e.target)[e.target_port] = e.source_port;
    }
    return tags;
  }, [graph, hubs, showInputWires]);
  const wired = useMemo(() => {   // which ports of each card have a wire: those stay visible when the card collapses
    const map = new Map(), of = id => { if (!map.has(id)) map.set(id, { in: new Set(), out: new Set() }); return map.get(id); };
    for (const edge of graph.edges) { of(edge.source).out.add(edge.source_port); if (edge.target_role !== 'iteration') of(edge.target).in.add(edge.target_port); }
    return map;
  }, [graph]);
  const hiddenMembers = useMemo(() => new Set(groups.filter(g => collapsed.has(g.id)).flatMap(g => g.members)), [groups, collapsed]);
  const sizeOf = id => measurements[id] || { width: implementation ? 230 : 215, height: implementation ? 300 : 150 };
  const frames = useMemo(() => groupFrames(groups.filter(g => !collapsed.has(g.id)), displayedPositions, measurements, hiddenMembers),
    [groups, collapsed, displayedPositions, measurements, hiddenMembers]);
  const nodes = useMemo(() => [
    ...frames.map(frame => ({ id: frame.id, type: 'groupFrame', position: { x: frame.x, y: frame.y }, draggable: false, selectable: false, connectable: false, zIndex: -1,
      data: { label: frame.label, count: frame.members.length, first: frame.first, width: frame.width, height: frame.height, onToggle: () => toggleGroup(frame.group) } })),
    ...groups.filter(g => collapsed.has(g.id)).map(group => ({ id: group.id, type: 'groupCard', position: displayedPositions[group.members[0]] || { x: 0, y: 0 },
      draggable: false, data: { label: group.label, members: group.members.map(id => graph.nodes.find(n => n.id === id)?.label || id), count: group.members.length,
        failed: group.members.filter(id => statuses.get(graph.nodes.find(n => n.id === id)?.instance_symbol)?.state === 'failed').length, onToggle: () => toggleGroup(group.id) } })),
    ...graph.nodes.filter(row => !hiddenMembers.has(row.id)).map(row => ({ id: row.id, type: 'body', position: displayedPositions[row.id], ...(measurements[row.id] ? { measured: measurements[row.id] } : {}),   // keep the measured size, or the node blinks hidden until it is measured again
    className: (focusId && focusId !== row.id ? 'node-dim' : '') + (pinId === row.id ? ' node-pinned' : ''),
    data: { ...row,connected:wired.get(row.id) || { in: new Set(), out: new Set() },compact:!implementation,onInspect:()=>setInspected(row.id), locked:!editable, onSource: () => onSource(row.id), onDefinition, onParameterChange, onParameterEdit,
      status: statuses.get(row.instance_symbol), inputTags: inputTags.get(row.id),
      onRegion:branch=>setRegionPath([...regionPath,{node:row.id,branch}]),
      outputs: row.outputs.map(port => {
        const formal = row.id === 'body:@inputs' && signature?.value_inputs?.find(p => p.name === port.name);
        const name = formal?.source?.replace(/^configuration\./,'');
        return {...port, parameter: name && parameters.find(p => p.source_symbol === name && p.editable !== false && typeof p.default_value === 'number')};
      })
    } }))], [graph, frames, groups, collapsed, hiddenMembers, displayedPositions, onSource, onSourceEdit, onDefinition, parameters, signature, editable, onParameterChange,onParameterEdit,regionPath,implementation,measurements,wired,statuses,inputTags,focusId,pinId,toggleGroup]);
  const valueOf = (nodeId, port) => graph.nodes.find(n => n.id === nodeId)?.evaluated_outputs?.[port];
  const edges = useMemo(() => visibleEdges.map((row, i) => {
    const focused = focusId && (row.source === focusId || row.target === focusId);
    const value = focused && row.source_port !== '@group' ? valueOf(row.source, row.source_port) : undefined;
    const preview = Array.isArray(value) ? collectionSummary(value) : typeof value === 'number' ? String(+value.toPrecision(4)) : typeof value === 'boolean' ? String(value) : '';
    return { id: 'body-edge:' + i, source: row.source, target: row.target, sourceHandle: 'out:' + row.source_port,
      targetHandle: row.target_role === 'iteration' ? 'iteration:sequence' : 'in:' + row.target_port,
      className: (row.scripted ? 'recipe-script-edge' : isValueType(graph.nodes.find(n => n.id === row.source)?.outputs.find(p => p.name === row.source_port)?.type) ? 'recipe-value-edge' : 'recipe-input-edge')
        + (focusId ? (focused ? ' edge-focus' : ' edge-dim') : '') + (hubs.has(row.source) || String(row.target).startsWith('body:@') ? ' edge-boundary' : '') + (row.grouped ? ' edge-grouped' : ''),
      ...(row.scripted ? {label:'script: '+row.script_chain.join(' → '),style:{strokeDasharray:'5 4'},labelStyle:{fontSize:10},ariaLabel:'Script dependency through '+row.script_chain.join(', ')}
        : preview ? { label: preview, labelStyle: { fontSize: 10 }, labelBgPadding: [4, 2], className: 'edge-value-label' } : {}),
      markerEnd: { type: MarkerType.ArrowClosed } };
  }), [visibleEdges, graph, focusId, hubs]);
  const results = useMemo(() => searchNodes(graph.nodes, query), [graph, query]);
  const jumpTo = row => {
    const group = groupOf.get(row.id);
    if (group && collapsed.has(group.id)) toggleGroup(group.id);
    const at = displayedPositions[row.id], size = sizeOf(row.id);
    if (at) flow.current?.setCenter(at.x + size.width / 2, at.y + size.height / 2, { zoom: Math.max(flow.current.getZoom(), 0.9), duration: 300 });
    arranged.current = true;
    setPinId(row.id); setSearchOpen(false); setQuery('');
  };
  const keys = event => {
    if (editableTarget(event.target)) return;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'f') { event.preventDefault(); setSearchOpen(true); requestAnimationFrame(() => searchRef.current?.focus()); }
    else if (event.key === 'Tab' && !event.ctrlKey && !event.altKey && editable && catalog) {
      event.preventDefault();
      const box = container.current.getBoundingClientRect();
      openQuickAdd({ clientX: box.left + box.width / 2 - 160, clientY: box.top + box.height / 3 });
    }
  };
  return <section ref={container} tabIndex={-1} onKeyDown={keys} className={'mt-body-graph' + (instanceGraph ? ' mt-instance-graph' : '') + (focusId ? ' has-focus' : '') + (far ? ' graph-far' : '') + (preview ? ' graph-preview' : '')} aria-label={t('MT body graph')}>
    <div className="graph-toolbar" role="toolbar" aria-label={t('Node graph')}>
      <div className="graph-segment" role="group" aria-label={t('Detail')}>
        <button type="button" aria-pressed={!implementation} title={t('Typed operations and formulas: what the method does')} onClick={()=>{setImplementation(false);setInspected(null);setMeasurements({});}}>{t('Modelling')}</button>
        <button type="button" aria-pressed={implementation} title={t('Every expression, list update, loop and branch: how it is computed')} onClick={()=>{setImplementation(true);setInspected(null);setMeasurements({});}}>{t('Implementation')}</button>
      </div>
      {regionPath.length>0 && <nav className="graph-crumbs" aria-label={t('MT loop navigation')}><button type="button" onClick={()=>setRegionPath([])}>{t('Method')}</button>
        {regionPath.map((step, index) => <React.Fragment key={index}><span aria-hidden="true">›</span><button type="button" disabled={index === regionPath.length - 1} onClick={() => setRegionPath(regionPath.slice(0, index + 1))}>{step.branch === 'body' ? 'loop' : step.branch}</button></React.Fragment>)}</nav>}
      {instanceGraph && <div className="graph-search">
        <Search size={13} aria-hidden="true" />
        <input ref={searchRef} aria-label={t('Find a node')} placeholder={t('Find (Ctrl+F)')} value={query} onFocus={() => setSearchOpen(true)} onBlur={() => setSearchOpen(false)} onChange={e => { setQuery(e.target.value); setSearchOpen(true); }}
          onKeyDown={e => { if (e.key === 'Enter' && results[0]) jumpTo(results[0]); if (e.key === 'Escape') { setQuery(''); e.currentTarget.blur(); } }} />
        {searchOpen && results.length > 0 && <ol className="graph-search-results">{results.map(row => <li key={row.id}><button type="button" onMouseDown={e => e.preventDefault()} onClick={() => jumpTo(row)}>
          <strong>{row.label}</strong><small>{row.class_name || kindPill(row)}</small></button></li>)}</ol>}
      </div>}
      {(catalog || controlGraph) && <div className="graph-menu-host">
        <button type="button" className="graph-primary" aria-haspopup="menu" aria-expanded={toolMenu === 'add'} disabled={!editable} onClick={() => setToolMenu(m => m === 'add' ? null : 'add')}><Plus size={14} aria-hidden="true" />{t('Add')}</button>
        {toolMenu === 'add' && <div className="graph-menu" role="menu" onKeyDown={e => { if (e.key === 'Escape') setToolMenu(null); }}>
          {catalog && <button role="menuitem" title={t('An MT method from the library. Also: drop a wire on empty canvas, double-click it, or press Tab.')} autoFocus onClick={() => { setToolMenu(null); const box = container.current.getBoundingClientRect(); openQuickAdd({ clientX: box.left + box.width / 2 - 160, clientY: box.top + 80 }); }}>
            <span className="graph-check" /><strong>{t('Node…')}</strong></button>}
          {controlGraph && <button role="menuitem" disabled={graph.region_info?.can_insert === false} onClick={() => { setToolMenu(null); insertStatement(); }}>
            <span className="graph-check" /><strong>{t('MT statement…')}</strong><small>{t('A formula, loop or condition, typed as MT.')}</small></button>}
        </div>}
      </div>}
      <div className="graph-menu-host">
        <button type="button" aria-haspopup="menu" aria-expanded={toolMenu === 'view'} onClick={() => setToolMenu(m => m === 'view' ? null : 'view')}>{t('View')}<ChevronDown size={13} aria-hidden="true" /></button>
        {toolMenu === 'view' && <div className="graph-menu" role="menu" onKeyDown={e => { if (e.key === 'Escape') setToolMenu(null); }}>
          {instanceGraph && <button role="menuitemcheckbox" title={t('Draw every wire from the class inputs. Off: each port names its input, and hovering a card shows its wires.')} aria-checked={showInputWires} autoFocus onClick={() => setShowInputWires(value => { remember('mt-graph-input-wires', !value); return !value; })}>
            <Check size={14} className="graph-check" aria-hidden="true" /><strong>{t('Input wires')}</strong></button>}
          {beside3d && <button role="menuitemcheckbox" title={t('The model next to the graph; hovering a card lights up what it builds.')} aria-checked={beside3d.on} onClick={() => { setToolMenu(null); beside3d.toggle(); }}>
            <Check size={14} className="graph-check" aria-hidden="true" /><strong>{t('3D beside')}</strong></button>}
          <button role="menuitemcheckbox" aria-checked={showMiniMap} onClick={() => setShowMiniMap(value => { remember('mt-graph-minimap', !value); return !value; })}>
            <Check size={14} className="graph-check" aria-hidden="true" /><strong>{t('Overview map')}</strong></button>
          {groups.length > 0 && <button role="menuitem" onClick={() => { setToolMenu(null); const next = collapsed.size ? new Set() : new Set(groups.map(g => g.id)); setCollapsed(next); remember('mt-graph-collapsed:' + sourcePath, [...next]); }}>
            <span className="graph-check" /><strong>{collapsed.size ? t('Expand all groups') : t('Collapse all groups')}</strong></button>}
          {instanceGraph && onLayoutChange && <button role="menuitem" title={t('Lay out by dependency, groups together, and keep it as the file\'s arrangement')} disabled={!editable} onClick={() => { setToolMenu(null); onLayoutChange(Object.fromEntries(graph.nodes.filter(n => positions[n.id]).map(n => [n.id, positions[n.id]]))); setPlaced({}); arranged.current = false; fitted.current = ''; }}>
            <span className="graph-check" /><strong>{t('Arrange')}</strong></button>}
          <button role="menuitem" onClick={() => { setToolMenu(null); flow.current?.fitView({ padding: 0.15, duration: 200 }); }}><span className="graph-check" /><strong>{t('Fit to window')}</strong></button>
        </div>}
      </div>
      <span className="graph-status" role="status">{preview ? t('Building · values and editing arrive when the build finishes') : locked ? t('Updating · showing last valid results') : ''}</span>
      <div className="graph-menu-host graph-help-host">
        <button type="button" className="icon-button" aria-label={t('How the node graph works')} aria-expanded={toolMenu === 'help'} onClick={() => setToolMenu(m => m === 'help' ? null : 'help')}><HelpCircle size={15} aria-hidden="true" /></button>
        {toolMenu === 'help' && <div className="graph-menu graph-help" role="dialog" aria-label={t('Node graph help')} onKeyDown={e => { if (e.key === 'Escape') setToolMenu(null); }}>
          <p><strong>{implementation ? t('Implementation') : t('Modelling')}</strong> · {!implementation ? t('typed operations and formulas.') : controlGraph ? t('expressions, ordered list updates and control flow; open a loop or branch to see its body.') : t('every expression and instance binding.')}</p>
          <ul><li>{t('Click a card to inspect it; right-click for its actions; double-click does the first one.')}</li>
            <li>{t('Drag from an output to an input to wire them. A wire that does not fit says why.')}</li>
            <li>{t('Drop a wire on empty canvas, double-click the canvas, or press Tab to add a node.')}</li>
            <li>{t('Ctrl+F finds a node. Zoomed far out, cards show their names only.')}</li>
            <li>{t('The graph is the MT source: every change here is an edit to the draft. The Source tab shows the text.')}</li></ul>
        </div>}
      </div>
    </div>
    {toolMenu && <div className="graph-menu-shield" onPointerDown={() => setToolMenu(null)} />}
    {error && !editor && <p role="alert" className="body-graph-error">{error}<button type="button" className="icon-button" aria-label={t('Dismiss')} onClick={() => setError('')}>×</button></p>}
    {!inspectedNode && instanceGraph && (graph.contract || graph.implementations?.length > 0) && <aside className={'mt-modelling-inspector graph-class-panel' + (classOpen ? ' open' : '')} aria-label={t('This class')}>
      <button type="button" className="graph-class-toggle" aria-expanded={classOpen} onClick={() => setClassOpen(value => !value)}>
        {classOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}<strong>{t('Class')}</strong>
        <small>{graph.contract ? t('{length} inputs · {length2} outputs', { length: graph.contract.inputs.length, length2: graph.contract.outputs.length }) : ''}{graph.implementations?.length ? ` · ${graph.implementations.length} scripted` : ''}</small></button>
      {classOpen && graph.contract && <section className="body-class-contract"><h4>{t('Signature · declared in outputs')}</h4>
        <div className="body-contract-inputs">{graph.contract.inputs.map(port => <label key={port.name}><span>{port.name} · {port.type}</span><code>{port.source ? wordOf(port.source) : t('caller supplied')}</code></label>)}</div>
        {graph.contract.outputs.map(port => <div className="body-contract-output" key={port.name}><span>{port.name} · {port.type}</span><code>{wordOf(port.source_namespace)}.{port.source}</code>
          {graph.contract.evaluated_outputs?.[port.name] !== undefined && <details className="body-result"><summary>{t('Class result {name}', { name: port.name })}</summary><pre>{JSON.stringify(graph.contract.evaluated_outputs[port.name],null,2)}</pre></details>}
        </div>)}</section>}
      {classOpen && graph.implementations?.length > 0 && <section className="body-implementation"><h4>{t('Scripted expressions · {length}', { length: graph.implementations.length })}</h4><p>{t('Dashed wires run through this code.')} <InfoTip about={t('scripted expressions')}>{t('These are MT source expressions, not component instances. Their wires are labelled script.')}</InfoTip></p>{graph.implementations.map(row => <div key={row.id}><pre>{row.source_text || (row.edit_target?.field==='binding' ? row.expression : row.source_span ? source?.slice(...row.source_span) : row.expression)}</pre>{row.readonly ? <button type="button" onClick={()=>onSource(row.id)}>{t('Open script in MT source')}</button> : <button type="button" disabled={!editable} onClick={() => openEditor({...row,label:row.symbol})}>{t('Edit {symbol}', { symbol: row.symbol })}</button>}</div>)}</section>}
    </aside>}
    {inspectedNode && <aside className="mt-modelling-inspector" aria-label={t('Selected MT operation')}>
      <button type="button" className="mt-inspector-close" aria-label={t('Close operation inspector')} onClick={()=>setInspected(null)}>×</button>
      <strong>{inspectedNode.label}</strong><code>{inspectedNode.class_name || (inspectedNode.source_section && wordOf(inspectedNode.source_section)) || (inspectedNode.boundary_kind==='scope_updates'?'Loop/branch boundary':'MT '+inspectedNode.kind)}</code>
      {statuses.get(inspectedNode.instance_symbol)?.title && <p className={'inspector-status ' + statuses.get(inspectedNode.instance_symbol).state}>{statuses.get(inspectedNode.instance_symbol).title}</p>}
      {inspectedNode.source_description && <p>{inspectedNode.source_description}</p>}
      {inspectedNode.expression && <MtCode wrap text={inspectedNode.expression} />}
      {inspectedNode.inputs.map(p=><div key={p.name}><strong>{p.label || p.name}</strong><small>{p.type}</small><code>{inspectedNode.bindings?.[p.name]}</code>
        {p.declaration && <><MtCode wrap text={p.declaration} /><button type="button" onClick={()=>onSource(p.declaration_source_id)}>{t('Open declaration · {name} · line {declaration_line}', { name: p.name, declaration_line: p.declaration_line })}</button></>}
        {p.binding_source_id && <button type="button" onClick={()=>onSource(p.binding_source_id)}>{t('Open connection · {name} · line {binding_line}', { name: p.name, binding_line: p.binding_line })}</button>}
      </div>)}
      {inspectedNode.outputs.map(p=><div key={p.name}><strong>{p.name}</strong><small>{p.type}</small>
        {Array.isArray(inspectedNode.evaluated_outputs?.[p.name]) && <><small>{collectionSummary(inspectedNode.evaluated_outputs[p.name])}</small><details><summary>{t('Inspect ordered values')}</summary><pre>{JSON.stringify(inspectedNode.evaluated_outputs[p.name],null,2)}</pre></details></>}
        {p.declaration && <><MtCode wrap text={p.declaration} /><button type="button" onClick={()=>onSource(p.declaration_source_id)}>{t('Open declaration · {name} · line {declaration_line}', { name: p.name, declaration_line: p.declaration_line })}</button></>}
      </div>)}
      {actionsOf(inspectedNode).map(action => <button type="button" key={action.label} onClick={action.run}>{action.label}</button>)}
      {inspectedNode.runtime_calls?.length>0 && <details><summary>{t('MT call trace ·')} {inspectedNode.runtime_calls.length} calls <InfoTip about={t('the call trace')}>{t('The calls behind this result. Calls reused because their inputs and MT definitions did not change are listed too.')}</InfoTip></summary><pre>{JSON.stringify(inspectedNode.runtime_calls.map(c=>({class:c.class,instance_path:c.instance_path})),null,2)}</pre></details>}
      {inspectedNode.parameter_control && <ParameterControl parameter={{...inspectedNode.parameter_control,node_id:inspectedNode.id}} onEdit={onParameterEdit} locked={!editable}/>}
    </aside>}
    <div className="graph-canvas" onDoubleClick={event => { if (event.target.classList?.contains('react-flow__pane')) openQuickAdd(event); }}><ReactFlowProvider><ReactFlow defaultEdgeOptions={EDGE_DEFAULTS} nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView minZoom={0.04} maxZoom={2} zoomOnDoubleClick={false}
      onMoveEnd={event => { if (event) arranged.current = true; }}
      onMove={(_event, viewport) => { const next = viewport.zoom < 0.45; setFar(current => current === next ? current : next); }}
      onNodesChange={changes=>{
        const moved=Object.fromEntries(changes.filter(c=>c.type==='position'&&c.position&&c.dragging===true&&!String(c.id).startsWith('group:')).map(c=>[c.id,c.position]));
        if(Object.keys(moved).length)setDragPositions(current=>({...current,...moved}));
        const sizes=changes.filter(c=>c.type==='dimensions'&&c.dimensions&&!String(c.id).startsWith('group:'));if(sizes.length)setMeasurements(current=>{
        const changed=sizes.filter(c=>current[c.id]?.width!==c.dimensions.width || current[c.id]?.height!==c.dimensions.height);
        return changed.length?{...current,...Object.fromEntries(changed.map(c=>[c.id,c.dimensions]))}:current;
      });}}
      onInit={instance => { flow.current = instance; }}
      onNodeMouseEnter={(_event,node)=>{ if (node.type !== 'groupFrame') setHoverId(node.id); }} onNodeMouseLeave={()=>setHoverId(null)}
      onNodeClick={(_event,node)=>{ if (node.type === 'body') setPinId(current=>current===node.id?null:node.id); }} onPaneClick={()=>{setPinId(null);setMenu(null);}}
      onNodeDoubleClick={(_event, node) => { const row = graph.nodes.find(n => n.id === node.id); const action = row && actionsOf(row)[0]; if (action) action.run(); }}
      onNodeContextMenu={(event, node) => { const row = graph.nodes.find(n => n.id === node.id); if (!row) return; event.preventDefault(); setMenu({ x: event.clientX, y: event.clientY, row }); }}
      nodesDraggable={!locked && !busy && Boolean(onLayoutChange)} nodesConnectable={instanceGraph && editable} deleteKeyCode={null}
      onNodeDragStop={(_event,node,draggedNodes)=>{
        arranged.current=true;
        onLayoutChange?.(movedBodyPositions(node,(draggedNodes || []).filter(n => n.type === 'body')));
        setDragPositions({});
      }}
      isValidConnection={connection => wireTypesFit(graph, connection)}
      onConnect={connect}
      onConnectEnd={(event, state) => {
        if (!editable || state.isValid || !state.fromNode) return;
        const fromPort = String(state.fromHandle?.id || '');
        if (!state.toNode && state.fromHandle?.type === 'source' && fromPort.startsWith('out:')) {
          const node = graph.nodes.find(n => n.id === state.fromNode.id), port = node?.outputs.find(p => 'out:' + p.name === fromPort);
          const point = 'changedTouches' in event ? event.changedTouches[0] : event;
          if (port) openQuickAdd(point, { node: node.id, port: port.name, type: port.type, label: node.label });
        } else if (state.toNode && state.toHandle) {
          explainRefusal({ source: state.fromNode.id, sourceHandle: state.fromHandle.id, target: state.toNode.id, targetHandle: state.toHandle.id });
        }
      }}>
      <Background gap={20} /><Controls showInteractive={false} />
      {showMiniMap && <MiniMap position="bottom-right" pannable zoomable ariaLabel={t('Graph overview')} nodeStrokeWidth={2}
        nodeColor={node => node.type === 'groupFrame' ? 'transparent' : node.data?.status?.state === 'failed' ? 'var(--sc-danger-ink, #c0392b)' : node.type === 'groupCard' ? 'var(--sc-folder)' : node.data?.kind === 'Module' ? 'var(--sc-accent)' : 'var(--sc-dim)'} />}
    </ReactFlow></ReactFlowProvider></div>
    {menu && <><div className="scene-context-shield" onPointerDown={() => setMenu(null)} onContextMenu={e => { e.preventDefault(); setMenu(null); }} />
      <div className="scene-context-menu" role="menu" onKeyDown={e => { if (e.key === 'Escape') setMenu(null); }} style={{ left: Math.min(menu.x, window.innerWidth - 230), top: Math.min(menu.y, window.innerHeight - 260) }}>
        {actionsOf(menu.row).map((action, index) => <button key={action.label} role="menuitem" autoFocus={index === 0} onClick={() => { setMenu(null); action.run(); }}>{action.label}</button>)}
        {!actionsOf(menu.row).length && <button role="menuitem" disabled>{t('No actions')}{editable ? '' : ' while updating'}</button>}
      </div></>}
    {adding && <QuickAdd catalog={catalog} sourcePath={sourcePath} at={adding.at} from={adding.from} onChoose={addNode} onClose={() => setAdding(null)} />}
    {editor && <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal body-expression-editor" role="dialog" aria-modal="true" aria-label={(editor.bindingEditor ? 'Edit MT bindings ' : 'Edit MT expression ') + editor.label} onSubmit={submit}>
      <div className="modal-heading"><h2>{editor.bindingEditor ? t('Instance bindings') : t('Edit expression')} · {editor.label}</h2></div>
      {editor.edit_target?.field==='insert' && <div className="modal-body">
        {editor.inserting && <label>{t('MT section')}<select aria-label={t('New statement section')} value={insertScope} onChange={e=>setInsertScope(e.target.value)}>{graph.sections.map(s=><option key={s} value={s}>{wordOf(s)}</option>)}</select></label>}
        <p>{t('One MT statement.')} <InfoTip about={t('the statement')}>{t('It goes at the end of this section or expanded body. Rename new symbols as needed. It is checked before the draft changes.')}{graph.execution_mode==='Dataflow' && ' The top level of a Dataflow class takes MT calls, formulas and checks. Put loops and conditions in an MT class you call.'}</InfoTip></p>
        
        {graph.execution_mode!=='Dataflow' && <><button type="button" onClick={()=>setExpression('for each item in [] {\n  // Add MT declarations and ordered appends here.\n}')}>{t('Loop template')}</button>
        <button type="button" onClick={()=>setExpression('if true {\n  // Selected branch.\n} else {\n  // Alternative branch.\n}')}>{t('Condition template')}</button></>}
        <button type="button" onClick={()=>{if(graph.sections.includes('algorithm'))setExpression('module Collections.Logic.Not negated;\nnegated.value = false;');else if(graph.sections.includes('components')){setInsertScope('components');setExpression('module Geometry.Curves.LineAlongX extraBaseline;');}else setExpression('module Collections.Logic.Not negated {\n  value = false;\n};');}}>{t('MT call template')}</button>
      </div>}
      <div className="modal-body">{editor.bindingEditor && ['components','algorithm'].includes(editor.scope) && <p>{t('Inputs')} <InfoTip about={t('the inputs')}>{t('Leave an optional input blank to use its default. A required input must have a value.')}</InfoTip></p>}{editor.kind==='RepeatedModule' && <label>{t('Ordered sequence · each item is')} {editor.iteration.variable}<MtTextArea aria-label={t('MT iteration sequence')} value={sequence} onChange={e => setSequence(e.target.value)} spellCheck={false} required /></label>}{editor.bindingEditor ? Object.entries(bindings).map(([port,value]) => <label key={port}>{port}<MtTextArea aria-label={'MT binding ' + port} value={value} onChange={e => setBindings({...bindings,[port]:e.target.value})} spellCheck={false} required={!['components','algorithm'].includes(editor.scope)} /></label>) : <MtTextArea aria-label={t('MT expression')} value={expression} onChange={e => setExpression(e.target.value)} spellCheck={false} required />}{error && <p role="alert">{error}</p>}</div>
      <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={() => setEditor(null)}>{t('Cancel')}</button><button className="button primary" type="submit" disabled={busy}>{editor.bindingEditor ? t('Apply bindings to MT draft') : t('Apply expression to MT draft')}</button></div>
    </form></div>}
  </section>;
}

function editableTarget(target) {
  const tag = target?.tagName?.toLowerCase();
  return target?.isContentEditable || ['input', 'textarea', 'select'].includes(tag);
}

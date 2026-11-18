import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ReactFlow, ReactFlowProvider, Handle, Position, Controls, Background, MarkerType, useUpdateNodeInternals } from '@xyflow/react';
import { isValueType } from './componentPorts.js';
import { api } from './model.js';
import { MT_METHOD_DRAG } from './LibraryPanel.jsx';
import { moduleConnectionEdit, layoutBodyInstances, bodyRegionGraph, modellingProjection, modellingConnections, implementationConnections, connectionBindings, connectionIsMuted, readableFormula, visibleBinding, bodyNodePositions, movedBodyPositions, bodyProducerForGeometry, bodyGraphDeletion, bodyViewPositions, bodyStoredPositions } from './mtInstanceGraph.js';
import { ParameterControl } from './TypedConfiguration.jsx';
import { collectionSummary, shortType } from './collectionShape.js';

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

function BodyNode({ id, data }) {
  const updateNodeInternals = useUpdateNodeInternals();
  useEffect(() => {
    updateNodeInternals(id);
  }, [id, data.compact, data.hasIncomingBundle, data.hasOutgoingBundle, updateNodeInternals]);
  const directive=['Extends','Redeclare'].includes(data.kind);
  if(data.compact) return <div className="mt-modelling-node" data-scope={data.kind==='Module'?(data.class_name.startsWith('Collections.')?'collections':data.class_name.startsWith('Geometry.')?'geometry':data.scope):'language'} data-body-kind={data.kind}>
    <button type="button" className="mt-modelling-title" aria-label={'Inspect '+data.label} onClick={data.onInspect}>
      <span className="mt-modelling-kind">{data.kind==='Module' ? data.class_name.split('.').pop() : data.kind==='Expression'?'Formula':data.kind==='LanguageInputs'?'Inputs':data.kind==='LanguageOutputs'?'Outputs':data.kind}</span>
      <strong>{data.label}</strong>
    </button>
    {data.hasIncomingBundle && <Handle type="target" position={Position.Left} id="overview:in" className="mt-overview-handle" isConnectable={false}/>}
    {data.hasOutgoingBundle && <Handle type="source" position={Position.Right} id="overview:out" className="mt-overview-handle" isConnectable={false}/>}
    {data.kind==='Expression' && <code className="mt-modelling-formula">{readableFormula(data.expression)}</code>}
    {directive && <code className="mt-modelling-formula">{data.source_text}</code>}
    {data.inputs.length + data.outputs.length > 0 && <details key={data.modelPath} open={Boolean(data.portsOpen)} className="mt-modelling-ports nodrag nopan" onToggle={event=>{data.onPortsToggle(event.currentTarget.open);updateNodeInternals(id);}}>
      <summary>Ports ({data.inputs.length + data.outputs.length})</summary>
      {data.inputs.map(port=><div className="node-port-row" key={'in:'+port.name} title={port.type+(data.bindings?.[port.name]?' · '+data.bindings[port.name]:'')}>
      {!port.static && <Handle type="target" position={Position.Left} id={'in:'+port.name} className={'typed-handle '+(isValueType(port.type)?'value-input-handle':'input-handle')}/>}
      <span>{readableFormula(port.label || port.name)}</span><small>{shortType(port.type)}</small>
      {(port.inline_formula || data.bindings?.[port.name] && visibleBinding(data.bindings[port.name])) && <code className="mt-modelling-binding">{port.script_source_id && 'Script: '}{readableFormula(port.inline_formula || data.bindings[port.name])}</code>}
      {port.source_ref && <code className="mt-modelling-binding">{port.source_ref}</code>}
    </div>)}
      {data.outputs.map(port=>{const value=data.evaluated_outputs?.[port.name];return <div className="node-port-row output-port-row" key={'out:'+port.name} title={port.type}>
      <span>{readableFormula(port.label || (data.kind==='Expression'&&port.name==='value'?data.label:port.name))}</span>
      <small>{shortType(port.type)}{Array.isArray(value)?' · '+collectionSummary(value):''}</small>
      <Handle type="source" position={Position.Right} id={'out:'+port.name} className="typed-handle output-handle" isConnectable={data.kind!=='RepeatedModule'}/>
      </div>;})}
    </details>}
    {data.regions && <div className="mt-modelling-regions">{Object.keys(data.regions).map(branch=><button type="button" className="nodrag nopan" key={branch} onClick={e=>{e.stopPropagation();data.onRegion(branch);}}>Open {branch}</button>)}</div>}
  </div>;
  return <div className="recipe-node constructed mt-body-node" data-body-kind={data.kind}>
    <div className="node-type">{data.kind === 'RepeatedModule' ? 'Repeated MT module' : ['Loop','Conditional','Expression','Append','LanguageInputs','LanguageOutputs'].includes(data.kind) ? 'MT language · '+data.kind : data.kind}</div><div className="node-label">{data.label}</div>
    {directive ? <code className="mt-modelling-formula">{data.source_text}</code> : data.class_name && <><div className="body-class-name">{data.class_name}</div><small>{data.scope}.{data.instance_symbol}</small></>}
    {data.source_order && <small className="body-source-order">Source step {data.source_order}</small>}
    {data.iteration && <div className="body-iteration-control">{data.kind==='RepeatedModule'&&<Handle type="target" position={Position.Left} id="iteration:sequence" className="typed-handle value-input-handle" />}<strong>Ordered repetition · {data.iteration.sequence_type}</strong><code>{data.iteration.sequence}</code><small>Each {data.iteration.item_type} is bound as {data.iteration.variable}.</small></div>}
    {data.execution && <small className="body-execution">{!data.execution.observed ? 'Execution unresolved or branch not reached' : data.kind==='Loop' ? `${data.execution.iterations} observed iterations` : `Then: ${data.execution.then} · Else: ${data.execution.else}`} · bounded trace</small>}
    {data.inputs.map(port => <div className="node-port-row" key={'in:' + port.name}>
      {!port.static && <Handle className={'typed-handle ' + (isValueType(port.type) ? 'value-input-handle' : 'input-handle')} type="target" position={Position.Left} id={'in:' + port.name} />}
      <span>{port.label || port.name}{(data.bindings?.[port.name] || port.inline_formula || port.source_ref) && <code className="body-binding-expression">{data.bindings?.[port.name] || port.source_ref || port.inline_formula}</code>}</span><small>{port.type}{port.static ? ' · static' : ''}{port.scope ? ' · ' + port.scope : ''}</small>
    </div>)}
    {data.outputs.map(port => <div className="node-port-row output-port-row" key={'out:' + port.name}>
      <span>{port.label || port.name}</span><small>{port.type}{port.scope ? ' · ' + port.scope : ''}</small>
      {port.parameter && <ParameterValue name={port.name} parameter={port.parameter} onChange={data.onParameterChange} locked={data.locked} />}
      <Handle className="typed-handle output-handle" type="source" position={Position.Right} id={'out:' + port.name} isConnectable={data.kind !== 'RepeatedModule'} />
    </div>)}
    {data.editable && <pre className="body-expression-preview">{data.expression}</pre>}
    {data.result !== undefined && <details className="body-result nodrag nopan"><summary>{Array.isArray(data.result) ? `${data.result.length} values` : 'Evaluated value'}{data.locked ? ' · last valid' : ''}</summary><pre>{JSON.stringify(Array.isArray(data.result) ? data.result.slice(0,100) : data.result, null, 2)}</pre>{Array.isArray(data.result) && data.result.length > 100 && <small>Showing the first 100 values.</small>}</details>}
    {data.evaluated_outputs && Object.entries(data.evaluated_outputs).map(([name,value]) => <details key={name} className="body-result nodrag nopan"><summary>{name} · {Array.isArray(value) ? `${value.length} values` : 'Evaluated value'}</summary><pre>{JSON.stringify(Array.isArray(value) ? value.slice(0,100) : value,null,2)}</pre></details>)}
    {data.runtime_calls?.length > 0 && <details className="body-call-trace"><summary>MT calls · {data.runtime_calls.length}</summary><ol>{data.runtime_calls.slice(0,100).map(call => <li key={call.instance_path}><strong>{call.class}{typeof call.inputs?.instanceName === 'string' && ' · ' + call.inputs.instanceName}</strong><code>{call.instance_path}</code><small>{call.source_path}</small></li>)}</ol></details>}
  </div>;
}
const nodeTypes = { body: BodyNode };

export default function MTBodyGraph({ graph:rootGraph, onDraft, onDeleteReady, onSelectionChange, onSource, source, sourcePath, onSourceEdit, onDefinition, signature, parameters = [], onParameterChange, onParameterEdit, layoutPositions = {}, onLayoutChange, selectedGeometry, diagramState={}, onDiagramChange, surface='docked', locked = false }) {
  const container = useRef(null), flow = useRef(null);
  const [editor, setEditor] = useState(null), [expression, setExpression] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [bindings, setBindings] = useState({}), [sequence, setSequence] = useState('');
  const [implementation,setImplementation]=useState(Boolean(diagramState.implementation)),[inspected,setInspected]=useState(null);
  const [regionPath,setRegionPath]=useState(diagramState.regionPath||[]);
  const [dragPositions,setDragPositions]=useState({});
  const [selection,setSelection]=useState({nodes:[],edges:[]});
  const selectionRef=useRef(selection);
  const selectionKey=useRef('');
  const selectionCallback=useRef(onSelectionChange);
  selectionCallback.current=onSelectionChange;
  // Accept controlled selection changes immediately. A passive Flow selection
  // listener can otherwise feed stale IDs back while a node is being dragged.
  const handleSelectionChange=useCallback(value=>{
    const key=JSON.stringify([value.nodes.map(node=>node.id),value.edges.map(edge=>edge.id)]);
    if(key===selectionKey.current)return;
    selectionKey.current=key;
    selectionRef.current=value;
    setSelection(value);
    selectionCallback.current?.(value);
  },[]);
  const dragging=useRef(false);
  useEffect(()=>{if(!dragging.current)setDragPositions({});},[layoutPositions]);
  useEffect(()=>{
    const producer=bodyProducerForGeometry(rootGraph,selectedGeometry);
    if(producer){setRegionPath([]);setImplementation(false);setInspected(producer);}
  },[selectedGeometry?.id]);
  useEffect(()=>{setDragPositions({});},[sourcePath]);
  useEffect(()=>{onDiagramChange?.({implementation,regionPath});},[implementation,regionPath,onDiagramChange]);
  const rawGraph=bodyRegionGraph(rootGraph,regionPath);
  const graph=useMemo(()=>modellingProjection(rawGraph),[rawGraph]);
  const bundles = useMemo(() => implementation ? [] : modellingConnections(graph.edges), [graph.edges, implementation]);
  const detailedConnections=useMemo(()=>implementationConnections(graph.edges),[graph.edges]);
  const incomingBundles = useMemo(() => new Set(bundles.map(bundle => bundle.target)), [bundles]);
  const outgoingBundles = useMemo(() => new Set(bundles.map(bundle => bundle.source)), [bundles]);
  const inspectedNode=graph.nodes.find(n=>n.id===inspected);
  const controlGraph=graph.basis==='MT source control flow';
  const instanceGraph = graph.basis === 'MT module instances' || controlGraph;
  const layoutScope=sourcePath+JSON.stringify(regionPath)+implementation;
  const remembered=diagramState.layouts?.[layoutScope];
  const [measurementState,setMeasurements]=useState({scope:layoutScope,values:{}});
  const measurements=measurementState.scope===layoutScope?measurementState.values:{};
  const positions=useMemo(()=>instanceGraph?layoutBodyInstances(graph.nodes,measurements,!implementation):{},[graph.nodes,measurements,instanceGraph,implementation]);
  const viewLayoutPositions=useMemo(()=>bodyViewPositions(layoutPositions,implementation),[layoutPositions,implementation]);
  const retainedLayout=useRef({scope:layoutScope,positions:{}});
  if(retainedLayout.current.scope!==layoutScope)retainedLayout.current={scope:layoutScope,positions:remembered?.positions||{}};
  if(!Object.keys(retainedLayout.current.positions).length && remembered?.positions)retainedLayout.current.positions=remembered.positions;
  const displayedPositions=useMemo(()=>bodyNodePositions(graph.nodes,positions,viewLayoutPositions,dragPositions,retainedLayout.current.positions),[graph.nodes,positions,viewLayoutPositions,dragPositions,layoutScope]);
  useEffect(()=>{
    if(graph.nodes.length && graph.nodes.every(node=>measurements[node.id])){
      retainedLayout.current.positions=displayedPositions;
      onDiagramChange?.({layoutScope,positions:displayedPositions,implementation});
    }
  },[graph.nodes,measurements,displayedPositions,onDiagramChange,layoutScope,implementation]);
  const fitPending=useRef(true);
  const [flowInstance,setFlowInstance]=useState(null);
  const flowScope=useRef('');
  useEffect(()=>{fitPending.current=!remembered?.viewports?.[surface];},[layoutScope,surface]);
  useEffect(()=>{
    if(!fitPending.current || !graph.nodes.length || !graph.nodes.every(node=>measurements[node.id]))return;
    const owner=container.current?.ownerDocument.defaultView;if(!owner)return;
    const frame=owner.requestAnimationFrame(()=>{
      if(!flow.current || flowScope.current!==layoutScope)return;
      fitPending.current=false;
      flow.current.fitView({padding:.15,duration:0});
    });
    return()=>owner.cancelAnimationFrame(frame);
  },[measurements,displayedPositions,graph.nodes,flowInstance,layoutScope]);
  const openEditor = row => { setEditor(row); setExpression(row.expression); setError(''); };
  const editBindings = row => { setEditor({...row, bindingEditor:true}); setBindings(['components','algorithm'].includes(row.scope)?Object.fromEntries(row.inputs.map(p=>[p.name,row.bindings[p.name] || ''])):row.bindings); setSequence(row.iteration?.sequence || ''); setError(''); };
  const accept = result => onDraft ? onDraft({...result,layout_positions:{...layoutPositions,...result.layout_positions,...bodyStoredPositions(displayedPositions,implementation)}}) : onSourceEdit(result.source);
  const graphEdit = async change => {
    const result = await api('/api/library/graph-edit', {method:'POST', body:JSON.stringify({source_path:sourcePath,source,...change})});
    accept(result);
    return result;
  };
  const dropModule = async event => {
    if (!event.dataTransfer.types.includes(MT_METHOD_DRAG)) return;
    event.preventDefault();
    event.stopPropagation();
    if (busy || editor || implementation || locked || !onSourceEdit) return;
    const methodPath = event.dataTransfer.getData(MT_METHOD_DRAG);
    const position = flow.current?.screenToFlowPosition({x:event.clientX,y:event.clientY});
    setBusy(true);setError('');
    try {
      const result = await graphEdit({action:'insert',method_path:methodPath,...(graph.region_info || {})});
      if(position && result.inserted_node_id)onLayoutChange?.(bodyStoredPositions({[result.inserted_node_id]:position},implementation));
    } catch(failure) {setError(failure.message);}
    finally {setBusy(false);}
  };
  const applyBindings = async edit => {
    if(edit.output_port){await graphEdit({action:'connect_output',port:edit.output_port,expression:edit.expression});return;}
    const result = await api('/api/library/module', {method:'POST', body:JSON.stringify({source_path:sourcePath, source, ...edit})});
    accept(result);
  };
  const submit = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      if (editor.bindingEditor) await applyBindings({scope:editor.scope, symbol:editor.instance_symbol, ...(editor.source_node_id ? {node_id:editor.source_node_id}:{}),bindings:['components','algorithm'].includes(editor.scope)?Object.fromEntries(Object.entries(bindings).filter(([,v])=>v.trim())):bindings, ...(editor.kind==='RepeatedModule' ? {sequence} : {})});      else {
        const result = await api('/api/library/expression', { method:'POST', body:JSON.stringify({source_path:sourcePath, source, node_id:editor.id,...editor.edit_target,expression}) });
        accept(result);
      }
      setEditor(null);
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const nodes = useMemo(() => graph.nodes.map(row => ({ id: row.id, type: 'body', selected:selection.nodes.some(node=>node.id===row.id), position: displayedPositions[row.id],
    // React Flow replaces its internal node when controlled props change.
    // Keep measured dimensions so dragging does not hide the node until resize.
    measured: measurements[row.id],
    data: { ...row,compact:!implementation,modelPath:sourcePath,hasIncomingBundle:incomingBundles.has(row.id),hasOutgoingBundle:outgoingBundles.has(row.id),onInspect:()=>setInspected(row.id), locked:implementation || locked || busy || !onSourceEdit, onSource: () => row.source_file && row.source_file !== sourcePath ? onDefinition?.(row.source_file) : onSource(row.id), onEdit:() => openEditor(row), onBindings:() => editBindings(row), onDefinition, onParameterChange, onParameterEdit,
      portsOpen:remembered?.expandedPorts?.[row.id],
      onPortsToggle:open=>onDiagramChange?.({layoutScope,expandedPort:{id:row.id,open}}),
      onRegion:branch=>setRegionPath([...regionPath,{node:row.id,branch}]),
      onStatement:()=>openEditor({...row,expression:source.slice(...row.source_span),edit_target:{node_id:row.edit_target?.node_id || row.source_node_id || row.id,field:'statement'}}),
      outputs: row.outputs.map(port => {
        const formal = row.id === 'body:@inputs' && signature?.value_inputs?.find(p => p.name === port.name);
        const name = formal?.source?.replace(/^configuration\./,'');
        return {...port, parameter: name && parameters.find(p => p.source_symbol === name && p.editable !== false && typeof p.default_value === 'number')};
      })
    } })), [graph, displayedPositions, measurements, onSource, onSourceEdit, onDefinition, parameters, signature, locked, busy, onParameterChange,onParameterEdit,regionPath,source,sourcePath,implementation,incomingBundles,outgoingBundles,selection.nodes,remembered?.expandedPorts,onDiagramChange,layoutScope]);
  const edges = useMemo(() => (implementation ? detailedConnections.map(row => ({ id:row.id,source:row.source,
    selected:selection.edges.some(edge=>edge.id===row.id),data:{connections:row.connections,scripted:row.scripted},
    target:row.target,sourceHandle:'out:'+row.source_port,
    targetHandle:row.target_role==='iteration'?'iteration:sequence':'in:'+row.target_port,
    interactionWidth:22,
    className:row.scripted?'recipe-script-edge':isValueType(graph.nodes.find(n=>n.id===row.source)?.outputs.find(p=>p.name===row.source_port)?.type)?'recipe-value-edge':'recipe-input-edge',
    ...(row.scripted?{style:{strokeDasharray:'5 5'},
      ariaLabel:`Scripted dependencies from ${graph.nodes.find(n=>n.id===row.source)?.label || row.source} to ${graph.nodes.find(n=>n.id===row.target)?.label || row.target}, ${row.connections.length} ${row.connections.length===1?'path':'paths'}. Select for bindings.`}:{}),
    markerEnd: { type: MarkerType.ArrowClosed } })) : bundles.map(({source, target, connections}) => ({
    id: `body-overview:${encodeURIComponent(source)}:${encodeURIComponent(target)}`,
    source, target, sourceHandle: 'overview:out', targetHandle: 'overview:in',
    className: 'recipe-overview-edge', selected:selection.edges.some(edge=>edge.id===`body-overview:${encodeURIComponent(source)}:${encodeURIComponent(target)}`), data:{connections,scripted:connections.every(edge=>edge.scripted)},
    ariaLabel: `${graph.nodes.find(node => node.id === source)?.label || source} to ${graph.nodes.find(node => node.id === target)?.label || target}, ${connections.length} ${connections.length === 1 ? 'connection' : 'connections'}`,
    markerEnd: { type: MarkerType.ArrowClosed },
  }))).map(edge=>({...edge,type:'default',
    className:edge.className+(connectionIsMuted(edge,selection)?' mt-connection-muted':selection.nodes.length || selection.edges.length?' mt-connection-focused':''),
    zIndex:edge.selected?1:0})), [graph, implementation, bundles, detailedConnections, selection]);
  const selectedConnections=useMemo(()=>edges.filter(edge=>selection.edges.some(selected=>selected.id===edge.id)),[edges,selection.edges]);
  const selectedBindings=useMemo(()=>connectionBindings(selectedConnections.flatMap(edge=>edge.data.connections),graph.nodes),[selectedConnections,graph.nodes]);
  const deleteSelected = async () => {
    if(locked || busy || !onSourceEdit)return;
    const change=bodyGraphDeletion(graph,selectionRef.current);
    if(!change.node_ids.length && !change.connections.length){
      if(selectionRef.current.nodes.length)setError('Class input/output boxes show the MT signature. Edit methodSignature in MT source to change them.');
      return;
    }
    setBusy(true);setError('');
    try {await graphEdit({action:'delete',...change});handleSelectionChange({nodes:[],edges:[]});setInspected(null);}
    catch(failure){setError(failure.message);}
    finally{setBusy(false);}
  };
  useEffect(()=>{onDeleteReady?.(deleteSelected);return()=>onDeleteReady?.(null);});
  return <section ref={container} className={'mt-body-graph' + (instanceGraph ? ' mt-instance-graph' : '')} aria-label="MT body graph" tabIndex={0} onDrop={dropModule} onKeyDown={event=>{
      if(event.key!=='Delete' || event.target.closest('input,textarea,select,[contenteditable="true"]'))return;
      event.preventDefault();event.stopPropagation();deleteSelected();
    }}>
    <div className="mt-body-graph-note">{rootGraph.source_only ? 'Declarations in this MT file.' : !implementation ? 'Holistic view · one wire per connected node pair. Expand Ports on a node for its typed inputs and outputs.' : 'MT implementation · curved port connections. Select a wire for details, or a node to highlight its connections.'}{locked && !rootGraph.source_only && ' Updating · showing last valid results.'}
      <div className="mt-modelling-toolbar"><button type="button" aria-pressed={!implementation} onClick={()=>{setImplementation(false);setInspected(null);setMeasurements({});handleSelectionChange({nodes:[],edges:[]});}}>Holistic view</button><button type="button" aria-pressed={implementation} onClick={()=>{setImplementation(true);setInspected(null);setMeasurements({});handleSelectionChange({nodes:[],edges:[]});}}>Implementation view</button></div>
      {regionPath.length>0 && <nav aria-label="MT loop navigation"><button type="button" onClick={()=>setRegionPath([])}>Method overview</button><button type="button" onClick={()=>setRegionPath(regionPath.slice(0,-1))}>Back one level</button><span>{regionPath.map(s=>s.branch).join(' → ')}</span></nav>}
      {instanceGraph && graph.contract && (graph.contract.inputs.length > 0 || graph.contract.outputs.length > 0) && <details className="body-class-contract"><summary>Class signature · declared in methodSignature</summary>
        <div className="body-contract-inputs">{graph.contract.inputs.map(port => {
          const name = port.source?.replace(/^configuration\./,'');
          const parameter = name && parameters.find(p => p.source_symbol === name && p.editable !== false && typeof p.default_value === 'number');
          return <label key={port.name}><span>{port.name} · {port.type}</span><code>{port.source || 'caller supplied'}</code></label>;
        })}</div>
        {graph.contract.outputs.map(port => <div className="body-contract-output" key={port.name}><span>{port.name} · {port.type}</span><code>{port.source_namespace}.{port.source}</code>
          {graph.contract.evaluated_outputs?.[port.name] !== undefined && <details className="body-result"><summary>Class result {port.name}</summary><pre>{JSON.stringify(graph.contract.evaluated_outputs[port.name],null,2)}</pre></details>}
        </div>)}
      </details>}
      {graph.implementations?.length > 0 && <details className="body-implementation"><summary>Scripted logic · {graph.implementations.length}</summary>{graph.implementations.map(row=><div key={row.id}>
        <pre>{row.source_text || (row.source_span ? source.slice(...row.source_span) : row.expression)}</pre>
        {row.regions && <nav aria-label={'MT scopes in '+row.label}>{Object.keys(row.regions).map(branch=><button type="button" key={branch} onClick={()=>setRegionPath([...regionPath,{node:row.id,branch}])}>Open {row.label} · {branch}</button>)}</nav>}
      </div>)}</details>}
    </div>
    {error && !editor && <p role="alert" className="body-graph-error">{error}</p>}
    {selectedConnections.length>0 && <aside className="mt-modelling-inspector mt-connection-inspector" aria-label="Selected connection">
      <button type="button" className="mt-inspector-close" aria-label="Close connection inspector" onClick={()=>handleSelectionChange({nodes:[],edges:[]})}>×</button>
      <strong>{selectedConnections.every(edge=>edge.data.scripted)?'Scripted dependencies':'MT connections'}</strong>
      <p>{selectedBindings.length} {selectedBindings.length===1?'binding':'bindings'}. {selectedConnections.some(edge=>edge.data.scripted)?'Dashed wires summarize dependencies through MT script. They are not direct typed port connections.':'These connections come from the MT source.'}</p>
      {selectedBindings.map(binding=><section key={JSON.stringify([binding.target,binding.port])}>
        <strong>{binding.label}</strong>{binding.expression && <pre>{binding.expression}</pre>}
        <small>From {binding.sources.join(', ')}</small>
        {binding.scripts.length>0 && <details><summary>Script paths ({binding.scripts.length})</summary><ul>{binding.scripts.map(chain=><li key={chain}>{chain}</li>)}</ul></details>}
      </section>)}
      {!locked && <small>Delete disconnects the {selectedBindings.length===1?'binding shown above':'bindings shown above'} in the MT draft.</small>}
    </aside>}
    {!selectedConnections.length && !implementation && inspectedNode && <aside className="mt-modelling-inspector" aria-label="Selected MT operation">
      <button type="button" className="mt-inspector-close" aria-label="Close operation inspector" onClick={()=>setInspected(null)}>×</button>
      <strong>{inspectedNode.label}</strong><code>{inspectedNode.class_name || inspectedNode.source_section || (inspectedNode.boundary_kind==='scope_updates'?'Loop/branch boundary':'MT '+inspectedNode.kind)}</code>
      {inspectedNode.source_description && <p>{inspectedNode.source_description}</p>}
      {inspectedNode.expression && <pre>{inspectedNode.expression}</pre>}
      {inspectedNode.inputs.map(p=><div key={p.name}><strong>{p.label || p.name}</strong><small>{p.type}</small><code>{inspectedNode.bindings?.[p.name]}</code>
        {p.declaration && <><pre>{p.declaration}</pre><button type="button" onClick={()=>onSource(p.declaration_source_id)}>Open declaration · {p.name} · line {p.declaration_line}</button></>}
        {p.binding_source_id && <button type="button" onClick={()=>onSource(p.binding_source_id)}>Open connection · {p.name} · line {p.binding_line}</button>}
      </div>)}
      {inspectedNode.outputs.map(p=><div key={p.name}><strong>{p.name}</strong><small>{p.type}</small>
        {Array.isArray(inspectedNode.evaluated_outputs?.[p.name]) && <><small>{collectionSummary(inspectedNode.evaluated_outputs[p.name])}</small><details><summary>Inspect ordered values</summary><pre>{JSON.stringify(inspectedNode.evaluated_outputs[p.name],null,2)}</pre></details></>}
        {p.declaration && <><pre>{p.declaration}</pre><button type="button" onClick={()=>onSource(p.declaration_source_id)}>Open declaration · {p.name} · line {p.declaration_line}</button></>}
      </div>)}
      {inspectedNode.kind==='Module' && <button type="button" disabled={locked||busy} onClick={()=>editBindings(inspectedNode)}>Edit instance bindings</button>}
      {inspectedNode.editable && <button type="button" disabled={locked||busy} onClick={()=>openEditor(inspectedNode)}>Edit formula</button>}
      {inspectedNode.regions && <button type="button" disabled={locked||busy} onClick={()=>openEditor({...inspectedNode,expression:source.slice(...inspectedNode.source_span),edit_target:{node_id:inspectedNode.id,field:'statement'}})}>Edit control block as script</button>}
      {inspectedNode.class_source_path && <button type="button" onClick={()=>onDefinition?.(inspectedNode.class_source_path)}>Open MT definition</button>}
      {inspectedNode.line && <button type="button" onClick={()=>onSource(inspectedNode.id)}>Open MT source · line {inspectedNode.line}</button>}
      {inspectedNode.runtime_calls?.length>0 && <details><summary>MT call trace · {inspectedNode.runtime_calls.length} calls</summary><small>Trace of this result, including reused calls with unchanged inputs and MT definitions.</small><pre>{JSON.stringify(inspectedNode.runtime_calls.map(c=>({class:c.class,instance_path:c.instance_path})),null,2)}</pre></details>}
      {inspectedNode.parameter_control && <ParameterControl parameter={{...inspectedNode.parameter_control,node_id:inspectedNode.id}} onEdit={onParameterEdit} locked={locked||busy}/>}
    </aside>}
    {<ReactFlowProvider><ReactFlow key={layoutScope} nodes={nodes} edges={edges} nodeTypes={nodeTypes} defaultViewport={remembered?.viewports?.[surface]} minZoom={0.15} maxZoom={2}
      onNodesChange={changes=>{
        const moved=Object.fromEntries(changes.filter(c=>c.type==='position'&&c.position&&c.dragging===true).map(c=>[c.id,c.position]));
        if(Object.keys(moved).length)setDragPositions(current=>Object.entries(moved).some(([id,p])=>current[id]?.x!==p.x || current[id]?.y!==p.y)?{...current,...moved}:current);
        const selected=changes.filter(c=>c.type==='select');
        if(selected.length){
          const ids=new Set(selectionRef.current.nodes.map(node=>node.id));
          selected.forEach(change=>change.selected?ids.add(change.id):ids.delete(change.id));
          handleSelectionChange({...selectionRef.current,nodes:nodes.filter(node=>ids.has(node.id))});
        }
        const sizes=changes.filter(c=>c.type==='dimensions'&&Number.isFinite(c.dimensions?.width)&&Number.isFinite(c.dimensions?.height)&&c.dimensions.width>0&&c.dimensions.height>0);if(sizes.length)setMeasurements(current=>{
        const values=current.scope===layoutScope?current.values:{};
        const changed=sizes.filter(c=>values[c.id]?.width!==c.dimensions.width || values[c.id]?.height!==c.dimensions.height);
        return changed.length?{scope:layoutScope,values:{...values,...Object.fromEntries(changed.map(c=>[c.id,c.dimensions]))}}:current;
      });}}
      onInit={instance => { flow.current = instance;flowScope.current=layoutScope;setFlowInstance(instance); }}
      onMoveEnd={(_event,viewport)=>onDiagramChange?.({layoutScope,surface,viewport})}
      onNodeClick={(_event,node)=>{handleSelectionChange({nodes:[node],edges:[]});container.current?.focus({preventScroll:true});}}
      onEdgeClick={(event,edge)=>{
        event.stopPropagation();
        handleSelectionChange({nodes:[],edges:[edge]});
        container.current?.focus({preventScroll:true});
      }}
      onEdgesChange={changes=>{
        const selected=changes.filter(c=>c.type==='select');
        if(!selected.length)return;
        const ids=new Set(selectionRef.current.edges.map(edge=>edge.id));
        selected.forEach(change=>change.selected?ids.add(change.id):ids.delete(change.id));
        handleSelectionChange({...selectionRef.current,edges:edges.filter(edge=>ids.has(edge.id))});
      }}
      onPaneClick={()=>handleSelectionChange({nodes:[],edges:[]})}
      elementsSelectable
      nodesDraggable={!locked && !busy && Boolean(onLayoutChange)} nodesConnectable={instanceGraph && !locked && !busy} deleteKeyCode={null}
      onNodeDragStart={()=>{dragging.current=true;}}
      onNodeDragStop={(_event,node,draggedNodes)=>{
        dragging.current=false;
        onLayoutChange?.(bodyStoredPositions({...displayedPositions,...movedBodyPositions(node,draggedNodes)},implementation));
      }}
      isValidConnection={connection => Boolean(moduleConnectionEdit(graph,connection))}
      onConnect={async connection => { const edit = moduleConnectionEdit(graph,connection); if (!edit || locked || busy) return; setBusy(true); setError(''); try {await applyBindings(edit);} catch(failure) {setError(failure.message);} finally {setBusy(false);} }}>
      <Background gap={20} /><Controls showInteractive={false} />
    </ReactFlow></ReactFlowProvider>}
    {editor && <div className="modal-backdrop"><form className="modal body-expression-editor" role="dialog" aria-modal="true" aria-label={(editor.bindingEditor ? 'Edit MT bindings ' : 'Edit MT expression ') + editor.label} onSubmit={submit}>
      <div className="modal-heading"><h2>{editor.bindingEditor ? 'Instance bindings' : 'Edit expression'} · {editor.label}</h2></div>
      <div className="modal-body"><p>Changes update the MT draft. Save the MT file to persist them.</p>{editor.bindingEditor && ['components','algorithm'].includes(editor.scope) && <p>Leave an input with a configured default blank to use that default. Enter an MT expression for each required input.</p>}
        {editor.kind==='RepeatedModule' && <label>Ordered sequence · each item is {editor.iteration.variable}<textarea aria-label="MT iteration sequence" value={sequence} onChange={e => setSequence(e.target.value)} spellCheck={false} required /></label>}
        {editor.bindingEditor ? Object.entries(bindings).map(([port,value]) => {
          return <label key={port}>{port}<textarea aria-label={'MT binding ' + port} value={value} onChange={e => setBindings({...bindings,[port]:e.target.value})} spellCheck={false} required={!['components','algorithm'].includes(editor.scope)} /></label>;
        }) : <textarea aria-label="MT expression" value={expression} onChange={e => setExpression(e.target.value)} spellCheck={false} required />}{error && <p role="alert">{error}</p>}</div>
      <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={() => setEditor(null)}>Cancel</button><button className="button primary" type="submit" disabled={busy}>{editor.bindingEditor ? 'Apply bindings to MT draft' : 'Apply expression to MT draft'}</button></div>
    </form></div>}
  </section>;
}

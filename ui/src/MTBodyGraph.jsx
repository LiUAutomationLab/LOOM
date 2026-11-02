import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ReactFlow, ReactFlowProvider, Handle, Position, Controls, Background, MarkerType } from '@xyflow/react';
import { isValueType } from './componentPorts.js';
import { api } from './model.js';
import { moduleConnectionEdit, layoutBodyInstances, bodyRegionGraph, modellingProjection, readableFormula, visibleBinding, bodyNodePositions, movedBodyPositions, bodyProducerForGeometry } from './mtInstanceGraph.js';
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

function BodyNode({ data }) {
  if(data.compact) return <div className="mt-modelling-node" data-scope={data.kind==='Module'?(data.class_name.startsWith('Collections.')?'collections':data.class_name.startsWith('Geometry.')?'geometry':data.scope):'language'} data-body-kind={data.kind}
    role="button" tabIndex={0} aria-label={'Inspect '+data.label} onClick={e=>{if(!e.target.closest('.react-flow__handle'))data.onInspect();}}
    onKeyDown={e=>{if(e.target===e.currentTarget && ['Enter',' '].includes(e.key)){e.preventDefault();data.onInspect();}}}>
    <div className="mt-modelling-kind">{data.kind==='Module' ? data.class_name.split('.').pop() : data.kind==='Expression'?'Formula':data.kind==='LanguageInputs'?'Inputs':data.kind==='LanguageOutputs'?'Outputs':data.kind}</div>
    <strong>{data.label}</strong>
    {data.kind==='Expression' && <code className="mt-modelling-formula">{readableFormula(data.expression)}</code>}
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
    {data.regions && <div className="mt-modelling-regions">{Object.keys(data.regions).map(branch=><button type="button" className="nodrag nopan" key={branch} onClick={e=>{e.stopPropagation();data.onRegion(branch);}}>Open {branch}</button>)}</div>}
  </div>;
  return <div className="recipe-node constructed mt-body-node" data-body-kind={data.kind}>
    <div className="node-type">{data.kind === 'RepeatedModule' ? 'Repeated MT module' : ['Loop','Conditional','Expression','Append','LanguageInputs','LanguageOutputs'].includes(data.kind) ? 'MT language · '+data.kind : data.kind}</div><div className="node-label">{data.label}</div>
    {data.class_name && <><div className="body-class-name">{data.class_name}</div><small>{data.scope}.{data.instance_symbol}</small></>}
    {data.source_order && <small className="body-source-order">Source step {data.source_order}</small>}
    {data.iteration && <div className="body-iteration-control">{data.kind==='RepeatedModule'&&<Handle type="target" position={Position.Left} id="iteration:sequence" className="typed-handle value-input-handle" />}<strong>Ordered repetition · {data.iteration.sequence_type}</strong><code>{data.iteration.sequence}</code><small>Each {data.iteration.item_type} is bound as {data.iteration.variable}.</small></div>}
    {data.execution && <small className="body-execution">{!data.execution.observed ? 'Execution unresolved or branch not reached' : data.kind==='Loop' ? `${data.execution.iterations} observed iterations` : `Then: ${data.execution.then} · Else: ${data.execution.else}`} · bounded trace</small>}
    {data.regions && Object.keys(data.regions).map(branch=><button type="button" className="mt-body-source nodrag nopan" key={branch} onClick={()=>data.onRegion(branch)}>Expand {branch==='body'?'loop':branch+' branch'}</button>)}
    {data.inputs.map(port => <div className="node-port-row" key={'in:' + port.name}>
      {!port.static && <Handle className={'typed-handle ' + (isValueType(port.type) ? 'value-input-handle' : 'input-handle')} type="target" position={Position.Left} id={'in:' + port.name} />}
      <span>{port.label || port.name}{data.bindings?.[port.name] && <code className="body-binding-expression">{data.bindings[port.name]}</code>}</span><small>{port.type}{port.static ? ' · static' : ''}{port.scope ? ' · ' + port.scope : ''}</small>
    </div>)}
    {data.outputs.map(port => <div className="node-port-row output-port-row" key={'out:' + port.name}>
      <span>{port.label || port.name}</span><small>{port.type}{port.scope ? ' · ' + port.scope : ''}</small>
      {port.parameter && <ParameterValue name={port.name} parameter={port.parameter} onChange={data.onParameterChange} locked={data.locked} />}
      <Handle className="typed-handle output-handle" type="source" position={Position.Right} id={'out:' + port.name} isConnectable={data.kind !== 'RepeatedModule'} />
    </div>)}
    {data.editable && <><pre className="body-expression-preview">{data.expression}</pre><button type="button" className="mt-body-source nodrag nopan" disabled={data.locked} onClick={data.onEdit}>Edit expression {data.label}</button></>}
    {data.result !== undefined && <details className="body-result nodrag nopan"><summary>{Array.isArray(data.result) ? `${data.result.length} values` : 'Evaluated value'}{data.locked ? ' · last valid' : ''}</summary><pre>{JSON.stringify(Array.isArray(data.result) ? data.result.slice(0,100) : data.result, null, 2)}</pre>{Array.isArray(data.result) && data.result.length > 100 && <small>Showing the first 100 values.</small>}</details>}
    {data.evaluated_outputs && Object.entries(data.evaluated_outputs).map(([name,value]) => <details key={name} className="body-result nodrag nopan"><summary>{name} · {Array.isArray(value) ? `${value.length} values` : 'Evaluated value'}</summary><pre>{JSON.stringify(Array.isArray(value) ? value.slice(0,100) : value,null,2)}</pre></details>)}
    {data.parameter_control && <details className="body-input-control nodrag nopan" open={data.parameter_control.editor==='number'}><summary>Edit input value</summary><ParameterControl compact parameter={{...data.parameter_control,node_id:data.id}} onEdit={data.onParameterEdit} locked={data.locked}/></details>}
    {data.runtime_calls?.length > 0 && <details className="body-call-trace"><summary>MT calls · {data.runtime_calls.length}</summary><ol>{data.runtime_calls.slice(0,100).map(call => <li key={call.instance_path}><strong>{call.class}</strong><code>{call.instance_path}</code><small>{call.source_path}</small></li>)}</ol></details>}
    {['Module','RepeatedModule'].includes(data.kind) && <button type="button" className="mt-body-source nodrag nopan" disabled={data.locked} onClick={data.onBindings}>{data.iteration ? 'Edit repeated instance bindings' : 'Edit instance bindings'}</button>}
    {data.class_source_path && data.onDefinition && <button type="button" className="mt-body-source nodrag nopan" onClick={() => data.onDefinition(data.class_source_path)}>Open MT definition</button>}
    {data.source_span && !data.boundary_kind && <button type="button" className="mt-body-source nodrag nopan" disabled={data.locked} onClick={data.onStatement}>Edit MT statement</button>}
    {data.line && <button type="button" className="mt-body-source nodrag nopan" onClick={data.onSource}>Open MT source · line {data.line}</button>}
  </div>;
}
const nodeTypes = { body: BodyNode };

export default function MTBodyGraph({ graph:rootGraph, onSource, source, sourcePath, onSourceEdit, onDefinition, signature, parameters = [], onParameterChange, onParameterEdit, layoutPositions = {}, onLayoutChange, selectedGeometry, locked = false }) {
  const container = useRef(null), flow = useRef(null);
  const [editor, setEditor] = useState(null), [expression, setExpression] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [bindings, setBindings] = useState({}), [sequence, setSequence] = useState('');
  const [insertScope,setInsertScope]=useState('geometry');
  const [implementation,setImplementation]=useState(false),[inspected,setInspected]=useState(null);
  const [scriptView,setScriptView]=useState(false);
  const [regionPath,setRegionPath]=useState([]);
  const [dragPositions,setDragPositions]=useState({});
  useEffect(()=>{
    const producer=bodyProducerForGeometry(rootGraph,selectedGeometry);
    if(producer){setRegionPath([]);setImplementation(false);setScriptView(false);setInspected(producer);}
  },[selectedGeometry?.id,rootGraph]);
  useEffect(()=>{setRegionPath([]);setScriptView(false);setDragPositions({});},[sourcePath]);
  const rawGraph=bodyRegionGraph(rootGraph,regionPath);
  const graph=useMemo(()=>modellingProjection(rawGraph),[rawGraph]);
  const inspectedNode=graph.nodes.find(n=>n.id===inspected);
  const controlGraph=graph.basis==='MT source control flow';
  const instanceGraph = graph.basis === 'MT module instances' || controlGraph;
  const [measurements,setMeasurements]=useState({});
  useEffect(()=>setMeasurements({}),[graph.source_path]);
  const positions=useMemo(()=>instanceGraph?layoutBodyInstances(graph.nodes,measurements,!implementation):{},[graph.nodes,measurements,instanceGraph,implementation]);
  const displayedPositions=useMemo(()=>bodyNodePositions(graph.nodes,positions,layoutPositions,dragPositions),[graph.nodes,positions,layoutPositions,dragPositions]);
  useEffect(()=>{const frame=requestAnimationFrame(()=>flow.current?.fitView({padding:0.15,duration:0}));return()=>cancelAnimationFrame(frame);},[measurements]);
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
  useEffect(() => {
    let frame;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => flow.current?.fitView({ padding: 0.15, duration: 0 }));
    });
    if (container.current) observer.observe(container.current);
    const canvas = container.current?.querySelector('.react-flow');
    if (canvas) observer.observe(canvas);
    return () => { observer.disconnect(); cancelAnimationFrame(frame); };
  }, []);
  const nodes = useMemo(() => graph.nodes.map(row => ({ id: row.id, type: 'body', position: displayedPositions[row.id],
    data: { ...row,compact:!implementation,onInspect:()=>setInspected(row.id), locked:locked || busy || !onSourceEdit, onSource: () => onSource(row.id), onEdit:() => openEditor(row), onBindings:() => editBindings(row), onDefinition, onParameterChange, onParameterEdit,
      onRegion:branch=>setRegionPath([...regionPath,{node:row.id,branch}]),
      onStatement:()=>openEditor({...row,expression:source.slice(...row.source_span),edit_target:{node_id:row.edit_target?.node_id || row.source_node_id || row.id,field:'statement'}}),
      outputs: row.outputs.map(port => {
        const formal = row.id === 'body:@inputs' && signature?.value_inputs?.find(p => p.name === port.name);
        const name = formal?.source?.replace(/^configuration\./,'');
        return {...port, parameter: name && parameters.find(p => p.source_symbol === name && p.editable !== false && typeof p.default_value === 'number')};
      })
    } })), [graph, displayedPositions, onSource, onSourceEdit, onDefinition, parameters, signature, locked, busy, onParameterChange,onParameterEdit,regionPath,source,implementation]);
  const edges = useMemo(() => graph.edges.map((row, i) => ({ id: 'body-edge:' + i, source: row.source,
    target: row.target, sourceHandle: 'out:' + row.source_port, targetHandle: row.target_role === 'iteration' ? 'iteration:sequence' : 'in:' + row.target_port,
    className: row.scripted ? 'recipe-script-edge' : isValueType(graph.nodes.find(n => n.id === row.source)?.outputs.find(p => p.name === row.source_port)?.type) ? 'recipe-value-edge' : 'recipe-input-edge',
    ...(row.scripted ? {label:'script: '+row.script_chain.join(' → '),style:{strokeDasharray:'5 4'},labelStyle:{fontSize:10},ariaLabel:'Script dependency through '+row.script_chain.join(', ')}:{}),
    markerEnd: { type: MarkerType.ArrowClosed } })), [graph]);
  return <section ref={container} className={'mt-body-graph' + (instanceGraph ? ' mt-instance-graph' : '')} aria-label="MT body graph">
    <div className="mt-body-graph-note">{!implementation ? 'MT modelling · typed operations and formulas. Select an operation to inspect, edit or open its MT definition.' : controlGraph ? 'MT implementation · expressions, ordered list updates and control flow. Open a loop or branch to inspect its body.' : instanceGraph ? `${graph.sections?.join(' + ') || 'MT'} · component nodes are MT module instances. Connect compatible ports or edit instance bindings.` : 'MT implementation · edit expressions on the nodes. Wires show dependencies; edit the expression to change them.'}{locked && ' Updating · showing last valid results.'}
      <div className="mt-modelling-toolbar"><button type="button" aria-pressed={!implementation} onClick={()=>{setImplementation(false);setInspected(null);setMeasurements({});}}>Modelling view</button><button type="button" aria-pressed={implementation} onClick={()=>{setImplementation(true);setInspected(null);setMeasurements({});}}>Implementation view</button></div>
      {graph.script_sections?.length>0 && <div className="mt-modelling-toolbar" role="group" aria-label="MT presentation"><button type="button" aria-pressed={!scriptView} onClick={()=>setScriptView(false)}>Nodes</button><button type="button" aria-pressed={scriptView} onClick={()=>setScriptView(true)}>Script</button><span>Two views of the same MT source</span></div>}
      {regionPath.length>0 && <nav aria-label="MT loop navigation"><button type="button" onClick={()=>setRegionPath([])}>Method overview</button><button type="button" onClick={()=>setRegionPath(regionPath.slice(0,-1))}>Back one level</button><span>{regionPath.map(s=>s.branch).join(' → ')}</span></nav>}
      {controlGraph && <button type="button" disabled={locked||busy||!onSourceEdit||graph.region_info?.can_insert===false} onClick={insertStatement}>Add MT statement</button>}
      {instanceGraph && graph.contract && <details className="body-class-contract"><summary>Class signature · declared in methodSignature</summary>
        <div className="body-contract-inputs">{graph.contract.inputs.map(port => {
          const name = port.source?.replace(/^configuration\./,'');
          const parameter = name && parameters.find(p => p.source_symbol === name && p.editable !== false && typeof p.default_value === 'number');
          return <label key={port.name}><span>{port.name} · {port.type}</span><code>{port.source || 'caller supplied'}</code></label>;
        })}</div>
        {graph.contract.outputs.map(port => <div className="body-contract-output" key={port.name}><span>{port.name} · {port.type}</span><code>{port.source_namespace}.{port.source}</code>
          {graph.contract.evaluated_outputs?.[port.name] !== undefined && <details className="body-result"><summary>Class result {port.name}</summary><pre>{JSON.stringify(graph.contract.evaluated_outputs[port.name],null,2)}</pre></details>}
        </div>)}
      </details>}
      {graph.implementations?.length > 0 && <details className="body-implementation"><summary>Scripted expressions · {graph.implementations.length}</summary><p>These are MT source expressions, not component instances. Dashed paths labelled script show dependencies through this code.</p>{graph.implementations.map(row => <div key={row.id}><pre>{row.source_text || (row.edit_target?.field==='binding' ? row.expression : row.source_span ? source.slice(...row.source_span) : row.expression)}</pre>{row.readonly ? <button type="button" onClick={()=>onSource(row.id)}>Open script in MT source</button> : <button type="button" disabled={locked || busy} onClick={() => openEditor({...row,label:row.symbol})}>Edit implementation {row.symbol}</button>}</div>)}</details>}
    </div>
    {error && !editor && <p role="alert" className="body-graph-error">{error}</p>}
    {!scriptView && !implementation && inspectedNode && <aside className="mt-modelling-inspector" aria-label="Selected MT operation">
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
    {scriptView ? <div className="mt-script-view" aria-label="MT scripted implementation">{graph.script_sections.map(s=><section key={s.name}><div><strong>{s.name}</strong><button type="button" disabled={locked||busy||!onSourceEdit} onClick={()=>openEditor({id:s.node_id || '@section:'+s.name,label:s.name,expression:s.statement || s.body,edit_target:s.node_id?{node_id:s.node_id,field:'statement'}:{scope:s.name,field:'section'}})}>Edit {s.name} script</button></div><pre>{s.body}</pre></section>)}</div> : <ReactFlowProvider><ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView minZoom={0.15} maxZoom={2}
      onNodesChange={changes=>{
        const moved=Object.fromEntries(changes.filter(c=>c.type==='position'&&c.position&&c.dragging===true).map(c=>[c.id,c.position]));
        if(Object.keys(moved).length)setDragPositions(current=>({...current,...moved}));
        const sizes=changes.filter(c=>c.type==='dimensions'&&c.dimensions);if(sizes.length)setMeasurements(current=>{
        const changed=sizes.filter(c=>current[c.id]?.width!==c.dimensions.width || current[c.id]?.height!==c.dimensions.height);
        return changed.length?{...current,...Object.fromEntries(changed.map(c=>[c.id,c.dimensions]))}:current;
      });}}
      onInit={instance => { flow.current = instance; }}
      nodesDraggable={!locked && !busy && Boolean(onLayoutChange)} nodesConnectable={instanceGraph && !locked && !busy} deleteKeyCode={null}
      onNodeDragStop={(_event,node,draggedNodes)=>{
        onLayoutChange?.(movedBodyPositions(node,draggedNodes));
        setDragPositions({});
      }}
      isValidConnection={connection => Boolean(moduleConnectionEdit(graph,connection))}
      onConnect={async connection => { const edit = moduleConnectionEdit(graph,connection); if (!edit || locked || busy) return; setBusy(true); setError(''); try {await applyBindings(edit);} catch(failure) {setError(failure.message);} finally {setBusy(false);} }}>
      <Background gap={20} /><Controls showInteractive={false} />
    </ReactFlow></ReactFlowProvider>}
    {editor && <div className="modal-backdrop"><form className="modal body-expression-editor" role="dialog" aria-modal="true" aria-label={(editor.bindingEditor ? 'Edit MT bindings ' : 'Edit MT expression ') + editor.label} onSubmit={submit}>
      <div className="modal-heading"><h2>{editor.bindingEditor ? 'Instance bindings' : 'Edit expression'} · {editor.label}</h2></div>
      {editor.edit_target?.field==='insert' && <div className="modal-body">
        {editor.inserting && <label>MT section<select aria-label="New statement section" value={insertScope} onChange={e=>setInsertScope(e.target.value)}>{graph.sections.map(s=><option key={s} value={s}>{s}</option>)}</select></label>}
        <p>Insert one MT statement at the end of this section or expanded body. Rename new symbols as needed. Validation runs before the draft changes.</p>
        {graph.execution_mode==='Dataflow' && <p>Dataflow top level accepts MT calls, immutable formulas and checks. Put ordered loops or conditional construction in a called MT.</p>}
        {graph.execution_mode!=='Dataflow' && <><button type="button" onClick={()=>setExpression('for each item in [] {\n  // Add MT declarations and ordered appends here.\n}')}>Loop template</button>
        <button type="button" onClick={()=>setExpression('if true {\n  // Selected branch.\n} else {\n  // Alternative branch.\n}')}>Condition template</button></>}
        <button type="button" onClick={()=>{if(graph.sections.includes('algorithm'))setExpression('module Collections.Logic.Not negated;\nnegated.value = false;');else if(graph.sections.includes('components')){setInsertScope('components');setExpression('module Geometry.Curves.LineAlongX extraBaseline;');}else setExpression('module Collections.Logic.Not negated {\n  value = false;\n};');}}>MT call template</button>
      </div>}
      <div className="modal-body"><p>Changes update the MT draft. Save the MT file to persist them.</p>{editor.bindingEditor && ['components','algorithm'].includes(editor.scope) && <p>Connections update MT source bindings. Leave an optional input blank to use its configured default; required inputs must remain bound.</p>}{editor.kind==='RepeatedModule' && <label>Ordered sequence · each item is {editor.iteration.variable}<textarea aria-label="MT iteration sequence" value={sequence} onChange={e => setSequence(e.target.value)} spellCheck={false} required /></label>}{editor.bindingEditor ? Object.entries(bindings).map(([port,value]) => <label key={port}>{port}<textarea aria-label={'MT binding ' + port} value={value} onChange={e => setBindings({...bindings,[port]:e.target.value})} spellCheck={false} required={!['components','algorithm'].includes(editor.scope)} /></label>) : <textarea aria-label="MT expression" value={expression} onChange={e => setExpression(e.target.value)} spellCheck={false} required />}{error && <p role="alert">{error}</p>}</div>
      <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={() => setEditor(null)}>Cancel</button><button className="button primary" type="submit" disabled={busy}>{editor.bindingEditor ? 'Apply bindings to MT draft' : 'Apply expression to MT draft'}</button></div>
    </form></div>}
  </section>;
}

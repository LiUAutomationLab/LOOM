import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Code2, Copy, PanelTopClose, RefreshCw, Save, Trash2 } from 'lucide-react';
import { api } from './model.js';
import NodeModeller from './NodeModeller.jsx';
import ThreeWireframe from './ThreeWireframe.jsx';
import ChatPanel from './ChatPanel.jsx';
import KnowledgeExplorer from './KnowledgeExplorer.jsx';
import ModelSource, { ModelHistoryButtons } from './ModelSource.jsx';
import TypedConfiguration from './TypedConfiguration.jsx';
import ReplacementConfiguration from './ReplacementConfiguration.jsx';
import InstanceConfiguration, { InspectorConfigurationTabs } from './InstanceConfiguration.jsx';
import useModelEditing from './useModelEditing.js';
import {rememberBodyDiagram,bodyDiagramPositions} from './bodyDiagramState.js';
import { DockTabs, StructureList } from './WorkspaceDock.jsx';
const fullGeometrySymbol = value => value ? (value.startsWith('geometry.') ? value : 'geometry.' + value.replace(/^geometryObjects\./, '')) : '';
export default function LibraryWorkspace({
  sourcePath,
  mode,
  rightPanel,
  onRightPanelChange,
  popoutTargets = {},
  onDockPopout,
  onPanelPopout,
  onPanelDock,
  onViewDock,
  onViewFocus,
  setNotice,
  setProblems,
  onDirtyChange,
  onShowSource,
  onShowNode,
  onOpenSource,
  onDelete
}) {
  const [document, setDocument] = useState(null),
    [geometry, setGeometry] = useState(null);
  const [preview, setPreview] = useState(null),
    [positions, setPositions] = useState({});
  const [error, setError] = useState(''),
    [refresh, setRefresh] = useState(0);
  const [parameterBusy,setParameterBusy]=useState(false);
  const [bodyDiagram,setBodyDiagram]=useState({sourcePath,layouts:{}});
  const rememberDiagram=useCallback(change=>setBodyDiagram(current=>current.sourcePath===sourcePath?rememberBodyDiagram(current,change):current),[sourcePath]);
  const parameterRequest=useRef(false), parameterSource=useRef({});
  const [selectedObjectId, setSelectedObjectId] = useState(null),
    [saving, setSaving] = useState(false);
  const [selectedMtSymbol, setSelectedMtSymbol] = useState(null);
  const [reviewSelectedSymbols, setReviewSelectedSymbols] = useState([]);
  const [nodeFocusRequest, setNodeFocusRequest] = useState(null);
  const [reusePlan, setReusePlan] = useState(null), [reuseStep, setReuseStep] = useState(null);
  const [profileFocus, setProfileFocus] = useState(null);
  const [saveReceipt, setSaveReceipt] = useState(null);
  const [replacementLookup, setReplacementLookup] = useState(null);
  const [inspectorTab, setInspectorTab] = useState('parameters');
  const [selectedInstanceId, setSelectedInstanceId] = useState(null);
  const viewRef = useRef(null);
  const chatHostRef = useRef(null);
  const chatContainer = useRef(null);
  if (!chatContainer.current) chatContainer.current = window.document.createElement('div');
  const [dockBounds, setDockBounds] = useState(null);
  const workspaceId = 'library:' + sourcePath;
  const chatGeometryItems = useMemo(() => (geometry?.geometry_objects || [])
    .filter(object => object.definition?.mt_symbol).map(object => ({
      symbol: fullGeometrySymbol(object.definition.mt_symbol), label: object.label, type: object.type
    })), [geometry?.geometry_objects]);
  const reviewSelectedObjectIds = useMemo(() => {
    const symbols = new Set(reviewSelectedSymbols);
    return (geometry?.geometry_objects || []).filter(object =>
      symbols.has(fullGeometrySymbol(object.definition?.mt_symbol))).map(object => object.id);
  }, [geometry?.geometry_objects, reviewSelectedSymbols]);
  const recipe = preview?.recipe || document?.recipe;
  const editing = useModelEditing({
    scopeKey: `${sourcePath}:${refresh}`,
    architecture: document?.architecture,
    geometry,
    recipe,
    enabled: Boolean(document),
    librarySourcePath: sourcePath,
    libraryDocument: document,
    layoutPositions: positions,
    onSourceWorkspace: result => {
      setDocument(result);
      setGeometry(result.geometry);
      setPreview({
        designId: workspaceId,
        recipe: result.recipe
      });
      if (result.layout_positions) setPositions(result.layout_positions);
    }
  });
  const validationError = editing.error || document?.compilation_error;
  const replacementSlots = document?.entry.class_features?.slots;
  const hasReplacementSlots = Object.keys(replacementSlots || {}).length > 0;
  const replacementSource = editing.source || document?.source;
  const replacementReady = hasReplacementSlots && Boolean(replacementSource) && !editing.pending && !validationError;
  const currentReplacements = replacementLookup?.sourcePath === sourcePath && replacementLookup.source === replacementSource
    ? replacementLookup : null;
  useEffect(() => {
    if (!replacementReady) return;
    let controller;
    const load = () => {
      controller?.abort();
      const request = new AbortController();
      controller = request;
      setReplacementLookup(null);
      api('/api/knowledge/replacements', {
        method: 'POST', signal: request.signal,
        body: JSON.stringify({ source_path: sourcePath, source: replacementSource }),
      }).then(result => {
        if (!request.signal.aborted) setReplacementLookup({ sourcePath, source: replacementSource, slots: result.slots });
      }).catch(error => {
        if (!request.signal.aborted) setReplacementLookup({ sourcePath, source: replacementSource, error: error.message });
      });
    };
    load();
    window.addEventListener('mt-library-changed', load);
    return () => {
      controller?.abort();
      window.removeEventListener('mt-library-changed', load);
    };
  }, [sourcePath, replacementSource, replacementReady, refresh]);
  useEffect(() => {
    let cancelled = false;
    setReusePlan(null); setReuseStep(null); setProfileFocus(null);
    setSaveReceipt(null);
    setDocument(null);
    setGeometry(null);
    setPreview(null);
    setPositions({});
    setBodyDiagram({sourcePath,layouts:{}});
    setError('');
    setSelectedObjectId(null);
    setSelectedMtSymbol(null);
    setReviewSelectedSymbols([]);
    setNodeFocusRequest(null);
    api('/api/library/workspace?path=' + encodeURIComponent(sourcePath)).then(result => {
      if (cancelled) return;
      setDocument(result);
      setGeometry(result.geometry);
      if (result.node_positions) setPositions(Object.fromEntries(result.node_positions.map(row => [row.node_id, {
        x: row.x,
        y: row.y
      }])));
    }).catch(failure => {
      if (!cancelled) setError(failure.message);
    });
    return () => {
      cancelled = true;
    };
  }, [sourcePath, refresh]);
  useEffect(() => { setReusePlan(null); setReuseStep(null); }, [editing.source]);
  const rememberLayout = useCallback((changed, replace) => setPositions(current => replace ? changed : {
    ...current,
    ...changed
  }), []);
  const changeParameter = useCallback((id, value) => {
    if (editing.locked) return;
    setGeometry(current => ({
      ...current,
      parameters: current.parameters.map(item => item.id === id ? {
        ...item,
        default_value: value
      } : item)
    }));
  }, [editing.locked]);
  parameterSource.current={sourcePath,source:editing.source};
  const applyConfigurationEdit=async (endpoint,fields)=>{
    if(parameterRequest.current || editing.locked || editing.pending || saving) throw new Error('Wait for the current MT edit to finish.');
    parameterRequest.current=true;setParameterBusy(true);
    const basis={sourcePath,source:editing.source};
    try {
      const result=await api(endpoint,{method:'POST',body:JSON.stringify({
        source_path:basis.sourcePath,source:basis.source,...fields
      })});
      if(parameterSource.current.sourcePath!==basis.sourcePath || parameterSource.current.source!==basis.source) throw new Error('The MT source changed during this edit. Apply it again against the current source.');
      editing.acceptDraft(result);
    } finally {parameterRequest.current=false;setParameterBusy(false);}
  };
  const editParameter=(control,change)=>applyConfigurationEdit(control.node_id?'/api/library/input':'/api/library/configuration',{
    ...control.target,...(control.node_id?{node_id:control.node_id}:{}),...change
  });
  const editVisibility=(group,visible)=>applyConfigurationEdit('/api/library/visibility',{port:group.port,visible});
  const editReplacement=(slot,implementation)=>applyConfigurationEdit('/api/library/redeclare',{slot,class:implementation});
  const selectObject = useCallback(id => {
    setSelectedObjectId(id);
    setSelectedMtSymbol(null);
    if (id && rightPanel !== 'chat' && !popoutTargets['panel:chat']) onRightPanelChange('inspector');
  }, [onRightPanelChange, rightPanel, popoutTargets]);
  const instances = document?.instance_configuration;
  const activeInstance = instances?.find(row => row.id === selectedInstanceId);
  const sceneObjectId = selectedInstanceId ? activeInstance?.geometry_id || null : selectedObjectId;
  const selectSceneObject = (id, multiple = false) => {
    selectObject(id);
    const instance = !multiple && id && instances?.find(row => row.geometry_id === id);
    if (instance) {
      setSelectedInstanceId(instance.id);
      setInspectorTab('instances');
    } else {
      setSelectedInstanceId(null);
      if (id) setInspectorTab('parameters');
    }
  };
  const selectSymbol = symbol => {
    const normalized = fullGeometrySymbol(symbol);
    const object = geometry?.geometry_objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === normalized);
    setSelectedObjectId(object?.id || null);
    setSelectedMtSymbol(normalized || null);
  };
  const locateReuse = (alias, view, objects = geometry?.geometry_objects) => {
    const object = objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === `geometry.${alias}`);
    if (object) {
      setSelectedObjectId(object.id);
      setSelectedMtSymbol(null);
      setNodeFocusRequest({ id: object.id, key: Date.now() });
    }
    if (view === 'source') onShowSource?.();
    else if (view === 'nodes') onShowNode?.();
  };
  const createGroup = async (objectIds, name) => {
    if (editing.locked || editing.pending || saving) throw new Error('Wait for the current MT edit to finish.');
    const result = await api('/api/library/group', {
      method: 'POST',
      body: JSON.stringify({ source_path: sourcePath, source: editing.source, content_hash: document.content_hash,
        object_ids: objectIds, name, node_positions: positions })
    });
    editing.acceptSaved(result.workspace);
    window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: result.source_path } }));
    setNotice(`Created ${result.source_path} and saved ${sourcePath}.`);
    return result.root_object_id;
  };
  const dirty = Boolean(document && geometry && (
    editing.locked || editing.pending ||
    (editing.source && editing.source !== document.saved_source) ||
    JSON.stringify(geometry) !== JSON.stringify(document.geometry) ||
    JSON.stringify(recipe) !== JSON.stringify(document.recipe) ||
    JSON.stringify(positions) !== JSON.stringify(document.layout_positions || {})
  ));
  useEffect(() => { onDirtyChange?.(dirty); }, [dirty, onDirtyChange]);
  useLayoutEffect(() => {
    const view = viewRef.current;
    const tabs = view?.querySelector('.dock-tabs');
    const panel = tabs?.parentElement;
    if (!view || !tabs || !panel) return;
    const measure = () => {
      const container = view.getBoundingClientRect();
      const header = tabs.getBoundingClientRect();
      const body = panel.getBoundingClientRect();
      const next = { left: header.left - container.left, top: header.bottom - container.top,
        width: header.width, height: Math.max(0, body.bottom - header.bottom) };
      setDockBounds(current => current && Object.keys(next).every(key => Math.abs(current[key] - next[key]) < 1) ? current : next);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(view); observer.observe(panel); observer.observe(tabs);
    window.addEventListener('resize', measure);
    return () => { observer.disconnect(); window.removeEventListener('resize', measure); };
  }, [mode, document?.entry?.source_path, Boolean(popoutTargets.dock)]);
  useLayoutEffect(() => {
    const panelTarget = popoutTargets['panel:chat'];
    const target = panelTarget || popoutTargets.dock || chatHostRef.current;
    if (!target) return;
    const container = chatContainer.current;
    target.appendChild(container);
    container.className = panelTarget ? 'panel-popout-chat' : popoutTargets.dock ? 'dock-popout-chat' : 'dock-chat-surface';
    container.removeAttribute('style');
    if (!panelTarget && !popoutTargets.dock) {
      if (dockBounds) {
        container.style.left = `${dockBounds.left}px`;
        container.style.top = `${dockBounds.top}px`;
        container.style.width = `${dockBounds.width}px`;
        container.style.height = `${dockBounds.height}px`;
      } else container.style.display = 'none';
    }
    container.hidden = rightPanel !== 'chat' && !panelTarget;
  }, [popoutTargets['panel:chat'], popoutTargets.dock, dockBounds, rightPanel, document]);
  if (!document || !geometry) return <div className="library-message" role={error ? 'alert' : 'status'}>{error || 'Loading MT workspace...'}</div>;
  const saveFile = async () => {
    if (parameterRequest.current || editing.pending || editing.locked || editing.error || document.compilation_error || !editing.source) return;
    setSaving(true);
    const savedDraft = editing.source;
    try {
      const result = await api('/api/library/save', {
        method: 'POST',
        body: JSON.stringify({
          source_path: sourcePath,
          source: editing.source,
          content_hash: document.content_hash,
          node_positions: {...bodyDiagramPositions(bodyDiagram),...positions}
        })
      });
      editing.acceptSaved(result);
      setSaveReceipt({source_path: sourcePath, draft_source: savedDraft, content_hash: result.content_hash,
        saved_at: new Date().toISOString()});
      setNotice('MT file saved.');
      window.dispatchEvent(new Event('mt-library-changed'));
      return result;
    } catch (failure) {
      setProblems([failure.message]);
    } finally {
      setSaving(false);
    }
  };
  const planFocus = profileFocus ? { ...profileFocus,
    geometry_ids: (geometry?.geometry_objects || []).filter(object =>
      profileFocus.symbols.includes(fullGeometrySymbol(object.definition?.mt_symbol))).map(object => object.id)
  } : reusePlan?.steps.find(step => step.id === reuseStep) || null;
  const warnings = [...new Set([validationError, document.node_edit_error, ...(document.warnings || [])].filter(Boolean))];
  const showWarningBanner = mode !== 'source' && warnings.length > 0;
  const displayName = document.entry.display_name || document.entry.name;
  const sourceFor = detached => <ModelSource architecture={document.architecture} editor={editing} validationError={validationError} diagnostics={warnings} setNotice={setNotice} selectedObjectId={selectedObjectId} title={displayName} documentKey={sourcePath} sourcePath={sourcePath} validatedSource={document.source} filename={sourcePath.split('/').pop()} onSave={saveFile} saving={saving || parameterBusy} readOnly={detached} saveLabel="Save MT file"
    interfaceReview={document.entry.method_interface ? { contentHash: document.content_hash, onOpenSource } : null} />;
  const product = <div className="library-file-details"><h2>{displayName}</h2><p className="library-path">{document.entry.source_path}</p>
    <p>{document.entry.summary}</p><span>{document.entry.kind}</span></div>;
  const structure = <StructureList groups={[{
    label: 'Objects / Modules',
    items: (preview?.recipe || document.recipe).objects
  }, {
    label: 'Parameters',
    items: geometry.parameters
  }]} onSelect={item => selectObject(item.id)} />;
  const dock = <DockTabs value={rightPanel} onChange={onRightPanelChange} onPopout={onDockPopout} onPanelPopout={onPanelPopout} detachedPanels={popoutTargets} detached={Boolean(popoutTargets.dock)} />;
  const rightContent = rightPanel === 'structure' ? structure : rightPanel === 'product' ? product : null;
  const panelContent = panel => panel === 'product' ? product : panel === 'structure' ? structure : panel === 'inspector'
    ? renderMode('recipe', true)
    : null;
  const dockTarget = popoutTargets.dock;
  const replacementsFor = detached => hasReplacementSlots &&
    <ReplacementConfiguration authoredSlots={replacementSlots} response={currentReplacements} ready={replacementReady}
      locked={detached || editing.locked || saving || parameterBusy} onEdit={editReplacement} />;
  const configurationLocked = editing.locked || editing.pending || saving || parameterBusy || Boolean(validationError);
  const parameters = (document.configuration_parameters || []).filter(
    parameter => !document.instance_configuration_parameters?.includes(parameter.name));
  const instanceEditor = detached => <InstanceConfiguration instances={instances} loops={document.instance_configuration_loops} selected={selectedInstanceId}
    locked={detached || configurationLocked} onEdit={change => applyConfigurationEdit('/api/library/instance-configuration', change)}
    onSelect={instance => {
      setSelectedInstanceId(instance?.id || null);
      setSelectedObjectId(instance?.geometry_id || null);
      setSelectedMtSymbol(null);
    }}/>;
  const assemblyParameters = detached => <>
    {replacementsFor(detached)}
    <TypedConfiguration parameters={parameters} onEdit={detached ? null : editParameter} locked={detached || configurationLocked}/>
    {geometry.parameters.filter(item => !(document.configuration_parameters || []).some(parameter => parameter.name === item.source_symbol || parameter.name === item.label)).map(item =>
      <label className="configuration-parameter" key={item.id}><span>{item.label}</span><input aria-label={item.label} type="number" step="any" value={item.default_value ?? ''} disabled={detached || item.editable === false || editing.locked} onChange={event => changeParameter(item.id, Number(event.target.value))}/><small>{item.unit}</small></label>)}
  </>;
  const renderMode = (view, detached = false) => {
    const target = detached ? null : dockTarget;
    const side = <aside className="inspector">{detached ? null : dock}{detached ? null : rightContent}</aside>;
    if (view === 'knowledge') return <main className="workspace knowledge-workspace"><KnowledgeExplorer sourcePath={sourcePath} onOpenSource={onOpenSource} onSelectSymbol={selectSymbol} reviewSelectedSymbols={reviewSelectedSymbols} reusePlan={reusePlan} planFocus={planFocus} />{detached ? null : target ? createPortal(side, target) : side}</main>;
    if (view === 'source') return <main className="workspace source-workspace">{sourceFor(detached)}{detached ? null : target ? createPortal(side, target) : side}</main>;
    if (view === 'configure') {
      if (!instances) return <main className="workspace source-workspace"><div className="model-configuration"><h2>Parameters</h2>
        {assemblyParameters(detached)}</div>{detached ? null : target ? createPortal(side, target) : side}</main>;
      const configureInspector = <aside className="inspector">{!detached && dock}
        {rightContent || <InspectorConfigurationTabs active={inspectorTab} onChange={setInspectorTab}
          parameters={<div className="model-configuration">{assemblyParameters(detached)}</div>}
          instances={instanceEditor(detached)}/>}</aside>;
      return <main className="workspace source-workspace instance-configure-workspace">
        <div className="model-configuration"><h2>{displayName}</h2>
          <p>Select an instance in the Inspector to edit its values.</p>
          <button className="button" type="button" disabled={detached || !dirty || configurationLocked} onClick={saveFile}>Save MT file</button>
        </div>{target ? createPortal(configureInspector, target) : configureInspector}
      </main>;
    }
    if (view === 'three') return <ThreeWireframe replacementConfiguration={replacementsFor(detached)} designId={workspaceId} componentId={geometry.component_id} geometryScope="component" geometry={geometry} geometryRevision={0} recipePreview={preview || {
      designId: workspaceId, recipe: document.recipe
    }} libraryPreviewPath={sourcePath} sourceWorkspace={document} librarySource={editing.source} configurationParameters={parameters}
      instanceInspector={instances ? {active: inspectorTab, onChange: setInspectorTab, content: instanceEditor(detached), selectionByName: Boolean(selectedInstanceId)} : null}
      onParameterEdit={detached ? null : editParameter} onVisibilityEdit={detached ? null : editVisibility} onParameterChange={detached ? () => {} : changeParameter} onReset={() => setGeometry(document.geometry)} saving={saving} catalog={document.catalog} selectedObjectId={sceneObjectId} reviewSelectedObjectIds={reviewSelectedObjectIds} onObjectSelect={selectSceneObject} onCreateGroup={!detached && sourcePath.startsWith('User Library/') ? createGroup : null} previewGeometry={editing.hasSourceEdits} editingLocked={detached || configurationLocked} onShowSource={() => onShowSource?.()} onOpenMTDefinition={onOpenSource} dockHeader={detached ? null : dock} rightPanelContent={detached ? null : rightContent} dockTarget={target} planFocus={planFocus} />;
    return <NodeModeller bodyDiagramState={bodyDiagram.sourcePath===sourcePath?bodyDiagram:undefined} onBodyDiagramChange={rememberDiagram} diagramSurface={detached?'detached':'docked'} onSourceDraft={detached ? null : editing.acceptDraft} onShowSource={onShowSource} onOpenMTDefinition={onOpenSource} designId={workspaceId} componentId={geometry.component_id} setNotice={setNotice} setProblems={setProblems} onRecipeChange={detached ? () => {} : setPreview} initialRecipePreview={preview} workspacePreview={document} initialPreviewLayout={positions} onPreviewLayoutChange={detached ? () => {} : rememberLayout} sourcePanel={sourceFor(detached)} rightPanel={detached ? 'inspector' : rightPanel} onRightPanelChange={detached ? () => {} : onRightPanelChange} onDockPopout={detached ? null : onDockPopout} onPanelPopout={detached ? null : onPanelPopout} detachedPanels={popoutTargets} dockTarget={target} productPanel={product} geometryRevision={0} geometryParameters={geometry.parameters} onParameterChange={detached ? () => {} : changeParameter} geometry={geometry} selectedObjectId={selectedObjectId} reviewSelectedObjectIds={reviewSelectedObjectIds} focusRequest={nodeFocusRequest} onObjectSelect={selectObject} modelEpoch={editing.modelEpoch} editingLocked={detached || editing.locked || saving || Boolean(validationError || document.node_edit_error || document.body_graph)} extractionBlocked={detached || editing.pending || Boolean(validationError || document.node_edit_error || document.body_graph) || saving} bodyEditingLocked={detached || editing.locked || editing.pending || saving || parameterBusy || Boolean(validationError)} onSourceEdit={detached ? null : editing.editSource} onParameterEdit={detached ? null : editParameter} workingSource={editing.source} onExtractionSaved={detached ? () => {} : editing.acceptSaved} />;
  };
  return <section className={`library-model-workspace ${showWarningBanner ? 'with-warnings' : ''}`} aria-label="Library MT workspace" data-source-path={sourcePath}>
    <div className="library-model-toolbar"><Code2 size={16} /><span className="library-workspace-path" title={document.entry.source_absolute_path || sourcePath}>{sourcePath}</span>
      <button className="icon-button" title="Copy MT file path" onClick={() => navigator.clipboard.writeText(document.entry.source_absolute_path || sourcePath).then(() => setNotice('MT file path copied.')).catch(() => setProblems(['Could not copy the MT file path.']))}><Copy size={15} /></button>
      <span className="status">{dirty ? 'Modified' : 'MT source'}</span>
      <ModelHistoryButtons editor={editing} />
      <button className="icon-button" title="Save library MT file" disabled={saving || parameterBusy || editing.locked || editing.pending || Boolean(validationError)} onClick={saveFile}><Save size={15} /></button>
      <button className="icon-button" title="Reload MT file" onClick={() => {
        if (dirty && !window.confirm('Discard unsaved MT changes?')) return;
        onDirtyChange?.(false);
        setRefresh(value => value + 1);
      }}><RefreshCw size={15} /></button>
      {sourcePath.startsWith('User Library/') && <button className="icon-button" title="Delete this MT file" onClick={() => onDelete?.(sourcePath)}><Trash2 size={15} /></button>}</div>
    {showWarningBanner && <div className="workspace-warnings" role="alert">{warnings.map(warning => <div key={warning}>{warning}</div>)}</div>}
    <div ref={viewRef} className={`library-view ${rightPanel === 'chat' ? 'chat-dock-active' : ''}${dockTarget ? ' dock-detached' : ''}`}>
      {popoutTargets[`view:${mode}`] ? <div className="popout-placeholder"><strong>{mode === 'recipe' ? 'Node modeller' : mode === 'three' ? '3D' : mode === 'source' ? 'MT source' : mode === 'configure' ? 'Configure' : 'Knowledge graph'} is in another window</strong><button className="button" onClick={() => onViewFocus?.(mode)}>Show window</button><button className="button secondary" onClick={() => onViewDock?.(mode)}>Dock here</button></div> : renderMode(mode)}
      <div ref={chatHostRef} />
    </div>
    {Object.entries(popoutTargets).filter(([id]) => id.startsWith('view:')).map(([id, target]) => createPortal(<div className="popout-view library-view" key={id}>
      <div className="popout-heading"><strong>{displayName} · {id.slice(5) === 'recipe' ? 'Node modeller' : id.slice(5) === 'three' ? '3D' : id.slice(5) === 'source' ? 'MT source' : id.slice(5) === 'configure' ? 'Configure' : 'Knowledge graph'}</strong><button className="icon-button" title="Dock view" onClick={() => onViewDock?.(id.slice(5))}><PanelTopClose size={16} /></button></div>
      {renderMode(id.slice(5), true)}</div>, target))}
    {Object.entries(popoutTargets).filter(([id]) => id.startsWith('panel:')).map(([id, target]) => createPortal(<div className={`popout-panel popout-panel-${id.slice(6)}`} key={id}>
      <div className="popout-heading"><strong>{displayName} · {id.slice(6)}</strong><button className="icon-button" title="Dock panel" onClick={() => onPanelDock?.(id.slice(6))}><PanelTopClose size={16} /></button></div>
      <div className="popout-panel-content">{panelContent(id.slice(6))}</div></div>, target))}
    {createPortal(<ChatPanel visible={rightPanel === 'chat' || Boolean(popoutTargets['panel:chat'])} compact sourcePath={sourcePath} classId={document.entry.class_id} source={editing.source || document.source}
      saveReceipt={saveReceipt}
      selectedSymbol={selectedMtSymbol || fullGeometrySymbol(geometry.geometry_objects?.find(object => object.id === selectedObjectId)?.definition?.mt_symbol)}
      geometryItems={chatGeometryItems}
      onGeometrySelectionChange={setReviewSelectedSymbols}
      onSelectSymbol={selectSymbol}
      blocked={editing.pending || Boolean(validationError)}
      reusePlan={reusePlan} onReusePlan={value => { setReusePlan(value); setReuseStep(value?.steps[0]?.id || null); }} onReuseStep={setReuseStep}
      onReuseApplied={(result, alias) => { editing.acceptSaved(result.workspace); locateReuse(alias, null, result.workspace.geometry.geometry_objects); setReusePlan(null); setReuseStep(null); setNotice('Reusable group applied and MT file saved.'); window.dispatchEvent(new Event('mt-library-changed')); }}
      onReuseUndone={result => { editing.acceptSaved(result.workspace); setSelectedObjectId(null); setSelectedMtSymbol(null); setNodeFocusRequest(null); setNotice('Reusable group change undone.'); window.dispatchEvent(new Event('mt-library-changed')); }}
      onLocateReuse={locateReuse}
      onProfileFocus={setProfileFocus}
      onInsertDraft={plan => { setProfileFocus(null); editing.editSource(plan.proposed_source); setNotice(`${plan.label} added to the unsaved MT draft. Review it in MT source and save when ready.`); onShowSource?.(); }}
      onShowObject={symbol => {
        const object = geometry.geometry_objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === symbol);
        if (object) selectSymbol(symbol);
        onShowSource?.();
      }} />, chatContainer.current)}
  </section>;
}

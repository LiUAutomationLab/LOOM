import React, { useCallback, useEffect, useState } from 'react';
import { Code2, Copy, RefreshCw, Save, Trash2 } from 'lucide-react';
import { api } from './model.js';
import NodeModeller from './NodeModeller.jsx';
import ThreeWireframe from './ThreeWireframe.jsx';
import ChatPanel from './ChatPanel.jsx';
import ModelSource, { ModelHistoryButtons } from './ModelSource.jsx';
import useModelEditing from './useModelEditing.js';
import { DockTabs, StructureList } from './WorkspaceDock.jsx';
const fullGeometrySymbol = value => value ? (value.startsWith('geometry.') ? value : 'geometry.' + value.replace(/^geometryObjects\./, '')) : '';
export default function LibraryWorkspace({
  sourcePath,
  mode,
  rightPanel,
  onRightPanelChange,
  setNotice,
  setProblems,
  onDirtyChange,
  onShowSource,
  onDelete
}) {
  const [document, setDocument] = useState(null),
    [geometry, setGeometry] = useState(null);
  const [preview, setPreview] = useState(null),
    [positions, setPositions] = useState({});
  const [error, setError] = useState(''),
    [refresh, setRefresh] = useState(0);
  const [selectedObjectId, setSelectedObjectId] = useState(null),
    [saving, setSaving] = useState(false);
  const workspaceId = 'library:' + sourcePath;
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
  useEffect(() => {
    let cancelled = false;
    setDocument(null);
    setGeometry(null);
    setPreview(null);
    setPositions({});
    setError('');
    setSelectedObjectId(null);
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
  const selectObject = useCallback(id => {
    setSelectedObjectId(id);
    if (id) onRightPanelChange('inspector');
  }, [onRightPanelChange]);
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
  if (!document || !geometry) return <div className="library-message" role={error ? 'alert' : 'status'}>{error || 'Loading MT workspace...'}</div>;
  const saveFile = async () => {
    if (editing.pending || editing.locked || editing.error || document.compilation_error || !editing.source) return;
    setSaving(true);
    try {
      const result = await api('/api/library/save', {
        method: 'POST',
        body: JSON.stringify({
          source_path: sourcePath,
          source: editing.source,
          content_hash: document.content_hash,
          node_positions: positions
        })
      });
      editing.acceptSaved(result);
      setNotice('MT file saved.');
      window.dispatchEvent(new Event('mt-library-changed'));
      return result;
    } catch (failure) {
      setProblems([failure.message]);
    } finally {
      setSaving(false);
    }
  };
  const validationError = editing.error || document.compilation_error;
  const warnings = [...new Set([validationError, document.node_edit_error, ...(document.warnings || [])].filter(Boolean))];
  const source = <ModelSource architecture={document.architecture} editor={editing} validationError={validationError} setNotice={setNotice} selectedObjectId={selectedObjectId} title={document.entry.name} filename={sourcePath.split('/').pop()} onSave={saveFile} saving={saving} saveLabel="Save MT file" />;
  const product = <div className="library-file-details"><h2>{document.entry.name}</h2><p className="library-path">{document.entry.source_path}</p>
    <p>{document.entry.summary}</p><span>{document.entry.kind}</span></div>;
  const structure = <StructureList groups={[{
    label: 'Objects / Modules',
    items: (preview?.recipe || document.recipe).objects
  }, {
    label: 'Parameters',
    items: geometry.parameters
  }]} onSelect={item => selectObject(item.id)} />;
  const dock = <DockTabs value={rightPanel} onChange={onRightPanelChange} />;
  return <section className={`library-model-workspace ${warnings.length ? 'with-warnings' : ''}`} aria-label="Library MT workspace" data-source-path={sourcePath}>
    <div className="library-model-toolbar"><Code2 size={16} /><span className="library-workspace-path" title={document.entry.source_absolute_path || sourcePath}>{sourcePath}</span>
      <button className="icon-button" title="Copy MT file path" onClick={() => navigator.clipboard.writeText(document.entry.source_absolute_path || sourcePath).then(() => setNotice('MT file path copied.')).catch(() => setProblems(['Could not copy the MT file path.']))}><Copy size={15} /></button>
      <span className="status">{dirty ? 'Modified' : 'MT source'}</span>
      <ModelHistoryButtons editor={editing} />
      <button className="icon-button" title="Save library MT file" disabled={saving || editing.locked || editing.pending || Boolean(validationError)} onClick={saveFile}><Save size={15} /></button>
      <button className="icon-button" title="Reload MT file" onClick={() => {
        if (dirty && !window.confirm('Discard unsaved MT changes?')) return;
        onDirtyChange?.(false);
        setRefresh(value => value + 1);
      }}><RefreshCw size={15} /></button>
      {sourcePath.startsWith('User Library/') && <button className="icon-button" title="Delete this MT file" onClick={() => onDelete?.(sourcePath)}><Trash2 size={15} /></button>}</div>
    {warnings.length > 0 && <div className="workspace-warnings" role="alert">{warnings.map(warning => <div key={warning}>{warning}</div>)}</div>}
    <ChatPanel visible={mode === 'chat'} sourcePath={sourcePath} source={editing.source || document.source}
      selectedSymbol={fullGeometrySymbol(geometry.geometry_objects?.find(object => object.id === selectedObjectId)?.definition?.mt_symbol)}
      blocked={editing.pending || Boolean(validationError)}
      onShowObject={symbol => {
        const object = geometry.geometry_objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === symbol);
        if (object) selectObject(object.id);
        onShowSource?.();
      }} />
    {mode === 'chat' ? null : mode === 'source' ? <main className="workspace source-workspace">{source}<aside className="inspector">{dock}{rightPanel === 'structure' ? structure : product}</aside></main> : mode === 'three' ? <ThreeWireframe designId={workspaceId} componentId={geometry.component_id} geometryScope="component" geometry={geometry} geometryRevision={0} recipePreview={preview || {
      designId: workspaceId,
      recipe: document.recipe
    }} libraryPreviewPath={sourcePath} librarySource={editing.source} onParameterChange={changeParameter} onReset={() => setGeometry(document.geometry)} saving={saving} catalog={document.catalog} selectedObjectId={selectedObjectId} onObjectSelect={selectObject} onCreateGroup={sourcePath.startsWith('User Library/') ? createGroup : null} previewGeometry={editing.hasSourceEdits} editingLocked={editing.locked || editing.pending || saving} onShowSource={() => onShowSource?.()} dockHeader={dock} rightPanelContent={rightPanel === 'structure' ? structure : rightPanel === 'product' ? product : null} /> : <NodeModeller designId={workspaceId} componentId={geometry.component_id} setNotice={setNotice} setProblems={setProblems} onRecipeChange={setPreview} initialRecipePreview={preview} workspacePreview={document} initialPreviewLayout={positions} onPreviewLayoutChange={rememberLayout} sourcePanel={source} rightPanel={rightPanel} onRightPanelChange={onRightPanelChange} productPanel={product} geometryRevision={0} geometryParameters={geometry.parameters} onParameterChange={changeParameter} geometry={geometry} selectedObjectId={selectedObjectId} onObjectSelect={selectObject} modelEpoch={editing.modelEpoch} editingLocked={editing.locked || saving || Boolean(validationError || document.node_edit_error)} extractionBlocked={editing.pending || Boolean(validationError || document.node_edit_error) || saving} workingSource={editing.source} onExtractionSaved={editing.acceptSaved} />}
  </section>;
}

import React, { useEffect, useRef, useState } from 'react';
import { ArrowUp, Check, Code2, Crosshair, GitBranch, MessageSquare, Network, Plus, RotateCcw, Settings2, X } from 'lucide-react';
import { api } from './model.js';
import ChatModelSettings from './ChatModelSettings.jsx';
import SolidCompositionEvidence from './SolidCompositionEvidence.jsx';
import RepeatEvidence from './RepeatEvidence.jsx';
import EditEvidence from './EditEvidence.jsx';
import ExternalModelPanel from './ExternalModelPanel.jsx';
import AgentActivity from './AgentActivity.jsx';

function GroupBetweenEvidence({ result, payload, stale, onInsertDraft }) {
  const group = result.group_between;
  const suggestion = group.suggestion;
  const [alias, setAlias] = useState(suggestion?.alias || '');
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!suggestion || suggestion.existing_instance) return null;
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/construction/group-between/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        template_path: result.methods[0].source_path, providers: suggestion.providers, alias
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-construction">
    <div className="chat-match"><strong>{group.requested[0]} → {group.requested[1]}</strong>
      <p>{result.methods[0].qualified_name}</p>
      <dl>{Object.entries(suggestion.bindings).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
    </div>
    <div className="chat-construction-fields"><label>Instance <input value={alias} onChange={event => { setAlias(event.target.value); setPreview(null); }} /></label></div>
    <p className="chat-hint">The preview checks four connecting lines and adds missing ribs and outputs to the production assembly when its existing group can identify it.</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview group between ribs'}</button>
    {preview && <div className="chat-construction-preview"><pre>{preview.block}</pre>
      <p>Compiled · {preview.verification.added_lines} new lines · existing wireframe preserved{preview.assembly_membership_added ? ' · ' + preview.assembly_members_added.length + ' assembly members added' : ' · no production assembly identified'}</p>
      <button className="button primary" disabled={stale || busy} onClick={() => onInsertDraft?.(preview)}>Add to MT draft</button>
    </div>}
  </div>;
}

function ConstructionEvidence({ result, payload, stale, onInsertDraft }) {
  const suggestion = result.suggestion;
  const [alias, setAlias] = useState(suggestion?.alias || '');
  const [label, setLabel] = useState(suggestion?.label || '');
  const [bindings, setBindings] = useState(suggestion?.bindings || {});
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (!suggestion) return <p className="chat-hint">Select an existing instance of this method to copy its bindings.</p>;
  const update = (port, value) => { setBindings(current => ({ ...current, [port]: value })); setPreview(null); };
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/construction/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        target_symbol: suggestion.source_symbol, alias, label, bindings
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-construction">
    <details className="chat-match"><summary>Existing {result.instances.length} instances <span>{result.methods[0]?.qualified_name}</span></summary>
      {result.instances.map(instance => <div className="chat-construction-instance" key={instance.symbol}>
        <strong>{instance.label}</strong><code>{instance.symbol}</code><span>{instance.bindings.ox || Object.entries(instance.bindings).find(([key]) => key.startsWith('o'))?.[1]}</span>
      </div>)}
      <p>Target bindings</p><dl>{Object.entries(result.instances.find(item => item.symbol === suggestion.source_symbol)?.bindings || {}).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
      <p className="chat-hint">Configuration: {suggestion.configuration_parameters.join(', ') || 'none'}. Existing connections: {result.instances.find(item => item.symbol === suggestion.source_symbol)?.consumers.join(', ') || 'none'}.</p>
    </details>
    <div className="chat-construction-fields"><label>Instance <input value={alias} onChange={event => { setAlias(event.target.value); setPreview(null); }} /></label>
      <label>Label <input value={label} onChange={event => { setLabel(event.target.value); setPreview(null); }} /></label>
      {Object.entries(bindings).map(([port, value]) => <label key={port}>{port}<input value={value} onChange={event => update(port, event.target.value)} /></label>)}
    </div>
    <p className="chat-hint">Only the profile is copied. Rails and assembly membership are unchanged.</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview new instance'}</button>
    {preview && <div className="chat-construction-preview"><pre>{preview.block}</pre>
      <p>Compiled · {preview.verification.added_points} new points · {preview.verification.added_lines} new lines · existing wireframe preserved</p>
      <button className="button primary" disabled={stale || busy} onClick={() => onInsertDraft?.(preview)}>Add to MT draft</button>
    </div>}
  </div>;
}

function ClarificationEvidence({ result, selectedSymbols, geometryItems, onRemoveSymbol, onClearSymbols, onClarify, canSend, stale }) {
  const method = result.methods.length === 1 ? result.methods[0] : null;
  const candidates = new Map(geometryItems.map(item => [item.symbol, item]));
  const selected = selectedSymbols.filter(symbol => candidates.has(symbol));
  return <div className="chat-methods chat-clarification">
    {method && <p><strong>{method.qualified_name}</strong> · {(method.signature.outputs || [method.signature.output]).filter(Boolean).map(port => `${port.name}: ${port.type}`).join(', ') || 'Method output'}</p>}
    <p>{result.candidate_count} existing geometry elements in this MT file.</p>
    <div className="chat-selected-heading"><strong>Selected geometry</strong>
      {selected.length > 0 && <button className="icon-button" title="Clear geometry selection" onClick={onClearSymbols}><X size={14} /></button>}</div>
    {selected.length ? <ol className="chat-selected-list">{selected.map(symbol => <li key={symbol}>
      <span><strong>{candidates.get(symbol).label}</strong><small>{candidates.get(symbol).type} · {symbol}</small></span>
      <button className="icon-button" title={`Remove ${symbol} from selection`} onClick={() => onRemoveSymbol(symbol)}><X size={13} /></button>
    </li>)}</ol> : <p className="chat-hint">Click points or lines in 3D, Node, or the current-MT knowledge graph.</p>}
    <button className="button" disabled={!canSend || stale || !selected.length} onClick={onClarify}>
      <Crosshair size={14} />{result.requested_operation === 'add' ? 'Review placement reference' : 'Review selected geometry'}
    </button>
    {result.selected && <details className="chat-match"><summary>References to {result.selected.display_name}</summary>
      {result.selected_consumers.length ? <ul>{result.selected_consumers.map((item, index) =>
        <li key={`${item.symbol}:${item.slot}:${index}`}><code>{item.symbol}</code> · {item.slot}</li>)}</ul>
        : <p>No referring bindings found in this indexed snapshot.</p>}
      {result.consumer_count > result.selected_consumers.length && <p>Showing the first {result.selected_consumers.length} of {result.consumer_count} bindings.</p>}
    </details>}
  </div>;
}

function CompletionEvidence({ result, selectedSymbols, onUseLoop, onInsertDraft, onProfileFocus, payload, sourceHash, stale }) {
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const selectionKey = selectedSymbols.join('|');
  useEffect(() => { setPreview(null); setError(''); onProfileFocus?.(null); }, [selectionKey, payload.source]);
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    try {
      setPreview(await api('/api/profile-replacement/preview', { method: 'POST', body: JSON.stringify({
        project: payload.project, source_path: payload.source_path, source: payload.source,
        source_hash: result.source_hash, selected_symbols: selectedSymbols
      }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="chat-methods chat-completion">
    {result.candidates.map((candidate, index) => {
      const members = [...candidate.lines, ...candidate.points];
      const allSelected = selectedSymbols.length === members.length && members.every(symbol => selectedSymbols.includes(symbol));
      return <article className="chat-match" key={candidate.lines.join(':')}>
      <strong>{result.selection_status === 'complete' ? 'Complete boundary' : `Profile loop ${index + 1}`}</strong>
      <span>{candidate.lines.length} lines · {candidate.points.length} points</span>
      <p>Selected here: {[...candidate.matched_lines, ...candidate.matched_points].map(value => value.replace('geometry.', '')).join(', ')}</p>
      {candidate.inferred_points.length > 0 && <p>Points from selected lines: {candidate.inferred_points.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {candidate.missing_lines.length > 0 && <p>Suggested lines: {candidate.missing_lines.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {candidate.missing_points.length > 0 && <p>Suggested points: {candidate.missing_points.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {!candidate.missing_lines.length && !candidate.missing_points.length && <p>No boundary members are missing.</p>}
      {candidate.outside_selection.length > 0 && <p>Outside this loop: {candidate.outside_selection.map(value => value.replace('geometry.', '')).join(', ')}</p>}
      {(candidate.missing_lines.length > 0 || candidate.missing_points.length > 0) && <details><summary>Producer dependencies</summary><ul>{[...candidate.missing_lines, ...candidate.missing_points].map(symbol =>
        <li key={symbol}><code>{symbol}</code> ← {[...(result.dependencies[symbol]?.inputs || []), ...(result.dependencies[symbol]?.references || [])].join(', ') || 'No indexed inputs'}</li>)}</ul></details>}
      {allSelected ? <div className="chat-completion-actions"><p className="chat-selection-confirmation" role="status">{members.length} loop members selected for review. MT source unchanged.</p>
        <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview RectangleProfile2 replacement'}</button></div>
        : <button className="button" disabled={stale} onClick={() => onUseLoop(candidate)}>Select all loop members</button>}
    </article>; })}
    {error && <p className="chat-error" role="alert">{error}</p>}
    {preview && <section className="chat-profile-plan" aria-label="RectangleProfile2 replacement preview">
      <strong>{preview.label} · {preview.plane} plane</strong>
      <p>The 3D line geometry is unchanged in {preview.verification.parameter_cases.length} parameter cases. Four template corner points coincide with the preserved originals.</p>
      <ol>{preview.steps.map((step, index) => <li key={step.id} onMouseEnter={() => onProfileFocus?.(step)} onMouseLeave={() => onProfileFocus?.(null)}>
        <span>{index + 1}</span><div><strong>{step.title}</strong><small>{step.detail}</small></div>
      </li>)}</ol>
      <details><summary>Bindings and exact MT diff</summary><dl>{Object.entries(preview.bindings).map(([port, value]) =>
        <React.Fragment key={port}><dt>{port}</dt><dd><code>{value}</code></dd></React.Fragment>)}</dl>
        <pre>{preview.diff}</pre></details>
      <p>Existing lines redirected: {Object.entries(preview.output_map).map(([old, replacement]) => `${old} → ${replacement}`).join('; ')}.</p>
      <button className="button primary" disabled={stale || busy || preview.source_hash !== sourceHash}
        onClick={() => { onProfileFocus?.(null); onInsertDraft?.(preview); }}>Add verified replacement to MT draft</button>
    </section>}
    {result.candidate_count > result.candidates.length && <p className="chat-hint">Showing {result.candidates.length} of {result.candidate_count} possible loops.</p>}
  </div>;
}

function Evidence({ observation, question, selectedSymbols, geometryItems, onRemoveSymbol, onClearSymbols, onUseLoop, onClarify, canSend, onPreview, onLocateReuse, onInsertDraft, onProfileFocus, previewBusy, sourceHash, stale, payload, saveReceipt }) {
  const { skill, result } = observation;
  if (skill === 'propose_edit') return <EditEvidence result={result}
    stale={stale || (result.source_hash && result.source_hash !== sourceHash)} onInsertDraft={onInsertDraft} />;
  if (result.error) return <p className="chat-error">{result.error}</p>;
  if (skill === 'match_group') return <div className="chat-matches">
    {(result.existing_instance_providers || []).length > 0 && <div className="chat-existing"><strong>Already in this model</strong>
      {result.existing_instance_providers.map(row => <div key={row.instance}><span>{row.instance.replace('geometry.', '')}<small>{row.providers.map(value => value.replace('geometry.', '')).join(' → ')}</small></span>
        <button className="icon-button" title={`Locate ${row.instance} in node modeller`} disabled={stale} onClick={() => onLocateReuse?.(row.instance.replace('geometry.', ''), 'nodes')}><Network size={14} /></button>
        <button className="icon-button" title={`Locate ${row.instance} in MT source`} disabled={stale} onClick={() => onLocateReuse?.(row.instance.replace('geometry.', ''), 'source')}><Code2 size={14} /></button></div>)}</div>}
    {result.candidates.map(candidate => <article className="chat-match" key={candidate.candidate_id}>
      <strong>{candidate.providers.map(value => value.replace('geometry.', '')).join(' → ')}</strong>
      <span>{candidate.output_map.length} rails · {new Set(candidate.output_map.flatMap(output => output.consumers.map(consumer => consumer.target))).size} consumer</span>
      <button className="button chat-preview-button" disabled={stale || previewBusy} onClick={() => onPreview(result, candidate)}>{previewBusy ? 'Preparing…' : 'Preview plan'}</button>
    </article>)}
  </div>;
  if (skill === 'find_producers') return <div className="chat-methods">{result.methods.map(method => <details className="chat-match" key={method.qualified_name}>
    <summary>{method.qualified_name} <span>{method.execution_support || 'Definition only'}</span></summary>
    <p>{method.source_path}</p>
    <ul>{method.inputs.map(input => <li key={input.symbol_path}><code>{input.symbol_path.replace('methodSignature.', '')}</code>: {input.mt_type}{input.optional ? ' (optional)' : ''}
      {input.direction === 'Input' && result.prerequisites[input.mt_type] && <span> · Producers: {result.prerequisites[input.mt_type].map(row => row.qualified_name).join(', ')}</span>}
    </li>)}</ul>
    {method.runtime_requirements.map((requirement, index) => <p key={index}>{requirement.display_name}</p>)}
  </details>)}<p className="chat-hint">{result.limitation}{result.truncated ? ' Results are limited; narrow the requested type for further review.' : ''}</p></div>;
  if (skill === 'class_contract') return null;
  if (skill === 'plan_construction' && result.repeat) return <RepeatEvidence
    repeat={result.repeat} payload={payload} stale={stale} onInsertDraft={onInsertDraft} />;
  if (skill === 'plan_construction' && result.composition) return <SolidCompositionEvidence
    composition={result.composition} payload={payload} stale={stale} onInsertDraft={onInsertDraft} saveReceipt={saveReceipt} />;
  if (skill === 'plan_construction') return result.group_between
    ? <GroupBetweenEvidence result={result} payload={payload} stale={stale} onInsertDraft={onInsertDraft} />
    : <ConstructionEvidence result={result} payload={payload} stale={stale} onInsertDraft={onInsertDraft} />;
  if (skill === 'clarify_geometry') return <ClarificationEvidence result={result} selectedSymbols={selectedSymbols}
    geometryItems={geometryItems} onRemoveSymbol={onRemoveSymbol} onClearSymbols={onClearSymbols} canSend={canSend} stale={stale}
    onClarify={() => onClarify(question, result.requested_operation === 'replace_existing' ? 'complete' : 'clarify')} />;
  if (skill === 'trace_geometry_completion') return <CompletionEvidence result={result} selectedSymbols={selectedSymbols} onUseLoop={onUseLoop}
    onInsertDraft={onInsertDraft} onProfileFocus={onProfileFocus} payload={payload} sourceHash={sourceHash} stale={stale} />;
  return <details className="chat-raw"><summary>Model objects and connections{result.truncated ? ' (limited view)' : ''}</summary>
    <pre>{JSON.stringify({ objects: result.objects, parameters: result.parameters, connections: result.connections }, null, 2)}</pre>
  </details>;
}

const LIBRARY_TOOLS = '__library_tools__';

export default function ChatPanel({ visible, compact = false, sourcePath, classId, source, selectedSymbol, blocked, onShowObject,
  onSelectSymbol, onGeometrySelectionChange, geometryItems = [], reusePlan, onReusePlan, onReuseStep, onReuseApplied, onReuseUndone, onLocateReuse, onInsertDraft, onProfileFocus, saveReceipt }) {
  const fileProject = sourcePath.startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [status, setStatus] = useState(null), [selectedProject, setProject] = useState(fileProject);
  const project = fileProject || selectedProject;
  const [context, setContext] = useState(null), [template, setTemplate] = useState('');
  const [turns, setTurns] = useState([]), [threads, setThreads] = useState([]), [threadId, setThreadId] = useState(null);
  const [text, setText] = useState(''), [pending, setPending] = useState(false), [loading, setLoading] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [models, setModels] = useState([]), [selectedModel, setSelectedModel] = useState('');
  const [modelsLoading, setModelsLoading] = useState(false), [modelError, setModelError] = useState('');
  const [modelsRevision, setModelsRevision] = useState(0);
  const [error, setError] = useState(''), [contextError, setContextError] = useState('');
  const [outputType, setOutputType] = useState('Line');
  const [selectedSymbols, setSelectedSymbols] = useState([]);
  const [selectionActive, setSelectionActive] = useState(false);
  useEffect(() => { onGeometrySelectionChange?.(selectionActive ? selectedSymbols : []); }, [selectionActive, selectedSymbols, onGeometrySelectionChange]);
  const [contextOpen, setContextOpen] = useState(false);
  const [planBusy, setPlanBusy] = useState(false), [planError, setPlanError] = useState('');
  const [selectedStep, setSelectedStep] = useState(null);
  const [undoReceipt, setUndoReceipt] = useState(null);
  const [refreshAfterSave, setRefreshAfterSave] = useState('');
  const messagesRef = useRef(null), scopeRef = useRef('');
  const payload = { project, source_path: sourcePath, source, selected_symbol: selectedSymbol, template_path: template };
  const enabledProjects = (status?.projects || []).filter(row => row.enabled);
  const activeProjectId = enabledProjects.find(row => row.name === project)?.project_id;
  const storageKey = classId?.length === 32
    ? `mt-chat:${activeProjectId}:${classId}`
    : `mt-chat:${project}:${sourcePath}`;
  const enabled = enabledProjects.some(row => row.name === project);
  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => api('/api/chat/status').then(value => {
      if (controller.signal.aborted) return;
      setStatus(value);
      if (!fileProject) setProject(current => current || value.projects.find(row => row.enabled)?.name || '');
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message); });
    refresh(); window.addEventListener('mt-library-changed', refresh);
    return () => { controller.abort(); window.removeEventListener('mt-library-changed', refresh); };
  }, [fileProject, visible]);
  useEffect(() => {
    if (!visible || !status) return;
    const controller = new AbortController();
    setModelsLoading(true); setModelError('');
    api('/api/chat/models', { signal: controller.signal }).then(value => {
      setModels(value.models);
      setModelError(value.local_error || '');
      setSelectedModel(current => {
        if (current) return current;
        let remembered = '';
        try { remembered = localStorage.getItem('loom:ollama-model') || ''; } catch { /* Browser storage may be disabled. */ }
        const available = name => name === LIBRARY_TOOLS || value.models.some(model => (model.id || model.name) === name && model.tools !== false);
        return available(remembered) ? remembered : available(value.default_model) ? value.default_model : LIBRARY_TOOLS;
      });
    }).catch(failure => {
      if (failure.name === 'AbortError') return;
      setModels([]);
      setModelError(failure.message);
    })
      .finally(() => { if (!controller.signal.aborted) setModelsLoading(false); });
    return () => controller.abort();
  }, [visible, Boolean(status), status?.provider, status?.model, modelsRevision]);
  const chooseModel = name => {
    setSelectedModel(name); setError('');
    try { localStorage.setItem('loom:ollama-model', name); } catch { /* The selection still works for this session. */ }
  };
  useEffect(() => {
    setTemplate(''); setContext(null); setContextError(''); setError('');
    setSelectedSymbols([]); setSelectionActive(false);
    setUndoReceipt(null);
    setRefreshAfterSave('');
    setTurns([]); setThreads([]); setThreadId(null);
    setRestoring(false);
    scopeRef.current = storageKey;
    if (!project || !enabled) return;
    setRestoring(true);
    const controller = new AbortController();
    const remembered = sessionStorage.getItem(storageKey);
    const list = api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath }), signal: controller.signal })
      .then(value => setThreads(value.threads)).catch(failure => { if (failure.name !== 'AbortError') setError(failure.message); });
    const restore = remembered ? api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: remembered }), signal: controller.signal })
      .then(value => { setThreadId(value.thread_id); setTurns(value.turns); })
      .catch(failure => { if (failure.name !== 'AbortError') sessionStorage.removeItem(storageKey); }) : Promise.resolve();
    Promise.all([list, restore]).finally(() => { if (!controller.signal.aborted) setRestoring(false); });
    return () => controller.abort();
  }, [project, sourcePath, enabled, storageKey]);
  const hasGeometrySelectionRequest = turns.at(-1)?.observations?.some(item =>
    ['clarify_geometry', 'trace_geometry_completion'].includes(item.skill) && !item.result?.error);
  useEffect(() => { setSelectionActive(false); setSelectedSymbols([]); }, [source]);
  useEffect(() => {
    if (!selectionActive || !selectedSymbol?.startsWith('geometry.')) return;
    if (geometryItems.some(item => item.symbol === selectedSymbol)) {
      setSelectedSymbols(current => current.includes(selectedSymbol) ? current : [...current, selectedSymbol]);
    }
  }, [selectedSymbol, selectionActive, storageKey, geometryItems]);
  useEffect(() => {
    if (!visible || !enabled || !status?.graph_available || blocked) {
      setLoading(false);
      setContext(null);
      return;
    }
    const controller = new AbortController();
    setLoading(true); setContextError('');
    api('/api/chat/context', { method: 'POST', body: JSON.stringify(payload), signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setContext(value); })
      .catch(failure => { if (!controller.signal.aborted) { setContext(null); setContextError(failure.message); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [visible, project, sourcePath, source, selectedSymbol, template, enabled, status?.graph_available, blocked]);
  useEffect(() => {
    if (!visible || !messagesRef.current) return;
    const viewport = messagesRef.current;
    const answer = [...viewport.querySelectorAll('.chat-turn .chat-answer')].at(-1);
    if (answer) viewport.scrollTop += answer.getBoundingClientRect().top - viewport.getBoundingClientRect().top;
  }, [turns.length, visible]);

  const activeModel = models.find(model => (model.id || model.name) === selectedModel);
  const modelReady = selectedModel === LIBRARY_TOOLS ||
    (!modelsLoading && activeModel && activeModel.tools !== false && activeModel.key_configured !== false);
  const canInspect = enabled && status?.graph_available && !blocked && !pending && !loading && !restoring && Boolean(context) && !contextError;
  const canSend = canInspect && modelReady;
  const readinessMessage = !status ? 'Loading assistant settings…'
    : !enabled ? 'This project is excluded from Assistant knowledge queries. New projects created in LOOM are included automatically.'
    : !status.graph_available ? 'Install the chat dependencies to enable the Assistant.'
    : blocked ? 'Waiting for the current MT edit to validate. Check the MT source error panel if validation fails.'
    : contextError ? contextError
    : loading ? 'Reading the current MT model…'
    : restoring ? 'Restoring this model’s conversation…'
    : !context ? 'Waiting for the current MT model.'
    : !modelReady ? 'Local inspection is ready. Choose an available model or Library tools to send a chat message.'
    : '';
  const send = async (message, action, preserveDraft = false) => {
    const inspect = action === 'inspect';
    if (!(inspect ? canInspect : canSend) || !message.trim()) return;
    const requestScope = storageKey;
    setPending(true); setError(''); if (!preserveDraft) setText('');
    try {
      const value = await api('/api/chat/message', { method: 'POST', body: JSON.stringify({ ...payload, selected_symbols: selectedSymbols,
        model: inspect || selectedModel === LIBRARY_TOOLS ? '' : selectedModel,
        thread_id: threadId, message, action, output_type: action === 'producers' ? outputType : undefined }) });
      if (scopeRef.current !== requestScope) return;
      setThreadId(value.thread_id); sessionStorage.setItem(storageKey, value.thread_id);
      setTurns(current => [...current, { question: message, ...value }]);
      setThreads(current => current.some(item => item.thread_id === value.thread_id) ? current : [{ thread_id: value.thread_id, title: message }, ...current]);
      const reviewRequested = value.observations?.some(item =>
        ['clarify_geometry', 'trace_geometry_completion'].includes(item.skill) && !item.result?.error);
      setSelectionActive(Boolean(reviewRequested));
      if (!reviewRequested) setSelectedSymbols([]);
    } catch (failure) {
      if (scopeRef.current === requestScope) { setError(failure.message); setText(message); }
    } finally { setPending(false); }
  };
  useEffect(() => {
    if (!refreshAfterSave || !canSend || context?.source_hash !== refreshAfterSave) return;
    setRefreshAfterSave('');
    send('Find remaining places where this reusable group can replace matching constructions.', 'match', true);
  }, [refreshAfterSave, canSend, context?.source_hash]);
  const previewReuse = async (matches, candidate) => {
    if (planBusy) return;
    setPlanBusy(true); setPlanError('');
    try {
      const plan = await api('/api/reuse/preview', { method: 'POST', body: JSON.stringify({ ...payload,
        template_path: matches.template_path, candidate_id: candidate.candidate_id }) });
      onReusePlan(plan); setSelectedStep(plan.steps[0]?.id || null);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const applyReuse = async () => {
    if (!reusePlan || planBusy || !window.confirm(`Apply ${reusePlan.candidate_id}? This will remove ${reusePlan.removed_symbols.length} redundant rail declarations and save the MT file.`)) return;
    setPlanBusy(true); setPlanError('');
    try {
      const result = await api('/api/reuse/apply', { method: 'POST', body: JSON.stringify({ ...payload,
        template_path: reusePlan.template_path, candidate_id: reusePlan.candidate_id,
        plan_id: reusePlan.plan_id, approved: true }) });
      onReuseApplied(result, reusePlan.candidate_id); setSelectedStep(null);
      setUndoReceipt({ undo_id: result.undo_id, content_hash: result.content_hash, source_path: result.source_path, alias: reusePlan.candidate_id });
      setRefreshAfterSave(result.content_hash);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const undoReuse = async () => {
    if (!undoReceipt || planBusy) return;
    setPlanBusy(true); setPlanError('');
    try {
      const result = await api('/api/reuse/undo', { method: 'POST', body: JSON.stringify({
        project, source_path: sourcePath, undo_id: undoReceipt.undo_id }) });
      onReuseUndone(result); setUndoReceipt(null);
      setRefreshAfterSave(result.content_hash);
    } catch (failure) { setPlanError(failure.message); }
    finally { setPlanBusy(false); }
  };
  const planStale = Boolean(reusePlan && (reusePlan.source_hash !== context?.source_hash || reusePlan.source_set_hash !== context?.source_set_hash));
  const chooseThread = async id => {
    setSelectedSymbols([]); setSelectionActive(false); onSelectSymbol?.(null);
    setError('');
    if (!id) { setThreadId(null); setTurns([]); sessionStorage.removeItem(storageKey); return; }
    setPending(true);
    try {
      const value = await api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: id }) });
      setThreadId(value.thread_id); setTurns(value.turns); sessionStorage.setItem(storageKey, value.thread_id);
    } catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  };
  const endGeometrySelection = () => {
    setSelectionActive(false); setSelectedSymbols([]);
    onSelectSymbol?.(null); onProfileFocus?.(null);
  };
  const insertDraft = plan => { endGeometrySelection(); onInsertDraft?.(plan); };
  return <section className={`mt-chat ${compact ? 'compact' : ''}`} style={visible ? undefined : { display: 'none' }} aria-label="MT project chat">
    <section className="chat-conversation">
      <header className="chat-heading"><MessageSquare size={19} /><div><h2>{compact ? 'Assistant' : 'Project assistant'}</h2><p>{selectedModel === LIBRARY_TOOLS ? 'Library tools' : activeModel?.name || 'Choose a model'}{compact ? '' : ' · Read-only'}</p></div>
        <select aria-label="Conversation" value={threadId || ''} disabled={pending || restoring} onChange={event => chooseThread(event.target.value)}><option value="">{compact ? 'New' : 'New conversation'}</option>{threads.map(item => <option key={item.thread_id} value={item.thread_id}>{item.title?.slice(0, 60) || 'Conversation'}</option>)}</select>
        <button className="icon-button" title="New conversation" disabled={pending || restoring} onClick={() => chooseThread('')}><Plus size={16} /></button>
        <ChatModelSettings disabled={pending} onChange={() => setModelsRevision(value => value + 1)} />
        {selectionActive ? <button className="icon-button" title="Finish geometry selection" onClick={endGeometrySelection}><X size={16} /></button>
          : hasGeometrySelectionRequest && turns.at(-1)?.context?.source_hash === context?.source_hash
            ? <button className="icon-button" title="Resume geometry selection" onClick={() => setSelectionActive(true)}><Crosshair size={16} /></button> : null}
        {compact && <button className="icon-button" title="Chat context and tools" aria-expanded={contextOpen} onClick={() => setContextOpen(value => !value)}><Settings2 size={16} /></button>}
        <div className="chat-model-picker">
          <label><span>Model</span><select aria-label="Assistant model" value={selectedModel} disabled={pending || modelsLoading} onChange={event => chooseModel(event.target.value)}>
            <option value="" disabled>{modelsLoading ? 'Loading models…' : 'Choose a model'}</option>
            <option value={LIBRARY_TOOLS}>Library tools (no model)</option>
            {selectedModel && selectedModel !== LIBRARY_TOOLS && !activeModel && <option value={selectedModel} disabled>Selected model unavailable</option>}
            {models.map(model => <option key={model.id || model.name} value={model.id || model.name} disabled={model.tools === false || model.key_configured === false}>{model.provider_label || 'Ollama'} · {model.name}{model.tools === false ? ' (no tool calling)' : model.key_configured === false ? ' (API key required)' : ''}</option>)}
          </select></label>
          <button className="icon-button" title="Refresh models" aria-label="Refresh models" disabled={pending || modelsLoading} onClick={() => setModelsRevision(value => value + 1)}><RotateCcw size={14} /></button>
          {modelError && <p className="chat-error" role="alert">{modelError}</p>}
          {!modelError && !modelsLoading && status?.provider === 'ollama' && !models.some(model => !model.id) &&
            <p className="chat-hint">Install a chat model in Ollama, then refresh.</p>}
          {!modelError && !modelsLoading && selectedModel && selectedModel !== LIBRARY_TOOLS && !activeModel &&
            <p className="chat-error" role="alert">The selected model is no longer available. Choose another model.</p>}
          {activeModel?.key_configured === false && <p className="chat-hint">Add an API key in Model settings to use this model.</p>}
        </div>
      </header>
      <div ref={messagesRef} className="chat-messages" role="log" aria-label="Conversation messages">
        {!turns.length && <div className="chat-empty"><GitBranch size={30} /><h3>Understand the model before changing it</h3><p>Inspect connections, trace methods from a required output, or find constructions that match a reusable group.</p><p>{status?.message || 'Loading assistant…'}</p></div>}
        {turns.map((turn, index) => {
          const stale = turn.context?.source_hash !== context?.source_hash || turn.context?.source_set_hash !== context?.source_set_hash;
          return <div className="chat-turn" key={index}><div className="chat-question"><span>You</span><p>{turn.question}</p></div>
            <article className="chat-answer"><span>{turn.mode === 'model' ? `Supervisor${turn.model ? ` · ${turn.model}` : ''}` : 'Library tools'}{stale ? ' · Earlier source snapshot' : turn.context?.unsaved ? ' · Unsaved draft' : ''}</span>
              <p>{turn.reply}</p>
              <AgentActivity turn={turn} stale={stale} />
              {turn.trace?.length > 0 && <div className="chat-trace">{turn.trace.map((item, i) => <span className={item.status === 'error' ? 'failed' : ''} key={i}>{item.label}</span>)}</div>}
              {(turn.observations || []).filter(observation => observation.skill !== 'inspect_model' ||
                !(turn.observations || []).some(item => ['match_group', 'trace_geometry_completion', 'propose_edit'].includes(item.skill) && !item.result.error))
                // When the model proposed edits, its checked proposals replace the routing evidence.
                .filter(observation => !(turn.observations || []).some(item => item.skill === 'propose_edit') ||
                  !['plan_construction', 'clarify_geometry', 'class_contract', 'find_producers'].includes(observation.skill))
                .map((observation, i) => <Evidence key={i} observation={observation} question={turn.question}
                  selectedSymbols={selectedSymbols} geometryItems={geometryItems}
                  onRemoveSymbol={symbol => { setSelectedSymbols(current => current.filter(item => item !== symbol));
                    if (selectedSymbol === symbol) onSelectSymbol?.(null); }}
                  onClearSymbols={() => { setSelectedSymbols([]); onSelectSymbol?.(null); }}
                  onUseLoop={candidate => setSelectedSymbols(current => {
                    const members = [...candidate.lines, ...candidate.points];
                    return [...current.filter(symbol => members.includes(symbol)),
                      ...members.filter(symbol => !current.includes(symbol))];
                  })}
                  onClarify={(question, action) => send(question, action, true)} canSend={canSend}
                  stale={stale} payload={payload} sourceHash={context?.source_hash} onPreview={previewReuse} onLocateReuse={onLocateReuse}
                  onProfileFocus={onProfileFocus}
                  onInsertDraft={insertDraft} previewBusy={planBusy} saveReceipt={saveReceipt} />)}
            </article></div>;
        })}
        {pending && <p className="chat-progress" role="status">Checking the project…</p>}
      </div>
      {reusePlan && <div className="chat-plan-dock"><section className="chat-plan" aria-label="Proposed MT replacement plan">
          <header><div><strong>{reusePlan.candidate_id}</strong><small>{reusePlan.template_path.split('/').pop()} · {reusePlan.verification.lines} lines preserved</small></div>
            <button className="icon-button" title="Close plan" onClick={() => { onReusePlan(null); setSelectedStep(null); }}><X size={15} /></button></header>
          <div className="chat-plan-scroll"><ol>{reusePlan.steps.map((step, index) => <li key={step.id}>
            <button className={`chat-plan-step ${selectedStep === step.id ? 'active' : ''} plan-${step.effect}`}
              onMouseEnter={() => onReuseStep(step.id)} onMouseLeave={() => onReuseStep(selectedStep || reusePlan.steps[0]?.id)}
              onFocus={() => onReuseStep(step.id)} onClick={() => { setSelectedStep(step.id); onReuseStep(step.id); }}
              title={`${step.symbols.length} affected MT symbols`}><span>{index + 1}</span><strong>{step.title}</strong><small>{step.detail}</small></button>
          </li>)}</ol>
            <details className="chat-plan-map"><summary>Exact MT changes</summary>
              <strong>Input bindings</strong><dl>{Object.entries(reusePlan.input_map).map(([port, value]) => <React.Fragment key={port}><dt>{port}</dt><dd>{value}</dd></React.Fragment>)}</dl>
              <strong>Replace and remove</strong>{reusePlan.output_map.map(output => <p key={output.old_symbol}><code>{output.old_symbol}</code> → <code>{output.replacement_reference}</code></p>)}
            </details>
          </div>
          <div className="chat-plan-check"><Check size={14} />Compiled · Wireframe unchanged in {reusePlan.verification.parameter_cases.length} parameter cases</div>
          {planStale && <p className="chat-error">The source or library changed. Preview this replacement again.</p>}
          {context?.unsaved && <p className="chat-hint">Save the current MT draft before applying this plan.</p>}
          <button className="button primary" disabled={planBusy || planStale || context?.unsaved || blocked} onClick={applyReuse}>Apply verified plan</button>
        </section></div>}
      {undoReceipt && !reusePlan && <div className="chat-undo"><span>Saved <strong>{undoReceipt.alias}</strong> in this MT file.</span>
        <div className="chat-undo-actions"><button className="button" title="Locate the saved instance in the node modeller" onClick={() => onLocateReuse?.(undoReceipt.alias, 'nodes')}><Network size={14} />Nodes</button>
          <button className="button" title="Locate the saved instance in MT source" onClick={() => onLocateReuse?.(undoReceipt.alias, 'source')}><Code2 size={14} />Source</button>
          <button className="button" disabled={planBusy || blocked || undoReceipt.content_hash !== context?.source_hash} onClick={undoReuse}><RotateCcw size={14} />Undo</button></div></div>}
      <div className="chat-composer">
        {planError && <p className="chat-error" role="alert">{planError}</p>}
        <div className="chat-actions"><button className="button" disabled={!canInspect} onClick={() => send('Inspect the active model and its connections.', 'inspect')}>Inspect model</button>
          <button className="button" disabled={!canSend} onClick={() => send(`Find methods producing ${outputType}.`, 'producers')}>Find methods</button>
          <button className="button" disabled={!canSend} onClick={() => send('Find where this group can replace similar constructions.', 'match')}>Find similar groups</button></div>
        {error && <p className="chat-error" role="alert">{error}</p>}
        {readinessMessage && <p className={contextError || blocked || (status && !enabled) ? 'chat-error' : 'chat-hint'} role="status">{readinessMessage}</p>}
        <form onSubmit={event => { event.preventDefault(); send(text); }}><textarea aria-label="Chat message" placeholder="Ask about this MT model…" value={text} disabled={pending} onChange={event => setText(event.target.value)} maxLength={8000} onKeyDown={event => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(text); }
        }} /><button className="button primary" aria-label="Send message" disabled={!canSend || !text.trim()}><ArrowUp size={19} /></button></form>
        <ExternalModelPanel payload={payload} context={context} disabled={!enabled || blocked || !context} initialRequest={text} onInsertDraft={insertDraft} />
      </div>
    </section>
    <aside className={`chat-context ${contextOpen ? 'open' : ''}`}><h3>Working context</h3>
      <label className="field"><span>Project</span><select aria-label="Chat project" disabled={Boolean(fileProject) || pending} value={project} onChange={event => setProject(event.target.value)}>
        {fileProject && !enabled && <option value={fileProject}>{fileProject} (excluded)</option>}{enabledProjects.map(row => <option key={row.project_id} value={row.name}>
          {row.display_name}{enabledProjects.some(other => other !== row && other.display_name === row.display_name) ? ` · ${row.name}` : ''}
        </option>)}</select></label>
      <p className="library-path">{sourcePath}</p><p>{context?.unsaved ? 'Using the unsaved MT draft' : 'Using the current MT source'}</p>
      <label className="field"><span>Reusable group</span><select aria-label="Reusable group" value={template} disabled={!enabled || pending || blocked} onChange={event => setTemplate(event.target.value)}><option value="">{context?.template_path ? `Auto: ${context.template_path.split('/').pop()}` : 'Choose a group'}</option>{context?.templates.map(item => <option key={item.source_path} value={item.source_path}>{item.name}</option>)}</select></label>
      <label className="field"><span>Required output</span><select aria-label="Required output type" value={outputType} disabled={pending} onChange={event => setOutputType(event.target.value)}>{['Point', 'Line', 'Plane', 'Profile', 'SplineCurve', 'GeometryCollection', 'Surface', 'Solid'].map(type => <option key={type}>{type}</option>)}</select></label>
      <p className="chat-hint">{selectedSymbol ? `Selected: ${selectedSymbol.replace('geometryObjects.', 'geometry.')}` : 'Select an object in the modeller or 3D view to focus inspection.'}</p>
      {!enabled && status && <p className="chat-error">This existing project is excluded from agent knowledge queries.</p>}
      {!status?.graph_available && status && <p className="chat-error">Install the chat dependencies to enable the assistant.</p>}
      {blocked && <p className="chat-error">Finish and validate the current MT edit before asking the assistant.</p>}
      {contextError && <p className="chat-error" role="alert">{contextError}</p>}
      {loading && <p role="status">Reading current model…</p>}
      <h3>Available skills</h3><ol className="chat-skills">{status?.skills.map(skill => <li key={skill.name}><strong>{skill.label}</strong><span>{skill.description}</span></li>)}</ol>
    </aside>
  </section>;
}

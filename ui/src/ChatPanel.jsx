import React, { useEffect, useRef, useState } from 'react';
import { ArrowUp, GitBranch, MessageSquare, Plus, Settings2 } from 'lucide-react';
import { api } from './model.js';

function Evidence({ observation, onShowObject, stale }) {
  const { skill, result } = observation;
  if (result.error) return <p className="chat-error">{result.error}</p>;
  if (skill === 'match_group') return <div className="chat-matches">
    {result.candidates.map(candidate => <article className="chat-match" key={candidate.candidate_id}>
      <strong>{candidate.providers.map(value => value.replace('geometry.', '')).join(' → ')}</strong>
      <span>{candidate.output_map.length} lines · Exact construction match</span>
      <details><summary>Inputs, outputs and consumers</summary>
        <dl>{Object.entries(candidate.input_map).map(([port, value]) => <React.Fragment key={port}><dt>{port}</dt><dd>{value}</dd></React.Fragment>)}</dl>
        {candidate.output_map.map(output => <div className="chat-output" key={output.old_symbol}>
          <button className="chat-symbol" disabled={stale} title="Show object in MT source" onClick={() => onShowObject(output.old_symbol)}>{output.old_symbol}</button>
          <code>→ {output.replacement_reference}</code>
          <small>{output.consumers.length} consumer(s): {output.consumers.map(consumer => `${consumer.target}.${consumer.slot}`).join(', ') || 'none'}</small>
        </div>)}
      </details>
    </article>)}
    <details className="chat-raw"><summary>Matching evidence and limitations</summary><pre>{JSON.stringify({ existing_instances: result.existing_instances, limitations: result.limitations, ambiguous_provider_pairs: result.ambiguous_provider_pairs, source_hash: result.source_hash }, null, 2)}</pre></details>
  </div>;
  if (skill === 'find_producers') return <div className="chat-methods">{result.methods.map(method => <details className="chat-match" key={method.qualified_name}>
    <summary>{method.qualified_name} <span>{method.execution_support || 'Definition only'}</span></summary>
    <p>{method.source_path}</p>
    <ul>{method.inputs.map(input => <li key={input.symbol_path}><code>{input.symbol_path.replace('methodSignature.', '')}</code>: {input.mt_type}{input.optional ? ' (optional)' : ''}
      {input.direction === 'Input' && result.prerequisites[input.mt_type] && <span> · Producers: {result.prerequisites[input.mt_type].map(row => row.qualified_name).join(', ')}</span>}
    </li>)}</ul>
    {method.runtime_requirements.map((requirement, index) => <p key={index}>{requirement.display_name}</p>)}
  </details>)}<p className="chat-hint">{result.limitation}{result.truncated ? ' Results are limited; narrow the requested type for further review.' : ''}</p></div>;
  return <details className="chat-raw"><summary>Model objects and connections{result.truncated ? ' (limited view)' : ''}</summary>
    <pre>{JSON.stringify({ objects: result.objects, parameters: result.parameters, connections: result.connections }, null, 2)}</pre>
  </details>;
}

export default function ChatPanel({ visible, compact = false, sourcePath, source, selectedSymbol, blocked, onShowObject }) {
  const fileProject = sourcePath.startsWith('User Library/') ? sourcePath.split('/')[1] : '';
  const [status, setStatus] = useState(null), [project, setProject] = useState(fileProject);
  const [context, setContext] = useState(null), [template, setTemplate] = useState('');
  const [turns, setTurns] = useState([]), [threads, setThreads] = useState([]), [threadId, setThreadId] = useState(null);
  const [text, setText] = useState(''), [pending, setPending] = useState(false), [loading, setLoading] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [error, setError] = useState(''), [contextError, setContextError] = useState('');
  const [outputType, setOutputType] = useState('Line');
  const [contextOpen, setContextOpen] = useState(false);
  const end = useRef(null), scopeRef = useRef('');
  const storageKey = `mt-chat:${project}:${sourcePath}`;
  const payload = { project, source_path: sourcePath, source, selected_symbol: selectedSymbol, template_path: template };
  const enabledProjects = (status?.projects || []).filter(row => row.enabled);
  const enabled = enabledProjects.some(row => row.project_id === project);
  useEffect(() => {
    api('/api/chat/status').then(value => {
      setStatus(value);
      if (!fileProject) setProject(value.projects.find(row => row.enabled)?.project_id || '');
    }).catch(failure => setError(failure.message));
  }, [fileProject]);
  useEffect(() => {
    setTemplate(''); setContext(null); setContextError(''); setError('');
    setTurns([]); setThreads([]); setThreadId(null);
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
  useEffect(() => {
    if (!visible || !enabled || !status?.graph_available || blocked) return;
    const controller = new AbortController();
    setLoading(true); setContextError('');
    api('/api/chat/context', { method: 'POST', body: JSON.stringify(payload), signal: controller.signal })
      .then(setContext).catch(failure => { if (failure.name !== 'AbortError') { setContext(null); setContextError(failure.message); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [visible, project, sourcePath, source, selectedSymbol, template, enabled, status?.graph_available, blocked]);
  useEffect(() => { if (visible) end.current?.scrollIntoView({ block: 'nearest' }); }, [turns, pending, visible]);

  const canSend = enabled && status?.graph_available && !blocked && !pending && !loading && !restoring && Boolean(context) && !contextError;
  const send = async (message, action) => {
    if (!canSend || !message.trim()) return;
    const requestScope = storageKey;
    setPending(true); setError(''); setText('');
    try {
      const value = await api('/api/chat/message', { method: 'POST', body: JSON.stringify({ ...payload, thread_id: threadId, message, action, output_type: action === 'producers' ? outputType : undefined }) });
      if (scopeRef.current !== requestScope) return;
      setThreadId(value.thread_id); sessionStorage.setItem(storageKey, value.thread_id);
      setTurns(current => [...current, { question: message, ...value }]);
      setThreads(current => current.some(item => item.thread_id === value.thread_id) ? current : [{ thread_id: value.thread_id, title: message }, ...current]);
    } catch (failure) {
      if (scopeRef.current === requestScope) { setError(failure.message); setText(message); }
    } finally { setPending(false); }
  };
  const chooseThread = async id => {
    setError('');
    if (!id) { setThreadId(null); setTurns([]); sessionStorage.removeItem(storageKey); return; }
    setPending(true);
    try {
      const value = await api('/api/chat/history', { method: 'POST', body: JSON.stringify({ project, source_path: sourcePath, thread_id: id }) });
      setThreadId(value.thread_id); setTurns(value.turns); sessionStorage.setItem(storageKey, value.thread_id);
    } catch (failure) { setError(failure.message); }
    finally { setPending(false); }
  };
  return <section className={`mt-chat ${compact ? 'compact' : ''}`} style={visible ? undefined : { display: 'none' }} aria-label="MT project chat">
    <section className="chat-conversation">
      <header className="chat-heading"><MessageSquare size={19} /><div><h2>{compact ? 'Assistant' : 'Project assistant'}</h2><p>{status?.model_configured ? status.model : 'Library tools'}{compact ? '' : ' · Read-only'}</p></div>
        <select aria-label="Conversation" value={threadId || ''} disabled={pending || restoring} onChange={event => chooseThread(event.target.value)}><option value="">{compact ? 'New' : 'New conversation'}</option>{threads.map(item => <option key={item.thread_id} value={item.thread_id}>{item.title?.slice(0, 60) || 'Conversation'}</option>)}</select>
        <button className="icon-button" title="New conversation" disabled={pending || restoring} onClick={() => chooseThread('')}><Plus size={16} /></button>
        {compact && <button className="icon-button" title="Chat context and tools" aria-expanded={contextOpen} onClick={() => setContextOpen(value => !value)}><Settings2 size={16} /></button>}
      </header>
      <div className="chat-messages" role="log" aria-label="Conversation messages">
        {!turns.length && <div className="chat-empty"><GitBranch size={30} /><h3>Understand the model before changing it</h3><p>Inspect connections, trace methods from a required output, or find constructions that match a reusable group.</p><p>{status?.message || 'Loading assistant…'}</p></div>}
        {turns.map((turn, index) => {
          const stale = turn.context?.source_hash !== context?.source_hash || turn.context?.source_set_hash !== context?.source_set_hash;
          return <div className="chat-turn" key={index}><div className="chat-question"><span>You</span><p>{turn.question}</p></div>
            <article className="chat-answer"><span>{turn.mode === 'model' ? 'Supervisor' : 'Library tools'}{stale ? ' · Earlier source snapshot' : turn.context?.unsaved ? ' · Unsaved draft' : ''}</span>
              <p>{turn.reply}</p>
              {turn.trace?.length > 0 && <div className="chat-trace">{turn.trace.map((item, i) => <span className={item.status === 'error' ? 'failed' : ''} key={i}>{item.label}</span>)}</div>}
              {(turn.observations || []).map((observation, i) => <Evidence key={i} observation={observation} stale={stale} onShowObject={onShowObject} />)}
            </article></div>;
        })}
        {pending && <p className="chat-progress" role="status">Checking the project…</p>}
        <div ref={end} />
      </div>
      <div className="chat-composer">
        <div className="chat-actions"><button className="button" disabled={!canSend} onClick={() => send('Inspect the active model and its connections.', 'inspect')}>Inspect model</button>
          <button className="button" disabled={!canSend} onClick={() => send(`Find methods producing ${outputType}.`, 'producers')}>Find methods</button>
          <button className="button" disabled={!canSend} onClick={() => send('Find where this group can replace similar constructions.', 'match')}>Find similar groups</button></div>
        {error && <p className="chat-error" role="alert">{error}</p>}
        <form onSubmit={event => { event.preventDefault(); send(text); }}><textarea aria-label="Chat message" placeholder="Ask about this MT model…" value={text} disabled={pending} onChange={event => setText(event.target.value)} maxLength={8000} onKeyDown={event => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(text); }
        }} /><button className="button primary" aria-label="Send message" disabled={!canSend || !text.trim()}><ArrowUp size={19} /></button></form>
      </div>
    </section>
    <aside className={`chat-context ${contextOpen ? 'open' : ''}`}><h3>Working context</h3>
      <label className="field"><span>Project</span><select aria-label="Chat project" disabled={Boolean(fileProject) || pending} value={project} onChange={event => setProject(event.target.value)}>
        {fileProject && !enabled && <option value={fileProject}>{fileProject} (excluded)</option>}{enabledProjects.map(row => <option key={row.project_id} value={row.project_id}>{row.project_id}</option>)}</select></label>
      <p className="library-path">{sourcePath}</p><p>{context?.unsaved ? 'Using the unsaved MT draft' : 'Using the current MT source'}</p>
      <label className="field"><span>Reusable group</span><select aria-label="Reusable group" value={template} disabled={!enabled || pending || blocked} onChange={event => setTemplate(event.target.value)}><option value="">{context?.template_path ? `Auto: ${context.template_path.split('/').pop()}` : 'Choose a group'}</option>{context?.templates.map(item => <option key={item.source_path} value={item.source_path}>{item.name}</option>)}</select></label>
      <label className="field"><span>Required output</span><select aria-label="Required output type" value={outputType} disabled={pending} onChange={event => setOutputType(event.target.value)}>{['Point', 'Line', 'Plane', 'Profile', 'SplineCurve', 'GeometryCollection', 'Surface'].map(type => <option key={type}>{type}</option>)}</select></label>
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

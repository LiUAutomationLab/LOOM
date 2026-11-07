import React, { useEffect, useRef, useState } from 'react';
import { api } from './model.js';
import {savedWorkflowEvent} from './agentActivityData.js';
import {downloadActivity} from './AgentActivity.jsx';
import './solidComposition.css';

export default function SolidCompositionEvidence({ composition, payload, stale, onInsertDraft, saveReceipt }) {
  const [bindings, setBindings] = useState(composition.bindings);
  const [producerAlias, setProducerAlias] = useState(composition.producer_alias);
  const [solidAlias, setSolidAlias] = useState(composition.solid_alias);
  const [outputName, setOutputName] = useState(composition.output_name);
  const [reuseSymbol, setReuseSymbol] = useState('');
  const [surfaces, setSurfaces] = useState(composition.surface_ports);
  const [preview, setPreview] = useState(null), [previewSource, setPreviewSource] = useState(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [workflow, setWorkflow] = useState([]), [applied, setApplied] = useState(null);
  const appliedObserved = useRef(false), savedObserved = useRef('');
  const event = value => setWorkflow(rows => [...rows, {at: new Date().toISOString(), ...value}].slice(-24));
  useEffect(() => {
    if (applied && !appliedObserved.current && payload.source === applied.source) {
      appliedObserved.current = true;
      event({stage: 'draft_applied', status: 'complete'});
    }
  }, [applied, payload.source]);
  useEffect(() => {
    const saved = savedWorkflowEvent(saveReceipt, applied);
    if (saved && saved.at !== savedObserved.current) {
      savedObserved.current = saved.at; event(saved);
    }
  }, [saveReceipt, applied]);
  const change = (setter, value) => { setter(value); setPreview(null); setError(''); };
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    const source = payload.source;
    const started = performance.now();
    event({stage: 'preview_requested', status: 'running', source_hash: composition.source_hash});
    try {
      const result = await api('/api/construction/solid/preview', { method: 'POST', body: JSON.stringify({
        ...payload, source_hash: composition.source_hash, source_set_hash: composition.source_set_hash,
        producer_path: composition.producer_path, producer_alias: producerAlias, solid_alias: solidAlias,
        reuse_symbol: reuseSymbol, bindings, surface_ports: surfaces, output_name: outputName,
      }) });
      setPreviewSource(source); setPreview(result);
      event({stage: 'preview_verified', status: 'complete', elapsed_ms: Math.round(performance.now() - started),
        checks: {mt_compilation: 'passed', native_valid_closed_solid: 'passed', positive_volume: result.verification.volume,
          preview_triangles: result.preview_triangles, draft_index: 'Complete'}, proposed_hash: result.proposed_hash});
    } catch (failure) {
      setError(failure.message);
      event({stage: 'preview_rejected', status: 'error', elapsed_ms: Math.round(performance.now() - started), error: failure.message});
    }
    finally { setBusy(false); }
  };
  const ready = preview && !stale && !busy && previewSource === payload.source;
  return <section className="chat-methods chat-construction chat-solid-composition" aria-label="Solid wing composition">
    <p><code>{composition.producer_class}</code> → <code>{composition.consumer_class}</code></p>
    <fieldset disabled={stale || busy} className="chat-composition-fields">
      <legend>MT instances and connections</legend>
      <label>Surface provider <select aria-label="Surface provider" value={reuseSymbol}
        onChange={event => change(setReuseSymbol, event.target.value)}>
        <option value="">Create a new instance</option>
        {composition.existing_instances.map(symbol => <option key={symbol} value={symbol}>Reuse {symbol}</option>)}
      </select></label>
      {!reuseSymbol && <div className="chat-construction-fields">
        <label>New surface instance <input value={producerAlias} onChange={event => change(setProducerAlias, event.target.value)} /></label>
        {composition.inputs.map(port => <label key={port.name}>{port.name} · {port.type}
          <input aria-label={`Bind ${port.name}`} value={bindings[port.name] || ''}
            onChange={event => change(setBindings, { ...bindings, [port.name]: event.target.value })} />
        </label>)}
      </div>}
      <label>Solid instance <input value={solidAlias} onChange={event => change(setSolidAlias, event.target.value)} /></label>
      <label>Public solid output <input value={outputName} onChange={event => change(setOutputName, event.target.value)} /></label>
      <div>Faces supplied to the solid</div>
      {composition.surface_ports.map(port => <label key={port}>
        <input type="checkbox" checked={surfaces.includes(port)} onChange={event => change(setSurfaces,
          event.target.checked ? [...surfaces, port] : surfaces.filter(value => value !== port))} />{port}
      </label>)}
    </fieldset>
    <p className="chat-hint">{composition.limitation} This adds a public solid output; existing declarations and visibility settings are preserved.</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy || !surfaces.length} onClick={prepare}>
      {busy ? 'Checking native geometry…' : 'Preview solid composition'}
    </button>
    {preview && <div className="chat-construction-preview">
      <p>Valid closed solid · volume {Number(preview.verification.volume).toPrecision(6)} m³
        {' · '}{preview.verification.face_count} faces · {preview.preview_triangles} preview triangles</p>
      <details open><summary>MT source changes</summary><pre>{preview.diff}</pre></details>
      <button className="button primary" disabled={!ready} onClick={() => {
        if (!ready) return;
        appliedObserved.current = false;
        setApplied({source: preview.proposed_source, source_path: payload.source_path, requested_at: Date.now()});
        event({stage: 'draft_apply_requested', status: 'running', proposed_hash: preview.proposed_hash});
        onInsertDraft?.(preview);
      }}>
        Add verified composition to MT draft
      </button>
      <p className="chat-hint">Review the draft in MT source and 3D, then save the MT file to persist it.</p>
    </div>}
    {workflow.length > 0 && <details className="agent-activity">
      <summary>Construction workflow · outside LangGraph</summary>
      <p>Session events from preview, draft application and successful Save responses. Preview timings include the HTTP round trip. Reloading clears this session log.</p>
      <ol>{workflow.map((row, index) => <li key={index}><strong>{row.stage.replaceAll('_', ' ')}</strong> · {row.status}
        {row.elapsed_ms != null && ` · ${row.elapsed_ms} ms`}
        <pre>{JSON.stringify(row, null, 2)}</pre></li>)}</ol>
      <button className="button" onClick={() => downloadActivity({format: 'loom-construction-workflow-v1', source_path: payload.source_path,
        events: workflow}, 'loom-construction-workflow.json')}>Download construction workflow</button>
    </details>}
  </section>;
}

import React, { useState } from 'react';
import { api } from './model.js';
import './solidComposition.css';

export default function SolidCompositionEvidence({ composition, payload, stale, onInsertDraft }) {
  const [bindings, setBindings] = useState(composition.bindings);
  const [producerAlias, setProducerAlias] = useState(composition.producer_alias);
  const [solidAlias, setSolidAlias] = useState(composition.solid_alias);
  const [outputName, setOutputName] = useState(composition.output_name);
  const [reuseSymbol, setReuseSymbol] = useState('');
  const [surfaces, setSurfaces] = useState(composition.surface_ports);
  const [preview, setPreview] = useState(null), [previewSource, setPreviewSource] = useState(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const change = (setter, value) => { setter(value); setPreview(null); setError(''); };
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    const source = payload.source;
    try {
      const result = await api('/api/construction/solid/preview', { method: 'POST', body: JSON.stringify({
        ...payload, source_hash: composition.source_hash, source_set_hash: composition.source_set_hash,
        producer_path: composition.producer_path, producer_alias: producerAlias, solid_alias: solidAlias,
        reuse_symbol: reuseSymbol, bindings, surface_ports: surfaces, output_name: outputName,
      }) });
      setPreviewSource(source); setPreview(result);
    } catch (failure) { setError(failure.message); }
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
      <button className="button primary" disabled={!ready} onClick={() => { if (ready) onInsertDraft?.(preview); }}>
        Add verified composition to MT draft
      </button>
      <p className="chat-hint">Review the draft in MT source and 3D, then save the MT file to persist it.</p>
    </div>}
  </section>;
}

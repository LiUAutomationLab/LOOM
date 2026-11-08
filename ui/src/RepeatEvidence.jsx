import React, { useState } from 'react';
import { api } from './model.js';

// Continue a pattern of instances found in the knowledge graph: review, preview, then add to the draft.
export default function RepeatEvidence({ repeat, payload, stale, onInsertDraft }) {
  const [proposed, setProposed] = useState(repeat.proposed);
  const [preview, setPreview] = useState(null), [previewSource, setPreviewSource] = useState(null);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [elapsed, setElapsed] = useState(null);
  const editable = [...Object.keys(repeat.varying), ...repeat.unresolved];
  const change = (index, key, value) => {
    setProposed(rows => rows.map((row, i) => i !== index ? row : key === 'alias'
      ? { ...row, alias: value } : { ...row, bindings: { ...row.bindings, [key]: value } }));
    setPreview(null); setError('');
  };
  const prepare = async () => {
    setBusy(true); setError(''); setPreview(null);
    const source = payload.source, started = performance.now();
    try {
      const result = await api('/api/construction/repeat/preview', { method: 'POST', body: JSON.stringify({
        ...payload, source_hash: repeat.source_hash, source_set_hash: repeat.source_set_hash,
        method: repeat.method, proposed }) });
      setPreviewSource(source); setPreview(result); setElapsed(Math.round(performance.now() - started));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const ready = preview && !stale && !busy && previewSource === payload.source;
  const check = preview?.verification;
  return <section className="chat-methods chat-construction" aria-label="Continue an instance pattern">
    <details className="chat-match" open><summary>{repeat.instances.length} existing <code>{repeat.method}</code> instances <span>from the knowledge graph</span></summary>
      <dl>{repeat.instances.map(item => <React.Fragment key={item.symbol}><dt>{item.alias}</dt>
        <dd>{Object.keys(repeat.varying).map(port => <code key={port}>{port} = {item.bindings[port]}</code>)}
          {!Object.keys(repeat.varying).length && <span>same bindings</span>}</dd></React.Fragment>)}</dl>
      <p className="chat-hint">Changes between the last two: {Object.entries(repeat.varying).map(([port, info]) =>
        `${port}: ${info.values.join(' → ')}`).join('; ') || 'none'}. Copied unchanged: {repeat.copied.join(', ') || 'none'}.
        {repeat.unresolved.length ? ` Review: ${repeat.unresolved.join(', ')} (no single numeric step).` : ''}</p>
      <p className="chat-hint">Lists that collect them: {repeat.collections.map(c => `${c.name} (.${c.port})`).join(', ') || 'none found'}.</p>
    </details>
    <fieldset className="chat-construction-fields" disabled={stale || busy}><legend>Proposed new instances</legend>
      {proposed.map((row, index) => <div key={index} className="chat-repeat-row">
        <label>Instance <input value={row.alias} onChange={event => change(index, 'alias', event.target.value)} /></label>
        {editable.map(port => <label key={port}>{port}<input value={row.bindings[port]} onChange={event => change(index, port, event.target.value)} /></label>)}
      </div>)}
    </fieldset>
    <p className="chat-hint">{repeat.limitation}</p>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <button className="button" disabled={stale || busy} onClick={prepare}>{busy ? 'Checking…' : 'Preview new instances'}</button>
    {preview && <div className="chat-construction-preview">
      <pre>{preview.block}</pre>
      <p>Compiled · indexed · {check.existing_results_preserved} existing results unchanged · {check.new_results.length} new results
        {check.new_results.length ? ': ' + check.new_results.map(r => `${r.id}${r.closed ? ` (closed, ${Number(r.volume).toFixed(6)} m³)` : ''}`).join(', ') : ''}
        {check.collections_extended.length ? ` · extended ${check.collections_extended.join(', ')}` : ''} · {check.lines_added} lines added{elapsed != null ? ` · ${elapsed} ms` : ''}</p>
      <details><summary>Exact MT diff</summary><pre>{preview.diff}</pre></details>
      <button className="button primary" disabled={!ready} onClick={() => onInsertDraft?.(preview)}>Add to MT draft</button>
    </div>}
  </section>;
}

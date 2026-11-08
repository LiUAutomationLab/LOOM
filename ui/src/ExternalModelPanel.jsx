import React, { useState } from 'react';
import { api } from './model.js';
import EditEvidence from './EditEvidence.jsx';

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
}

// Copy what LOOM knows to an external (proprietary) model, paste its answer back, and let LOOM check it.
export default function ExternalModelPanel({ payload, context, disabled, initialRequest, onInsertDraft }) {
  const [request, setRequest] = useState(initialRequest || '');
  const [prompt, setPrompt] = useState(null), [answer, setAnswer] = useState('');
  const [result, setResult] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [note, setNote] = useState('');
  const copyContext = async () => {
    setBusy(true); setError(''); setNote(''); setResult(null);
    try {
      const value = await api('/api/construction/external/context', { method: 'POST', body: JSON.stringify({ ...payload, request }) });
      setPrompt(value);
      setNote(await copyText(value.prompt)
        ? `Copied ${value.characters.toLocaleString()} characters. Paste them into the external model's chat.`
        : 'Copying was blocked by the browser: select the text below and copy it yourself.');
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const check = async () => {
    setBusy(true); setError(''); setResult(null);
    try {
      setResult(await api('/api/construction/external/check', { method: 'POST', body: JSON.stringify({
        ...payload, answer, source_hash: prompt?.source_hash, source_set_hash: prompt?.source_set_hash }) }));
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const stale = result && result.source_hash && result.source_hash !== context?.source_hash;
  return <details className="chat-external"><summary>External model (copy and paste)</summary>
    <p className="chat-hint">LOOM copies the request, the current MT file, the class contracts from the knowledge graph and the edit format. Nothing is sent anywhere until you paste it.</p>
    <label className="field"><span>Request</span><textarea aria-label="Request for the external model" value={request} maxLength={4000}
      onChange={event => setRequest(event.target.value)} /></label>
    <button className="button" disabled={disabled || busy || !request.trim()} onClick={copyContext}>Copy context for an external model</button>
    {note && <p className="chat-hint">{note}</p>}
    {prompt && <details><summary>What is copied</summary><textarea readOnly className="chat-external-prompt" value={prompt.prompt} onFocus={event => event.target.select()} /></details>}
    <label className="field"><span>The external model's answer</span><textarea aria-label="Answer from the external model" value={answer}
      placeholder="Paste the whole answer; LOOM finds the JSON edit in it." onChange={event => { setAnswer(event.target.value); setResult(null); }} /></label>
    <button className="button" disabled={disabled || busy || !answer.trim()} onClick={check}>{busy ? 'Checking…' : 'Check pasted edit'}</button>
    {error && <p className="chat-error" role="alert">{error}</p>}
    {result && <EditEvidence result={result} stale={stale} onInsertDraft={onInsertDraft} title="External model's edit" />}
    {result && !result.verified && <button className="button" onClick={async () => setNote(await copyText(result.feedback)
      ? 'Copied the error. Paste it into the external model and ask for a corrected edit.' : result.feedback)}>Copy error for the external model</button>}
  </details>;
}

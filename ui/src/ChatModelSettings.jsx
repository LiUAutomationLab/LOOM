import React, { useRef, useState } from 'react';
import { SlidersHorizontal, Trash2, X } from 'lucide-react';
import { api } from './model.js';

const endpoint = '/api/chat/model-settings';

export default function ChatModelSettings({ disabled, onChange }) {
  const dialog = useRef(null);
  const [providers, setProviders] = useState([]);
  const [selected, setSelected] = useState('gemini');
  const [key, setKey] = useState('');
  const [model, setModel] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [connectionResult, setConnectionResult] = useState('');
  const provider = providers.find(row => row.id === selected);

  async function request(payload) {
    setBusy(true);
    setError('');
    setConnectionResult('');
    try {
      const result = await api(endpoint, payload ? { method: 'POST', body: JSON.stringify(payload) } : {});
      if (payload?.action === 'test_connection') {
        setConnectionResult(result.message);
        return;
      }
      setProviders(result.providers);
      if (payload) {
        if (payload.api_key) setKey('');
        if (payload.action === 'add_model') setModel('');
        onChange();
      }
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function addModel(event) {
    event.preventDefault();
    const payload = { provider: selected, action: 'add_model', model: model.trim() };
    if (key.trim()) payload.api_key = key.trim();
    request(payload);
  }

  return <>
    <button type="button" className="icon-button" title="Model settings" aria-label="Model settings"
      disabled={disabled} onClick={() => { dialog.current.showModal(); request(); }}>
      <SlidersHorizontal size={16} />
    </button>
    <dialog ref={dialog} className="modal chat-model-settings" aria-labelledby="chat-model-settings-title"
      onClose={() => { setKey(''); setModel(''); }}>
      <div className="modal-heading">
        <h2 id="chat-model-settings-title">Model settings</h2>
        <form method="dialog"><button className="icon-button" aria-label="Close model settings"><X size={16} /></button></form>
      </div>
      <div className="modal-body">
        <p>Cloud models receive your chat and the MT and knowledge graph context used by the assistant.</p>
        <label>Provider<select value={selected} disabled={busy || !providers.length} onChange={event => {
          setSelected(event.target.value); setKey(''); setModel(''); setError(''); setConnectionResult('');
        }}>{providers.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select></label>
        {provider && <>
          <form onSubmit={event => { event.preventDefault(); request({ provider: selected, action: 'set_key', api_key: key }); }}>
            <label>API key<input type="password" value={key} autoComplete="off" maxLength={512} onChange={event => setKey(event.target.value)} /></label>
            <button className="button" disabled={busy || !key.trim()}>Set session key</button>
          </form>
          <p className="chat-hint">{provider.key_configured ? 'API key configured.' : 'Paste your API key and add a model, or set the key for models already listed.'} Pasted keys last until LOOM restarts.</p>
          {provider.session_key && <button className="button" disabled={busy}
            onClick={() => request({ provider: selected, action: 'clear_key' })}>Clear session key</button>}
          <form onSubmit={addModel}>
            <label>Model ID<input value={model} maxLength={200} onChange={event => setModel(event.target.value)} /></label>
            <button className="button primary" disabled={busy || !model.trim()}>Add model</button>
          </form>
          <p className="chat-hint">Enter the API model ID for a model that supports tool calling.{selected === 'gemini' && <> <a href="https://ai.google.dev/gemini-api/docs/models" target="_blank" rel="noreferrer">Google’s Gemini model IDs</a></>}</p>
          {provider.models.length > 0 && <ul>{provider.models.map(name => <li key={name}><span>{name}</span>
            {selected === 'gemini' && <button type="button" className="button" disabled={busy || !provider.key_configured}
              title={`Test connection to ${name}`}
              onClick={() => request({ provider: selected, action: 'test_connection', model: name })}>Test connection</button>}
            <button className="icon-button" title={`Remove ${name}`} aria-label={`Remove ${name}`} disabled={busy}
              onClick={() => request({ provider: selected, action: 'remove_model', model: name })}><Trash2 size={14} /></button>
          </li>)}</ul>}
        </>}
        {busy && <p role="status">Updating model settings…</p>}
        {connectionResult && <p role="status">{connectionResult}</p>}
        {error && <p className="chat-error" role="alert">{error}</p>}
      </div>
    </dialog>
  </>;
}

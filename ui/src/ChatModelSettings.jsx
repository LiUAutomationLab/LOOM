import React, { useEffect, useRef, useState } from 'react';
import { Check, Loader2, Plug, RefreshCw, Save, TriangleAlert } from 'lucide-react';
import { api } from './model.js';
import DialogCard from './DialogCard.jsx';
import { ORIGIN_NOTE, PLACES, addressFor, modelLabel, placeOf, placeText, saveBlocker, usable } from './chatModel.js';

// Preferences > Assistant > Chat model. The choice is kept by the server (it makes the model calls), not by the browser.
export default function ChatModelSettings({ onError }) {
  const [effective, setEffective] = useState(null), [place, setPlace] = useState('local'), [remote, setRemote] = useState('');
  const [models, setModels] = useState([]), [model, setModel] = useState(''), [version, setVersion] = useState('');
  const [busy, setBusy] = useState(''), [problem, setProblem] = useState(''), [result, setResult] = useState(null), [saved, setSaved] = useState(false);
  const [includeSource, setIncludeSource] = useState(true);
  const [claude, setClaude] = useState({ available: true, models: [] }), [apiKey, setApiKey] = useState(''), [hasKey, setHasKey] = useState(false);
  const request = useRef(0);

  const load = async (nextPlace, nextRemote, keep) => {   // ask the chosen machine what it has installed
    const address = addressFor(nextPlace, nextRemote);
    if (nextPlace === 'off' || nextPlace === 'claude' || !address) { setModels([]); return; }
    const mine = ++request.current;
    setBusy('models'); setProblem(''); setResult(null);
    try {
      const listing = await api(`/api/chat/model/models?base_url=${encodeURIComponent(address)}`);
      if (mine !== request.current) return;
      setModels(listing.models); setVersion(listing.version);
      setModel(listing.models.find(item => item.name === keep && usable(item))?.name || '');   // never guess a model: only keep the one already in use
    } catch (failure) { if (mine === request.current) { setModels([]); setModel(''); setProblem(failure.message); } }
    finally { if (mine === request.current) setBusy(''); }
  };

  useEffect(() => {
    api('/api/chat/model').then(({ effective: status, saved: kept, claude: options }) => {
      setEffective(status);
      if (options) setClaude(options);
      setHasKey(Boolean(kept?.has_api_key));
      if (status.provider === 'anthropic') setModel(status.model);
      setIncludeSource(status.include_source !== false);
      const where = placeOf(status);
      setPlace(where);
      const remoteAddress = where === 'remote' ? status.endpoint : '';
      setRemote(remoteAddress);
      if (where !== 'off' && where !== 'claude') load(where, remoteAddress, status.model);
    }).catch(failure => onError?.(failure.message));
  }, []);

  const address = addressFor(place, remote);
  const blocker = saveBlocker(place, address, model, models, { ...claude, key: apiKey.trim(), hasKey });
  const pick = next => {
    setPlace(next); setSaved(false); setResult(null); setProblem('');
    if (next === 'local') load('local', '', model);
    else { setModels([]); setModel(next === 'claude' ? (effective?.provider === 'anthropic' ? effective.model : claude.models[0]?.name || '') : ''); }
  };

  const test = async () => {
    setBusy('test'); setProblem(''); setResult(null);
    const body = place === 'claude' ? { provider: 'anthropic', model, api_key: apiKey.trim() } : { base_url: address, model, ping: true };
    try { setResult(await api('/api/chat/model/test', { method: 'POST', body: JSON.stringify(body) })); }
    catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };
  const save = async () => {
    setBusy('save'); setProblem('');
    try {
      const body = place === 'off' ? { provider: '', include_source: includeSource }
        : place === 'claude' ? { provider: 'anthropic', model, api_key: apiKey.trim(), include_source: includeSource }
          : { provider: 'ollama', model, base_url: address, include_source: includeSource };
      const reply = await api('/api/chat/model', { method: 'POST', body: JSON.stringify(body) });
      setEffective(reply.effective); setSaved(true);
      setHasKey(Boolean(reply.saved?.has_api_key)); setApiKey('');   // the key stays on the server; the field empties
      window.dispatchEvent(new Event('mt-chat-model-changed'));
    } catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };

  const overridden = effective?.origin === 'environment';
  return <DialogCard title="Chat model" remember="pref-Chat model" className="pref-section chat-model">
    <p className="dialog-hint">The assistant explains the open model using a language model that runs in Ollama, or Claude from Anthropic as an add-on. Everything else in MT Studio works without one.</p>
    {effective && <p className="chat-model-now" role="status">Now: <strong>{effective.provider ? `${effective.model} on ${placeText(effective)}` : 'no model (library tools only)'}</strong>. {ORIGIN_NOTE[effective.origin ?? '']}</p>}
    {overridden && <p className="chat-model-warn" role="alert"><TriangleAlert size={14} /> {ORIGIN_NOTE.environment}</p>}

    <div className="pref-row"><label>Where it runs</label>
      <div className="segmented" role="radiogroup" aria-label="Where the model runs">{PLACES.map(item =>
        <button key={item.id} type="button" role="radio" aria-checked={place === item.id} className={place === item.id ? 'active' : ''} onClick={() => pick(item.id)}>{item.label}</button>)}</div></div>

    {place === 'remote' && <div className="pref-row"><label htmlFor="chat-remote">Address</label>
      <input id="chat-remote" className="chat-model-address" placeholder="http://192.168.1.20:11434" value={remote} spellCheck={false}
        onChange={event => { setRemote(event.target.value); setSaved(false); setModels([]); setModel(''); }}
        onKeyDown={event => { if (event.key === 'Enter') load('remote', remote, model); }} />
      <button type="button" className="button" disabled={!remote.trim() || busy === 'models'} onClick={() => load('remote', remote, model)}>{busy === 'models' ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />} Load models</button></div>}

    {place === 'claude' && !claude.available && <p className="chat-model-warn" role="alert"><TriangleAlert size={14} /> The Claude add-on is not installed. In the project folder run <code>.venv\Scripts\python -m pip install langchain-anthropic</code> (or run setup.ps1 again), then restart Studio.</p>}
    {place === 'claude' && <div className="pref-row"><label htmlFor="chat-claude-model">Model</label>
      <select id="chat-claude-model" value={model} onChange={event => { setModel(event.target.value); setSaved(false); setResult(null); }}>
        {claude.models.map(item => <option key={item.name} value={item.name}>{item.label}</option>)}</select></div>}
    {place === 'claude' && <div className="pref-row"><label htmlFor="chat-claude-key">API key</label>
      <input id="chat-claude-key" className="chat-model-address" type="password" autoComplete="off" spellCheck={false} value={apiKey}
        placeholder={hasKey ? 'Saved. Paste a new key to replace it' : 'sk-ant-…'} onChange={event => { setApiKey(event.target.value); setSaved(false); setResult(null); }} /></div>}
    {place === 'claude' && <p className="dialog-hint">Create a key at console.anthropic.com. It is kept on this computer next to the chat history and never shown here again. Anthropic bills the account of the key for each message.</p>}

    {place !== 'off' && place !== 'claude' && <div className="pref-row"><label htmlFor="chat-model-pick">Model</label>
      <select id="chat-model-pick" value={model} disabled={!models.length} onChange={event => { setModel(event.target.value); setSaved(false); setResult(null); }}>
        {!models.length ? <option value="">{busy === 'models' ? 'Loading…' : place === 'remote' ? 'Load the models first' : 'No models found'}</option> : <option value="">Choose a model…</option>}
        {models.map(item => <option key={item.name} value={item.name} disabled={!usable(item)}>{modelLabel(item)}</option>)}</select>
      {place === 'local' && <button type="button" className="icon-button" title="Reload the installed models" aria-label="Reload the installed models" disabled={busy === 'models'} onClick={() => load('local', '', model)}>{busy === 'models' ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />}</button>}</div>}
    {version && place !== 'off' && place !== 'claude' && models.length > 0 && <p className="dialog-hint">Ollama {version} · {models.filter(usable).length} of {models.length} models can call tools.</p>}

    {place !== 'off' && <div className="pref-row pref-toggle"><label htmlFor="chat-include-source"><span className="pref-label-text">Include the MT source of the open file in chat messages</span></label>
      <input id="chat-include-source" className="pref-switch" type="checkbox" role="switch" checked={includeSource} onChange={event => { setIncludeSource(event.target.checked); setSaved(false); }} /></div>}
    {place !== 'off' && <p className="dialog-hint">On: the assistant reads exact values (materials, numbers, expressions) from the file, so it answers more accurately and no longer guesses. Files over about 6,000 tokens are sent as an outline. Off: it only sees a summary of the model's structure.</p>}

    {place === 'remote' && <p className="chat-model-notice"><TriangleAlert size={14} /> <span>Chat messages include the open model's structure (object names, parameters, connections){includeSource ? <> <strong>and the MT source of the open file</strong></> : ''}. With this choice they are sent to <strong>{address || 'the address above'}</strong>. Only this PC and private network addresses are accepted.</span></p>}
    {place === 'claude' && <p className="chat-model-notice"><TriangleAlert size={14} /> <span>Chat messages include the open model's structure (object names, parameters, connections){includeSource ? <> <strong>and the MT source of the open file</strong></> : ''}. With Claude they leave this network and are sent over the internet to <strong>Anthropic</strong>. Choose Ollama to keep them here.</span></p>}
    {place === 'off' && <p className="dialog-hint">The assistant keeps working with library tools (inspect, find methods, find similar groups) but answers no open-ended questions.</p>}

    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {result && <p className={`chat-model-result ${result.ok ? 'ok' : 'bad'}`} role="status">{result.ok ? <Check size={14} /> : <TriangleAlert size={14} />} {result.message}{result.reply ? ` It replied “${result.reply}”.` : ''}</p>}
    <div className="chat-model-actions">
      {place !== 'off' && <button type="button" className="button" disabled={Boolean(blocker) || busy === 'test'} title={blocker || (place === 'claude' ? 'Ask Claude for one word with this key and time it' : 'Ask the model for one word and time it. A model that is not loaded yet takes longer.')} onClick={test}>{busy === 'test' ? <Loader2 size={14} className="spin" /> : <Plug size={14} />} Test connection</button>}
      <button type="button" className="button primary" disabled={Boolean(blocker) || busy === 'save'} title={blocker || 'Use this for the assistant from now on'} onClick={save}><Save size={14} /> Save model settings</button>
      {saved && <span className="chat-model-saved" role="status"><Check size={14} /> Saved. The assistant uses it from the next message.</span>}
      {blocker && <span className="dialog-hint">{blocker}</span>}</div>
  </DialogCard>;
}

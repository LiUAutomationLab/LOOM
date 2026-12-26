import React, { useEffect, useRef, useState } from 'react';
import { Check, Loader2, Plug, RefreshCw, Save, TriangleAlert } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import DialogCard from './DialogCard.jsx';
import { ORIGIN_NOTE, PLACES, addressFor, modelLabel, outsideHost, serverBlocker, placeOf, placeText, saveBlocker, usable } from './chatModel.js';
import { t } from './i18n/index.js';

// Preferences > Assistant > Chat model. The choice is kept by the server (it makes the model calls), not by the browser.
export default function ChatModelSettings({ onError }) {
  const [effective, setEffective] = useState(null), [place, setPlace] = useState('local'), [remote, setRemote] = useState('');
  const [models, setModels] = useState([]), [model, setModel] = useState(''), [version, setVersion] = useState('');
  const [busy, setBusy] = useState(''), [problem, setProblem] = useState(''), [result, setResult] = useState(null), [saved, setSaved] = useState(false);
  const [includeSource, setIncludeSource] = useState(true);
  const [claude, setClaude] = useState({ available: true, models: [] }), [apiKey, setApiKey] = useState(''), [hasKey, setHasKey] = useState(false);
  const [server, setServer] = useState({ address: '', agreed: false, names: [] }), [hasServerKey, setHasServerKey] = useState(false);   // any server with the common chat format
  const request = useRef(0);
  const [advanced, setAdvanced] = useState({ start_mode: 'led', router: '', num_ctx: 0 }), [advancedNote, setAdvancedNote] = useState('');   // CH-013

  const load = async (nextPlace, nextRemote, keep) => {   // ask the chosen machine what it has installed
    const address = addressFor(nextPlace, nextRemote);
    if (nextPlace === 'off' || nextPlace === 'claude' || nextPlace === 'server' || !address) { setModels([]); return; }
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
      setHasServerKey(Boolean(kept?.has_compatible_key));
      setServer({ address: kept?.compatible_url || (status.provider === 'compatible' ? status.endpoint : ''), agreed: Boolean(kept?.compatible_outside), names: [], model: kept?.compatible_model || '' });
      if (status.provider === 'anthropic' || status.provider === 'compatible') setModel(status.model);
      setIncludeSource(status.include_source !== false);
      setAdvanced({ start_mode: kept?.start_mode || 'led', router: kept?.router || '', num_ctx: kept?.num_ctx || 0 });
      const where = placeOf(status);
      setPlace(where);
      const remoteAddress = where === 'remote' ? status.endpoint : '';
      setRemote(remoteAddress);
      if (!['off', 'claude', 'server'].includes(where)) load(where, remoteAddress, status.model);
    }).catch(failure => onError?.(failure.message));
  }, []);

  const address = addressFor(place, remote);
  const outside = place === 'server' ? outsideHost(server.address) : '', typed = { ...server, model, outside };
  const blocker = place === 'server' ? serverBlocker(typed) : saveBlocker(place, address, model, models, { ...claude, key: apiKey.trim(), hasKey });
  const serverBody = { provider: 'compatible', base_url: server.address.trim(), api_key: apiKey.trim(), ...(server.agreed && outside ? { confirm_host: outside } : {}) };
  const changeServer = change => { setServer(current => ({ ...current, ...change })); setSaved(false); setResult(null); setProblem(''); };
  const listServer = async () => {   // the names the server itself gives
    setBusy('models'); setProblem(''); setResult(null);
    try {
      const { models: names } = await api('/api/chat/model/test', { method: 'POST', body: JSON.stringify(serverBody) });
      setServer(current => ({ ...current, names }));
      if (!names.length) setProblem('The server gives no list of models. Write the model name.');
      else if (names.length === 1 && !model) setModel(names[0]);
    } catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };
  const pick = next => {
    setPlace(next); setSaved(false); setResult(null); setProblem(''); setApiKey('');   // a key typed for one place is never sent to another
    if (next === 'local') load('local', '', model);
    else { setModels([]); setModel(next === 'server' ? server.model || '' : next === 'claude' ? (effective?.provider === 'anthropic' ? effective.model : claude.models[0]?.name || '') : ''); }
  };

  const test = async () => {
    setBusy('test'); setProblem(''); setResult(null);
    const body = place === 'server' ? { ...serverBody, model: model.trim() } : place === 'claude' ? { provider: 'anthropic', model, api_key: apiKey.trim() } : { base_url: address, model, ping: true };
    try { setResult(await api('/api/chat/model/test', { method: 'POST', body: JSON.stringify(body) })); }
    catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };
  const save = async () => {
    setBusy('save'); setProblem('');
    try {
      const body = place === 'off' ? { provider: '', include_source: includeSource }
        : place === 'claude' ? { provider: 'anthropic', model, api_key: apiKey.trim(), include_source: includeSource }
          : place === 'server' ? { ...serverBody, model: model.trim(), include_source: includeSource } : { provider: 'ollama', model, base_url: address, include_source: includeSource };
      const reply = await api('/api/chat/model', { method: 'POST', body: JSON.stringify(body) });
      setEffective(reply.effective); setSaved(true);
      setHasKey(Boolean(reply.saved?.has_api_key)); setHasServerKey(Boolean(reply.saved?.has_compatible_key)); setApiKey('');   // the key stays on the server; the field empties
      window.dispatchEvent(new Event('mt-chat-model-changed'));
    } catch (failure) { setProblem(failure.message); } finally { setBusy(''); }
  };

  const overridden = effective?.origin === 'environment';
  return <DialogCard title={t('Chat model')} remember="pref-Chat model" className="pref-section chat-model">
    {effective && <p className="chat-model-now" role="status">{t('Now:')} <strong>{effective.provider ? t('{model} on {value}', { model: effective.model, value: placeText(effective) }) : t('no model (library tools only)')}</strong>. {ORIGIN_NOTE[effective.origin ?? '']}</p>}
    {overridden && <p className="chat-model-warn" role="alert"><TriangleAlert size={14} /> {ORIGIN_NOTE.environment}</p>}

    <div className="pref-row"><label>{t('Where it runs')} <InfoTip about={t('the chat model')}>{t('The assistant explains the open model using a language model that runs in Ollama, Claude from Anthropic as an add-on, or another model server. Everything else in LOOM works without one.')}</InfoTip></label>
      <div className="segmented" role="radiogroup" aria-label={t('Where the model runs')}>{PLACES.map(item =>
        <button key={item.id} type="button" role="radio" aria-checked={place === item.id} className={place === item.id ? 'active' : ''} onClick={() => pick(item.id)}>{item.label}</button>)}</div></div>

    {place === 'remote' && <div className="pref-row"><label htmlFor="chat-remote">{t('Address')}</label>
      <input id="chat-remote" className="chat-model-address" placeholder="http://192.168.1.20:11434" value={remote} spellCheck={false}
        onChange={event => { setRemote(event.target.value); setSaved(false); setModels([]); setModel(''); }}
        onKeyDown={event => { if (event.key === 'Enter') load('remote', remote, model); }} />
      <button type="button" className="button" disabled={!remote.trim() || busy === 'models'} onClick={() => load('remote', remote, model)}>{busy === 'models' ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />} {t('Load models')}</button></div>}

    {place === 'claude' && !claude.available && <p className="chat-model-warn" role="alert"><TriangleAlert size={14} /> {t('The Claude add-on is not installed. In the project folder run')} <code>.venv\Scripts\python -m pip install langchain-anthropic</code> (or run setup.ps1 again), then restart Studio.</p>}
    {place === 'claude' && <div className="pref-row"><label htmlFor="chat-claude-model">{t('Model')}</label>
      <select id="chat-claude-model" value={model} onChange={event => { setModel(event.target.value); setSaved(false); setResult(null); }}>
        {claude.models.map(item => <option key={item.name} value={item.name}>{item.label}</option>)}</select></div>}
    {place === 'claude' && <div className="pref-row"><label htmlFor="chat-claude-key">{t('API key')}</label>
      <input id="chat-claude-key" className="chat-model-address" type="password" autoComplete="off" spellCheck={false} value={apiKey}
        placeholder={hasKey ? t('Saved. Paste a new key to replace it') : t('sk-ant-…')} onChange={event => { setApiKey(event.target.value); setSaved(false); setResult(null); }} /></div>}
    {place === 'claude' && <p className="dialog-hint">{t('Kept on this computer. Anthropic bills each message.')} <InfoTip about={t('the API key')}>Create a key at console.anthropic.com. It is kept next to the chat history and never shown here again. Each message is billed to the account of the key.</InfoTip></p>}

    {place === 'server' && <>
      <div className="pref-row"><label htmlFor="chat-server">{t('Address')} <InfoTip about={t('another model server')}>{t('Any server with the common chat format (OpenAI style): LM Studio, vLLM, llama.cpp, or a paid service. The address usually ends with /v1.')}</InfoTip></label>
        <input id="chat-server" className="chat-model-address" placeholder="http://127.0.0.1:1234/v1" value={server.address} spellCheck={false}
          onChange={event => { changeServer({ address: event.target.value, agreed: false, names: [] }); setHasServerKey(false); }} /></div>
      {outside && <div className="pref-row pref-toggle chat-model-notice"><label htmlFor="chat-server-agree"><TriangleAlert size={14} aria-hidden="true" /> <span>{t('Send my chat to')} <strong>{outside}</strong>. It is outside your network: messages, pictures and facts about the open model go there{includeSource ? t(', and its MT source') : ''}.</span></label>
        <input id="chat-server-agree" type="checkbox" checked={server.agreed} onChange={event => changeServer({ agreed: event.target.checked })} /></div>}
      <div className="pref-row"><label htmlFor="chat-server-key">{t('Key')}</label>
        <input id="chat-server-key" className="chat-model-address" type="password" autoComplete="off" spellCheck={false} value={apiKey}
          placeholder={hasServerKey ? t('Saved. Paste a new key to replace it') : t('Only if the server wants one')} onChange={event => { setApiKey(event.target.value); setSaved(false); setResult(null); }} /></div>
      <div className="pref-row"><label htmlFor="chat-server-model">{t('Model')}</label>
        <input id="chat-server-model" className="chat-model-address" list="chat-server-models" placeholder={server.names.length ? t('Choose one of {length}', { length: server.names.length }) : t('The name the server uses')} value={model} spellCheck={false}
          onChange={event => { setModel(event.target.value); setSaved(false); setResult(null); }} />
        <datalist id="chat-server-models">{server.names.map(name => <option key={name} value={name} />)}</datalist>
        <button type="button" className="button" disabled={Boolean(serverBlocker(typed, true)) || busy === 'models'} title={serverBlocker(typed, true) || t('Ask the server for its models')} onClick={listServer}>{busy === 'models' ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />} {t('Load models')}</button></div>
      {server.names.length > 1 && !model && <p className="dialog-hint" role="status">{t('The server has {length} models. Click the box to see them.', { length: server.names.length })}</p>}
    </>}

    {place !== 'off' && place !== 'claude' && place !== 'server' && <div className="pref-row"><label htmlFor="chat-model-pick">{t('Model')}</label>
      <select id="chat-model-pick" value={model} disabled={!models.length} onChange={event => { setModel(event.target.value); setSaved(false); setResult(null); }}>
        {!models.length ? <option value="">{busy === 'models' ? t('Loading…') : place === 'remote' ? t('Load the models first') : t('No models found')}</option> : <option value="">{t('Choose a model…')}</option>}
        {models.map(item => <option key={item.name} value={item.name} disabled={!usable(item)}>{modelLabel(item)}</option>)}</select>
      {place === 'local' && <button type="button" className="icon-button" title={t('Reload the installed models')} aria-label={t('Reload the installed models')} disabled={busy === 'models'} onClick={() => load('local', '', model)}>{busy === 'models' ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />}</button>}</div>}
    {version && place !== 'off' && place !== 'claude' && place !== 'server' && models.length > 0 && <p className="dialog-hint">{t('Ollama {version} · {length} of {length2} models can call tools.', { version: version, length: models.filter(usable).length, length2: models.length })}</p>}

    {place !== 'off' && <div className="pref-row pref-toggle"><label htmlFor="chat-include-source"><span className="pref-label-text">{t('Include the MT source of the open file in chat messages')}</span> <InfoTip about={t('sending the MT source')}>{t('On: the assistant reads exact values (materials, numbers, expressions) from the file, so it answers more accurately and no longer guesses. Files over about 6,000 tokens are sent as an outline. Off: it only sees a summary of the model\'s structure.')}</InfoTip></label>
      <input id="chat-include-source" className="pref-switch" type="checkbox" role="switch" checked={includeSource} onChange={event => { setIncludeSource(event.target.checked); setSaved(false); }} /></div>}

    {place === 'remote' && <p className="chat-model-notice"><TriangleAlert size={14} /> <span>{t('Chat messages include the open model\'s structure (object names, parameters, connections)')}{includeSource ? <> <strong>{t('and the MT source of the open file')}</strong></> : ''}. With this choice they are sent to <strong>{address || t('the address above')}</strong>. Only this PC and private network addresses are accepted.</span></p>}
    {place === 'claude' && <p className="chat-model-notice"><TriangleAlert size={14} /> <span>{t('Chat messages include the open model\'s structure (object names, parameters, connections)')}{includeSource ? <> <strong>{t('and the MT source of the open file')}</strong></> : ''}. With Claude they leave this network and are sent over the internet to <strong>{t('Anthropic')}</strong>. Choose Ollama to keep them here.</span></p>}
    {place === 'off' && <p className="dialog-hint">{t('Library tools only')} <InfoTip about={t('library tools only')}>{t('The assistant can still inspect, find methods and find similar groups. It answers no open questions.')}</InfoTip></p>}

    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {result && <p className={`chat-model-result ${result.ok ? 'ok' : 'bad'}`} role="status">{result.ok ? <Check size={14} /> : <TriangleAlert size={14} />} {result.message}{result.reply ? ` It replied “${result.reply}”.` : ''}</p>}
    <div className="chat-model-actions">
      {place !== 'off' && <button type="button" className="button" disabled={Boolean(blocker) || busy === 'test'} title={blocker || (place === 'claude' ? t('Ask Claude for one word with this key and time it') : t('Ask the model for one word and time it. A model that is not loaded yet takes longer.'))} onClick={test}>{busy === 'test' ? <Loader2 size={14} className="spin" /> : <Plug size={14} />} {t('Test connection')}</button>}
      <button type="button" className="button primary" disabled={Boolean(blocker) || busy === 'save'} title={blocker || t('Use this for the assistant from now on')} onClick={save}><Save size={14} /> {t('Save model settings')}</button>
      {saved && <span className="chat-model-saved" role="status"><Check size={14} /> {t('Saved. The assistant uses it from the next message.')}</span>}
      {blocker && <span className="dialog-hint">{blocker}</span>}</div>

    {place !== 'off' && <details className="chat-model-advanced"><summary>{t('Advanced: how a message starts, context size')}</summary>
      <div className="pref-row"><label htmlFor="chat-start-mode"><span className="pref-label-text">{t('How a message starts')}</span></label>
        <select id="chat-start-mode" value={advanced.start_mode} onChange={event => { setAdvanced(current => ({ ...current, start_mode: event.target.value })); setAdvancedNote(''); }}>
          <option value="led">{t('The model decides (recommended)')}</option>
          <option value="pipeline">{t('Always read the request first')}</option>
          <option value="router">{t('A small model picks the route first')}</option></select></div>
      {advanced.start_mode === 'router' && <div className="pref-row"><label htmlFor="chat-router"><span className="pref-label-text">{t('Route model (local)')}</span></label>
        <input id="chat-router" value={advanced.router} placeholder={t('qwen3.5:4b')} onChange={event => { setAdvanced(current => ({ ...current, router: event.target.value })); setAdvancedNote(''); }} /></div>}
      <div className="pref-row"><label htmlFor="chat-num-ctx"><span className="pref-label-text">{t('Context size, tokens (0: Ollama decides)')}</span></label>
        <input id="chat-num-ctx" type="number" min="0" step="1024" value={advanced.num_ctx} onChange={event => { setAdvanced(current => ({ ...current, num_ctx: Number(event.target.value) || 0 })); setAdvancedNote(''); }} /></div>
      <p className="dialog-hint">{t('A context size other than the loaded model\'s makes Ollama load it again. A setting in the environment (MT_CHAT_MODE, MT_CHAT_NUM_CTX) still wins.')}</p>
      <div className="chat-model-actions"><button type="button" className="button" onClick={async () => {
        try { await api('/api/chat/model', { method: 'POST', body: JSON.stringify({ advanced }) }); setAdvancedNote('Saved. It applies from the next message.'); }
        catch (failure) { setAdvancedNote(failure.message); }
      }}><Save size={14} /> {t('Save')}</button>{advancedNote && <span className="dialog-hint" role="status">{advancedNote}</span>}</div>
    </details>}
  </DialogCard>;
}

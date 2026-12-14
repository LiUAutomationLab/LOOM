import React, { useEffect, useState } from 'react';
import { Check, Loader2, Settings2 } from 'lucide-react';
import { api } from '../model.js';
import { LOCAL_URL, ORIGIN_NOTE, menuChoices, placeOf } from '../chatModel.js';

const LISTED = new Map();   // address -> { at, listing }: the server asks Ollama about every model (seconds), so a list is kept a minute

async function listModels(address) {
  const kept = LISTED.get(address);
  if (kept && Date.now() - kept.at < 60000) return kept.listing;
  const listing = await api(`/api/chat/model/models?base_url=${encodeURIComponent(address)}`);
  LISTED.set(address, { at: Date.now(), listing });
  return listing;
}

// The model chip's menu in the Chat: the models it can switch to, the one in use ticked. Picking one saves it at once (the same
// choice as Preferences > Assistant > Chat model, which "More settings" opens for the rest: another computer, the Claude key, Off).
export default function ModelMenu({ status, disabled, onClose }) {
  const [choices, setChoices] = useState(null), [problem, setProblem] = useState(''), [saving, setSaving] = useState('');

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const settings = await api('/api/chat/model');
        const address = placeOf(status) === 'remote' ? status.endpoint : settings.saved?.base_url || LOCAL_URL;
        const listing = await listModels(address).catch(failure => {
          if (live) setProblem(`Could not list the models on ${address}: ${failure.message}`);
          return { models: [] };
        });
        if (live) setChoices(menuChoices(status, listing, settings));
      } catch (failure) { if (live) { setProblem(failure.message); setChoices({ ollama: [], claude: [], fixed: false }); } }
    })();
    return () => { live = false; };
  }, []);

  const choose = async row => {
    if (row.current) { onClose(); return; }
    setSaving(row.key); setProblem('');
    try {
      await api('/api/chat/model', { method: 'POST', body: JSON.stringify(row.body) });
      window.dispatchEvent(new Event('mt-chat-model-changed'));   // the chip and Preferences read the new choice
      onClose();
    } catch (failure) { setProblem(failure.message); } finally { setSaving(''); }
  };
  const more = () => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } })); };

  const row = item => <button key={item.key} type="button" role="menuitemradio" aria-checked={item.current} className={`mtc-row ${item.current ? 'mtc-current' : ''}`}
    disabled={disabled || Boolean(saving) || choices?.fixed} onClick={() => choose(item)} title={item.detail ? `${item.label} · ${item.detail}` : item.label}>
    {saving === item.key ? <Loader2 size={14} className="spin" aria-hidden="true" /> : <Check size={14} aria-hidden="true" style={{ visibility: item.current ? 'visible' : 'hidden' }} />}
    <span>{item.label}</span>{item.detail && <small className="mtc-dim">{item.detail}</small>}</button>;

  return <div className="mtc-pop mtc-models" role="menu" aria-label="Chat model">
    {!choices && !problem && <p className="mtc-dim mtc-small mtc-pad"><Loader2 size={13} className="spin" aria-hidden="true" /> Listing the models…</p>}
    {choices?.fixed && <p className="mtc-dim mtc-small mtc-pad">{ORIGIN_NOTE.environment}</p>}
    {choices?.ollama.length > 0 && <><small className="mtc-menu-head">{placeOf(status) === 'remote' ? 'On the other computer' : 'On this PC'}</small>{choices.ollama.map(row)}</>}
    {choices?.claude.length > 0 && <><small className="mtc-menu-head">Claude</small>{choices.claude.map(row)}</>}
    {choices && !choices.ollama.length && !choices.claude.length && !problem && <p className="mtc-dim mtc-small mtc-pad">No model that can use tools is installed. Add one in Preferences.</p>}
    {problem && <p className="chat-error mtc-small mtc-pad" role="alert">{problem}</p>}
    {disabled && <p className="mtc-dim mtc-small mtc-pad">Switch after this answer finishes.</p>}
    <button type="button" role="menuitem" className="mtc-row mtc-more" onClick={more}><Settings2 size={14} aria-hidden="true" /><span>More settings…</span></button>
  </div>;
}

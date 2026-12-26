import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Check, ChevronDown, ChevronRight, Loader2, Settings2 } from 'lucide-react';
import { api } from '../model.js';
import { agentName, firstRows, foldedGroups, isClaude, openCodeLabel, openCodeRows, pickModel, saveFolded } from './openCodeChoice.js';
import { getSetting, updateSetting } from '../settings.js';
import { LOCAL_URL, ORIGIN_NOTE, menuChoices, placeOf } from '../chatModel.js';
import { t } from '../i18n/index.js';

const THINKING = [['default', 'Default'], ['low', 'Low'], ['medium', 'Medium'], ['high', 'High']];   // assistant.agentThinking (opencode_acp.THINK)
const LISTED = new Map();   // address -> { at, listing }: the server asks Ollama about every model (seconds), so a list is kept a minute

export async function listModels(address) {
  const kept = LISTED.get(address);
  if (kept && Date.now() - kept.at < 60000) return kept.listing;
  const listing = await api(`/api/chat/model/models?base_url=${encodeURIComponent(address)}`);
  LISTED.set(address, { at: Date.now(), listing });
  return listing;
}

// The model chip's menu in the Chat: the models it can switch to, the one in use ticked. Picking one saves it at once (the same
// choice as Preferences > Assistant > Chat model, which "More settings" opens for the rest: another computer, the Claude key, Off).
// OpenCode's own models follow in a second group: picking one sends this Chat's messages to OpenCode (chat/openCodeChoice.js).
export default function ModelMenu({ status, disabled, onClose, openCode = '' }) {
  // inside the window, whatever the Chat's place: in a narrow window the menu ran past the right edge, with "10 more…" and the online models out of
  // view (#14, 2026-12-22). Moved back by what sticks out, and no taller than the room above the Chat box.
  const box = useRef(null), [inside, setInside] = useState(undefined);
  useLayoutEffect(() => {
    const keep = () => {
      const menu = box.current;
      if (!menu) return;
      menu.style.translate = ''; menu.style.maxHeight = '';
      const room = menu.getBoundingClientRect(), right = window.innerWidth - 8;
      const left = Math.min(0, right - room.right) + Math.max(0, 8 - (room.left + Math.min(0, right - room.right)));
      setInside({ ...(left ? { translate: `${Math.round(left)}px 0` } : {}), ...(room.top < 8 ? { maxHeight: Math.max(160, room.bottom - 8) } : {}) });
    };
    keep();
    window.addEventListener('resize', keep);
    return () => window.removeEventListener('resize', keep);
  }, []);
  const [think, setThink] = useState(() => getSetting('assistant.agentThinking'));
  const [choices, setChoices] = useState(null), [problem, setProblem] = useState(''), [saving, setSaving] = useState('');

  const [outside, setOutside] = useState(null), [claude, setClaude] = useState(null), [all, setAll] = useState(() => new Set()), [folded, setFolded] = useState(foldedGroups);
  useEffect(() => {
    let live = true;
    api('/api/opencode').then(value => { if (live) setOutside(value); }).catch(() => { if (live) setOutside({ installed: false }); });
    api('/api/claude-agent').then(value => { if (live) setClaude(value); }).catch(() => {});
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
  }, [status?.provider, status?.model]);   // eslint-disable-line react-hooks/exhaustive-deps

  const choose = async row => {
    if (row.current) { if (openCode) pickModel(''); onClose(); return; }
    setSaving(row.key); setProblem('');
    try {
      await api('/api/chat/model', { method: 'POST', body: JSON.stringify(row.body) });
      window.dispatchEvent(new Event('mt-chat-model-changed'));   // the chip and Preferences read the new choice
      pickModel('');
      onClose();
    } catch (failure) { setProblem(failure.message); } finally { setSaving(''); }
  };
  const more = () => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'preferences:assistant' } })); };

  const ticked = item => item.current && !openCode;
  const row = item => <button key={item.key} type="button" role="menuitemradio" aria-checked={ticked(item)} className={`mtc-row ${ticked(item) ? 'mtc-current' : ''}`}
    disabled={disabled || Boolean(saving) || choices?.fixed} onClick={() => choose(item)} title={item.detail ? `${item.label} · ${item.detail}` : item.label}>
    {saving === item.key ? <Loader2 size={14} className="spin" aria-hidden="true" /> : <Check size={14} aria-hidden="true" style={{ visibility: ticked(item) ? 'visible' : 'hidden' }} />}
    <span>{item.label}</span>{item.detail && <small className="mtc-dim">{item.detail}</small>}</button>;

  // a category folds to its header, which then names the model in use if it is in there; the menu opens the next time as it was left (user, 2026-12-12)
  const fold = id => setFolded(current => { const next = new Set(current); next.has(id) ? next.delete(id) : next.add(id); saveFolded(next); return next; });
  const head = (id, label, count, { big = false, title, inUse = '' } = {}) => <button type="button" className={`mtc-menu-fold ${big ? 'mtc-menu-title' : 'mtc-menu-head'}`} aria-expanded={!folded.has(id)} title={title} onClick={() => fold(id)}>
    {folded.has(id) ? <ChevronRight size={12} aria-hidden="true" /> : <ChevronDown size={12} aria-hidden="true" />}<span>{label}</span>{folded.has(id) && <small>{inUse || count}</small>}</button>;
  const group = (id, label, rows, draw, few, options) => {
    if (!rows?.length) return null;
    const shown = all.has(id) ? rows : firstRows(rows, few), used = rows.find(item => item.current && (id.startsWith('opencode') || !openCode));
    return <React.Fragment key={id}>{head(id, label, rows.length, { ...options, inUse: used?.label })}
      {!folded.has(id) && shown.map(draw)}
      {!folded.has(id) && rows.length > shown.length && <button type="button" role="menuitem" className="mtc-row" onClick={() => setAll(current => new Set(current).add(id))}><span className="mtc-row-gap" aria-hidden="true" /><span>{rows.length - shown.length} {t('more…')}</span></button>}
    </React.Fragment>;
  };
  const studio = [...(choices?.ollama || []), ...(choices?.cloud || []), ...(choices?.claude || []), ...(choices?.server || [])], places = openCodeRows(outside?.models, openCode);
  const openCodeRow = item => <button key={item.id} type="button" role="menuitemradio" aria-checked={item.current} className={`mtc-row ${item.current ? 'mtc-current' : ''}`} disabled={disabled}
    onClick={() => { if (!item.current) pickModel(item.id); onClose(); }} title={item.online ? t('{id}: runs online. Your messages, pictures and the model\'s code leave this PC.', { id: item.id }) : t('{id}: runs on this PC', { id: item.id })}>
    <Check size={14} aria-hidden="true" style={{ visibility: item.current ? 'visible' : 'hidden' }} /><span>{item.label}</span>{item.detail && <small className="mtc-dim">{item.detail}</small>}</button>;

  return <div ref={box} style={inside} className="mtc-pop mtc-models" role="menu" aria-label={t('Chat model')}>
    {head('studio', 'Studio assistant', studio.length, { big: true, inUse: openCode ? '' : studio.find(item => item.current)?.label })}
    {!folded.has('studio') && <>
      {!choices && !problem && <p className="mtc-dim mtc-small mtc-pad"><Loader2 size={13} className="spin" aria-hidden="true" /> {t('Listing the models…')}</p>}
      {choices?.fixed && <p className="mtc-dim mtc-small mtc-pad">{ORIGIN_NOTE.environment}</p>}
      {group('studio-here', placeOf(status) === 'remote' ? 'On the other computer' : 'On this PC', choices?.ollama, row, 3)}
      {group('studio-cloud', 'Ollama cloud', choices?.cloud, row, 1, { title: "Cloud models run on ollama.com through the Ollama on this PC, which must be signed in: your messages and the model's code leave this PC" })}
      {group('studio-claude', 'Claude', choices?.claude, row, 2)}
      {group('studio-server', 'Other server', choices?.server, row, 1, { title: 'The model server set in Preferences. Your messages go to the address shown' })}
      {choices && !studio.length && !problem && <p className="mtc-dim mtc-small mtc-pad">{t('No model that can use tools is installed. Add one in Preferences.')}</p>}</>}
    {outside?.installed !== false && outside?.use !== 'off' && <div className="mtc-menu-second">
      {head('opencode', 'OpenCode', outside?.models?.length ?? '', { big: true, inUse: openCode && !isClaude(openCode) && openCodeLabel(openCode), title: "OpenCode works on the open model with LOOM's tools, using its own models" })}
      {!folded.has('opencode') && <>
        {!outside && <p className="mtc-dim mtc-small mtc-pad"><Loader2 size={13} className="spin" aria-hidden="true" /> {t('Asking OpenCode for its models…')}</p>}
        {group('opencode-here', 'On this PC', places.here, openCodeRow, 3)}
        {group('opencode-online', 'Online', places.online, openCodeRow, 3, { title: "Your messages, pictures and the model's code leave this PC" })}
        {outside?.problem && <p className="mtc-dim mtc-small mtc-pad">{outside.problem}</p>}</>}</div>}
    {claude?.installed && claude.use !== 'off' && <div className="mtc-menu-second">
      {head('claude-agent', agentName('claude-agent/'), claude.models.length || '', { big: true, inUse: isClaude(openCode) && openCodeLabel(openCode), title: "Claude's own agent works on the open model with LOOM's tools. It is paid by use with your Anthropic API key, and your messages, pictures and the model's code leave this PC" })}
      {!folded.has('claude-agent') && (claude.has_key ? claude.models.map(item => ({ ...item, current: item.id === openCode })).map(openCodeRow)
        : <p className="mtc-dim mtc-small mtc-pad">{t('Add an Anthropic API key under More settings to use it.')}</p>)}</div>}
    {openCode && <div className="mtc-menu-second mtc-think-row" role="group" aria-label={t('Thinking')} title={t('How much it thinks before it acts, for the next message. What it thinks is shown on the build card')}>
      <span>{t('Thinking')}</span>{THINKING.map(([value, label]) => <button key={value} type="button" aria-pressed={think === value} onClick={() => { updateSetting('assistant.agentThinking', value); setThink(value); }}>{label}</button>)}</div>}
    {problem && <p className="chat-error mtc-small mtc-pad" role="alert">{problem}</p>}
    {disabled && <p className="mtc-dim mtc-small mtc-pad">{t('Switch after this answer finishes.')}</p>}
    <button type="button" role="menuitem" className="mtc-row mtc-more" onClick={more}><Settings2 size={14} aria-hidden="true" /><span>{t('More settings…')}</span></button>
  </div>;
}

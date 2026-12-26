import React, { useEffect, useState } from 'react';
import { Check, Plus, Trash2 } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { t } from '../i18n/index.js';

// The project's standing instructions and the facts the assistant keeps ("Remember that ..."), shown and edited in the Chat's context panel.
// Both go into the model's instructions for every conversation of the project. `version` changes when a turn remembered something.
export default function ProjectNotes({ project, version, onError }) {
  const [saved, setSaved] = useState(null), [instructions, setInstructions] = useState(''), [memory, setMemory] = useState([]);
  const [newFact, setNewFact] = useState(''), [busy, setBusy] = useState(false), [done, setDone] = useState(false);
  useEffect(() => {
    if (!project) return undefined;
    const controller = new AbortController();
    api('/api/chat/notes', { method: 'POST', signal: controller.signal, body: JSON.stringify({ project }) })
      .then(value => { setSaved(value); setInstructions(value.instructions); setMemory(value.memory); })
      .catch(failure => { if (failure.name !== 'AbortError') onError?.(failure.message); });
    return () => controller.abort();
  }, [project, version]);
  const save = async (next = {}) => {
    setBusy(true); setDone(false);
    try {
      const value = await api('/api/chat/notes/save', { method: 'POST', body: JSON.stringify({ project, instructions: next.instructions ?? instructions, memory: next.memory ?? memory }) });
      setSaved(value); setInstructions(value.instructions); setMemory(value.memory); setDone(true);
    } catch (failure) { onError?.(failure.message); } finally { setBusy(false); }
  };
  const forget = async index => {   // a saved fact goes through the forget route, so the removal is logged on Project memory; an unsaved one just goes
    const fact = memory[index];
    if (!fact?.id) { save({ memory: memory.filter((_, i) => i !== index) }); return; }
    setBusy(true); setDone(false);
    try {
      const value = await api('/api/harness/facts/forget', { method: 'POST', body: JSON.stringify({ project, id: fact.id }) });
      setSaved(current => ({ ...current, memory: value.memory })); setMemory(current => current.filter((_, i) => i !== index)); setDone(true);
    } catch (failure) { onError?.(failure.message); } finally { setBusy(false); }
  };
  if (!project || !saved) return null;
  const changed = instructions !== saved.instructions || JSON.stringify(memory) !== JSON.stringify(saved.memory);
  const addFact = () => { const text = newFact.trim(); if (!text) return; const next = [...memory, { text }]; setNewFact(''); save({ memory: next }); };
  return <div className="mtc-notes">
    <h3>{t('Instructions for {project}', { project: project })}</h3>
    <textarea aria-label={t('Standing instructions for {project}', { project: project })} rows={3} maxLength={4000} value={instructions} placeholder={t('For example: give sizes in mm, name new parameters in camelCase, prefer S355 steel.')}
      onChange={event => { setInstructions(event.target.value); setDone(false); }} />
    <h3>{t('Memory')} <span className="mtc-dim">{memory.length ? `${memory.length} fact${memory.length === 1 ? '' : 's'}` : ''}</span></h3>
    {memory.length === 0 && <p className="chat-hint">{t('Say “Remember that …” in the Chat, or add a fact here.')} <InfoTip about="facts">{t('Every conversation in {project} uses them.', { project: project })}</InfoTip></p>}
    <ul className="mtc-facts">{memory.map((fact, index) => <li key={fact.id || index}>
      <input aria-label={`Fact ${index + 1}`} value={fact.text} maxLength={300} onChange={event => { setMemory(current => current.map((item, i) => i === index ? { ...item, text: event.target.value } : item)); setDone(false); }} />
      <button type="button" className="mtc-tool" title={t('Forget this')} aria-label={t('Forget: {value}', { value: fact.text.slice(0, 40) })} disabled={busy} onClick={() => forget(index)}><Trash2 size={13} /></button>
    </li>)}</ul>
    <div className="mtc-fact-add"><input aria-label={t('New fact to remember')} placeholder={t('Add a fact')} value={newFact} maxLength={300}
      onChange={event => setNewFact(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); addFact(); } }} />
      <button type="button" className="mtc-tool" title={t('Remember this')} aria-label={t('Remember this fact')} disabled={busy || !newFact.trim()} onClick={addFact}><Plus size={14} /></button></div>
    <div className="mtc-notes-foot">
      {done && !changed && <span className="mtc-dim mtc-small"><Check size={12} aria-hidden="true" /> {t('Saved')}</span>}
      <button type="button" className="button" disabled={busy || !changed} onClick={() => save()}>{t('Save')}</button></div>
  </div>;
}

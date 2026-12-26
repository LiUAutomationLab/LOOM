import React, { useEffect, useState } from 'react';
import { Check, CircleAlert, CircleX, MapPin, MinusCircle } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { profileRows, statusOf } from './reviewChecklist.js';
import { t } from './i18n/index.js';

// Review checklist (audit REV-014, REV-020, REV-021, REV-023): the checks that apply to the model, each with its verdict and a click that opens its
// panel; the project's check profile; Save report; notes pinned to the model. The numbers come from the Inspect analyses on the server.

async function post(path, kind, options, draft) {
  const response = await fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' },
    body: JSON.stringify({ path, kind, options, ...(draft == null ? {} : { source: draft }) }) });
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
  return data;
}
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const ICONS = { pass: Check, warn: CircleAlert, fail: CircleX, skip: MinusCircle, off: MinusCircle };

export default function ReviewChecklist({ path, draft, result, onResult }) {
  const [busy, setBusy] = useState(''), [error, setError] = useState(''), [said, setSaid] = useState('');
  const [profile, setProfile] = useState(result.profile), [text, setText] = useState(''), [placing, setPlacing] = useState(false), [at, setAt] = useState(null);
  useEffect(() => { setProfile(result.profile); }, [result.profile]);
  const act = async (label, work) => { setBusy(label); setError(''); setSaid(''); try { await work(); } catch (failure) { setError(failure.message); } finally { setBusy(''); } };
  const rerun = (options, note) => act('run', async () => { const data = await post(path, 'checklist', options, draft); onResult(data); if (note) setSaid(note(data)); });
  useEffect(() => {   // placing a note: the next click on the model is its place
    if (!placing) return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => { setAt({ at_m: event.detail.point, body: event.detail.body }); setPlacing(false); };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [placing]);
  const notes = result.notes || [], open = notes.filter(note => note.state === 'open');
  const changeNotes = options => act('notes', async () => { const data = await post(path, 'review-notes', options, null); onResult({ ...result, notes: data.notes, overlay: data.overlay }); fire('mt-analysis-overlay', data.overlay && Object.keys(data.overlay).length ? data.overlay : null); });
  const addNote = () => { if (!text.trim()) return; changeNotes({ add: { text, ...(at || {}), from: 'person' } }); setText(''); setAt(null); };
  const verdictText = { pass: 'Ready: every check passed.', warn: 'Ready, with warnings.', fail: `Not ready: ${(result.blocking || []).join(', ')} must pass.` }[result.verdict];
  return <div className="review-checklist">
    {error && <p className="three-group-error" role="alert">{error}</p>}
    <p className={result.verdict === 'pass' ? 'find-clear' : 'dialog-hint find-partial'} role="status">{verdictText}{result.draft ? ' (with your unsaved changes)' : ''}</p>
    <ul className="find-list" aria-label={t('Checks')}>{(result.checks || []).map(row => { const Icon = ICONS[row.status] || Check; return <li key={row.name} className={`find-card review-check ${statusOf(row)}`}>
      <button type="button" className="find-head" title={t('Open this check on its own')} onClick={() => fire('mt-action', { action: `inspect:${row.name}` })}>
        <Icon size={14} aria-hidden="true" /><span className="find-name">{row.label}{row.required ? ' *' : ''}</span><span className="review-seconds">{row.status === 'off' || row.status === 'skip' ? '' : `${row.seconds} s`}</span></button>
      <p className="find-facts">{row.text}</p></li>; })}</ul>
    <p className="dialog-hint">{t('* must pass before the model is ready.')} {result.profile_saved ? t('Limits from the project\'s check profile.') : t('Default limits: save them as the project\'s profile below.')}</p>
    <div className="find-actions">
      <button type="button" className="button primary" disabled={Boolean(busy)} onClick={() => rerun({ save: true }, data => `Saved as ${data.saved_as}.`)}>{t('Save report')}</button>
      {said && <span className="dialog-hint" role="status">{said}</span>}</div>
    {(result.reports || []).length > 0 && <details className="find-done"><summary>{t('Saved reports ({length})', { length: result.reports.length })}</summary><ul className="review-reports">{result.reports.map(row =>
      <li key={row.file}><code>{row.at || '?'}</code> · {row.verdict}</li>)}</ul></details>}
    <details className="find-done"><summary>{t('Check profile')}</summary>
      <table className="parameter-table review-profile"><thead><tr><th>{t('Check')}</th><th>{t('Run')}</th><th>{t('Must pass')}</th><th>{t('Limit')}</th></tr></thead><tbody>
        {profileRows(profile).map(row => <tr key={row.name}><td>{row.label}</td>
          <td><input type="checkbox" aria-label={t('Run {label}', { label: row.label })} checked={row.on} onChange={event => setProfile(old => ({ checks: { ...old.checks, [row.name]: { ...old.checks[row.name], on: event.target.checked } } }))} /></td>
          <td><input type="checkbox" aria-label={t('{label} must pass', { label: row.label })} checked={row.required} onChange={event => setProfile(old => ({ checks: { ...old.checks, [row.name]: { ...old.checks[row.name], required: event.target.checked } } }))} /></td>
          <td>{row.limit && <label className="review-limit"><input type="number" min="0" step="any" aria-label={`${row.label} ${row.limit.label}`} value={row.limit.value}
            onChange={event => setProfile(old => ({ checks: { ...old.checks, [row.name]: { ...old.checks[row.name], [row.limit.key]: Number(event.target.value) } } }))} /> {row.limit.label}</label>}</td></tr>)}</tbody></table>
      <div className="find-actions"><button type="button" className="button" disabled={Boolean(busy)} onClick={() => rerun({ profile })}>{t('Run with these')}</button>
        <button type="button" className="button" disabled={Boolean(busy)} onClick={() => rerun({ profile, save_profile: true }, () => 'Kept as the project\'s check profile.')}>{t('Save for the project')}</button>
        <InfoTip about={t('the check profile')}>Kept in the project (harness/review-profile.json). Agents and the next review use the same limits.</InfoTip></div></details>
    <h4 className="review-notes-head">{t('Notes')}{open.length ? ` (${open.length} open)` : ''}</h4>
    {notes.length > 0 && <ul className="find-list" aria-label={t('Review notes')}>{notes.map(note => <li key={note.id} className={`find-card ${note.state === 'open' ? 'changed' : 'accepted'}`}>
      <button type="button" className="find-head" disabled={!note.at_m} title={note.at_m ? t('Show where it is') : t('Not pinned to a place')} onClick={() => fire('mt-view-command', { action: 'view:zoomPoint', at: note.at_m, radius: 0.05 })}>
        <b className="find-no">{note.id}</b><span className="find-name">{note.text}</span></button>
      <div className="find-actions">{note.state === 'open' ? <button type="button" className="link-button" onClick={() => changeNotes({ done: note.id })}>{t('Done')}</button>
        : <button type="button" className="link-button" onClick={() => changeNotes({ reopen: note.id })}>{t('Open again')}</button>}
        <button type="button" className="link-button" onClick={() => changeNotes({ remove: note.id })}>{t('Remove')}</button></div></li>)}</ul>}
    <form className="review-note-add" onSubmit={event => { event.preventDefault(); addNote(); }}>
      <input type="text" value={text} maxLength={500} placeholder={t('A note for this model…')} aria-label={t('New note')} onChange={event => setText(event.target.value)} />
      <button type="button" className={`icon-button${placing ? ' active' : ''}`} title={at ? t('Pinned: click to place it again') : t('Pin it: then click the model')} aria-pressed={placing} onClick={() => setPlacing(value => !value)}><MapPin size={14} /></button>
      <button type="submit" className="button" disabled={!text.trim() || Boolean(busy)}>{t('Add')}</button></form>
    {placing && <p className="dialog-hint" role="status">{t('Click the model where the note belongs.')}</p>}
    {at && !placing && <p className="dialog-hint">{t('Pinned to')} {at.body || t('the model')}.</p>}
  </div>;
}

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Download, FolderInput, ListOrdered, RefreshCw, Send, Sparkles, Trash2, Upload } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import MtCode from '../MtCode.jsx';
import Mascot from '../help/Mascot.jsx';
import { downloadJson } from '../help/HelpBot.jsx';
import useCommand from './useCommand.js';

const KIND_LABEL = { bug: 'Problem', idea: 'Idea', gap: 'Unanswered question', question: 'Question', tool: 'Missing tool' };

function Destination({ config, onSaved, setNotice, setProblems }) {
  const [draft, setDraft] = useState(config);
  const saved = JSON.stringify(config);
  useEffect(() => setDraft(config), [saved]);   // eslint-disable-line react-hooks/exhaustive-deps -- only when the saved settings change: a reload of the list must not wipe a half-typed address (audit AW-032)
  const save = async event => {
    event.preventDefault();
    try { onSaved(await api('/api/feedback/config', { method: 'POST', body: JSON.stringify(draft) })); setNotice('Feedback settings saved.'); }
    catch (failure) { setProblems([failure.message]); }
  };
  const kind = draft.destination.kind;
  return <form className="ag-card fb-destination" onSubmit={save}>
    <h4>Where reports go <InfoTip about="the destinations">A folder in OneDrive or Teams uploads by itself. A web address can be a Teams or Power Automate workflow, a form backend or a script. Nothing here needs a password inside LOOM.</InfoTip></h4>
    <div className="fb-radios" role="radiogroup" aria-label="Destination">
      {[['none', 'Only this computer'], ['folder', 'A folder that syncs'], ['webhook', 'A web address']].map(([value, label]) =>
        <label key={value}><input type="radio" name="fb-destination" checked={kind === value} onChange={() => setDraft({ ...draft, destination: { kind: value, target: value === config.destination.kind ? config.destination.target : '' } })} /> {label}</label>)}
    </div>
    {kind === 'folder' && <label>Folder<input value={draft.destination.target} onChange={event => setDraft({ ...draft, destination: { kind, target: event.target.value } })} placeholder="C:\Users\you\OneDrive - Linköpings universitet\MT feedback" /></label>}
    {kind === 'webhook' && <label>https address that accepts JSON<input value={draft.destination.target} onChange={event => setDraft({ ...draft, destination: { kind, target: event.target.value } })} placeholder="https://prod-00.westeurope.logic.azure.com/workflows/…" /></label>}
    {kind !== 'none' && <label className="fb-inline"><input type="checkbox" checked={draft.auto_share} onChange={event => setDraft({ ...draft, auto_share: event.target.checked })} /> Send each new report automatically</label>}
    <label>Collect from (for whoever reads the reports)<input value={draft.inbox} onChange={event => setDraft({ ...draft, inbox: event.target.value })} placeholder="The shared folder the students' reports arrive in" /></label>
    <div className="hb-row"><button type="submit" className="button">Save</button></div>
  </form>;
}

function Digest({ digest, onWrite }) {   // onWrite reports its own failure
  return <section className="fb-digest">
    <div className="ag-bar"><h3>Improvement digest</h3><button type="button" className="button" onClick={onWrite}><ListOrdered size={14} /> Rewrite digest</button></div>
    <p className="ag-muted">Most reported first. <InfoTip about="the ranking">Problems ranked by reports (counted five times) plus how often the app saw them. Also written to <code>output/feedback/DIGEST.md</code> for an improver agent or a person to read.</InfoTip></p>
    {!digest?.groups?.length ? <p className="ag-muted">Nothing yet.</p> : <ol className="fb-groups">{digest.groups.slice(0, 25).map(group => <li key={group.key}>
      <span className={`fb-kind ${group.kind}`}>{KIND_LABEL[group.kind] || group.kind}</span><b>{group.title}</b>
      <small>{group.reports.length} report{group.reports.length === 1 ? '' : 's'} · seen {group.seen} · {group.open} open · {Object.entries(group.where).map(([key, value]) => `${key} ${value}`).join(', ')}</small></li>)}</ol>}
  </section>;
}

export default function FeedbackTab({ setNotice, setProblems, command }) {
  const [data, setData] = useState(null), [selected, setSelected] = useState(null), [report, setReport] = useState(null), [filter, setFilter] = useState('open');
  const [digest, setDigest] = useState(null), [resolution, setResolution] = useState(''), [busy, setBusy] = useState(false);
  const fileInput = useRef(null);
  const selectedRef = useRef(null);   // the report selected now, for replies that arrive later
  const load = useCallback(async () => {
    try { setData(await api(`/api/feedback${filter === 'all' ? '' : `?status=${filter}`}`)); } catch (failure) { setProblems([failure.message]); }
  }, [filter, setProblems]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {   // a report filed from the helper while this page is open
    window.addEventListener('mt-feedback-changed', load);
    return () => window.removeEventListener('mt-feedback-changed', load);
  }, [load]);
  useEffect(() => { api('/api/feedback/digest').then(setDigest).catch(() => {}); }, []);
  useEffect(() => {
    selectedRef.current = selected;
    if (!selected) { setReport(null); return undefined; }
    let live = true;   // a slow reply for a report no longer selected must not replace the one now shown
    api(`/api/feedback/read?id=${selected}`).then(value => { if (!live) return; setReport(value); setResolution(value.resolution || ''); }).catch(failure => { if (live) setProblems([failure.message]); });
    return () => { live = false; };
  }, [selected, setProblems]);
  const post = async (path, body, done) => {
    setBusy(true);
    try { const result = await api(path, { method: 'POST', body: JSON.stringify(body) }); if (done) setNotice(typeof done === 'function' ? done(result) : done); await load(); return result; }
    catch (failure) { setProblems([failure.message]); return null; } finally { setBusy(false); }
  };
  const importFile = async event => {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file) return;
    try { await post('/api/feedback/import', { bundle: JSON.parse(await file.text()) }, result => `Imported ${result.added} report${result.added === 1 ? '' : 's'} (${result.skipped} already here).`); }
    catch { setProblems(['That file is not a LOOM feedback file.']); }
  };
  const rows = data?.reports || [];
  const [drafting, setDrafting] = useState(false), [draftNote, setDraftNote] = useState('');
  useEffect(() => setDraftNote(''), [selected]);
  const draftResolution = async () => {
    const id = report.id;
    setDrafting(true); setDraftNote('');
    try {
      const result = await api('/api/feedback/suggest', { method: 'POST', body: JSON.stringify({ id }) });
      if (selectedRef.current !== id) return;   // another report was picked meanwhile: this draft is not for it
      if (result.found) { setResolution(result.draft); setDraftNote(`Draft from ${result.basis}${result.by_model ? ', worded by the assistant model' : ''}. Check it and edit before resolving.`); }
      else setDraftNote(result.note);
    } catch (failure) { setProblems([failure.message]); } finally { setDrafting(false); }
  };
  const download = async () => downloadJson(`mt-feedback-${new Date().toISOString().slice(0, 10)}.json`, await api(`/api/feedback/bundle?ids=${rows.map(row => row.id).join(',')}`));
  useCommand(command, Boolean(data), name => {   // the Feedback ribbon tab
    if (name === 'share') { if (data.config.destination.kind === 'none') setNotice('Choose where reports go first, below.'); else if (rows.length) post('/api/feedback/share', { ids: rows.map(row => row.id) }, result => `Sent ${result.sent} report${result.sent === 1 ? '' : 's'}.`); else setNotice('There are no reports to send.'); }
    else if (name === 'download') { if (rows.length) download(); else setNotice('There are no reports to download.'); }
    else if (name === 'import') fileInput.current?.click();
    else if (name === 'collect') { if (data.config.inbox) post('/api/feedback/collect', {}, result => `Collected ${result.added} new report${result.added === 1 ? '' : 's'}.`); else setNotice('Set the inbox folder first, under Where reports go.'); }
    else if (name === 'digest') { setSelected(null); api('/api/feedback/digest').then(setDigest).catch(failure => setProblems([failure.message])); }
  });
  return <div className="ag-pane fb">
    <header className="ag-bar">
      <Mascot mood="reporting" size={30} follow={false} />
      <label className="ag-project">Show<select value={filter} onChange={event => setFilter(event.target.value)}><option value="open">Open</option><option value="resolved">Resolved</option><option value="all">All</option></select></label>
      <span className="ag-chip">{rows.length} report{rows.length === 1 ? '' : 's'}</span>
      <button type="button" className="button" disabled={busy || !rows.length || data?.config?.destination?.kind === 'none'} title={data?.config?.destination?.kind === 'none' ? 'Choose where reports go first' : 'Send the listed reports'}
        onClick={() => post('/api/feedback/share', { ids: rows.map(row => row.id) }, result => `Sent ${result.sent} report${result.sent === 1 ? '' : 's'}.`)}><Send size={14} /> Share</button>
      <button type="button" className="button" disabled={!rows.length} onClick={download}><Download size={14} /> Download bundle</button>
      <button type="button" className="button" onClick={() => fileInput.current?.click()}><Upload size={14} /> Import</button>
      <input ref={fileInput} type="file" accept=".json,application/json" hidden onChange={importFile} />
      {data?.config?.inbox && <button type="button" className="button" disabled={busy} onClick={() => post('/api/feedback/collect', {}, result => `Collected ${result.added} new report${result.added === 1 ? '' : 's'}.`)}><FolderInput size={14} /> Collect</button>}
      <button type="button" className="button" aria-label="Refresh" onClick={load}><RefreshCw size={14} /></button>
    </header>
    <div className="ag-columns">
      <ol className="ag-timeline" aria-label="Reports">
        {!rows.length && <li className="fb-empty"><p className="ag-muted">No reports yet. File one from the helper in the corner. <InfoTip about="reports">The helper offers Report a problem, Suggest an idea, and Save as a question when it could not answer.</InfoTip></p></li>}
        {rows.map(row => <li key={row.id}><button type="button" className={selected === row.id ? 'selected' : ''} onClick={() => setSelected(row.id)}>
          <span className={`ag-dot fb-${row.kind}`} /><b>{row.title}</b>
          <small>{KIND_LABEL[row.kind]} · {row.created?.slice(0, 16).replace('T', ' ')}{row.where ? ` · ${row.where}` : ''}{row.shared?.length ? ' · shared' : ''}{row.status !== 'open' ? ` · ${row.status}` : ''}</small></button></li>)}
      </ol>
      <section className="ag-detail">
        {report ? <article className="fb-report">
          <h3>{report.title}</h3>
          <p className="ag-muted">{KIND_LABEL[report.kind]} · {report.id} · {report.context?.workspace || '-'} · {report.context?.file || 'no file'}{report.reporter ? ` · ${report.reporter}` : ''}</p>
          {report.description && <><h4>{report.kind === 'tool' ? 'What was needed' : 'What happened'}</h4><p>{report.description}</p></>}
          {report.expected && <><h4>{report.kind === 'tool' ? 'What the tool should give' : 'Expected'}</h4><p>{report.expected}</p></>}
          {report.kind === 'tool' && report.steps?.length > 0 && <><h4>Done without it</h4><ol>{report.steps.map((step, index) => <li key={index}>{step}</li>)}</ol></>}
          {report.kind === 'tool' && report.status === 'open' && <p className="ag-muted">Agentic, Skills lists it under New skill, to have a skill written for it.</p>}
          {report.errors?.length > 0 && <><h4>Errors</h4><ul>{report.errors.map((error, index) => <li key={index}><code>{error}</code></li>)}</ul></>}
          {report.trail?.length > 0 && <details><summary>Recent steps ({report.trail.length})</summary><ol className="fb-trail">{report.trail.map((row, index) => <li key={index}><code>{row.t}</code> {row.kind}: {row.what}</li>)}</ol></details>}
          {report.source && <details><summary>Attached MT text</summary><MtCode className="ag-text-diff" text={report.source} /></details>}
          <h4>Resolution <button type="button" className="fb-draft" disabled={drafting} onClick={draftResolution} title="The helper proposes a resolution from the tutorials, the FAQ and solved reports. You edit it, then resolve."><Sparkles size={12} /> {drafting ? 'Drafting…' : 'Draft with the helper'}</button></h4>
          {draftNote && <p className="ag-muted fb-draft-note">{draftNote}</p>}
          <textarea className="fb-resolution" rows={3} value={resolution} onChange={event => setResolution(event.target.value)} placeholder="What fixed it, or the answer. The helper uses resolved reports to answer the next person who asks." />
          <div className="hb-row">
            <button type="button" className="button" disabled={busy} onClick={() => { if (window.confirm(`Delete the report "${report.title}"? It cannot be undone.`)) post('/api/feedback/delete', { id: report.id }, 'Report deleted.').then(value => { if (value) setSelected(null); }); }}><Trash2 size={14} /> Delete</button>
            {report.status !== 'open' && <button type="button" className="button" disabled={busy} onClick={() => post('/api/feedback/update', { id: report.id, status: 'open' }, 'Reopened.').then(value => { if (value) setReport({ ...report, status: 'open' }); })}>Reopen</button>}
            <button type="button" className="button primary" disabled={!resolution.trim()} onClick={() => post('/api/feedback/update', { id: report.id, status: 'resolved', resolution }, 'Marked resolved. The helper can now answer it.').then(value => value && setReport(value))}><CheckCircle2 size={14} /> Resolve</button>
          </div>
        </article> : <Digest digest={digest} onWrite={() => api('/api/feedback/digest').then(setDigest).catch(failure => setProblems([failure.message]))} />}
        {data?.config && <Destination config={data.config} onSaved={config => setData({ ...data, config })} setNotice={setNotice} setProblems={setProblems} />}
        {data?.folder && <p className="ag-muted"><InfoTip about="where reports are stored">Stored in <code>{data.folder}</code>, one JSON and one Markdown file per report.</InfoTip></p>}
      </section>
    </div>
  </div>;
}

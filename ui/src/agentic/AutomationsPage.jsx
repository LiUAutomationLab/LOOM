import React, { useCallback, useEffect, useState } from 'react';
import { Check, CircleAlert, X } from 'lucide-react';
import { api } from '../model.js';

// Automations: what the harness does on its own when something happens in a project (harness/automations.py). The first one checks a
// saved model against the Brief in the background and keeps the result here and in the evidence ledger. It never changes a model.
const AUTOMATIONS = [
  { id: 'verify_on_save', label: 'Check the Brief when a model is saved', text: 'After each save of a model in this project, measure it against the Brief in the background. The verdicts go to the evidence ledger and the list below; nothing in the model changes.' },
];

export default function AutomationsPage({ projects, project, setProject, Picker, setProblems }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState(false);
  const load = useCallback(() => {
    if (!project) { setData(null); return; }
    api(`/api/harness/automations?project=${encodeURIComponent(project)}`).then(setData).catch(failure => setProblems([failure.message]));
  }, [project, setProblems]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {   // a check runs after a save: read the list again now and then while the page is open
    const timer = window.setInterval(load, 5000);
    return () => window.clearInterval(timer);
  }, [load]);
  const toggle = async (id, on) => {
    setBusy(true);
    try { setData(await api('/api/harness/automations/save', { method: 'POST', body: JSON.stringify({ project, settings: { ...data.settings, problem: undefined, [id]: on } }) })); }
    catch (failure) { setProblems([failure.message]); }
    finally { setBusy(false); }
  };
  if (!project) return <div className="ag-pane"><Picker projects={projects} project={project} onChange={setProject} /><p className="ag-muted">Open a model from a User Library project, or choose a project.</p></div>;
  return <div className="ag-pane ag-project">
    <header className="ag-bar"><Picker projects={projects} project={project} onChange={setProject} /></header>
    {!data ? <p className="ag-muted">Reading…</p> : <>
      {data.settings.problem && <p className="ag-warning">{data.settings.problem}</p>}
      <section>{AUTOMATIONS.map(row => <label key={row.id} className="ag-automation">
        <input type="checkbox" checked={Boolean(data.settings[row.id])} disabled={busy} onChange={event => toggle(row.id, event.target.checked)} />
        <span><b>{row.label}</b><small className="ag-muted">{row.text}</small></span></label>)}
      </section>
      <section>
        <h3>What it did <small className="ag-muted">newest first</small></h3>
        {data.log.length === 0 ? <p className="ag-muted">Nothing yet. With a check switched on, save a model of {project} that has requirements in its Brief.</p>
          : <ul className="br-notes">{data.log.map((row, index) => <li key={index}><span>{!row.ok ? <X size={13} aria-label="Failing" /> : row.overall === 'at_risk' ? <CircleAlert size={13} aria-label="At risk" /> : <Check size={13} aria-label="Passing" />}{' '}
            <b>{String(row.source_path || '').split('/').pop()}</b> {typeof row.summary === 'string' ? row.summary : row.summary?.explanation || ''}{row.failing?.length ? `: ${row.failing.join(', ')}` : ''}
            {' '}<small className="ag-muted">{Object.entries(row.counts || {}).filter(([, value]) => value).map(([name, value]) => `${value} ${name.replace('_', ' ')}`).join(', ')} · {String(row.at).replace('T', ' ').slice(0, 16)}</small></span></li>)}</ul>}
      </section>
    </>}
  </div>;
}

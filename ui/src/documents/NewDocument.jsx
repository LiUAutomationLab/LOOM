import React, { useEffect, useMemo, useState } from 'react';
import { FileInput, X } from 'lucide-react';
import { api, apiLibrary } from '../model.js';
import { NEW_TYPES, likelyModel, modelsOf } from './newDocument.js';

/** The New document window (2026-12-13): its type, its project, its title and the model it is about. Opened by `mt-docs-new {kind, project, about}`
 *  from the ribbon, from a project in the Library and from a model in the Library. `onMade(path, page)` shows the document that was made. */
export default function NewDocument({ sourcePath, onMade, onImport }) {
  const [asked, setAsked] = useState(null), [projects, setProjects] = useState([]), [entries, setEntries] = useState([]);
  const [kind, setKind] = useState('specification'), [project, setProject] = useState(''), [title, setTitle] = useState(''), [about, setAbout] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const models = useMemo(() => modelsOf(entries, project), [entries, project]);
  useEffect(() => {
    const show = event => {
      const wanted = event.detail || {}, open = /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
      setKind(wanted.kind || 'specification'); setProject(wanted.project || open); setTitle(''); setError(''); setAsked(wanted);
      api('/api/versions').then(result => setProjects((result.projects || []).map(row => row.name))).catch(failure => setError(failure.message));
      apiLibrary(kept => setEntries(kept.entries || [])).then(found => setEntries(found.entries || [])).catch(failure => setError(failure.message));
    };
    window.addEventListener('mt-docs-new', show);
    return () => window.removeEventListener('mt-docs-new', show);
  }, [sourcePath]);
  useEffect(() => {   // a model asked for, else the one that is open, else the project's only one
    if (asked) setAbout(models.find(row => row.path === asked.about)?.name || likelyModel(models, sourcePath));
  }, [asked, models, sourcePath]);
  const close = () => { if (!busy) setAsked(null); };
  useEffect(() => {
    if (!asked) return undefined;
    const key = event => { if (event.key === 'Escape') { event.stopPropagation(); close(); } };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  });
  if (!asked) return null;
  const type = NEW_TYPES.find(row => row.id === kind), drawing = kind === 'drawing', ready = project && (drawing ? about : title.trim());
  const create = async event => {
    event.preventDefault();
    if (!ready || busy) return;
    setBusy(true); setError('');
    try {
      const made = drawing ? await api('/api/drawings/new', { method: 'POST', body: JSON.stringify({ subject_path: models.find(row => row.name === about).path }) })
        : await api('/api/docs/new', { method: 'POST', body: JSON.stringify({ project, kind, title: title.trim(), about }) });
      setAsked(null); window.dispatchEvent(new CustomEvent('mt-docs-changed'));
      onMade(made.path || made.source_path, drawing ? 'drawing' : 'write');
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) close(); }}>
    <form className="modal dc-new-dialog" role="dialog" aria-modal="true" aria-labelledby="dc-new-title" onSubmit={create}>
      <div className="modal-heading"><h2 id="dc-new-title">New document</h2><button type="button" className="icon-button" aria-label="Close" onClick={close}><X size={16} /></button></div>
      <label><span>Type</span><select value={kind} onChange={event => setKind(event.target.value)}>{NEW_TYPES.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select><small>{type.hint}</small></label>
      <label><span>Project</span><select value={project} onChange={event => setProject(event.target.value)}><option value="" disabled>Choose a project</option>{[...new Set([...projects, project].filter(Boolean))].map(name => <option key={name} value={name}>{name}</option>)}</select></label>
      {!drawing && <label><span>Title</span><input autoFocus value={title} maxLength={160} placeholder={kind === 'report' ? 'Cover joint: torque test' : 'What it is called'} onChange={event => setTitle(event.target.value)} /></label>}
      <label><span>Model</span><select value={about} onChange={event => setAbout(event.target.value)} disabled={!project}><option value="">{drawing ? 'Choose a model' : 'None yet'}</option>{models.map(row => <option key={row.name} value={row.name}>{row.label}</option>)}</select>
        <small>{drawing ? 'The drawing shows this model.' : 'Its limits are checked against this model. You can connect one later, in Inspect.'}</small></label>
      {error && <p className="dc-bad" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="button" onClick={() => { setAsked(null); onImport(project); }}><FileInput size={14} /> Import a file instead</button>
        <button type="submit" className="button primary" disabled={!ready || busy}>{busy ? 'Making it…' : 'Create'}</button></div>
    </form></div>;
}

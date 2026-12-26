import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FileInput, X } from 'lucide-react';
import { api, apiLibrary } from '../model.js';
import { NEW_TYPES, likelyModel, modelsOf } from './newDocument.js';

/** The New document window (2026-12-13): its type, its project, its title and the model it is about. Opened by `mt-docs-new {kind, project, about}`
 *  from the ribbon, from a project in the Library and from a model in the Library. `onMade(path, page)` shows the document that was made. */
export default function NewDocument({ sourcePath, onMade, onImport }) {
  const [asked, setAsked] = useState(null), [projects, setProjects] = useState([]), [entries, setEntries] = useState([]);
  const [kind, setKind] = useState('specification'), [project, setProject] = useState(''), [title, setTitle] = useState(''), [about, setAbout] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const models = useMemo(() => modelsOf(entries, project), [entries, project]);
  const [templates, setTemplates] = useState([]);   // the project's and the shared templates (DOC-083): <project>/Documents/Templates, Standards/Templates
  useEffect(() => {
    if (!asked) return undefined;
    let live = true;
    api(`/api/docs/list?${new URLSearchParams({ project })}`).then(found => { if (live) setTemplates(found.templates || []); }).catch(() => { if (live) setTemplates([]); });
    return () => { live = false; };
  }, [asked, project]);
  useEffect(() => {
    const show = event => {
      const wanted = event.detail || {}, open = /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
      setKind(wanted.kind || 'specification'); setProject(wanted.project || open); setTitle(wanted.title || ''); setError(''); setAsked(wanted);
      api('/api/versions').then(result => setProjects((result.projects || []).map(row => row.name))).catch(failure => setError(failure.message));
      apiLibrary(kept => setEntries(kept.entries || [])).then(found => setEntries(found.entries || [])).catch(failure => setError(failure.message));
    };
    window.addEventListener('mt-docs-new', show);
    return () => window.removeEventListener('mt-docs-new', show);
  }, [sourcePath]);
  useEffect(() => {   // a model asked for, else the one that is open, else the project's only one
    if (asked) setAbout(models.find(row => row.path === asked.about)?.name || likelyModel(models, sourcePath));
  }, [asked, models, sourcePath]);
  const opener = useRef(null), form = useRef(null);
  const close = () => { if (busy) return; setAsked(null); window.setTimeout(() => opener.current?.focus?.(), 0); };   // focus goes back to what opened it (R2-U48)
  useEffect(() => { if (asked) opener.current = document.activeElement; }, [asked]);
  useEffect(() => {   // a template that is not in this project's list any more: back to a plain type, not a Create that never wakes (R2-U15)
    if (kind.startsWith('template:') && !templates.some(row => `template:${row.path}` === kind && !row.error)) setKind('specification');
  }, [templates]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!asked) return undefined;
    const key = event => {
      if (event.key === 'Escape') { event.stopPropagation(); close(); return; }
      if (event.key !== 'Tab' || !form.current) return;   // Tab stays inside the window (R2-U48)
      const stops = [...form.current.querySelectorAll('button, select, input, [tabindex]:not([tabindex="-1"])')].filter(node => !node.disabled);
      if (!stops.length) return;
      const first = stops[0], last = stops[stops.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      else if (!form.current.contains(document.activeElement)) { event.preventDefault(); first.focus(); }
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  });
  if (!asked) return null;
  const template = kind.startsWith('template:') ? templates.find(row => `template:${row.path}` === kind) : null;
  const type = template ? { hint: `Starts as a copy of ${template.path.split('/').pop()}, with its own number, title and date.` } : NEW_TYPES.find(row => row.id === kind) || NEW_TYPES[0];
  const drawing = kind === 'drawing', ready = project && (drawing ? about : title.trim()) && (!kind.startsWith('template:') || template);
  const create = async event => {
    event.preventDefault();
    if (!ready || busy) return;
    setBusy(true); setError('');
    try {
      const made = drawing ? await api('/api/drawings/new', { method: 'POST', body: JSON.stringify({ subject_path: models.find(row => row.name === about).path }) })
        : await api('/api/docs/new', { method: 'POST', body: JSON.stringify(template ? { project, template: template.path, title: title.trim(), about } : { project, kind, title: title.trim(), about }) });
      setAsked(null); window.dispatchEvent(new CustomEvent('mt-docs-changed'));
      onMade(made.path || made.source_path, drawing ? 'drawing' : 'write');
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget && !title.trim()) close(); }}>   {/* a typed title is not lost to a stray click (R2-U50) */}
    <form ref={form} className="modal dc-new-dialog" role="dialog" aria-modal="true" aria-labelledby="dc-new-title" onSubmit={create}>
      <div className="modal-heading"><h2 id="dc-new-title">New document</h2><button type="button" className="icon-button" aria-label="Close" onClick={close}><X size={16} /></button></div>
      <label><span>Type</span><select value={kind} onChange={event => setKind(event.target.value)}>{NEW_TYPES.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
        {templates.length > 0 && <optgroup label="Templates">{templates.map(row => <option key={row.path} value={`template:${row.path}`} disabled={Boolean(row.error)} title={row.error || undefined}>{row.title}{row.group === 'shared' ? ' (shared)' : ''}{row.error ? ' (does not read)' : ''}</option>)}</optgroup>}</select><small>{type.hint}</small></label>
      <label><span>Project</span><select value={project} onChange={event => setProject(event.target.value)}><option value="" disabled>Choose a project</option>{[...new Set([...projects, project].filter(Boolean))].map(name => <option key={name} value={name}>{name}</option>)}</select></label>
      {!drawing && <label><span>Title</span><input autoFocus value={title} maxLength={200} placeholder={kind === 'report' ? 'Cover joint: torque test' : 'What it is called'} onChange={event => setTitle(event.target.value)} /></label>}
      <label><span>Model</span><select value={about} onChange={event => setAbout(event.target.value)} disabled={!project}><option value="">{drawing ? 'Choose a model' : 'None yet'}</option>{models.map(row => <option key={row.name} value={row.name}>{row.label}</option>)}</select>
        <small>{project && !models.length ? 'This project has no model yet.' : drawing ? 'The drawing shows this model.' : 'Its limits are checked against this model. You can connect one later, in Inspect.'}</small></label>
      {error && <p className="dc-bad" role="alert">{error}</p>}
      <div className="modal-actions"><button type="button" className="button" onClick={() => { setAsked(null); onImport(project); }}><FileInput size={14} /> Import a file instead</button>
        <button type="submit" className="button primary" disabled={!ready || busy}>{busy ? 'Making it…' : 'Create'}</button></div>
    </form></div>;
}

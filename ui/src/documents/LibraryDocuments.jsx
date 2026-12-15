import React, { useEffect, useMemo, useState } from 'react';
import { BookOpen, ChevronDown, ChevronRight, ClipboardList, FileText, Landmark, Lock, Mail, NotebookPen, Plus, Ruler, ScrollText, Search, Table2 } from 'lucide-react';
import { api } from '../model.js';
import TablerIcon from '../TablerIcon.jsx';
import { documentTree } from './libraryDocuments.js';

const ICONS = { BookOpen, ClipboardList, FileText, Landmark, Mail, NotebookPen, Ruler, ScrollText, Table2 };
const OPEN_KEY = 'mt-library-documents-open';
const saved = () => { try { const raw = JSON.parse(localStorage.getItem(OPEN_KEY)); return Array.isArray(raw) ? raw.filter(item => typeof item === 'string') : null; } catch { return null; } };

/** The Library's Documents side: shared standards, then every project's documents by kind. A click opens the document in the Documents workspace.
 *  `sectionOf(project)` says whether a project is one of the person's own, a sample or a draft, as on the Models side. */
export default function LibraryDocuments({ current, names = [], sectionOf, onOpen, fold }) {
  const [documents, setDocuments] = useState(null), [error, setError] = useState(''), [query, setQuery] = useState(''), [shown, setShown] = useState(() => { try { return localStorage.getItem('mt-docs.path') || ''; } catch { return ''; } });
  const [open, setOpen] = useState(() => new Set(saved() || ['projects', ...(current ? [`project:${current}`] : [])]));   // the first time: the open model's project
  useEffect(() => { try { localStorage.setItem(OPEN_KEY, JSON.stringify([...open])); } catch { /* not remembered */ } }, [open]);
  useEffect(() => { if (fold) setOpen(new Set()); }, [fold]);   // Collapse all folders, in the panel's heading
  useEffect(() => {
    let live = true;
    const read = () => api('/api/docs/list').then(result => { if (live) { setDocuments(result.documents || []); setError(''); } }).catch(failure => { if (live) setError(failure.message); });
    const on = event => { if (event.detail?.path) setShown(event.detail.path); };
    read();
    ['mt-library-changed', 'mt-docs-changed', 'focus'].forEach(name => window.addEventListener(name, read)); window.addEventListener('mt-docs-open', on);
    return () => { live = false; ['mt-library-changed', 'mt-docs-changed', 'focus'].forEach(name => window.removeEventListener(name, read)); window.removeEventListener('mt-docs-open', on); };
  }, []);
  const tree = useMemo(() => documentTree(documents || [], query, current, names), [documents, query, current, names]);
  const searching = Boolean(query.trim()), isOpen = key => searching || open.has(key);
  const toggle = key => setOpen(now => { const next = new Set(now); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const arrow = key => isOpen(key) ? <ChevronDown size={13} /> : <ChevronRight size={13} />;
  const leaf = (row, depth) => <div key={row.path} className={`library-leaf ${shown === row.path ? 'selected' : ''}`}>
    <button type="button" className="library-entry" style={{ paddingLeft: 12 + depth * 13 }} aria-current={shown === row.path || undefined} title={row.error ? `${row.name}: ${row.error}` : `${row.reference || row.name}: ${row.title || row.name}${row.status ? `, ${row.status}` : ''}`} onClick={() => { setShown(row.path); onOpen(row.path); }}>
      <TablerIcon name="file-text" size={14} className="entry-icon" /><span className="library-doc"><b>{row.title || row.name}</b><small>{[row.revision && row.revision !== 'snapshot' ? `${row.id || ''} ${row.revision}`.trim() : row.id, row.error ? 'does not read' : row.status].filter(Boolean).join(', ')}</small></span></button></div>;
  const folder = (key, depth, icon, label, count) => <button type="button" className="library-folder" style={{ paddingLeft: 10 + depth * 13 }} aria-expanded={isOpen(key)} onClick={() => toggle(key)}>
    {arrow(key)}{icon}<span>{label}</span><span className="library-doc-count">{count}</span></button>;
  const project = row => <React.Fragment key={row.name}><div className="library-doc-project">{folder(`project:${row.name}`, 1, null, row.name, row.rows.length || '')}
      <button type="button" className="library-doc-add" title={`Add a document to ${row.name}`} aria-label={`Add a document to ${row.name}`} onClick={() => window.dispatchEvent(new CustomEvent('mt-docs-new', { detail: { project: row.name } }))}><Plus size={14} /></button></div>
    {isOpen(`project:${row.name}`) && !row.rows.length && <p className="library-doc-note">No documents yet. Add one with +.</p>}
    {isOpen(`project:${row.name}`) && row.groups.map(group => { const key = `${row.name}:${group.id}`, Icon = ICONS[group.icon];
      return <React.Fragment key={key}>{folder(key, 2, <Icon size={14} aria-hidden="true" />, group.label, group.rows.length)}{isOpen(key) && group.rows.map(item => leaf(item, 4))}</React.Fragment>; })}</React.Fragment>;
  const section = (key, label, tip, rows, lock, body) => <section key={key} data-library-root={label}>
    <button type="button" className="library-folder" aria-expanded={isOpen(key)} onClick={() => toggle(key)}>{arrow(key)}<TablerIcon name={isOpen(key) ? 'folder-open' : 'folder'} size={14} className="folder-icon" /><span title={tip}>{label}</span>
      <span className="library-doc-count">{rows.length}</span>{lock && <Lock size={11} aria-label="Shared by every project" />}</button>
    {isOpen(key) && <div>{body}</div>}</section>;
  const of = kind => tree.projects.filter(row => sectionOf(row.name) === kind), samples = of('samples'), drafts = of('drafts'), own = of('projects');
  const nothing = searching && documents && !tree.shared.length && !tree.projects.length;
  return <><label className="library-search"><Search size={14} /><input aria-label="Search documents" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search documents" /></label>
    <div className="library-tree library-documents">
      {error && <p role="alert">{error}</p>}
      {!documents && !error && <p className="library-doc-note">Reading the documents…</p>}
      {nothing && <p className="library-doc-note">No document matches “{query.trim()}”. This looks at names and numbers; to search inside documents, use Search all in the Documents workspace.</p>}
      {documents && !nothing && <>
        {(!searching || tree.shared.length > 0) && section('shared', 'Standards', 'Standards kept outside any project, shared by every project', tree.shared, true, tree.shared.map(row => leaf(row, 1)))}
        {(!searching || own.length > 0) && section('projects', 'Projects', 'The documents of your projects', own, false, own.length ? own.map(project) : <p className="library-doc-note">There are no projects yet.</p>)}
        {samples.length > 0 && section('samples', 'Samples', 'The documents of the benchmarks, demos and studies that come with the app', samples, false, samples.map(project))}
        {(!searching || drafts.length > 0) && section('drafts', 'Drafts', 'The documents of files that are in no project yet', drafts, false, drafts.map(project))}
      </>}
    </div></>;
}

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Network, BookOpen, CheckCheck, Images, ClipboardList, FileInput, FilePlus, FileText, Files, Hash, Landmark, ListTree, Mail, PanelLeftClose, Paperclip, PencilLine, RefreshCw, Ruler, Save, ScrollText, Search, Send, ShieldCheck, Upload, ChevronDown, ListChecks, X, TriangleAlert, Printer, Trash2 } from 'lucide-react';
import { api, apiLibrary } from '../model.js';
import { modelsOf, setAbout } from './newDocument.js';
import InfoTip from '../InfoTip.jsx';
import { FAMILIES, FAMILY_OF_TAB, PAGE_OF_TAB, familyOf, pageAndTab, pageForTab, tabOf } from './docsTabs.js';
import { addUnit, lineOfAnchor } from './addUnit.js';
import { runAction } from '../actions.js';
import { SIZE_MODES, setSizesMode, useSizes } from './sizes.js';
import { takeNewDocument } from '../chat/newFlows.js';
import { useActive, useSlots } from '../Slots.jsx';
import ModelSource, { ModelHistoryButtons } from '../ModelSource.jsx';
import SplitView from '../SplitView.jsx';
import PageView from './PageView.jsx';
import FigurePicture from './FigurePicture.jsx';
import { chooseFigure } from './figurePicture.js';
import ViewSketch, { isSketch } from './ViewSketch.jsx';
import PanelHandle from '../PanelHandle.jsx';
import usePanelSize from '../usePanelSize.js';
import printPage from './printPage.js';
import { PAPERS, paperOf } from './pageKinds.js';
import { changedPaths, draftFor, draftOf, dropDraft, isChanged, keepDraft, redone, typed, undone } from './documentDraft.js';
import DrawnSheet, { NoDrawing } from '../drawing/DrawnSheet.jsx';
import DrawingCards from '../drawing/DrawingCards.jsx';
import { SHEET_TOOLS } from '../drawing/SheetTools.jsx';
import useDrawing from '../drawing/useDrawing.js';
import { Card, Rows } from './Card.jsx';
import DiagramsPage from './DiagramsPage.jsx';
import PresentationsPage from './PresentationsPage.jsx';
import { defaultView, swapView, tableLayout, tableNotes } from './tableLayout.js';
import { CellStructure, PickContext, usePick } from './TableStructure.jsx';
import './documents.css';
import './tableLooks.css';
import { pressable } from './keyboard.js';
import { forgetPath, goneNotice, isGone } from './remembered.js';
import { HeadingText, LanguageProvider, LanguageSwitch, useLanguage } from './Languages.jsx';
import { cellParts, lookStyle, rowParts } from './tableLooks.js';
import { reveal } from '../reveal.js';

// The Documents workspace: engineering documents (standards, specifications, manuals, reports, email) read and written as MT.
// Layout: as in Design, the top bar shows the document, its code, or both side by side (Split); the code is the same editor as a model's
// (ModelSource.jsx). Beside the document lies a Documents panel that folds away as the Browser does: the kinds, the list, the outline. The
// document is shown as a clean page (PageView.jsx) or Tagged, on script paper with the anchor of every unit. The chosen line, its
// links and the checks are in the Inspect tab of the right panel, as a chosen feature is in Design. An imported file keeps its raw form and gets an MT translation; every unit says where it came from and whether a person
// has reviewed it. See docs/architecture/MT_DOCUMENTS.md.
const PAGES = {
  library: { label: 'Library', icon: BookOpen, text: '' },
  read: { label: 'Read', icon: FileText, text: 'Choose a line to see its source.' },
  write: { label: 'Write', icon: PencilLine, text: 'The document as MT source.', info: 'It is checked before it is saved, so it can never hold a model body or a broken line.' },
  requirements: { label: 'Requirements', icon: ShieldCheck, text: 'Requirements judged against the model.', info: 'The harness evaluators judge them. The page also shows their place in the project\'s Brief.' },
  drawing: { label: 'Drawing', icon: Ruler, text: 'Drawing sheets of the open model.' },
  diagrams: { label: 'Diagrams', icon: Network, text: 'Diagrams kept in the project.', info: 'Mermaid diagrams, versioned with the project: drawn from the model or the history, or written by you.' },
  presentations: { label: 'Presentations', icon: Images, text: 'Saved shots and their pictures.' },
};
const VIEWS = ['page', 'source', 'split', 'nodes', 'graph'];
const OWN_PAGES = ['diagrams', 'presentations'];   // these have a page (and a save) of their own: no code beside them
const withPage = view => isSketch(view) ? 'page' : view;   // Nodes and Graph are placeholders (ViewSketch.jsx): showing a place in a document leaves them
const withCode = view => withPage(view) === 'page' ? 'split' : view;
const PROFILE = { norm: 'Specifications and standards', proc: 'Manuals and procedures', narr: 'Reports and descriptions', form: 'Records and forms', conv: 'Correspondence',
  list: 'Lists', worksheet: 'Worksheets', calc: 'Calculations', draw: 'Drawings', model: 'Models', bundle: 'Bundles' };
const ICON_OF_PROFILE = { norm: FileText, conv: Mail, narr: ScrollText, proc: BookOpen };
const VERDICT = { pass: 'Pass', fail: 'Fail', uncertain: 'Uncertain', unknown: 'Unknown', unchecked: 'Not measured', error: 'Cannot compare', waived: 'Waived', not_applicable: 'Does not apply' };
const MARK = { pass: '✓', fail: '✗', error: '✗', uncertain: '?', unknown: '?' };   // a verdict is said by a mark too, not by its colour alone (DOC-075)
const OPS = { '<=': '≤', '>=': '≥', '<': '<', '>': '>', '==': '=', is_true: 'is true', is_false: 'is false' };
const LIMIT = { '<=': 'at most', '>=': 'at least', '<': 'below', '>': 'above', '==': 'exactly' };
const projectOf = sourcePath => /^User Library\/([^/]+)\//.exec(sourcePath || '')?.[1] || '';
const remember = (key, value) => { try { window.localStorage.setItem(key, value); } catch { /* not remembered */ } };
const recall = (key, fallback) => { try { return window.localStorage.getItem(key) || fallback; } catch { return fallback; } };
const number = value => typeof value === 'number' ? String(Math.round(value * 10000) / 10000) : '—';
const sameUnit = (a, b) => !!a && !!b && a.anchor === b.anchor && a.locator?.mt_line === b.locator?.mt_line;
const sectionNumber = title => /^(\d+(?:\.\d+)*)\.?\s+(.*)$/.exec(title || '');

function readBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function Outline({ doc, goTo }) {
  const sections = [];
  const walk = (blocks, depth) => blocks.forEach(unit => { if (['section', 'clause', 'procedure', 'message'].includes(unit.kind)) { sections.push({ unit, depth }); walk(unit.children || [], depth + 1); } });
  walk(doc?.document?.blocks || [], 0);
  if (!sections.length) return null;
  return <section className="dc-outline"><h4><ListTree size={12} /> Outline</h4><ul>{sections.map(({ unit, depth }, index) => { const parts = sectionNumber(unit.title);
    return <li key={index} style={{ paddingLeft: depth * 10 }}><button type="button" onClick={() => goTo(unit)}><span className="dc-outline-no">{parts ? parts[1] : unit.kind === 'message' ? '✉' : '§'}</span>{parts ? parts[2] : (unit.title || unit.anchor)}</button></li>; })}</ul></section>;
}

function Collection({ width, projects, project, setProject, documents, family, path, open, filter, setFilter, doc, goTo, changed, onClose }) {
  const named = (FAMILIES.find(row => row.id === family) || FAMILIES[0]).label;
  const shown = documents.filter(row => family === 'all' || familyOf(row) === family).filter(row => !filter || `${row.title} ${row.id} ${row.name}`.toLowerCase().includes(filter.toLowerCase()));
  const own = shown.filter(row => row.project), shared = shown.filter(row => !row.project);
  const groups = family === 'all'   // All is grouped by the tabs, a tab by the kinds in it (Manuals and lists: manuals, lists)
    ? FAMILIES.slice(1).map(row => [row.label, own.filter(item => familyOf(item) === row.id)]).filter(([, rows]) => rows.length)
    : Object.entries(own.reduce((all, row) => { (all[PROFILE[row.profile] || row.profile || 'Other'] ||= []).push(row); return all; }, {}));
  const item = row => { const Icon = row.project ? (ICON_OF_PROFILE[row.profile] || FileText) : Landmark;
    return <li key={row.path}><button type="button" className={row.path === path ? 'active' : ''} onClick={() => open(row.path)} title={row.path}>
      <Icon size={14} strokeWidth={1.7} className="dc-item-icon" />
      <span className="dc-item-text"><span className="dc-item-title">{row.title || row.name}</span>
        <span className="dc-item-meta">{row.error ? <em className="dc-bad">does not read</em> : <>{row.reference}{row.status ? ` · ${row.status}` : ''}</>}</span></span>
      {changed.has(row.path) && <i className="dc-unsaved" title="Not saved" role="img" aria-label="Not saved" />}
      {row.to_review > 0 && <span className="dc-count" title="Units nobody has reviewed yet">{row.to_review}</span>}</button></li>; };
  return <aside className="dc-collection" aria-label="Documents"><PanelHandle panel={width} direction={1} label="Resize the Documents panel" className="browser-handle" />
    <header className="dc-panel-head"><i aria-hidden="true" /><strong>{named}</strong><span>{shown.length}</span>
      <button type="button" className="dc-icon" aria-label="Hide the document list" title="Hide the document list" onClick={onClose}><PanelLeftClose size={15} /></button></header>
    <select className="dc-project" value={project} onChange={event => setProject(event.target.value)} aria-label="Project">
      {!project && <option value="">Choose a project…</option>}
      {projects.map(name => <option key={name} value={name}>{name}</option>)}
    </select>
    <input className="dc-filter" aria-label="Filter documents" placeholder="Filter documents" value={filter} onChange={event => setFilter(event.target.value)} />
    <div className="dc-collection-list">
      {groups.map(([label, rows]) => <section key={label}><h4>{label}</h4><ul>{rows.map(item)}</ul></section>)}
      {shared.length > 0 && <section><h4>{family === 'standards' ? 'Shared standards' : 'Shared documents'}</h4><ul>{shared.map(item)}</ul></section>}
      {own.length === 0 && shared.length === 0 && <section><h4>{named}</h4><p className="dc-muted">Nothing here yet. Start one with New in the ribbon, or import a file in the All tab.</p></section>}
    </div>
    <Outline doc={doc} goTo={goTo} />
  </aside>;
}

// Documents that something in the library requires and the library does not hold, and who needs them.
function Wanted({ project, documents }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { let live = true; api(`/api/docs/closure${project ? `?project=${encodeURIComponent(project)}` : ''}`).then(found => { if (live) setRows(found.wanted || []); }).catch(() => { if (live) setRows([]); }); return () => { live = false; }; }, [project, documents]);
  if (!rows.length) return null;
  return <section className="dc-card"><h3>Wanted documents ({rows.length})</h3>
    <p className="dc-muted">Cited, but not in the library. <InfoTip about="wanted documents">Documents you hold cite these. Import them, or a revision you hold may be the wrong one.{project ? '' : ' Choose a project to include its documents.'}</InfoTip></p>
    <ul className="dc-issues">{rows.map(row => <li key={row.ref} className={row.state === 'missing' ? 'error' : 'warning'}><b>{row.ref}</b> {row.state === 'missing' ? 'is not held' : `is held only as revision ${row.held_revisions.join(', ')}`}
      <span className="dc-dim"> · needed by {row.needed_by.join(', ')}</span></li>)}</ul></section>;
}

// What one document requires, directly and through what it requires.
function Requires({ doc, project, openCard }) {
  const [closure, setClosure] = useState(null);
  useEffect(() => {
    let live = true;   // only the reply for the document now open may land
    setClosure(null);
    const of = projectOf(doc?.path) || project;   // its own project: the one chosen in the list changes before the next document is read
    if (doc?.path) api(`/api/docs/closure?path=${encodeURIComponent(doc.path)}${of ? `&project=${encodeURIComponent(of)}` : ''}`).then(found => { if (live) setClosure(found.closure); }).catch(() => { if (live) setClosure(null); });
    return () => { live = false; };
  }, [doc?.path, doc?.content_hash, project]);   // a save can add or drop a requires line (DOC-061)
  if (!closure || !closure.required.length) return null;
  const say = { held: 'held', superseded: 'a newer revision exists', wrong_revision: 'held in another revision', missing: 'not held' };
  return <Card title="Requires" count={closure.complete ? closure.required.length : `${closure.required.length}, incomplete`} tone={closure.complete ? '' : 'warn'} open={openCard}>
    <ul className="dc-issues">{closure.required.map(row => <li key={row.as_written} className={row.state === 'held' ? '' : row.state === 'missing' || row.state === 'wrong_revision' ? 'error' : 'warning'}>
      <b>{row.as_written}</b> {say[row.state]}{row.level > 1 ? ` · through ${row.required_by.join(', ')}` : ''}{row.revisions?.length ? ` (${row.revisions.join(', ')})` : ''}</li>)}</ul>
    {closure.cycles.length > 0 && <p className="dc-bad">{closure.cycles[0]}</p>}</Card>;
}

// A ribbon command is done once. Page, Split and Code mount a page anew, and its effect then sees the same command again: without
// this, Next to review jumped again, Import opened the file picker again and Print printed again (R2-U03).
const DONE_COMMANDS = new Set();
function freshCommand(command) {
  if (!command?.at || DONE_COMMANDS.has(command.at)) return false;
  DONE_COMMANDS.add(command.at);
  return true;
}

function Library({ project, documents, open, refresh, setNotice, setProblems, command }) {
  const [query, setQuery] = useState(''), [results, setResults] = useState(null), [shared, setShared] = useState(false), [origin, setOrigin] = useState('external');
  const [busy, setBusy] = useState(false);
  const fileInput = useRef(null), searchInput = useRef(null);
  const find = useCallback(async text => {
    if (!text.trim()) { setResults(null); return; }
    try { setResults((await api(`/api/docs/search?${new URLSearchParams({ q: text, project })}`)).results); } catch (error) { setProblems([error.message]); }
  }, [project, setProblems]);
  const [link, setLink] = useState({ title: '', uri: '', system: '' });   // a document kept in another system: a record of it, with no copy (DOC-079)
  const [linking, setLinking] = useState(false);
  const linkDocument = async event => {
    event.preventDefault();
    if (!link.title.trim() || !link.uri.trim() || linking) return;   // one record for one click (R2-U27)
    setLinking(true);
    try {
      const made = await api('/api/docs/attach', { method: 'POST', body: JSON.stringify({ project, shared: shared || !project, origin, ...link }) });
      setLink({ title: '', uri: '', system: '' }); await refresh(); open(made.path, 'read');
      setNotice(made.duplicate ? `That address was linked before: ${made.path} is opened.` : `Linked: ${made.path} records where ${made.document?.descriptor?.title || 'it'} is kept.`);
    } catch (error) { setProblems([error.message]); } finally { setLinking(false); }
  };
  const [templates, setTemplates] = useState([]);   // the templates New document offers, to open, change or remove (R2-U29)
  useEffect(() => { let live = true; api(`/api/docs/list?${new URLSearchParams({ project: project || '' })}`).then(found => live && setTemplates(found.templates || [])).catch(() => live && setTemplates([])); return () => { live = false; }; }, [project, documents]);
  const [trash, setTrash] = useState(null);   // what was deleted, to put back (R2-F27)
  const readTrash = useCallback(() => api('/api/docs/trash', { method: 'POST', body: JSON.stringify({ project: project || undefined, shared: !project }) })
    .then(found => setTrash(found.trash || [])).catch(() => setTrash([])), [project]);
  useEffect(() => { setTrash(null); }, [project]);
  const restore = async row => {
    try { const back = await api('/api/docs/restore', { method: 'POST', body: JSON.stringify({ trash: row.trash }) }); setNotice(`${back.path} is back.`); await refresh(); readTrash(); open(back.path, 'read'); }
    catch (error) { setProblems([error.message]); }
  };
  const importFile = async event => {
    const files = [...(event.target.files || [])];
    event.target.value = '';
    if (!files.length) return;
    setBusy(true);
    let last = null;
    const said = [];
    try {
      for (const file of files) {
        const result = await api('/api/docs/import', { method: 'POST', body: JSON.stringify({ filename: file.name, content_base64: await readBase64(file), project, shared, origin }) });
        const info = result.import || {};
        last = result;
        said.push(info.adapter === 'record' ? `${file.name}: stored as a record (no content translated yet)`
          : `${file.name}: ${info.merged ? 'added to its thread' : 'translated'}, ${info.proposals || 0} proposed${info.dropped_proposals ? `, ${info.dropped_proposals} dropped (quote not found)` : ''}`);
        (info.notes || []).forEach(note => said.push(note));
        Object.entries(info.skipped || {}).forEach(([what, count]) => said.push(`${count} ${what} left out`));
      }
      setNotice(said.join('. ') + '.');
      await refresh();
      if (last) open(last.path, 'read');
    } catch (error) {   // the files already imported are still said and listed (R2-U26)
      setProblems([error.message]);
      if (said.length) { setNotice(said.join('. ') + '.'); await refresh(); }
    } finally { setBusy(false); }
  };
  const takeAsked = () => {   // the Chat's /document (chat/newFlows.js) opens the one New document window, its words as the title (DOC-068)
    const wanted = takeNewDocument(); if (!wanted) return;
    window.dispatchEvent(new CustomEvent('mt-docs-new', { detail: { kind: 'specification', project: project || undefined, title: wanted.description || wanted.name || '' } }));
  };
  useEffect(takeAsked, []);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!freshCommand(command)) return;
    if (command.name === 'new') takeAsked();
    if (command.name === 'import') { if (!project && !shared) setNotice('Choose a project in the list first: an imported file becomes a document of that project.'); else fileInput.current?.click(); }   // the same check as the Choose file button (DOC-064)
    else if (command.name === 'search') searchInput.current?.focus();
    else if (command.name === 'refresh') refresh();
  }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <div className="dc-pane">
    <form className="dc-search" onSubmit={event => { event.preventDefault(); find(query); }}>
      <Search size={14} /><input ref={searchInput} aria-label="Search every document" placeholder="Search every document: mass, clearance hole, R-3.1…" value={query} onChange={event => setQuery(event.target.value)} />
      <button type="submit" className="button">Search</button></form>
    {results && <section className="dc-card"><h3>{results.length} result{results.length === 1 ? '' : 's'}</h3>
      {results.length === 0 ? <p className="dc-muted">Nothing matches every word.</p> : <ul className="dc-results">{results.map((row, index) =>
        <li key={index}><button type="button" onClick={() => open(row.path, 'read', row.anchor)}>
          <span className="dc-anchor">{row.anchor}</span> <span className="dc-kind">{row.kind}</span> <span className="dc-muted">{row.document}{row.line ? ` · line ${row.line}` : ''}{row.kind === 'page' ? ' · the stored file, read by program' : ''}{row.review ? ` · ${row.review}` : ''}{row.applies === false ? ' · does not apply to this model' : row.applies === null ? ' · applies depending on the model' : ''}</span>
          <span className="dc-snippet">{row.snippet}</span></button></li>)}</ul>}</section>}
    <div className="dc-two">
      <section className="dc-card"><h3><FileInput size={14} /> Import a file</h3>
        <p className="dc-muted">Import a file or a mail. <InfoTip about="importing">Markdown, text, email, CSV/TSV, XLSX, DOCX, HTML and ReqIF are translated into MT. Any other file (a PDF, a datasheet, a picture) is stored with a record of it, and you cite the places you use. Mail messages of one thread go into one document. Sentences that say shall, must or should, and what someone accepts, become proposals with no check, until a person decides what they mean.</InfoTip></p>
        <div className="dc-bar">
          <label className="dc-field">Into <select value={shared ? 'shared' : 'project'} onChange={event => setShared(event.target.value === 'shared')}>
            <option value="project" disabled={!project}>{project || 'the project'}</option><option value="shared">Shared (the Standards folder)</option></select></label>
          <label className="dc-field">From <select value={origin} onChange={event => setOrigin(event.target.value)}>
            {['external', 'customer', 'supplier', 'internal'].map(value => <option key={value} value={value}>{value}</option>)}</select></label>
          <button type="button" className="button" disabled={busy || (!project && !shared)} onClick={() => fileInput.current?.click()}><Upload size={14} /> {busy ? 'Importing…' : 'Choose file'}</button>
          <input ref={fileInput} type="file" multiple hidden onChange={importFile} />
        </div>
        <form className="dc-bar dc-link" onSubmit={linkDocument}><span className="dc-muted">Or link one kept elsewhere <InfoTip about="linking">A document that stays in its own system (a PLM, SharePoint, a supplier portal): a record of its title and address, with no copy. Cite the places you use in it.</InfoTip></span>
          <input aria-label="Title of the linked document" placeholder="Title" value={link.title} onChange={event => setLink({ ...link, title: event.target.value })} />
          <input aria-label="Its address" placeholder="https://… or \\server\share\file.pdf" value={link.uri} onChange={event => setLink({ ...link, uri: event.target.value })} />
          <input aria-label="The system it is kept in" placeholder="System (optional)" value={link.system} onChange={event => setLink({ ...link, system: event.target.value })} />
          <button type="submit" className="button" disabled={linking || !link.title.trim() || !link.uri.trim() || (!project && !shared)}>{linking ? 'Linking…' : 'Link'}</button></form></section>
      <section className="dc-card"><h3><FilePlus size={14} /> New document</h3>
        <p className="dc-muted">A standard, specification, report, change order, mail, note, manual or list, in {project ? `${project}/Documents` : 'a project'}.</p>
        <div className="dc-bar"><button type="button" className="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-docs-new', { detail: { project: project || undefined } }))}><FilePlus size={14} /> New document…</button></div></section>
    </div>
    <Wanted project={project} documents={documents} />
    <section className="dc-card"><h3>Register</h3>
      <table className="dc-table"><thead><tr><th>Document</th><th>Id @ revision</th><th>Kind</th><th>Status</th><th>From</th><th>Level</th><th>Requirements</th><th>To review</th></tr></thead>
        <tbody>{documents.map(row => <tr key={row.path} onClick={() => open(row.path, 'read')} {...pressable(() => open(row.path, 'read'), 'row')}>
          <td>{row.title || row.name}{row.error && <div className="dc-bad">{row.error}</div>}</td><td>{row.reference}</td><td>{row.genre || row.profile}</td>
          <td>{row.status}</td><td>{row.origin}</td><td title={row.mode === 'link' ? `Kept in ${row.system || 'its own system'}: ${row.uri || ''}` : undefined}>{row.level_name}{row.mode === 'link' ? ' (link)' : ''}</td><td>{row.requirements || ''}</td><td>{row.to_review || ''}</td></tr>)}</tbody></table>
      {documents.length === 0 && <p className="dc-muted">No documents yet.</p>}</section>
    {templates.length > 0 && <section className="dc-card"><h3><Files size={14} /> Templates</h3>
      <p className="dc-muted">New document starts from these. Open one to change it; Inspect > File removes it.</p>
      <ul className="dc-trash">{templates.map(row => <li key={row.path}><span>{row.title}{row.group === 'shared' ? ' (shared)' : ''}</span> {row.error && <small className="dc-bad">{row.error}</small>}
        <button type="button" className="button" onClick={() => open(row.path, 'read')}>Open</button></li>)}</ul></section>}
    <section className="dc-card"><h3><Trash2 size={14} /> Deleted documents</h3>
      {trash === null ? <div className="dc-bar"><button type="button" className="button" onClick={readTrash}>Show what is in the trash</button></div>
        : trash.length === 0 ? <p className="dc-muted">Nothing deleted in {project || 'the Standards'}.</p>
          : <ul className="dc-trash">{trash.map(row => <li key={row.trash}><span>{row.path}</span> <small className="dc-muted">{row.deleted?.replace('T', ' ')}</small>
            <button type="button" className="button" onClick={() => restore(row)}>Restore</button></li>)}</ul>}</section>
  </div>;
}

// ----- the script paper -----

function Text({ unit }) {
  const lang = useLanguage();
  const values = unit.text_values || [];   // not unit.values: a table keeps its value headings there (DOC-017)
  if (!values.length) return <>{lang.node(unit.text)}</>;
  const parts = lang.main(unit.text).split(/(\{[^{}]+\})/);
  let index = 0;
  return <>{parts.map((part, key) => {
    if (!/^\{[^{}]+\}$/.test(part)) return <React.Fragment key={key}>{part}</React.Fragment>;
    const value = values[index++] || {};
    return <span key={key} className={`dc-val ${value.resolved ? '' : value.pending ? 'pending' : 'unresolved'}`} title={value.resolved ? `${value.expression} = ${value.text}\nfrom ${value.source}\nmodel revision ${value.revision}` : value.note}>{value.pending ? `${value.expression} …` : value.text}</span>;
  })}</>;
}

// a label of the page header (title, summary) in the chosen language
function Titled({ text }) { return <>{useLanguage().node(text)}</>; }

const reviewClass = state => state === 'extracted' ? 'ext' : state === 'reviewed' || state === 'trusted' ? 'rev' : state === 'rejected' ? 'rej' : '';

function Line({ unit, gutter, selected, select, children, className = '', dot }) {
  const pick = event => { event.stopPropagation(); select(unit); };
  return <div className={`dc-u ${unit.kind} ${reviewClass(unit.review)} ${sameUnit(selected, unit) ? 'selected' : ''} ${className}`} data-anchor={unit.anchor} data-line={unit.locator?.mt_line} onClick={pick} {...pressable(pick)} aria-current={sameUnit(selected, unit) || undefined}
    title={unit.review ? `${unit.review}${unit.confidence < 1 ? `, confidence ${unit.confidence}` : ''}` : undefined}>
    <span className="dc-gutter">{gutter}{dot && <i className={`dc-dot ${dot.verdict}`} role="img" aria-label={VERDICT[dot.verdict] || dot.verdict} data-mark={MARK[dot.verdict] || ''} title={`${VERDICT[dot.verdict] || dot.verdict}${dot.note ? `: ${dot.note}` : ''}`} />}</span>
    <div className="dc-line">{children}</div></div>;
}

// What a unit is about and holds under, written after its title: `about P-118`, `when Plate.span > 0.2 m`, and `default` for a unit that holds only where nothing is stated.
function When({ unit }) {
  if (!unit.applies?.length && !unit.default && !unit.about?.length) return null;
  return <span className="dc-when">{unit.about?.length ? ` · about ${unit.about.join(', ')}` : ''}{unit.default ? ' · default' : ''}{unit.applies?.length ? ` · when ${unit.applies.map(row => row.text).join(' and ')}` : ''}</span>;
}

function Unit({ unit, selected, select, verdicts }) {
  const picks = usePick();
  const lang = useLanguage();
  const kids = (unit.children || []).map((child, index) => <Unit key={index} unit={child} selected={selected} select={select} verdicts={verdicts} />);
  const native = unit.native_anchor ? unit.anchor : '';
  if (['section', 'clause', 'procedure'].includes(unit.kind)) {
    const shownTitle = lang.main(unit.title), parts = sectionNumber(shownTitle), under = lang.node(unit.title);
    return <section className="dc-sec" data-anchor={unit.anchor}><Line unit={unit} gutter={parts ? parts[1] : native} selected={selected} select={select} className="dc-h">{parts ? <>{parts[2]}{typeof under === 'object' && under?.props?.children?.[1]}</> : under}<When unit={unit} /></Line>{kids}</section>;
  }
  if (unit.kind === 'list') return <div className="dc-list">{(unit.children || []).map((child, index) => <Line key={index} unit={child} gutter={`${index + 1}.`} selected={selected} select={select}><Text unit={child} /></Line>)}</div>;
  if (unit.kind === 'message') return <section className="dc-sec dc-msg" data-anchor={unit.anchor}>
    <Line unit={unit} gutter={unit.anchor} selected={selected} select={select} className="dc-h"><Mail size={12} /> {unit.header?.subject || 'Message'}</Line>
    <Line unit={{ ...unit, anchor: `${unit.anchor}-from` }} gutter="" selected={selected} select={() => select(unit)} className="dc-meta">{unit.header?.from}{unit.header?.date ? ` · ${unit.header.date}` : ''}</Line>{kids}</section>;
  if (unit.kind === 'requirement') return <>
    <Line unit={unit} gutter={unit.anchor} selected={selected} select={select} dot={verdicts?.[unit.anchor]}>
      <b className={`dc-mod ${unit.modality}`}>{unit.modality}</b> {unit.title}<When unit={unit} />
      {!unit.expression && unit.limit && <> <span className="dc-expr">{OPS[unit.limit.op]} {number(unit.limit.value)} {unit.limit.unit}</span></>}
      {unit.expression ? <> <span className="dc-expr">{unit.expression}{unit.check?.evaluator?.evaluator && unit.check.evaluator.evaluator !== 'model.parameter' ? ` by ${unit.check.evaluator.evaluator}` : ''}</span></> : unit.verify ? <span className="dc-dim"> · verify by {unit.verify}</span> : null}</Line>
    {unit.statement && unit.statement !== unit.title && <Line unit={unit} gutter="" selected={selected} select={select} className="dc-cont"><span className="dc-dim">{unit.statement}</span></Line>}
    {unit.rationale && <Line unit={unit} gutter="" selected={selected} select={select} className="dc-cont"><span className="dc-dim">Rationale: {unit.rationale}</span></Line>}</>;
  if (unit.kind === 'table') return <div className="dc-tbl" data-anchor={unit.anchor}>
    <Line unit={unit} gutter={native} selected={selected} select={select} className="dc-cap">{lang.node(unit.title)}{unit.from && <span className="dc-dim"> · from {unit.from}</span>}<When unit={unit} /></Line>
    {unit.parts_list && !unit.parts_list.resolved && <Line unit={unit} gutter="" selected={selected} select={select} className="dc-cont"><span className="dc-dim">{unit.parts_list.note}</span></Line>}
    {unit.columns?.length > 0 && tableLayout(unit) && <MergedTable unit={unit} select={select} />}
    {unit.columns?.length > 0 && !tableLayout(unit) && <div className={`dc-tbl-body${unit.look_resolved ? ` ${lookStyle(unit.look_resolved).className}` : ''}`} style={lookStyle(unit.look_resolved)?.style} onClick={() => select(unit)}><table><thead><tr>{unit.columns.map((column, index) => <th key={index} className="dc-h-column lk-bottom"><HeadingText text={column} /></th>)}</tr></thead>
      <tbody>{(unit.rows || []).map((row, index) => <tr key={index} className={`${reviewClass(row.review)}${index % 2 ? ' lk-rodd' : ''}`} title={row.applies?.length ? `when ${row.applies.map(item => item.text).join(' and ')}` : undefined}>{row.cells.map((cell, key) => <td key={key} onClick={event => { event.stopPropagation(); picks.setPick({ anchor: unit.anchor, row: index, column: key }); select(unit); }} {...pressable(event => { event.stopPropagation(); picks.setPick({ anchor: unit.anchor, row: index, column: key }); select(unit); }, undefined)} className={[cell.quantity || cell.value ? 'num' : '', picks.pick && picks.pick.anchor === unit.anchor && picks.pick.row === index && picks.pick.column === key ? 'dc-picked' : ''].join(' ').trim()}>
        {cell.value ? <span className={`dc-val ${cell.value.resolved ? '' : 'unresolved'}`} title={cell.value.resolved ? `from ${cell.value.source}` : cell.value.note}>{cell.value.text}</span>
          : cell.quantity ? `${number(cell.quantity.value)} ${cell.quantity.unit}` : cell.typed?.kind === 'formula' ? <span className="dc-expr" title={`A formula: worked out in a lookup from ${(cell.typed.variables || []).join(', ') || 'the other cells'}`}>= {cell.text}</span> : lang.node(cell.text)}{key === row.cells.length - 1 && (row.marks || []).map(marker => <sup key={marker} className="dc-mark" title={unit.read?.marks?.[marker]?.text}>{marker}</sup>)}</td>)}</tr>)}</tbody></table>
      {tableNotes(unit).length > 0 && <div className="dc-tbl-notes">{tableNotes(unit).map((note, index) => <span key={index} className={`dc-note-${note.kind}`}>{note.kind === 'mark' ? <sup className="dc-mark">{note.label}</sup> : <b>{note.label}</b>} {note.plain ? <>{lang.node(note.plain)}{note.on ? ` (${lang.main(note.on)})` : ''}</> : lang.node(note.text)}</span>)}</div>}</div>}</div>;
  if (unit.kind === 'figure') return <><Line unit={unit} gutter={native} selected={selected} select={select} className="dc-cap">{unit.title}<When unit={unit} /></Line><div className="dc-fig">{unit.from || 'figure'}</div></>;
  if (unit.kind === 'decision') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">decision, {unit.state}</span> {unit.text}{unit.limit && <> <span className="dc-expr">{OPS[unit.limit.op]} {number(unit.limit.value)} {unit.limit.unit}</span></>}<When unit={unit} /></Line>;
  if (unit.kind === 'attachment') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><Paperclip size={12} /> {unit.text}<span className="dc-dim"> · {unit.attachment?.type}{unit.attachment?.bytes ? `, ${Math.max(1, Math.round(unit.attachment.bytes / 1024))} KB` : ''} · stored</span></Line>;
  if (unit.kind === 'statement') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">{unit.statementType}</span> {unit.text}<When unit={unit} /></Line>;
  if (unit.kind === 'parameter_value') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">{unit.role}</span> {unit.title}: <span className="dc-expr">{unit.expression}</span>{unit.from && <span className="dc-dim"> · from {unit.from}</span>}<When unit={unit} /></Line>;
  if (unit.kind === 'procedure_step') return <Line unit={unit} gutter={`${unit.anchor}.`} selected={selected} select={select}><Text unit={unit} /><When unit={unit} /></Line>;
  return <Line unit={unit} gutter={['note', 'caution', 'warning'].includes(unit.kind) ? unit.kind : ''} selected={selected} select={select} className={unit.kind}><Text unit={unit} /><When unit={unit} /></Line>;
}

// A file a document was made from (a PDF) shown beside it, with a form to cite a place in it: the page and the line the page prints. The unit is written with its locator; nothing reads the PDF.
function FileViewer({ doc, onCite }) {
  const [open, setOpen] = useState(false), [page, setPage] = useState('1'), [quote, setQuote] = useState(''), [kind, setKind] = useState('paragraph'), [busy, setBusy] = useState(false);
  const native = doc.native;
  if (!native || native.missing || !/\.(pdf|png|jpe?g|txt|csv)$/i.test(native.file)) return null;
  const isPdf = /\.pdf$/i.test(native.file);
  const src = `/api/docs/native?path=${encodeURIComponent(doc.path)}${isPdf ? `#page=${encodeURIComponent(page || 1)}` : ''}`;
  const submit = async event => {
    event.preventDefault();
    setBusy(true);
    try { if (await onCite({ path: doc.path, page, quote, kind, content_hash: doc.content_hash })) setQuote(''); } finally { setBusy(false); }
  };
  return <div className="dc-file">
    <button type="button" className="dc-file-toggle" aria-expanded={open} onClick={() => setOpen(value => !value)}>{open ? '▾' : '▸'} {open ? 'Hide' : 'Show'} the file, cite from it</button>
    {open && <div className="dc-file-body">
      <iframe className="dc-file-frame" title={`The file ${native.file}`} src={src} />
      <form className="dc-file-form" onSubmit={submit}>
        <div className="dc-muted">Type the line as printed. <InfoTip about="citing a page">The unit gets the page as its place. The program does not read the file, so the unit is not machine-checked.</InfoTip></div>
        <label>Page <input type="number" min="1" value={page} onChange={event => setPage(event.target.value)} aria-label="Page number" /></label>
        <label>As <select value={kind} onChange={event => setKind(event.target.value)} aria-label="Kind of unit"><option value="paragraph">paragraph</option><option value="note">note</option><option value="caution">caution</option><option value="warning">warning</option></select></label>
        <textarea rows={3} value={quote} onChange={event => setQuote(event.target.value)} placeholder="The line as the page prints it" aria-label="The line as the page prints it" />
        <button type="submit" disabled={busy || !quote.trim()}>Cite this place</button>
      </form>
    </div>}
  </div>;
}

// Values that come from building a model (mass, size, the parts list: mtstudio/documents/model_values.py) are measured once per change of the
// model. The model open in the Studio is measured without asking; any other waits for the button, as building it may take a while.
export function MeasureBar({ models, busy, measure }) {
  if (!models?.length) return null;
  const names = models.map(model => model.split('/').pop().replace(/\.mt$/, ''));
  return <div className="dc-bar dc-measure" role="status"><span className="dc-muted">{busy ? `Measuring ${names.join(', ')}…` : `Mass, size or the parts list of ${names.join(', ')} ${names.length > 1 ? 'are' : 'is'} not measured since the model last changed.`}</span>
    {!busy && <button type="button" className="button" onClick={() => measure(models)}>Measure {names.length > 1 ? 'the models' : names[0]}</button>}</div>;
}

// Export (DOC-040): the saved document as a file, made by the server (mtstudio/documents/export.py) with its values, tables and pictures.
export const EXPORTS = [['pdf', 'PDF'], ['docx', 'Word'], ['md', 'Markdown'], ['html', 'HTML']];
export function ExportBar({ busy, unsaved, choose, close }) {
  return <div className="dc-bar dc-measure" role="group" aria-label="Export the document"><span className="dc-muted">{unsaved ? 'Export the saved document (your unsaved changes are not in it) as' : 'Export the document as'}</span>
    {EXPORTS.map(([format, label]) => <button key={format} type="button" className="button" disabled={Boolean(busy)} onClick={() => choose(format)}>{busy === format ? 'Making…' : label}</button>)}
    <button type="button" className="dc-icon" aria-label="Close" title="Close" onClick={close}>×</button></div>;
}

function Read({ doc, saved, selected, select, verdicts, focus, command, onCite, look, drawing, open, measuring, exporting, setNotice }) {
  const scroller = useRef(null);
  const scrollTo = anchor => window.setTimeout(() => reveal(scroller.current?.querySelector(`[data-anchor="${CSS.escape(anchor)}"]`), { block: 'center', behavior: 'smooth' }), 40);
  useEffect(() => { if (focus?.anchor) scrollTo(focus.anchor); }, [focus?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (command?.name !== 'next' || !freshCommand(command)) return;
    if (!doc) { setNotice?.('Open a document first: Next to review goes through its lines.'); return; }
    if (doc.error) { setNotice?.('This document does not read, so it has nothing to review: correct it in Code first.'); return; }   // R2-U02: a broken document has no units
    const waiting = row => row.review === 'extracted' || (row.kind === 'table' && (row.rows || []).some(line => line.review === 'extracted'));   // table rows waiting too (R2-U13)
    const line = row => row.locator?.mt_line || 0;
    const next = doc.units.find(row => waiting(row) && (!selected || line(row) > line(selected))) || doc.units.find(waiting);
    if (next) { select(next); scrollTo(next.anchor); }
    else setNotice?.('Nothing in this document waits for review.');   // DOC-065: say it, not nothing
  }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!doc) return <div className="dc-pane"><p className="dc-muted">Choose a document from the list.</p></div>;
  if (doc.error) return <div className="dc-pane"><p className="dc-bad">{doc.error}</p><p className="dc-muted">Correct it in the code (Split or Code in the top bar).</p></div>;
  const d = doc.document.descriptor;
  if (drawing && look === 'page') return <DrawnSheet drawing={drawing} chosen={selected?.anchor} choose={anchor => { const unit = doc.units.find(row => row.anchor === anchor); if (unit) select(unit); }} />;
  const bar = <>{exporting?.open && <ExportBar busy={exporting.busy} unsaved={saved?.unsaved} choose={exporting.choose} close={exporting.close} />}{measuring && <MeasureBar models={doc.measure_needed} busy={measuring.busy} measure={measuring.measure} />}</>;
  if (look === 'page') return <LanguageProvider block={doc.document.languages} path={doc.path}><div className="dc-desk" ref={scroller}>{bar}<PageView doc={doc} verdicts={verdicts} choose={unit => select(doc.units.find(row => sameUnit(row, unit)) || unit)} chosen={unit => sameUnit(unit, selected)} merged={MergedTable} open={open} saved={saved} /></div></LanguageProvider>;
  return <LanguageProvider block={doc.document.languages} path={doc.path}><div className="dc-scroll" ref={scroller}>{bar}
    <article className="dc-paper">
      <header className="dc-p-head">
        <LanguageSwitch />
        <div className="dc-p-title"><Titled text={d.title || doc.document.name} /></div>
        <div className="dc-p-meta">{[doc.reference, d.genre, d.status, d.origin && `from ${d.origin}`, d.date, `level: ${doc.level_name}`, doc.issues?.length ? `${doc.issues.length} issue${doc.issues.length === 1 ? '' : 's'}` : ''].filter(Boolean).join('  ·  ')}</div>
        {doc.document.about && <div className="dc-p-meta">About {doc.document.about.object} ({doc.document.about.level}){doc.subject ? `, model ${doc.subject}` : ''}</div>}
        {doc.native && <div className={`dc-p-meta ${doc.native.missing || !doc.native.matches ? 'dc-bad' : ''}`}>{doc.interpolated ? '' : 'Translated from '}{doc.native.file}{doc.native.missing ? ': the raw file is missing.' : doc.native.matches ? `, ${doc.native.bytes} bytes, unchanged since translation.` : ': the raw file has changed, so this translation is stale.'}</div>}
        <FileViewer doc={doc} onCite={onCite} />
        {doc.document.summary && <div className="dc-p-summary"><Titled text={doc.document.summary} /></div>}
      </header>
      {doc.document.blocks.map((unit, index) => <Unit key={index} unit={unit} selected={selected} select={select} verdicts={verdicts} />)}
      <div className="dc-p-end">end of {doc.reference}</div>
    </article>
  </div></LanguageProvider>;
}

const TRUST = { written: 'written in MT', extracted: 'unreviewed', reviewed: 'reviewed', trusted: 'trusted', rejected: 'rejected' };

function Chips({ values, onPick }) {
  return <span className="dc-chips">{values.map(value => <button key={value} type="button" className="dc-chip" onClick={() => onPick(value)}>{value}</button>)}</span>;
}

// Sizes on the page in mm or inch (DOC-090): what is shown only, the file keeps its units
function SizesSwitch() {
  const mode = useSizes();
  return <label className="dc-sizes" title="Sizes: show lengths on the page in mm or inch, on screen and in print (Export keeps the written units). Only what is shown changes: the file keeps the units it was written in. Tables built from axes stay as written.">
    <Ruler size={13} aria-hidden="true" /><select aria-label="Show sizes in" value={mode} onChange={event => setSizesMode(event.target.value)}>{SIZE_MODES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>;
}

const cellText = cell => !cell ? '' : cell.value ? cell.value.text : cell.quantity ? `${number(cell.quantity.value)} ${cell.quantity.unit}` : cell.text;

// A table written with axes, drawn as the paper prints it: a heading over the columns of the last axis, labels spanning the rows of their block, one value spanning the columns it holds for.
function MergedTable({ unit, select }) {
  const { pick, setPick } = usePick();
  const lang = useLanguage();
  const [swapped, setSwapped] = useState(false);   // a reader may turn the table round for a moment; the arrangement the document states is the table's `view` line
  const layout = useMemo(() => tableLayout(unit, swapped ? swapView(unit.view || defaultView(unit)) : undefined), [unit, swapped]);
  const notes = useMemo(() => tableNotes(unit), [unit]);
  const canSwap = (unit.axes || []).length > 1;
  const look = lookStyle(unit.look_resolved);   // lines, shading and text by part, from the table's `look` (tableLooks.js)
  return <div className={`dc-tbl-body dc-merged${look ? ` ${look.className}` : ''}`} style={look?.style} onClick={() => select(unit)}>
    {canSwap && <button type="button" className="dc-swap" title={swapped ? 'Back to the arrangement the document states' : `Swap rows and columns (the document states: across ${(unit.view || defaultView(unit)).across.join(', ') || 'nothing'})`}
      onClick={event => { event.stopPropagation(); setSwapped(value => !value); }}>⇄ {swapped ? 'as written' : 'swap'}</button>}
    <table><thead>{layout.head.map((row, index) => <tr key={index}>{row.map((head, key) => <th key={key} colSpan={head.colSpan} rowSpan={head.rowSpan} title={head.title} className={`dc-h-${head.kind} ${cellParts(head)}`}><HeadingText text={head.text} /></th>)}</tr>)}</thead>
      <tbody>{layout.body.map((row, index) => <tr key={index} className={rowParts(row)}>{row.map((cell, key) => cell.kind === 'label'
        ? <th key={key} rowSpan={cell.rowSpan} title={cell.title} className={`dc-h-label ${cellParts(cell)}`}><HeadingText text={cell.text} /></th>
        : <td key={key} colSpan={cell.colSpan} onClick={cell.row != null ? event => { event.stopPropagation(); setPick({ anchor: unit.anchor, row: cell.row, column: cell.column }); select(unit); } : undefined} {...(cell.row != null ? pressable(event => { event.stopPropagation(); setPick({ anchor: unit.anchor, row: cell.row, column: cell.column }); select(unit); }, undefined) : {})} title={[cell.title, cell.means && `means ${cell.means}`, ...(cell.marks || []).map(mark => `${mark.marker}: ${mark.text}`), cell.when?.length && `when ${cell.when.join(' and ')}`].filter(Boolean).join(' · ') || undefined}
            className={[cell.cell?.quantity ? 'num' : '', cell.cg ? 'lk-cg' : '', cell.colSpan ? 'dc-span' : '', cell.means ? 'dc-absent' : '', cell.kind === 'missing' ? 'dc-missing' : '', pick && pick.anchor === unit.anchor && pick.row === cell.row && pick.column === cell.column ? 'dc-picked' : ''].join(' ').trim()}>
          {cell.cell && !cell.cell.quantity && !cell.cell.value ? lang.node(cellText(cell.cell)) : cellText(cell.cell)}{(cell.marks || []).map(mark => <sup key={mark.marker} className="dc-mark">{mark.marker}</sup>)}</td>)}</tr>)}</tbody></table>
    {notes.length > 0 && <div className="dc-tbl-notes">{notes.map((note, index) => <span key={index} className={`dc-note-${note.kind}`}>{note.kind === 'mark' ? <sup className="dc-mark">{note.label}</sup> : <b>{note.label}</b>} {note.plain ? <>{lang.node(note.plain)}{note.on ? ` (${lang.main(note.on)})` : ''}</> : lang.node(note.text)}</span>)}</div>}
  </div>;
}

// A table of a standard as a function: say the conditions, get the one row that fits with its receipt, or what is missing. Never a nearby row.
function TableLookup({ unit, doc, project, refresh, setNotice }) {
  const names = unit.column_names || unit.columns || [], columnUnits = unit.column_units || [];
  const [where, setWhere] = useState({}), [column, setColumn] = useState(Math.max(0, names.length - 1));
  const [result, setResult] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [models, setModels] = useState([]), [element, setElement] = useState(''), [bound, setBound] = useState(null);
  useEffect(() => { setWhere({}); setResult(null); setError(''); setBound(null); setColumn(Math.max(0, names.length - 1)); }, [doc?.path, unit.anchor]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!project) { setModels([]); return; }
    api(`/api/docs/models?${new URLSearchParams({ project })}`).then(answer => setModels(answer.models || [])).catch(() => setModels([]));
  }, [project]);
  const ref = `${doc.reference}#${unit.anchor}`;
  const run = async (next = where, wanted = column) => {
    setBusy(true); setError(''); setBound(null);
    const given = Object.fromEntries(Object.entries(next).filter(([, value]) => String(value).trim() !== ''));
    try { setResult(await api(`/api/docs/lookup?${new URLSearchParams({ ref, where: JSON.stringify(given), column: names[wanted] || '', project: project || '' })}`)); }
    catch (failure) { setResult(null); setError(failure.message); } finally { setBusy(false); }
  };
  const choose = (name, value) => { const next = { ...where, [name]: value }; setWhere(next); run(next); };
  const cite = async () => {
    try {
      const done = await api('/api/docs/bind', { method: 'POST', body: JSON.stringify({ project, ref: result.receipt, element }) });
      setBound(done); setNotice(done.created ? `Recorded ${done.unit} for ${done.element}.` : `${done.unit} already records this.`); refresh();
    } catch (failure) { setError(failure.message); }
  };
  const quantity = result?.status === 'found' && result.value && typeof result.value === 'object' && result.value.kind === 'quantity';
  return <div className="dc-lookup">
    <h4>Look up in this table</h4>
    <div className="dc-lookup-form">
      {names.map((name, index) => index === column ? null : <label key={name}><span>{name}{columnUnits[index] ? ` [${columnUnits[index]}]` : ''}</span>
        <input value={where[name] || ''} onChange={event => setWhere({ ...where, [name]: event.target.value })} onKeyDown={event => { if (event.key === 'Enter') run(); }} placeholder="any" /></label>)}
      <label><span>Value wanted</span><select value={column} onChange={event => { const next = Number(event.target.value); setColumn(next); setWhere(({ [names[next]]: dropped, ...rest }) => rest); setResult(null); }}>{names.map((name, index) => <option key={name} value={index}>{name}</option>)}</select></label>
      <button type="button" className="button" disabled={busy} onClick={() => run()}>{busy ? 'Looking…' : 'Look up'}</button>
    </div>
    {error && <p className="dc-bad">{error}</p>}
    {result?.status === 'found' && <div className="dc-found">
      <div className="dc-found-value">{result.value_text || Object.values(result.row).join(', ')}</div>
      <div className="dc-muted">{result.column ? `${result.column}, ` : ''}row {Object.values(result.row)[0]}</div>
      <div className="dc-found-line"><span className={`dc-review ${result.review === 'written' ? 'trusted' : result.review}`}>{TRUST[result.review] || result.review}</span>{result.review === 'extracted' && <span className="dc-muted"> Nobody has checked this row against the original.</span>}</div>
      <code className="dc-receipt">{result.receipt}</code>
      {result.notes?.map((note, index) => <p key={index} className="dc-muted">{note.kind}: {note.text}</p>)}
      {result.newer_revisions?.length > 0 && <p className="dc-bad">A newer revision exists: {result.newer_revisions.join(', ')}.</p>}
      {quantity && (project ? <div className="dc-bind">
        <label><span>Use for parameter</span><select value={element} onChange={event => { setElement(event.target.value); setBound(null); }}><option value="">Choose…</option>
          {models.map(model => <optgroup key={model.model} label={model.name}>{model.parameters.map(parameter => <option key={parameter.name} value={`${model.name}.${parameter.name}`}>{parameter.name}{parameter.value !== null && parameter.value !== undefined ? ` (${number(parameter.value)} ${parameter.unit})` : ''}</option>)}</optgroup>)}</select></label>
        <button type="button" className="button" disabled={!element} onClick={cite}>Cite for this parameter</button>
      </div> : <p className="dc-muted">Choose a project to bind this value to a parameter.</p>)}
      {bound && <p className={bound.drift && !bound.drift.matches ? 'dc-bad' : 'dc-muted'}>{bound.created ? `Recorded as ${bound.unit}.` : `Already recorded as ${bound.unit}.`}
        {bound.drift ? (bound.drift.matches ? ` The model already has ${bound.drift.model_value}.` : ` The model has ${bound.drift.model_value}; set ${bound.suggested_edit.parameter} to ${bound.suggested_edit.value} to follow the standard. The model was not changed.`) : ''}</p>}
    </div>}
    {result?.status === 'no_match' && <div className="dc-found"><p className="dc-bad">{result.message}</p>
      {Object.entries(result.printed || {}).map(([name, values]) => <div key={name}><span className="dc-muted">{name} prints</span> <Chips values={values} onPick={value => choose(name, value)} /></div>)}</div>}
    {result?.status === 'ambiguous' && <div className="dc-found"><p>{result.message}</p>
      {(result.needs || []).map(need => <div key={need.column}><span className="dc-muted">{need.column}</span> <Chips values={need.options} onPick={value => choose(need.column, value)} /></div>)}</div>}
  </div>;
}

// A reviewed table can be signed off by a second person, and compiled into a spec pack the geometry reads in place of its built-in numbers.
function TablePack({ unit, doc, project, setNotice, refresh }) {
  const [by, setBy] = useState(''), [error, setError] = useState('');
  const reviewed = (unit.rows || []).some(row => row.review === 'reviewed' || row.review === 'trusted' || !row.review);
  if (!reviewed) return null;
  const run = async (route, body, said) => {
    try { const done = await api(route, { method: 'POST', body: JSON.stringify(body) }); setError(''); setNotice(said(done)); refresh(); } catch (failure) { setError(failure.message); }
  };
  return <div className="dc-pack"><h4>Use in the geometry <InfoTip about="compiling">Compile the reviewed rows into a spec pack. Rows nobody has reviewed keep the built-in numbers.</InfoTip></h4>
    <div className="dc-bar"><button type="button" className="button" onClick={() => run('/api/docs/compile-pack', { ref: `${doc.reference}#${unit.anchor}`, project }, done => `${done.entries} rows written to ${done.path}${done.skipped?.length ? `; ${done.skipped.length} unreviewed rows keep the built-in values` : ''}.`)}>Compile reviewed rows</button></div>
    <div className="dc-bar"><input aria-label="Signed off by" placeholder="Signed off by" value={by} onChange={event => setBy(event.target.value)} />
      <button type="button" className="button" disabled={!by.trim() || !project} onClick={() => run('/api/docs/countersign', { path: doc.path, anchor: unit.anchor, project, by }, done => `Signed off by ${done.signed_off_by}.`)}>Sign off the review</button></div>
    {error && <p className="dc-bad" role="alert">{error}</p>}</div>;
}

// "Applies when": the conditions that govern a unit (its own and its sections'), judged by the harness. Open ones say what would settle them; a sentence is answered by a person.
function Applies({ unit, doc, project }) {
  const [report, setReport] = useState(null), [error, setError] = useState('');
  const load = useCallback(async () => {
    try { const found = await api(`/api/docs/applicable?path=${encodeURIComponent(doc.path)}&anchor=${encodeURIComponent(unit.anchor)}${project ? `&project=${encodeURIComponent(project)}` : ''}`); setReport(found.units[0] || null); setError(''); }
    catch (failure) { setError(failure.message); }
  }, [doc?.path, unit?.anchor, project]);
  useEffect(() => { setReport(null); if (doc && unit) load(); }, [load]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (error) return <p className="dc-error" role="alert">{error}</p>;
  if (!report || !report.conditions.length) return null;
  const say = async (condition, number, answer) => {
    try { await api('/api/docs/applies-answer', { method: 'POST', body: JSON.stringify({ project, document: doc.reference || doc.ref, anchor: condition.owner, number, answer }) }); load(); } catch (failure) { setError(failure.message); }
  };
  const state = report.applies === true ? 'applies' : report.applies === false ? 'does not apply here' : 'not settled yet';
  return <Card title="Applies when" count={report.applies === true ? 'holds' : report.applies === false ? 'does not hold' : 'open'} tone={report.applies === true ? 'pass' : report.applies === false ? 'fail' : 'warn'}>
    <p className={`dc-summary ${report.applies === true ? 'pass' : report.applies === false ? 'fail' : 'unknown'}`}>This unit {state}.</p>
    <ul className="dc-receipts">{report.conditions.map((condition, index) => <li key={index}>
      <span className={`dc-verdict ${condition.applies === true ? 'pass' : condition.applies === false ? 'fail' : 'unknown'}`}>{condition.applies === true ? 'holds' : condition.applies === false ? 'does not hold' : 'open'}</span> {condition.text}
      {condition.inherited && <span className="dc-muted"> (from section {condition.owner})</span>}
      {condition.value !== undefined && <span className="dc-muted"> = {String(condition.value)}</span>}
      {condition.needs && <div className="dc-muted">Needs {condition.needs}</div>}
      {condition.kind === 'text' && !condition.inherited && <div className="dc-bar">{['yes', 'no'].map(answer => <button key={answer} type="button" className="button" onClick={() => say(condition, (unit.applies || []).findIndex(row => row.text === condition.text) + 1, answer)}>{answer}</button>)}
        {condition.answered_by && <span className="dc-muted">answered by {condition.answered_by}</span>}</div>}
    </li>)}</ul></Card>;
}

const KIND_NAME = { parameter_value: 'Value', procedure_step: 'Step' };
const kindName = unit => KIND_NAME[unit.kind] || `${unit.kind[0].toUpperCase()}${unit.kind.slice(1)}`.replace(/_/g, ' ');
const nameOf = descriptor => [descriptor.id, descriptor.revision && descriptor.revision !== 'snapshot' && `revision ${descriptor.revision}`].filter(Boolean).join(' ');

// The chosen line: what it says, when it holds, what it is linked to and where it comes from.
function UnitCards({ unit, path, onReview, verdict, doc, project, refresh, setNotice, setProblems, links, open, runCheck, busy, figureFrom }) {
  const citedByHand = !!doc?.native && !doc.native.missing && unit.locator?.page != null && !unit.review && unit.confidence >= 1;   // a place a person cited from the stored file (DOC-014), not text written in MT
  const raw = Object.entries(unit.locator || {}).filter(([key]) => key !== 'mt_line').map(([key, value]) => `${key} ${value}`).join(', ');
  const evaluator = unit.check?.evaluator, linked = (links?.outgoing?.length || 0) + (links?.backlinks?.length || 0);
  return <>
    {unit.kind === 'figure' && figureFrom && doc && <FigurePicture unit={unit} doc={doc} choose={from => figureFrom(unit, from)} setNotice={setNotice} setProblems={setProblems} />}
    {unit.check && <Card title="Limit"><Rows rows={[['Says', <b key="says">{`${LIMIT[unit.check.op] || OPS[unit.check.op]} ${number(unit.check.limit)} ${unit.check.unit || ''}`}</b>], ['Quantity', unit.check.quantity],
      ['Measured by', evaluator && `${evaluator.evaluator}${evaluator.args?.name ? ` (${evaluator.args.name})` : ''}`],
      ['Model', verdict ? <><span className={`dc-verdict ${verdict.verdict}`}>{VERDICT[verdict.verdict] || verdict.verdict}</span>{verdict.value !== null && verdict.value !== undefined ? ` ${number(verdict.value)} ${verdict.unit || ''}` : ''}{verdict.note && <div className="dc-muted">{verdict.note}</div>}</>
        : <button type="button" className="button" disabled={busy} onClick={runCheck}>{busy ? 'Checking…' : 'Check against the model'}</button>]]} /></Card>}
    {(unit.text_values || []).length > 0 && <Card title="Values" count={unit.text_values.length}><ul className="dc-receipts">{unit.text_values.map((value, index) => <li key={index}><code>{value.expression}</code> = {value.text}
      <div className="dc-muted">{value.resolved ? `${value.kind}, ${value.source}, model revision ${value.revision}` : value.note}</div></li>)}</ul></Card>}
    {doc && <Applies unit={unit} doc={doc} project={project} />}
    {doc && unit.kind === 'table' && <Card title="This table">
    <TablePack unit={unit} doc={doc} project={project} setNotice={setNotice} refresh={refresh} />
    {unit.kind === 'table' && unit.rows?.length > 0 && doc && <CellStructure unit={unit} doc={doc} project={project} />}
    {unit.kind === 'table' && unit.rows?.length > 0 && doc && <TableLookup unit={unit} doc={doc} project={project} refresh={refresh} setNotice={setNotice} />}
    </Card>}
    <Card title="Linked to" count={linked}>{linked ? <ul className="dc-linklist">{(links.outgoing || []).map((row, index) => <LinkRow key={`o${index}`} row={row} side="to" open={open} />)}{(links.backlinks || []).map((row, index) => <LinkRow key={`b${index}`} row={row} side="from" open={open} />)}</ul> : <p className="dc-muted">Nothing.</p>}</Card>
    <Card title="Where it comes from"><Rows rows={[['About', (unit.about || []).join(', ')], ['Section', (unit.path || []).join(' / ')], ['In the code', `line ${unit.locator?.mt_line}`], ['In the raw file', raw], ['Anchor', !unit.native_anchor && `${unit.anchor} (given by LOOM)`],
      ...(citedByHand ? [['Confidence', `typed by a person from the file, page ${unit.locator.page}`], ['Review', 'not needed: a person typed it; the line was looked for in the stored file, where the file has readable text']]
        : [['Confidence', unit.confidence < 1 ? unit.confidence : 'written in MT'], ['Review', unit.review || (unit.confidence < 1 ? '' : 'not needed: written, not extracted')]])]} />
    {unit.review && <div className="dc-bar"><span className="dc-muted">Mark as</span>{['reviewed', 'trusted', 'rejected'].map(state =>
      <button key={state} type="button" aria-pressed={unit.review === state} className={`button ${unit.review === state ? 'active' : ''}`} onClick={() => onReview(path, unit.locator.mt_line, state)}>{state}</button>)}</div>}
    {unit.kind === 'table' && !unit.review && (unit.rows || []).some(row => row.review === 'extracted') && <div className="dc-bar"><span className="dc-muted">{unit.rows.filter(row => row.review === 'extracted').length} rows wait. Mark them all</span>{['reviewed', 'trusted', 'rejected'].map(state =>
      <button key={state} type="button" className="button" onClick={() => onReview(path, null, state, unit.anchor)}>{state}</button>)}</div>}
    </Card>
  </>;
}

function Verdicts({ doc, report, busy, runCheck, select }) {
  if (!doc || doc.error) return <p className="dc-muted dc-pad">Choose a document.</p>;
  const units = doc.units.filter(row => row.kind === 'requirement');
  if (!units.length) return <p className="dc-muted dc-pad">This document has no requirements.</p>;
  const byAnchor = Object.fromEntries((report?.verdicts || []).map(row => [row.anchor, row]));
  return <div className="dc-verdicts">
    <div className="dc-bar"><button type="button" className="button" disabled={busy} onClick={runCheck}><ShieldCheck size={14} /> {busy ? 'Checking…' : report ? 'Check again' : 'Check against the model'}</button></div>
    {report?.summary && <p className={`dc-summary ${report.summary.overall}`}>{report.summary.explanation}</p>}
    {report?.note && <p className="dc-muted">{report.note}</p>}
    <ul>{units.map(unit => { const verdict = byAnchor[unit.anchor];
      return <li key={unit.anchor}><button type="button" onClick={() => select(unit, true)}><i className={`dc-dot ${verdict?.verdict || 'none'}`} role="img" aria-label={verdict ? VERDICT[verdict.verdict] || verdict.verdict : 'not checked'} data-mark={MARK[verdict?.verdict] || ''} /><span className="dc-anchor">{unit.anchor}</span>
        <span className="dc-v-title">{unit.title}</span><span className="dc-v-value">{verdict ? (verdict.value !== null && verdict.value !== undefined ? `${number(verdict.value)} ${verdict.unit || ''}` : VERDICT[verdict.verdict]) : ''}</span></button></li>; })}</ul>
  </div>;
}

function LinkRow({ row, side, open }) {
  const end = row[side];
  const target = end.path && end.type !== 'model' && end.type !== 'element' && end.type !== 'file';
  const text = end.title && end.title !== end.ref ? `${end.ref}: ${end.title}` : end.ref;
  return <li className={row.status}><button type="button" disabled={!target} onClick={() => target && open(end.path, 'read', end.anchor)} title={row.note || row.via}>
    <span className="dc-link-kind">{row.kind}</span><span className="dc-link-text">{side === 'from' && row.to.part && <b>{row.to.part} </b>}{text}</span>
    {side === 'from' && row.from.standing && <span className={`dc-link-standing ${row.from.standing}`}>{row.from.standing}</span>}
    {row.status !== 'resolved' && row.status !== 'mentioned' && <span className={`dc-link-status ${row.status}`}>{row.status}</span>}</button></li>;
}

// The model this document is about, and the way to connect one later. It changes one line of the document's text, so it is undone and saved as any other change.
function AboutModel({ doc, connect }) {
  const [entries, setEntries] = useState([]), project = projectOf(doc.path), models = useMemo(() => modelsOf(entries, project), [entries, project]);
  useEffect(() => { let live = true; apiLibrary(kept => { if (live) setEntries(kept.entries || []); }).then(found => { if (live) setEntries(found.entries || []); }).catch(() => {}); return () => { live = false; }; }, [doc.path]);
  const said = doc.document.about?.object || '', now = models.find(row => row.path === doc.subject)?.name || said;
  if (!project) return null;   // a shared standard belongs to no product
  return <Card title="Model" count={now ? '' : 'not connected'}><label className="dc-about"><select aria-label="The model this document is about" value={now} onChange={event => connect(event.target.value)}>
    <option value="">No model</option>{now && !models.some(row => row.name === now) && <option value={now}>{now}, not in this project</option>}{models.map(row => <option key={row.name} value={row.name}>{row.label}</option>)}</select></label>
    <p className="dc-muted">{now ? 'Its limits are checked against this model.' : 'Connect a model to check its limits against it.'}</p></Card>;
}

// The Inspect tab of the right panel while Documents is open (step 6, choice A, 2026-12-13): the chosen line first, then the document as a whole.
// The panel is the one Design has; the workspace draws into its place (`inspectHost` in DocumentsWorkspace).
// Rename, move or delete the file (DOC-011): the server shows who cites it first; a delete goes to the project's .trash folder.
function FileCard({ doc, fileAction, drawing = false, open = false }) {
  if (!fileAction || !/\.mt$/i.test(doc.path || '')) return null;
  return <Card title="File" open={open}><p className="dc-muted dc-path">{doc.path}</p>
    <div className="dc-bar"><button type="button" className="button" onClick={() => fileAction('move')}>Rename or move…</button>
      <button type="button" className="button" onClick={() => fileAction('delete')}>Delete…</button>
      {!doc.error && !drawing && <button type="button" className="button" title="The next revision as a new draft beside this one" onClick={() => fileAction('revise')}>Next revision…</button>}
      {!doc.error && !drawing && <button type="button" className="button" title="Keep a copy in the project's Documents/Templates folder: New document then offers it" onClick={() => fileAction('template')}>Save as template</button>}</div></Card>;
}

function Inspect({ doc, selected, clear, report, links, conflicts, open, project, checking, runCheck, select, drawing, connect, fileAction, ...unitProps }) {
  if (doc?.error) return <div className="dc-inspect"><p className="dc-bad dc-pad">This document does not read: {doc.error}</p>   {/* a broken file can still be renamed or put in the trash (R2-U28) */}
    <FileCard doc={doc} fileAction={fileAction} open /></div>;
  if (!doc) return <p className="dc-muted dc-pad">Choose a document from the list.</p>;
  const d = doc.document.descriptor, issues = doc.issues || [], requirements = doc.units.filter(row => row.kind === 'requirement').length, whole = !selected;
  const linked = whole ? (links?.outgoing?.length || 0) + (links?.backlinks?.length || 0) : 0;
  return <div className="dc-inspect">
    <header className="dc-inspect-head">{selected ? <ListChecks size={20} aria-hidden="true" /> : <FileText size={20} aria-hidden="true" />}
      <div><b>{selected ? selected.title || selected.text || selected.anchor : d.title || doc.document.name}</b>
        <span>{selected ? `${kindName(selected)}${selected.native_anchor ? ` ${selected.anchor}` : ''} in ${nameOf(d) || doc.document.name}${selected.modality ? `, ${selected.modality}` : ''}` : [nameOf(d), d.status, d.genre].filter(Boolean).join(', ')}</span></div>
      {selected && <button type="button" className="dc-icon" title="Show the whole document" aria-label="Show the whole document" onClick={clear}><X size={14} /></button>}</header>
    {selected ? <UnitCards key={`${doc.path}#${selected.anchor}`} unit={selected} doc={doc} project={project} links={links} open={open} runCheck={runCheck} busy={checking} {...unitProps} />
      : !drawing && <p className="dc-muted">Choose a line on the page to see its limit, its links and where it came from.</p>}
    {whole && !drawing && connect && <AboutModel doc={doc} connect={connect} />}
    {whole && doc.document.source?.uri && <Card title="Kept in" open>{/* a linked document opens where it is kept (R2-U14) */}
      <Rows rows={[['System', doc.document.source.system || 'its own system'], ['Address', /^https?:\/\//i.test(doc.document.source.uri) ? <a href={doc.document.source.uri} target="_blank" rel="noreferrer noopener">{doc.document.source.uri}</a> : <code className="dc-path">{doc.document.source.uri}</code>],
        ['Recorded', doc.document.source.retrieved]]} /></Card>}
    {drawing && whole && <DrawingCards {...drawing} />}
    {selected && <h4>The whole document</h4>}
    {(issues.length > 0 || whole && !drawing) && <Card title="To look at" count={issues.length || ''} tone="warn" open={whole}>{issues.length === 0 ? <p className="dc-muted">Nothing is broken or outdated.</p>
      : <ul className="dc-issues">{issues.map((row, index) => <li key={index} className={row.level}><b>{row.kind}</b> {row.message}{row.line ? <span className="dc-dim"> (line {row.line})</span> : null}</li>)}</ul>}</Card>}
    {conflicts.length > 0 && <Card title="Statements that disagree" count={conflicts.length} tone="warn" open={whole}><ul className="dc-issues">{conflicts.map((row, index) => <li key={index} className={row.kind === 'conflict' ? 'error' : 'warning'}><b>{row.possible ? 'possible ' : ''}{row.kind}</b> {row.message}
      <div className="dc-link-open"><button type="button" className="button" onClick={() => open(row.a.path, 'read', row.a.anchor)}>{row.a.anchor}</button><button type="button" className="button" onClick={() => open(row.b.path, 'read', row.b.anchor)}>{row.b.anchor}</button></div></li>)}</ul></Card>}
    {requirements > 0 && <Card title="Checked against the model" count={requirements} open={whole}><Verdicts doc={doc} report={report} busy={checking} runCheck={runCheck} select={select} /></Card>}
    <Requires doc={doc} project={project} openCard={whole} />
    {whole && <FileCard doc={doc} fileAction={fileAction} drawing={Boolean(drawing)} />}
    {whole && <Card title="Linked to" count={linked}>{linked ? <ul className="dc-linklist">{(links.outgoing || []).map((row, index) => <LinkRow key={`o${index}`} row={row} side="to" open={open} />)}{(links.backlinks || []).map((row, index) => <LinkRow key={`b${index}`} row={row} side="from" open={open} />)}</ul> : <p className="dc-muted">Nothing.</p>}</Card>}
  </div>;
}

// The document's MT source in the Design workspace's code editor. `draft` keeps what is typed (documentDraft.js).
function Code({ doc, draft, change, error, save, saving, setNotice }) {
  const editor = useMemo(() => draft && ({ source: draft.text, locations: {}, pending: false, locked: false, canUndo: draft.past.length > 0, canRedo: draft.future.length > 0,
    editSource: text => change(old => typed(old, text)), undo: () => change(undone), redo: () => change(redone) }), [draft, change]);
  const name = doc?.path?.split('/').pop() || '';
  const architecture = useMemo(() => ({ product: { id: name.replace(/\.mt$/i, '') } }), [name]);
  if (!editor || !doc?.path) return <main className="model-source dc-nocode">   {/* a draft can outlive its document for a moment (deleted, moved) */}<p className="dc-muted dc-pad">Choose a document from the list to see its code.</p></main>;
  return <ModelSource key={doc.path} architecture={architecture} editor={editor} filename={name} sourcePath={doc.path} baseline={draft.saved} validationError={error} saving={saving} onSave={save} saveLabel="Save the document" spellcheck setNotice={setNotice} templates={false} />;
}

function Requirements({ doc, project, report, busy, runCheck, setNotice, setProblems, refresh, open, command }) {
  const [working, setWorking] = useState(''), [merge, setMerge] = useState(null);
  useEffect(() => { setMerge(null); }, [doc?.path]);
  const post = async (route, label) => {
    setWorking(label);
    try { return await api(route, { method: 'POST', body: JSON.stringify({ path: doc.path }) }); } catch (error) { setProblems([error.message]); return null; } finally { setWorking(''); }
  };
  const toBrief = async () => { const result = await post('/api/docs/to-brief', 'brief'); if (result) { setMerge(result); setNotice(`Brief of ${result.project}: ${result.added.length} added, ${result.updated.length} updated, ${result.reopened.length} back to proposed.`); } };
  const publish = async () => { const result = await post('/api/docs/publish', 'publish'); if (result) { setNotice(`Wrote ${result.reference} with ${result.published.join(', ')}.`); await refresh(); open(result.path, 'read'); } };
  useEffect(() => {   // the ribbon's commands with the checks of the buttons below (DOC-064)
    if (!freshCommand(command)) return;
    if (!doc || doc.error) { setNotice('Open a document first.'); return; }
    if (command.name === 'check') runCheck();
    else if (command.name === 'to-brief') { if (!project || !doc.summary_row?.project) setNotice('Import to Brief works on a document of a project, with that project chosen.'); else toBrief(); }
    else if (command.name === 'print') printMatrix();
    else if (command.name === 'publish') { if (doc.document.descriptor.profile !== 'norm' || !doc.summary_row?.project) setNotice('Publish makes the next revision of a specification of a project (profile norm).'); else publish(); }
  }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!doc || doc.error) return <div className="dc-pane"><p className="dc-muted">Choose a document on the left.</p></div>;
  const units = doc.units.filter(row => row.kind === 'requirement');
  const printMatrix = () => { if (!printPage(document.querySelector('.documents-workspace .dc-matrix'))) setNotice('The document has no requirements to print.'); };   // DOC-045
  const verdictOf = anchor => report?.verdicts?.find(row => row.anchor === anchor);
  return <div className="dc-pane">
    <div className="dc-bar">
      <button type="button" className="button" disabled={busy || !!working} onClick={runCheck}><ShieldCheck size={14} /> {busy ? 'Checking…' : 'Check against the model'}</button>
      <button type="button" className="button" disabled={!!working || !project || !doc.summary_row?.project} onClick={toBrief}><Upload size={14} /> Import to Brief</button>
      <button type="button" className="button" disabled={!!working || doc.document.descriptor.profile !== 'norm' || !doc.summary_row?.project} onClick={publish}><Send size={14} /> Publish revision</button>
      <button type="button" className="button" onClick={() => runAction('agentic:brief')}><ClipboardList size={14} /> Open Brief</button>
      <button type="button" className="button" disabled={!units.length} onClick={printMatrix} title="Print the requirements with their verdicts: the compliance matrix"><Printer size={14} /> Print</button>
    </div>
    <div className="dc-matrix">
    <h2 className="dc-matrix-title">{doc.document.descriptor.title || doc.document.name} <span className="dc-muted">{doc.reference}{report?.revision ? ` · model ${report.subject}, revision ${report.revision}` : ' · not checked against the model'}</span></h2>
    {report?.note && <p className="dc-muted">{report.note}</p>}
    {report?.summary && <p className={`dc-summary ${report.summary.overall}`}><b>{report.summary.explanation}</b> <span className="dc-muted">Model {report.subject}, revision {report.revision}.</span></p>}
    {merge && <p className="dc-muted">Brief: added {merge.added.join(', ') || 'none'}; updated {merge.updated.join(', ') || 'none'}{merge.reopened.length ? `; back to proposed because the limit changed: ${merge.reopened.join(', ')}` : ''}.</p>}
    {units.length === 0 ? <p className="dc-muted">This document has no requirements.</p>
      : <table className="dc-table"><thead><tr><th>Anchor</th><th>Requirement</th><th>Limit</th><th>Measured by</th><th>Value</th><th>Verdict</th></tr></thead>
        <tbody>{units.map(unit => { const verdict = verdictOf(unit.anchor); return <tr key={unit.anchor}>
          <td><span className="dc-anchor">{unit.anchor}</span></td>
          <td><b className={`dc-mod ${unit.modality}`}>{unit.modality}</b> {unit.title}{unit.review && <> <span className={`dc-review ${unit.review}`}>{unit.review}</span></>}</td>
          <td>{unit.check ? `${unit.check.quantity} ${OPS[unit.check.op]} ${number(unit.check.limit)} ${unit.check.unit}` : unit.verify ? `verify by ${unit.verify}` : '—'}</td>
          <td>{unit.check?.evaluator?.evaluator || 'a person'}</td>
          <td>{verdict && verdict.value !== null && verdict.value !== undefined ? `${typeof verdict.value === 'number' ? number(verdict.value) : String(verdict.value)} ${verdict.unit || ''}` : ''}</td>
          <td>{verdict ? <span className={`dc-verdict ${verdict.verdict}`} title={verdict.note}>{VERDICT[verdict.verdict] || verdict.verdict}</span> : ''}</td></tr>; })}</tbody></table>}
    </div>
    <p className="dc-muted">Checking does not change the Brief. <InfoTip about="the verdicts">They come from the same harness evaluators as the Brief. Import to Brief does change it, and only a person can agree to a requirement there.</InfoTip></p>
  </div>;
}

export default function DocumentsWorkspace({ inspectHost = null, onInspect, sourcePath, setNotice: notify, setProblems: problems, assistant, ribbon, saveRef, onOwnSave }) {
  const callbacks = useRef({ notify, problems });
  callbacks.current = { notify, problems };
  const setNotice = useCallback(text => callbacks.current.notify?.(text), []), setProblems = useCallback(list => callbacks.current.problems?.(list), []);
  const visible = useActive(), visibleRef = useRef(visible);
  visibleRef.current = visible;
  const [page, setPage] = useState(() => { const saved = recall('mt-docs.page', 'library'); return PAGES[saved] ? saved : 'library'; });
  const [family, setFamily] = useState(() => { const saved = recall('mt-docs.family', 'all'); return FAMILIES.some(row => row.id === saved) ? saved : 'all'; });   // the family tab: it filters the list
  const tab = tabOf(page, family);
  const pageNow = useRef(page); pageNow.current = page;
  const tabChosen = useRef(false);   // the person chose a family tab since the last document was opened
  const sync = useRef(null), tabNow = useRef(tab); sync.current ||= pageAndTab(); tabNow.current = tab;      // the ribbon tab and the page follow each other (docsTabs.js)
  const [projects, setProjects] = useState([]), [project, setProject] = useState(projectOf(sourcePath));
  const [documents, setDocuments] = useState([]), [filter, setFilter] = useState('');
  const [path, setPath] = useState(() => recall('mt-docs.path', '')), [doc, setDoc] = useState(null), [focus, setFocus] = useState(() => { const asked = window.mtDocsPending; window.mtDocsPending = null; return asked?.anchor ? { anchor: asked.anchor, at: Date.now(), choose: true } : null; });   // a line asked for before this workspace was on screen (chat/documentSources.js)
  const [selected, setSelected] = useState(null), [report, setReport] = useState(null), [checking, setChecking] = useState(false);
  const [pick, setPick] = useState(null);   // the cell of a table a person clicked: the Unit panel and the node view read it
  const [linkRows, setLinkRows] = useState(null), [conflicts, setConflicts] = useState([]);
  const [wideList, setWideList] = useState(() => recall('mt-docs.list', 'open') === 'open');
  const [view, setView] = useState(() => VIEWS.includes(recall('mt-docs.view', 'page')) ? recall('mt-docs.view', 'page') : 'page');   // page, source or split: chosen in the top bar, as for a model
  const [look, setLook] = useState(() => recall('mt-docs.look', 'page') === 'tagged' ? 'tagged' : 'page');
  const [draft, setDraft] = useState(null), [live, setLive] = useState(null), [draftError, setDraftError] = useState(''), [saving, setSaving] = useState(false);
  const listWidth = usePanelSize('mt-documents-width', { initial: 246, min: 200, max: 520 });   // dragged by its edge, as the Browser
  const slots = useSlots(), [host, setHost] = useState(null), [narrow, setNarrow] = useState(false), [peek, setPeek] = useState(false);
  useEffect(() => {   // in a narrow pane (Split with the right panel open) the list lies over the page (documents.css): it starts folded there and folds again when a document is chosen
    if (!host) return undefined;
    const watch = new ResizeObserver(() => { if (!host.clientWidth) return; setNarrow(host.clientWidth <= 640); if (host.clientWidth > 640) setPeek(false); });
    watch.observe(host);
    return () => watch.disconnect();
  }, [host]);
  const list = narrow ? peek : wideList, setList = narrow ? setPeek : setWideList;
  const [command, setCommand] = useState({ page: '', name: '', at: 0 }), [drawings, setDrawings] = useState(null);   // the list of drawings says which model each shows and whether that model changed since
  useEffect(() => { remember('mt-docs.page', page); setCommand(current => current.page === page ? current : { page: '', name: '', at: 0 }); }, [page]);   // a command belongs to the page it was sent to
  useEffect(() => { remember('mt-docs.family', family); }, [family]);
  useEffect(() => { remember('mt-docs.list', wideList ? 'open' : 'closed'); }, [wideList]);
  useEffect(() => { remember('mt-docs.look', look); }, [look]);
  const ownPage = OWN_PAGES.includes(page);
  useEffect(() => { remember('mt-docs.view', view); window.dispatchEvent(new CustomEvent('mt-docs-view-is', { detail: { view: ownPage ? 'page' : view } })); }, [view, ownPage]);
  useEffect(() => { api('/api/versions').then(result => setProjects((result.projects || []).map(row => row.name))).catch(() => setProjects([])); }, []);
  useEffect(() => { const next = projectOf(sourcePath); if (next) setProject(next); }, [sourcePath]);
  const asked = useRef(0), opened = useRef(0);
  const refresh = useCallback(async () => {
    const mine = ++asked.current;      // the first look (before the open model's project is known, or while the index is still being built) can answer last: only the newest may fill the list
    try { const result = await api(`/api/docs/list?${new URLSearchParams({ project })}`); if (mine === asked.current) setDocuments(result.documents || []); } catch (error) { if (mine === asked.current) setProblems([error.message]); }
  }, [project, setProblems]);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { window.addEventListener('mt-docs-changed', refresh); return () => window.removeEventListener('mt-docs-changed', refresh); }, [refresh]);   // the assistant's plan was applied
  const load = useCallback(async target => {
    const mine = ++opened.current;      // a slow answer for an earlier choice must not replace the document now chosen
    if (!target) { setDoc(null); return; }
    try { const found = await api(`/api/docs/read?${new URLSearchParams({ path: target })}`); if (mine === opened.current) setDoc(found); } catch (error) {
      if (mine !== opened.current) return;
      setDoc(null);
      if (isGone(error.message)) { forgetPath(); setPath(current => current === target ? '' : current); setNotice(goneNotice(target)); }   // a deleted or moved document is forgotten, not an error on every visit
      else setProblems([error.message]);
    }
  }, [setNotice, setProblems]);
  useEffect(() => { load(path); remember('mt-docs.path', path); setSelected(null); setReport(null); tabChosen.current = false; }, [path, load]);
  useEffect(() => { setReport(null); }, [doc?.content_hash]);   // the check was of the text before the save (DOC-061)
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-docs-open', { detail: { reference: doc?.reference || '', path: doc?.path || '' } })); }, [doc?.reference, doc?.path]);   // the chat is told which document is open
  useEffect(() => { setDraft(draftFor(doc)); }, [doc]);
  const docFamily = doc && !doc.error ? familyOf(documents.find(row => row.path === doc.path) || { project: projectOf(doc.path), profile: doc.document?.descriptor?.profile, genre: doc.document?.descriptor?.genre, document_type: doc.document?.descriptor?.documentType }) : '';
  useEffect(() => { if (docFamily && family !== 'all' && docFamily !== family && !OWN_PAGES.includes(pageNow.current) && !tabChosen.current) setFamily(docFamily); }, [doc?.path, docFamily]);   // eslint-disable-line react-hooks/exhaustive-deps -- opening a document goes to its tab; choosing a tab leaves it open
  const change = useCallback(next => setDraft(old => old && doc?.path ? keepDraft(doc.path, next(old)) : old), [doc?.path]);
  const changed = isChanged(draft);
  useEffect(() => {   // a change made to the draft store while this page was not on screen (the figure picker shows the 3D view for a moment): read it
    const onDraft = event => { const target = event.detail?.path; if (target && target === doc?.path) setDraft(draftOf(target) || draftFor(doc)); };
    window.addEventListener('mt-docs-draft-changed', onDraft);
    return () => window.removeEventListener('mt-docs-draft-changed', onDraft);
  }, [doc]);
  useEffect(() => {   // the page follows the code while a person types: read from the unsaved text, nothing is written
    if (!changed || !doc?.path) { setLive(null); setDraftError(doc?.error || ''); return undefined; }
    let now = true;
    const timer = window.setTimeout(() => api('/api/docs/preview', { method: 'POST', body: JSON.stringify({ path: doc.path, source: draft.text }) })
      .then(found => { if (!now) return; setDraftError(found.error || ''); if (!found.error) setLive(found); }).catch(error => { if (now) setDraftError(error.message); }), 300);
    return () => { now = false; window.clearTimeout(timer); };
  }, [doc, changed, draft?.text]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = changed && live?.path === doc?.path ? live : doc;   // text that does not read keeps the last page that did
  useEffect(() => { if (selected && shown && !shown.error) setSelected(shown.units.find(row => sameUnit(row, selected)) || shown.units.find(row => row.anchor === selected.anchor) || null); }, [shown]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // the statements that disagree with another document's
    if (!doc?.path || doc.error) { setConflicts([]); return undefined; }
    let live = true;
    api(`/api/docs/conflicts?${new URLSearchParams({ path: doc.path })}`).then(result => { if (live) setConflicts(result.conflicts || []); }).catch(() => { if (live) setConflicts([]); });
    return () => { live = false; };
  }, [doc?.path, doc?.content_hash]);
  useEffect(() => {   // what the document, or the chosen line, points at and is pointed at by
    if (!doc?.path || doc.error) { setLinkRows(null); return undefined; }
    let live = true;
    api(`/api/docs/links?${new URLSearchParams({ path: doc.path, anchor: selected?.anchor || '' })}`).then(result => { if (live) setLinkRows(result); }).catch(() => { if (live) setLinkRows(null); });
    return () => { live = false; };
  }, [doc?.path, doc?.content_hash, selected?.anchor]);
  const open = useCallback((target, nextPage, anchor) => { setPath(target); if (nextPage) setPage(nextPage); setFocus(anchor ? { anchor, at: Date.now(), choose: true } : null); }, []);
  useEffect(() => {   // a line asked for from a link or the Chat is chosen, and scrolled to, once its document has been read
    if (!focus?.choose || doc?.path !== path || !shown?.units) return;
    const unit = shown.units.find(row => row.anchor === focus.anchor);
    setFocus({ anchor: focus.anchor, at: Date.now() }); setView(withPage);
    if (unit) { setSelected(unit); goToCode(unit); }
  }, [focus, shown, doc?.path, path]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // a document made elsewhere (File > New MT file > Document) is shown here; a Documents workspace not mounted yet reads it from mt-docs.path
    const addTo = event => { const owner = event.detail?.project; if (owner) setProject(owner); setPage('library'); };   // Import a file instead, in the New document window
    const show = event => { const target = event.detail?.path; if (!target) return; const owner = projectOf(target); const wanted = event.detail.page || 'write'; if (owner) setProject(owner); window.mtDocsPending = null; refresh(); open(target, wanted, event.detail.anchor); setView(wanted === 'write' ? withCode : withPage); };
    const drawn = event => { if (event.detail?.path) show({ detail: { path: event.detail.path, page: 'drawing' } }); };   // a drawing made from the model tree (drawingStage.js)
    window.addEventListener('mt-docs-show', show); window.addEventListener('mt-docs-import', addTo); window.addEventListener('mt-drawing-open', drawn);
    return () => { window.removeEventListener('mt-docs-show', show); window.removeEventListener('mt-docs-import', addTo); window.removeEventListener('mt-drawing-open', drawn); };
  }, [open, refresh]);
  const [measuringNow, setMeasuring] = useState(false), measured = useRef(new Set());
  const measure = useCallback(async models => {
    if (!doc?.path || !models?.length) return;
    const mine = opened.current;
    setMeasuring(true);
    try {
      const result = await api('/api/docs/measure', { method: 'POST', body: JSON.stringify({ path: doc.path, models }) });
      if (result.errors?.length) setProblems(result.errors);
      if (opened.current === mine) load(doc.path);   // read again: the values are filled now (the page beside unsaved code reads again with it)
    } catch (error) { setProblems([error.message]); } finally { setMeasuring(false); }
  }, [doc?.path, load, setProblems]);
  useEffect(() => {   // the model open in the Studio is measured without asking: it was just built, so it is quick
    const wanted = (shown?.measure_needed || []).filter(model => model === sourcePath && !measured.current.has(`${model}@${shown.subject_revision}`));
    if (!wanted.length || measuringNow) return;
    wanted.forEach(model => measured.current.add(`${model}@${shown.subject_revision}`));
    measure(wanted);
  }, [shown?.measure_needed, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [exportOpen, setExportOpen] = useState(false), [exportBusy, setExportBusy] = useState('');
  const exportAs = useCallback(async format => {
    if (!doc?.path) return;
    setExportBusy(format);
    try {
      const made = await api('/api/docs/export', { method: 'POST', body: JSON.stringify({ path: doc.path, format }) });
      const bytes = Uint8Array.from(atob(made.data), letter => letter.charCodeAt(0)), link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([bytes], { type: made.type })); link.download = made.filename;
      document.body.append(link); link.click(); link.remove(); window.setTimeout(() => URL.revokeObjectURL(link.href), 4000);
      setNotice(`Exported ${made.filename}.`); setExportOpen(false);
    } catch (error) { setProblems([error.message]); } finally { setExportBusy(''); }
  }, [doc?.path, setNotice, setProblems]);
  const goToCode = useCallback(unit => { if (unit.locator?.mt_line) window.dispatchEvent(new CustomEvent('mt-code-goto', { detail: { path, line: unit.locator.mt_line } })); }, [path]);   // a line chosen on the page is shown in the code
  const select = useCallback((unit, scroll) => { setSelected(unit); onInspect?.(); goToCode(unit); if (scroll) { setPage('read'); setView(withPage); setFocus({ anchor: unit.anchor, at: Date.now() }); } }, [goToCode, onInspect]);
  const goTo = useCallback(unit => { setPage('read'); setView(withPage); setFocus({ anchor: unit.anchor, at: Date.now() }); }, []);
  const runCheck = useCallback(async () => {
    if (!doc?.path) return;
    if (isChanged(draftFor(doc))) setNotice('The check reads the saved document. Your unsaved changes are not in it.');
    setChecking(true);
    try { setReport(await api('/api/docs/check', { method: 'POST', body: JSON.stringify({ path: doc.path }) })); } catch (error) { setProblems([error.message]); } finally { setChecking(false); }
  }, [doc, setNotice, setProblems]);
  const unsaved = () => { if (changed) setProblems(['Save the document first: this writes to the saved file.']); return changed; };
  const onCite = async payload => {   // cite a place in the stored file: the document comes back with the new unit
    if (unsaved()) return false;
    try { setDoc(await api('/api/docs/cite-file', { method: 'POST', body: JSON.stringify(payload) })); refresh(); setNotice('Cited: the unit is in the document with its page.'); return true; } catch (error) { setProblems([error.message]); return false; }
  };
  const onReview = async (target, line, state, anchor) => {   // with an anchor: a whole table, every row that waits; either way the review is recorded in the project's ledger
    if (unsaved()) return;
    try { setDoc(await api('/api/docs/review', { method: 'POST', body: JSON.stringify({ path: target, line, state, anchor, project, ...(target === doc?.path && doc?.content_hash ? { content_hash: doc.content_hash } : {}) }) })); refresh(); } catch (error) { setProblems([error.message]); }
  };
  // a drawing (profile draw): its page is the sheet the server draws from the model (drawing/useDrawing.js), not the words of its code
  const drawn = Boolean(doc && !doc.error && doc.document.descriptor.profile === 'draw'), subject = /\/Drawings\//.test(sourcePath || '') ? '' : sourcePath || '';
  const readDrawings = useCallback(() => api('/api/drawings/list').then(found => setDrawings(found.drawings || [])).catch(() => setDrawings([])), []);
  useEffect(() => { if (drawn || page === 'drawing') readDrawings(); }, [drawn, page, doc?.path, readDrawings]);
  const drawing = useDrawing({ path: drawn ? doc.path : '', text: draft?.text, changed, released: Boolean(drawn && drawings?.find(row => row.source_path === doc.path)?.released), active: visible && drawn && look === 'page' && !isSketch(view), descriptor: doc?.document?.descriptor,
    edit: text => change(old => typed(old, text)), opened: target => { refresh(); open(target, 'drawing'); }, setNotice, setProblems });
  const makeDrawing = async kind => {
    if (!subject) { setNotice('Open a model first: a new drawing is a drawing of the model that is open.'); return; }
    try { const made = await api('/api/drawings/new', { method: 'POST', body: JSON.stringify({ subject_path: subject, ...(kind ? { kind } : {}) }) }); await refresh(); open(made.source_path, 'drawing'); setNotice(made.made?.length > 1 ? `Made ${made.made.length} drawings, one for each pipe line.` : `Made ${made.source_path}.`); } catch (error) { setProblems([error.message]); }
  };
  const openReview = () => {
    window.mtDrawingPending = doc.path;   // Review opens this drawing, also when it draws another model than the open one
    if (changed) setNotice('Review reads the saved drawing. Your unsaved changes are not in it.');
    window.dispatchEvent(new CustomEvent('mt-ribbon-tab', { detail: { tab: 'drawing_check' } }));   // App.jsx opens the page; this ribbon is pinned to Documents
  };
  const save = async () => {
    if (!doc || !draft || saving) return;
    if (!changed) { setNotice('The document has no unsaved changes.'); return; }
    const mine = opened.current, sent = draft.text;
    setSaving(true);
    try {
      let result;
      if (drawn) {   // a drawing is saved by its own route: it refuses a release the redraw test does not pass
        await api('/api/drawings/save', { method: 'POST', body: JSON.stringify({ source_path: doc.path, source: sent, content_hash: draft.base }) });
        result = await api(`/api/docs/read?${new URLSearchParams({ path: doc.path })}`);
      } else {
        try { result = await api('/api/docs/save', { method: 'POST', body: JSON.stringify({ path: doc.path, source: sent, content_hash: draft.base }) }); }
        catch (error) {   // someone else saved it meanwhile: keep yours over theirs, or keep both and look first (R2-U16)
          if (!/changed on disk/i.test(error.message)) throw error;
          if (!window.confirm('Someone saved this document after you opened it.\n\nOK saves your text over theirs. Cancel keeps your text unsaved here, so you can compare with Read again in another tab first.')) { setNotice('Not saved: the file on disk is newer. Your text is still here, unsaved.'); return; }
          const disk = await api(`/api/docs/read?${new URLSearchParams({ path: doc.path })}`);
          result = await api('/api/docs/save', { method: 'POST', body: JSON.stringify({ path: doc.path, source: sent, content_hash: disk.content_hash }) });
        }
      }
      const latest = draftOf(doc.path) || draft;   // text typed while the save ran stays, unsaved; the undo steps go back past the save
      keepDraft(doc.path, { ...latest, saved: sent, base: result.content_hash });
      if (opened.current === mine) setDoc(result);   // another document may have been opened meanwhile
      refresh(); if (drawn) readDrawings(); setNotice(`Saved ${doc.path}.`);
    } catch (error) { setProblems([error.message]); } finally { setSaving(false); }
  };
  const saveNow = useRef(save);
  saveNow.current = save;
  const owns = visible && !ownPage;   // Undo, Redo, Save and Ctrl+S are the document's while a document is on screen, the model's elsewhere
  useEffect(() => {
    if (!owns || !saveRef) return undefined;
    saveRef.current = () => saveNow.current(); onOwnSave?.(true);
    return () => { saveRef.current = null; onOwnSave?.(false); };
  }, [owns, saveRef, onOwnSave]);
  const readAgain = () => {
    if (changed && !window.confirm('Read the document from disk again? Your unsaved changes are lost.')) return;
    if (doc?.path) dropDraft(doc.path);
    refresh(); load(path);
  };
  useEffect(() => {   // a view chosen in the top bar
    const onView = event => { const next = event.detail?.view; if (!visibleRef.current || !VIEWS.includes(next)) return; setView(next); if (next !== 'page') setPage(current => OWN_PAGES.includes(current) || isSketch(next) ? 'read' : current); };
    window.addEventListener('mt-docs-view', onView);
    return () => window.removeEventListener('mt-docs-view', onView);
  }, []);
  useEffect(() => {
    const onCommand = event => {
      if (!visibleRef.current) return;
      const { page: target, command: name, at } = event.detail || {};
      if (!PAGES[target]) return;
      setPage(target);
      setView(now => target === 'write' ? withCode(now) : now === 'source' && target !== 'read' ? 'page' : withPage(now));   // Write opens the code beside the page
      if (name) setCommand({ page: target, name, at: at || Date.now() });
    };
    const onTab = event => {   // a family tab filters the list and keeps the open document open
      const chosen = event.detail?.tab;
      if (!visibleRef.current || !PAGE_OF_TAB[chosen] || tabNow.current === chosen) return;
      sync.current.fromTab(tabNow.current, chosen);
      if (FAMILY_OF_TAB[chosen]) { setFamily(FAMILY_OF_TAB[chosen]); tabChosen.current = true; }   // a document still loading does not pull the person back to its tab (DOC-071)
      setPage(now => pageForTab(chosen, now)); setView(withPage);
    };   // the ribbon repeats its tab when it is drawn again (Split to Nodes): only another tab leaves Nodes and Graph
    window.addEventListener('mt-docs', onCommand); window.addEventListener('mt-ribbon-tab', onTab);
    return () => { window.removeEventListener('mt-docs', onCommand); window.removeEventListener('mt-ribbon-tab', onTab); };
  }, []);
  useEffect(() => {
    if (!visible || !sync.current.mustTell(tab)) return undefined;
    const timer = window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab } })), 0);
    return () => window.clearTimeout(timer);
  }, [tab, visible]);
  const verdicts = useMemo(() => Object.fromEntries((report?.verdicts || []).map(row => [row.anchor, row])), [report]);
  const pageCommand = command.page === page ? command : null;
  useEffect(() => { if (pageCommand?.page !== 'read' || pageCommand.name !== 'export') return; if (!doc) { setNotice('Open a document first: it is what is exported.'); return; } if (doc.error) { setNotice('This document does not read, so it cannot be exported: correct it in Code first.'); return; } if (drawn && changed) { setNotice('Save the drawing first: its PDF is made from the saved drawing.'); return; } if (drawn) { runAction('drawing:pdf'); setNotice('A drawing is exported as a PDF at its true size; SVG and DXF are on the Drawings tab.'); return; }   /* one Export button that knows drawings (DOC-093) */ setExportOpen(true); }, [pageCommand?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setExportOpen(false); }, [doc?.path]);
  useEffect(() => { if (pageCommand?.page !== 'read' || pageCommand.name !== 'revise') return; if (!doc) { setNotice('Open a document first: its next revision is made.'); return; } if (drawn) { setNotice('A drawing gets its next revision on the Drawing tab.'); return; } fileAction('revise'); }, [pageCommand?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (pageCommand?.page !== 'read' || pageCommand.name !== 'print') return; if (doc?.error) { setNotice('This document does not read, so its page cannot be printed: correct it in Code first.'); return; } if (drawn && changed) { setNotice('Save the drawing first: it prints from its PDF, which is made from the saved drawing.'); return; } if (drawn) { runAction('drawing:pdf'); setNotice('A drawing prints from its PDF, which keeps its true size: open the PDF that downloads and print it.'); return; } setView(now => now === 'source' ? 'page' : now); window.setTimeout(() => { if (!printPage()) setNotice('Open a document first: its page is what is printed.'); }, 400); }, [pageCommand?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  const pickValue = useMemo(() => ({ pick, setPick, doc, project }), [pick, doc, project]);
  const flagged = (doc?.issues?.length || 0) + conflicts.length;
  const nowDrawing = useRef(null); nowDrawing.current = { drawing, drawn, makeDrawing, save };
  useEffect(() => {   // the Drawing tab of the ribbon
    const onAction = event => {
      const [, name, tool] = /^drawing:(\w+)(?::(\w+))?$/.exec(event.detail?.action || '') || [], now = nowDrawing.current;
      if (!name || !visibleRef.current) return;
      if (name === 'new' || name === 'piping') { now.makeDrawing(name === 'piping' ? 'piping' : ''); return; }
      if (!now.drawn) { setNotice('Open a drawing first, or make one with New drawing.'); return; }
      if (name === 'save') now.save();
      else if (name === 'render') now.drawing.again();
      else if (name === 'fit') window.dispatchEvent(new Event('mt-drawing-fit'));
      else if (['pdf', 'svg', 'dxf', 'inspection'].includes(name)) now.drawing.download(name);
      else if (['add', 'numbers', 'standard', 'section', 'detail'].includes(name) && !now.drawing.canEdit) setNotice('This revision is released. Make a new revision to change it.');   // every tool that edits the sheet (R2-U17)
      else if (name === 'add' && SHEET_TOOLS.some(([id]) => id === tool)) { setLook('page'); setView(withPage); now.drawing.setTool(tool); }
      else if (name === 'numbers') now.drawing.numbers();
      else if (name === 'standard') now.drawing.standard();
      else if (name === 'sheet' || name === 'section' || name === 'detail') { setSelected(null); now.drawing.setForm(name === 'sheet' ? '' : name); onInspect?.(true); }
    };
    window.addEventListener('mt-action', onAction);
    return () => window.removeEventListener('mt-action', onAction);
  }, [onInspect, setNotice]);
  const adding = useRef(null); adding.current = { doc, draft, selected, drawn, change, shown };
  useEffect(() => {   // an Add button of the ribbon: a line written after the chosen one (addUnit.js), shown in the code with its words to write over chosen
    const onAdd = event => {
      if (!visibleRef.current) return;
      const now = adding.current, what = event.detail?.what;
      if (!now.doc || now.doc.error || !now.draft) { setNotice('Open a document first: the line is written into it.'); return; }
      if (now.drawn) { setNotice('A drawing takes its sizes and notes from the Drawings tab.'); return; }
      const behind = now.shown?.source != null && now.shown.source !== now.draft.text;   // the page is of text from before the last keys typed
      const line = now.selected ? (lineOfAnchor(now.draft.text, now.selected.anchor) || (behind ? -1 : now.selected.locator?.mt_line || 0)) : 0;   // the chosen unit where it is now (DOC-058)
      if (line < 0) { setNotice('The page is still catching up with the code: choose the line again, then Add.'); return; }
      const made = addUnit(now.draft.text, what, line);
      if (made.refused) { setNotice(made.refused); return; }
      if (made.text !== now.draft.text) now.change(old => typed(old, made.text, 0));
      setPage(current => ['read', 'write'].includes(current) ? current : 'read'); setView(withCode);
      window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-code-goto', { detail: { path: now.doc.path, from: made.from, to: made.to } })), 350);
    };
    window.addEventListener('mt-docs-add', onAdd);
    return () => window.removeEventListener('mt-docs-add', onAdd);
  }, [setNotice]);
  const frame = inner => <main className={`workspace documents-workspace${assistant ? ' with-dock' : ''}`}>{ribbon?.(tab)}{inner}{assistant}</main>;
  if (page === 'diagrams') return frame(<DiagramsPage sourcePath={sourcePath} project={project || undefined} setNotice={setNotice} setProblems={setProblems} command={pageCommand} />);   // diagrams of the project (moved from Agentic, 2026-12-08)
  if (page === 'presentations') return frame(<PresentationsPage sourcePath={sourcePath} project={project || undefined} setNotice={setNotice} setProblems={setProblems} />);   // shot lists and their pictures (View > Render > Shots)
  const noDrawing = page === 'drawing' && doc && !drawn && !doc.error, reading = ['read', 'write', 'drawing'].includes(page) && !noDrawing, readable = reading && shown && !shown.error;
  const actions = owns && slots.actions && createPortal(<>
    <ModelHistoryButtons editor={{ canUndo: Boolean(draft?.past.length), canRedo: Boolean(draft?.future.length), undo: () => change(undone), redo: () => change(redone) }} />
    <button type="button" className={`icon-button save-button${changed ? ' is-dirty' : ''}`} title={changed ? 'Save the document (Ctrl+S): there are unsaved changes' : 'Save the document (Ctrl+S)'} aria-label="Save" disabled={saving || !doc} onClick={save}><Save size={16} />{changed && <i className="save-dot" role="img" aria-label="unsaved changes" />}</button></>, slots.actions);
  const code = <Code doc={doc} draft={draft} change={change} error={draftError} save={save} saving={saving} setNotice={setNotice} />;
  const body = <div className="dc-host" ref={setHost}><div className={`documents-workspace-body${list ? ' with-list' : ''}`} style={{ '--dc-list': `${listWidth.size}px` }}>
    {list ? <Collection width={listWidth} projects={projects} project={project} setProject={setProject} documents={documents} family={family} path={path} doc={shown} changed={changedPaths()} onClose={() => setList(false)}
      goTo={unit => { goTo(unit); goToCode(unit); if (narrow) setList(false); }} open={target => { const sheet = documents.find(row => row.path === target)?.profile === 'draw'; open(target, sheet ? 'drawing' : ['library', 'drawing'].includes(page) ? 'read' : page); if (narrow) setList(false); }} filter={filter} setFilter={setFilter} />
      : <button type="button" className="dc-panel-chip" aria-label="Show the document list" title="Show the document list" onClick={() => setList(true)}><i aria-hidden="true" /><strong>{(FAMILIES.find(row => row.id === family) || FAMILIES[0]).label}</strong><span>{documents.filter(row => family === 'all' || familyOf(row) === family).length}</span></button>}
    {isSketch(view) ? <ViewSketch view={view} /> : <div className="dc-main">
      <div className="dc-tools">
        {readable ? <div className="dc-look" role="group" aria-label="How the document is shown">
          <button type="button" aria-pressed={look === 'page'} title={`Clean page, as a person reads it (${PAPERS[paperOf(shown.document.descriptor)]})`} onClick={() => setLook('page')}><FileText size={14} /> Page</button>
          <button type="button" aria-pressed={look === 'tagged'} title="With the anchor, the kind and the review state of every unit" onClick={() => setLook('tagged')}><Hash size={14} /> Tagged</button>
          {look === 'page' && !drawn && <SizesSwitch />}</div> : page === 'library' ? <button type="button" className="button" disabled={!doc} onClick={() => setPage('read')}><FileText size={14} /> Back to the document</button> : <h2>{reading ? '' : PAGES[page].label}{!reading && PAGES[page].info && <> <InfoTip about={PAGES[page].label}>{PAGES[page].info}</InfoTip></>}</h2>}
        <span className="dc-tools-end">
          {flagged > 0 && <button type="button" className="dc-icon dc-flagged" title="What is broken, outdated or disagrees, in Inspect" onClick={() => { setSelected(null); onInspect?.(true); }}><TriangleAlert size={14} /> {flagged} to look at</button>}</span></div>
      {page === 'library' ? <Library project={project} documents={documents} open={open} refresh={refresh} setNotice={setNotice} setProblems={setProblems} command={pageCommand} />
        : page === 'requirements' ? <Requirements doc={doc} project={project} report={report} busy={checking} runCheck={runCheck} setNotice={setNotice} setProblems={setProblems} refresh={refresh} open={open} command={pageCommand} />
          : noDrawing || page === 'drawing' && !doc ? <NoDrawing rows={drawings || []} subject={subject} open={target => open(target, 'drawing')} create={() => makeDrawing()} />
          : <Read setNotice={setNotice} drawing={drawn ? drawing : null} doc={shown} saved={{ hash: doc?.content_hash || '', unsaved: shown !== doc }} selected={selected} select={select} verdicts={verdicts} focus={focus} command={pageCommand} onCite={onCite} look={look} open={open} measuring={{ busy: measuringNow, measure }} exporting={{ open: exportOpen, busy: exportBusy, choose: exportAs, close: () => setExportOpen(false) }} />}
      <button type="button" className="view-rebuild dc-again" title="Read the documents again" aria-label="Read the documents again" onClick={readAgain}><RefreshCw size={12} /></button>
    </div>}
  </div></div>;
  const fileAction = async kind => {   // DOC-011
    if (!doc?.path) return;
    if (changed) { setNotice({ move: 'Save the document first: it is the saved file that is renamed or moved.', delete: 'Save or undo your changes first: it is the saved file that goes to the trash.',
      template: 'Save the document first: the template is a copy of the saved file.', revise: 'Save the document first: the new revision starts from the saved file.' }[kind]); return; }   // said per action (R2-U30)
    const from = doc.path, name = from.split('/').pop();
    let to = '';
    if (kind === 'revise') {   // R2-F07
      const change = window.prompt('What changes in the new revision? (one line for its revision history)', '');
      if (change === null) return;
      try { const made = await api('/api/docs/revise', { method: 'POST', body: JSON.stringify({ path: from, change }) }); await refresh(); open(made.path, 'read'); setNotice(`Made ${made.reference} as a draft. It supersedes ${made.supersedes} once released.`); }
      catch (error) { setProblems([error.message]); }
      return;
    }
    if (kind === 'template') {   // DOC-083
      try { const kept = await api('/api/docs/save-template', { method: 'POST', body: JSON.stringify({ path: from, shared: !/^User Library\//.test(from) }) }); setNotice(`Kept as a template: ${kept.template}. New document offers it.`); }
      catch (error) { setProblems([error.message]); }
      return;
    }
    if (kind === 'move') {
      to = (window.prompt('The new name, or a new place in the same project\'s Documents folder. A name is letters, digits and _, starting with a letter (no spaces or dashes):', from) || '').trim();
      if (!to || to === from) return;
      if (!/\//.test(to)) to = from.replace(/[^/]+$/, /\.mt$/i.test(to) ? to : `${to}.mt`);
      if (!/^[A-Za-z][A-Za-z0-9_]*\.mt$/i.test(to.split('/').pop())) { setProblems([`${to.split('/').pop()} is not a document name: use letters, digits and _, starting with a letter.`]); return; }   // said before it is sent (R2-U31)
    }
    else if (!window.confirm(`Delete ${name}? It goes to the trash: Library > Deleted documents puts it back.`)) return;
    const url = kind === 'move' ? '/api/docs/move' : '/api/docs/delete', send = confirmed => api(url, { method: 'POST', body: JSON.stringify({ path: from, ...(to ? { to } : {}), confirmed }) });
    try {
      let result = await send(false);
      if (result.needs_confirm) {
        const list = result.cited_by.slice(0, 12).map(row => `  ${row.ref || row.path}${row.anchor ? ` ${row.anchor}` : ''}`).join('\n');
        if (!window.confirm(`${result.cited_by.length} place(s) cite this document:\n${list}\n\nA link by its id still finds it; a link by its path must be fixed by hand. Go on?`)) return;
        result = await send(true);
      }
      await refresh(); window.dispatchEvent(new CustomEvent('mt-library-changed'));   // the Library panel lists it again
      if (kind === 'move') { open(result.path); setNotice(`Moved to ${result.path}.`); }
      else { setPath(''); setNotice(`Deleted: ${name} is in ${result.trash}.`); }
    } catch (error) { setProblems([error.message]); }
  };
  const inspect = inspectHost && createPortal(<Inspect doc={shown} fileAction={fileAction} selected={selected} clear={() => setSelected(null)} path={doc?.path} onReview={onReview} verdict={selected ? verdicts[selected.anchor] : null} report={report} links={linkRows} conflicts={conflicts} open={open} project={project}
    checking={checking} runCheck={runCheck} select={select} refresh={refresh} setNotice={setNotice} connect={draft && (name => change(old => typed(old, setAbout(old.text, name))))}
    figureFrom={draft && !drawn ? ((unit, from) => chooseFigure(doc.path, unit.anchor, from)) : null} setProblems={setProblems}
    drawing={drawn && draft ? { drawing, text: draft.text, row: drawings?.find(row => row.source_path === doc.path), openReview, units: shown.units, choose: select, status: doc.document.descriptor.status } : null} />, inspectHost);
  return <PickContext.Provider value={pickValue}>{actions}{inspect}
    {view === 'split' ? <SplitView storageKey="mt-split-ratio-documents" leftLabel="Code" rightLabel="Document" left={code} right={frame(body)} />
      : view === 'source' ? <main className="workspace source-workspace">{code}{assistant}</main> : frame(body)}
  </PickContext.Provider>;
}

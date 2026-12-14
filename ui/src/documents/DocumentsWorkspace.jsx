import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Network, BookOpen, CheckCheck, Images, ClipboardList, FileInput, FilePlus, FileText, Files, Landmark, Link2, ListTree, Mail, MessageSquare, Paperclip, PencilLine, Printer, RefreshCw, Ruler, Save, ScrollText, Search, Send, ShieldCheck, Upload } from 'lucide-react';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import { useActive } from '../Slots.jsx';
import DrawingWorkspace from '../drawing/DrawingWorkspace.jsx';
import DiagramsPage from './DiagramsPage.jsx';
import PresentationsPage from './PresentationsPage.jsx';
import { defaultView, swapView, tableLayout, tableNotes } from './tableLayout.js';
import { CellStructure, PickContext, usePick } from './TableStructure.jsx';
import './documents.css';
import './tableLooks.css';
import { LanguageProvider, LanguageSwitch, useLanguage } from './Languages.jsx';
import { cellParts, lookStyle, rowParts } from './tableLooks.js';

// The Documents workspace: engineering documents (standards, specifications, manuals, reports, email) read and written as MT.
// Layout (L2): an icon rail of kinds, the collection with the open document's outline, the document on ruled script paper,
// and one tabbed column on the right (Unit, Verdicts, Assistant). An imported file keeps its raw form and gets an MT
// translation; every unit says where it came from and whether a person has reviewed it. See docs/architecture/MT_DOCUMENTS.md.
const PAGES = {
  library: { label: 'Library', icon: BookOpen, text: 'Every document of the project and the shared Standards. Import a file, start a specification, or search them all.' },
  read: { label: 'Read', icon: FileText, text: 'The document on its script paper. Choose a line to see where it came from.' },
  write: { label: 'Write', icon: PencilLine, text: 'The document as MT source. It is checked before it is saved, so it can never hold a model body or a broken line.' },
  requirements: { label: 'Requirements', icon: ShieldCheck, text: 'The requirements judged against the model by the harness evaluators, and their place in the project\'s Brief.' },
  drawing: { label: 'Drawing', icon: Ruler, text: 'Drawing sheets of the open model. Drawings become MT documents of their own (profile draw).' },
  diagrams: { label: 'Diagrams', icon: Network, text: 'Mermaid diagrams kept in the project and versioned with it: drawn from the model or the history, or written by you.' },
  presentations: { label: 'Presentations', icon: Images, text: 'Shots of the project (a look and a camera each) and their rendered pictures, ready for slides.' },
};
const PAGE_OF_TAB = { doc_library: 'library', doc_read: 'read', doc_write: 'write', doc_requirements: 'requirements', drawing: 'drawing', doc_presentations: 'presentations', ag_diagrams: 'diagrams' };
const TAB_OF_PAGE = Object.fromEntries(Object.entries(PAGE_OF_TAB).map(([tab, page]) => [page, tab]));
const KINDS = [
  { id: 'all', label: 'All documents', icon: Files, test: () => true, tip: 'Everything in this project, and the shared standards' },
  { id: 'norm', label: 'Specifications and standards', icon: FileText, test: row => row.project && row.profile === 'norm', tip: "This project's own specifications and standards" },
  { id: 'conv', label: 'Correspondence', icon: Mail, test: row => row.profile === 'conv', tip: 'Emails and letters' },
  { id: 'narr', label: 'Reports', icon: ScrollText, test: row => row.profile === 'narr', tip: 'Reports and descriptions' },
  { id: 'proc', label: 'Manuals and procedures', icon: BookOpen, test: row => row.profile === 'proc', tip: 'Manuals and procedures' },
  { id: 'shared', label: 'Shared standards', icon: Landmark, test: row => !row.project, tip: 'Standards kept outside any project, shared by every project' },
  { id: 'review', label: 'Waiting for review', icon: CheckCheck, test: row => row.to_review > 0, tip: 'Documents with units nobody has reviewed yet' },
];
const PROFILE = { norm: 'Specifications and standards', proc: 'Manuals and procedures', narr: 'Reports and descriptions', form: 'Records and forms', conv: 'Correspondence',
  list: 'Lists', worksheet: 'Worksheets', calc: 'Calculations', draw: 'Drawings', model: 'Models', bundle: 'Bundles' };
const ICON_OF_PROFILE = { norm: FileText, conv: Mail, narr: ScrollText, proc: BookOpen };
const VERDICT = { pass: 'Pass', fail: 'Fail', uncertain: 'Uncertain', unknown: 'Unknown', unchecked: 'Not measured', error: 'Cannot compare', waived: 'Waived', not_applicable: 'Does not apply' };
const OPS = { '<=': '≤', '>=': '≥', '<': '<', '>': '>', '==': '=', is_true: 'is true', is_false: 'is false' };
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

function Rail({ documents, kind, setKind, drawer, setDrawer }) {
  return <nav className="dc-rail" aria-label="Kinds of document">
    <button type="button" className={`dc-rail-list ${drawer ? 'active' : ''}`} data-tip="Show the document list" aria-label="Show the document list" aria-expanded={drawer} onClick={() => setDrawer(open => !open)}><ListTree size={17} strokeWidth={1.7} /></button>
    {KINDS.map(item => { const Icon = item.icon, count = documents.filter(item.test).length;
      return <button key={item.id} type="button" className={kind === item.id ? 'active' : ''} data-tip={`${item.label} (${count}): ${item.tip}`} aria-label={item.label} onClick={() => { setKind(item.id); setDrawer(true); }}>
        <Icon size={17} strokeWidth={1.7} />{count > 0 && item.id !== 'all' && <span className={item.id === 'review' ? 'dc-rail-count warn' : 'dc-rail-count'}>{count}</span>}</button>; })}
  </nav>;
}

function Outline({ doc, goTo }) {
  const sections = [];
  const walk = (blocks, depth) => blocks.forEach(unit => { if (['section', 'clause', 'procedure', 'message'].includes(unit.kind)) { sections.push({ unit, depth }); walk(unit.children || [], depth + 1); } });
  walk(doc?.document?.blocks || [], 0);
  if (!sections.length) return null;
  return <section className="dc-outline"><h4><ListTree size={12} /> Outline</h4><ul>{sections.map(({ unit, depth }, index) => { const parts = sectionNumber(unit.title);
    return <li key={index} style={{ paddingLeft: depth * 10 }}><button type="button" onClick={() => goTo(unit)}><span className="dc-outline-no">{parts ? parts[1] : unit.kind === 'message' ? '✉' : '§'}</span>{parts ? parts[2] : (unit.title || unit.anchor)}</button></li>; })}</ul></section>;
}

function Collection({ projects, project, setProject, documents, kind, path, open, filter, setFilter, doc, goTo }) {
  const test = (KINDS.find(item => item.id === kind) || KINDS[0]).test;
  const shown = documents.filter(test).filter(row => !filter || `${row.title} ${row.id} ${row.name}`.toLowerCase().includes(filter.toLowerCase()));
  const own = shown.filter(row => row.project), shared = shown.filter(row => !row.project);
  const groups = Object.entries(own.reduce((all, row) => { (all[row.profile || 'unknown'] ||= []).push(row); return all; }, {}));
  const item = row => { const Icon = row.project ? (ICON_OF_PROFILE[row.profile] || FileText) : Landmark;
    return <li key={row.path}><button type="button" className={row.path === path ? 'active' : ''} onClick={() => open(row.path)} title={row.path}>
      <Icon size={14} strokeWidth={1.7} className="dc-item-icon" />
      <span className="dc-item-text"><span className="dc-item-title">{row.title || row.name}</span>
        <span className="dc-item-meta">{row.error ? <em className="dc-bad">does not read</em> : <>{row.reference}{row.status ? ` · ${row.status}` : ''}</>}</span></span>
      {row.to_review > 0 && <span className="dc-count" title="Units nobody has reviewed yet">{row.to_review}</span>}</button></li>; };
  return <aside className="dc-collection">
    <select className="dc-project" value={project} onChange={event => setProject(event.target.value)} aria-label="Project">
      {!project && <option value="">Choose a project…</option>}
      {projects.map(name => <option key={name} value={name}>{name}</option>)}
    </select>
    <input className="dc-filter" placeholder="Filter documents" value={filter} onChange={event => setFilter(event.target.value)} />
    <div className="dc-collection-list">
      {groups.map(([profile, rows]) => <section key={profile}><h4>{PROFILE[profile] || profile}</h4><ul>{rows.map(item)}</ul></section>)}
      {(kind === 'all' || kind === 'shared') && <section><h4>Shared standards</h4>{shared.length ? <ul>{shared.map(item)}</ul> : <p className="dc-muted">None yet.</p>}</section>}
      {kind !== 'all' && kind !== 'shared' && shared.length > 0 && <section><h4>Shared standards</h4><ul>{shared.map(item)}</ul></section>}
      {own.length === 0 && shared.length === 0 && <section><h4>{(KINDS.find(item => item.id === kind) || KINDS[0]).label}</h4><p className="dc-muted">Nothing here yet. Import a file or start a specification in Library.</p></section>}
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
    <p className="dc-muted">Required by documents you hold, and not in the library{project ? '' : ' (choose a project to include its documents)'}. Import them, or a revision you hold may be the wrong one.</p>
    <ul className="dc-issues">{rows.map(row => <li key={row.ref} className={row.state === 'missing' ? 'error' : 'warning'}><b>{row.ref}</b> {row.state === 'missing' ? 'is not held' : `is held only as revision ${row.held_revisions.join(', ')}`}
      <span className="dc-dim"> · needed by {row.needed_by.join(', ')}</span></li>)}</ul></section>;
}

// What one document requires, directly and through what it requires.
function Requires({ doc, project, open }) {
  const [closure, setClosure] = useState(null);
  useEffect(() => {
    let live = true;   // only the reply for the document now open may land
    setClosure(null);
    if (doc?.path) api(`/api/docs/closure?path=${encodeURIComponent(doc.path)}${project ? `&project=${encodeURIComponent(project)}` : ''}`).then(found => { if (live) setClosure(found.closure); }).catch(() => { if (live) setClosure(null); });
    return () => { live = false; };
  }, [doc?.path, project]);
  if (!closure || !closure.required.length) return null;
  const say = { held: 'held', superseded: 'a newer revision exists', wrong_revision: 'held in another revision', missing: 'not held' };
  return <><h4>Requires ({closure.required.length}) {closure.complete ? '' : '· incomplete'}</h4>
    <ul className="dc-issues">{closure.required.map(row => <li key={row.as_written} className={row.state === 'held' ? '' : row.state === 'missing' || row.state === 'wrong_revision' ? 'error' : 'warning'}>
      <b>{row.as_written}</b> {say[row.state]}{row.level > 1 ? ` · through ${row.required_by.join(', ')}` : ''}{row.revisions?.length ? ` (${row.revisions.join(', ')})` : ''}</li>)}</ul>
    {closure.cycles.length > 0 && <p className="dc-bad">{closure.cycles[0]}</p>}</>;
}

function Library({ project, documents, open, refresh, setNotice, setProblems, command }) {
  const [query, setQuery] = useState(''), [results, setResults] = useState(null), [shared, setShared] = useState(false), [origin, setOrigin] = useState('external');
  const [name, setName] = useState(''), [busy, setBusy] = useState(false);
  const fileInput = useRef(null), searchInput = useRef(null);
  const find = useCallback(async text => {
    if (!text.trim()) { setResults(null); return; }
    try { setResults((await api(`/api/docs/search?${new URLSearchParams({ q: text, project })}`)).results); } catch (error) { setProblems([error.message]); }
  }, [project, setProblems]);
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
    } catch (error) { setProblems([error.message]); } finally { setBusy(false); }
  };
  const create = async event => {
    event?.preventDefault();
    if (!name.trim()) return;
    try {
      const result = await api('/api/docs/new', { method: 'POST', body: JSON.stringify({ project, name: name.trim() }) });
      setName(''); await refresh(); open(result.path, 'write'); setNotice(`Started ${result.path}.`);
    } catch (error) { setProblems([error.message]); }
  };
  useEffect(() => {
    if (!command?.at) return;
    if (command.name === 'import') fileInput.current?.click();
    else if (command.name === 'search') searchInput.current?.focus();
    else if (command.name === 'new') document.querySelector('.dc-new input')?.focus();
    else if (command.name === 'refresh') refresh();
  }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <div className="dc-pane">
    <form className="dc-search" onSubmit={event => { event.preventDefault(); find(query); }}>
      <Search size={14} /><input ref={searchInput} placeholder="Search every document: mass, clearance hole, R-3.1…" value={query} onChange={event => setQuery(event.target.value)} />
      <button type="submit" className="button">Search</button></form>
    {results && <section className="dc-card"><h3>{results.length} result{results.length === 1 ? '' : 's'}</h3>
      {results.length === 0 ? <p className="dc-muted">Nothing matches every word.</p> : <ul className="dc-results">{results.map((row, index) =>
        <li key={index}><button type="button" onClick={() => open(row.path, 'read', row.anchor)}>
          <span className="dc-anchor">{row.anchor}</span> <span className="dc-kind">{row.kind}</span> <span className="dc-muted">{row.document} · line {row.line}{row.review ? ` · ${row.review}` : ''}{row.applies === false ? ' · does not apply to this model' : row.applies === null ? ' · applies depending on the model' : ''}</span>
          <span className="dc-snippet">{row.snippet}</span></button></li>)}</ul>}</section>}
    <div className="dc-two">
      <section className="dc-card"><h3><FileInput size={14} /> Import a file</h3>
        <p className="dc-muted">Markdown, text and email are translated. Any other file (a PDF, a spreadsheet, a datasheet) is stored with a record of it, and you cite the places you use. Mail messages of one thread go into one document. Sentences that say shall, must or should, and what someone accepts, become proposals with no check, until a person decides what they mean.</p>
        <div className="dc-bar">
          <label className="dc-field">Into <select value={shared ? 'shared' : 'project'} onChange={event => setShared(event.target.value === 'shared')}>
            <option value="project" disabled={!project}>{project || 'the project'}</option><option value="shared">Shared standards</option></select></label>
          <label className="dc-field">From <select value={origin} onChange={event => setOrigin(event.target.value)}>
            {['external', 'customer', 'supplier', 'internal'].map(value => <option key={value} value={value}>{value}</option>)}</select></label>
          <button type="button" className="button" disabled={busy || (!project && !shared)} onClick={() => fileInput.current?.click()}><Upload size={14} /> {busy ? 'Importing…' : 'Choose file'}</button>
          <input ref={fileInput} type="file" multiple hidden onChange={importFile} />
        </div></section>
      <section className="dc-card"><h3><FilePlus size={14} /> New specification</h3>
        <p className="dc-muted">A draft specification of {project || 'the project'}, about its model, in {project ? `User Library/${project}/Documents` : 'the project'}.</p>
        <form className="dc-bar dc-new" onSubmit={create}><input placeholder="WingSpec" value={name} onChange={event => setName(event.target.value)} />
          <button type="submit" className="button" disabled={!project || !name.trim()}>Create</button></form></section>
    </div>
    <Wanted project={project} documents={documents} />
    <section className="dc-card"><h3>Register</h3>
      <table className="dc-table"><thead><tr><th>Document</th><th>Id @ revision</th><th>Kind</th><th>Status</th><th>From</th><th>Level</th><th>Requirements</th><th>To review</th></tr></thead>
        <tbody>{documents.map(row => <tr key={row.path} onClick={() => open(row.path, 'read')}>
          <td>{row.title || row.name}{row.error && <div className="dc-bad">{row.error}</div>}</td><td>{row.reference}</td><td>{row.genre || row.profile}</td>
          <td>{row.status}</td><td>{row.origin}</td><td title={row.mode === 'link' ? `Kept in ${row.system || 'its own system'}: ${row.uri || ''}` : undefined}>{row.level_name}{row.mode === 'link' ? ' (link)' : ''}</td><td>{row.requirements || ''}</td><td>{row.to_review || ''}</td></tr>)}</tbody></table>
      {documents.length === 0 && <p className="dc-muted">No documents yet.</p>}</section>
  </div>;
}

// ----- the script paper -----

function Text({ unit }) {
  const lang = useLanguage();
  const values = unit.values || [];
  if (!values.length) return <>{lang.node(unit.text)}</>;
  const parts = lang.main(unit.text).split(/(\{[^{}]+\})/);
  let index = 0;
  return <>{parts.map((part, key) => {
    if (!/^\{[^{}]+\}$/.test(part)) return <React.Fragment key={key}>{part}</React.Fragment>;
    const value = values[index++] || {};
    return <span key={key} className={`dc-val ${value.resolved ? '' : 'unresolved'}`} title={value.resolved ? `${value.expression} = ${value.text}\nfrom ${value.source}\nmodel revision ${value.revision}` : value.note}>{value.text}</span>;
  })}</>;
}

// a label of the page header (title, summary) in the chosen language
function Titled({ text }) { return <>{useLanguage().node(text)}</>; }

const reviewClass = state => state === 'extracted' ? 'ext' : state === 'reviewed' || state === 'trusted' ? 'rev' : state === 'rejected' ? 'rej' : '';

function Line({ unit, gutter, selected, select, children, className = '', dot }) {
  const pick = event => { event.stopPropagation(); select(unit); };
  return <div className={`dc-u ${unit.kind} ${reviewClass(unit.review)} ${sameUnit(selected, unit) ? 'selected' : ''} ${className}`} data-anchor={unit.anchor} data-line={unit.locator?.mt_line} onClick={pick}
    title={unit.review ? `${unit.review}${unit.confidence < 1 ? `, confidence ${unit.confidence}` : ''}` : undefined}>
    <span className="dc-gutter">{gutter}{dot && <i className={`dc-dot ${dot.verdict}`} title={`${VERDICT[dot.verdict] || dot.verdict}${dot.note ? `: ${dot.note}` : ''}`} />}</span>
    <div className="dc-line">{children}</div></div>;
}

// What a unit holds under, written after its title: `when Plate.span > 0.2 m`, and `default` for a unit that holds only where nothing is stated.
function When({ unit }) {
  if (!unit.applies?.length && !unit.default) return null;
  return <span className="dc-when">{unit.default ? ' · default' : ''}{unit.applies?.length ? ` · when ${unit.applies.map(row => row.text).join(' and ')}` : ''}</span>;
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
    {unit.columns?.length > 0 && tableLayout(unit) && <MergedTable unit={unit} select={select} />}
    {unit.columns?.length > 0 && !tableLayout(unit) && <div className={`dc-tbl-body${unit.look_resolved ? ` ${lookStyle(unit.look_resolved).className}` : ''}`} style={lookStyle(unit.look_resolved)?.style} onClick={() => select(unit)}><table><thead><tr>{unit.columns.map((column, index) => <th key={index} className="dc-h-column lk-bottom">{lang.node(column)}</th>)}</tr></thead>
      <tbody>{(unit.rows || []).map((row, index) => <tr key={index} className={`${reviewClass(row.review)}${index % 2 ? ' lk-rodd' : ''}`} title={row.applies?.length ? `when ${row.applies.map(item => item.text).join(' and ')}` : undefined}>{row.cells.map((cell, key) => <td key={key} onClick={event => { event.stopPropagation(); picks.setPick({ anchor: unit.anchor, row: index, column: key }); select(unit); }} className={[cell.quantity || cell.value ? 'num' : '', picks.pick && picks.pick.anchor === unit.anchor && picks.pick.row === index && picks.pick.column === key ? 'dc-picked' : ''].join(' ').trim()}>
        {cell.value ? <span className={`dc-val ${cell.value.resolved ? '' : 'unresolved'}`} title={cell.value.resolved ? `from ${cell.value.source}` : cell.value.note}>{cell.value.text}</span>
          : cell.quantity ? `${number(cell.quantity.value)} ${cell.quantity.unit}` : lang.node(cell.text)}{key === row.cells.length - 1 && (row.marks || []).map(marker => <sup key={marker} className="dc-mark" title={unit.read?.marks?.[marker]?.text}>{marker}</sup>)}</td>)}</tr>)}</tbody></table>
      {tableNotes(unit).length > 0 && <div className="dc-tbl-notes">{tableNotes(unit).map((note, index) => <span key={index} className={`dc-note-${note.kind}`}>{note.kind === 'mark' ? <sup className="dc-mark">{note.label}</sup> : <b>{note.label}</b>} {note.plain ? <>{lang.node(note.plain)}{note.on ? ` (${lang.main(note.on)})` : ''}</> : lang.node(note.text)}</span>)}</div>}</div>}</div>;
  if (unit.kind === 'figure') return <><Line unit={unit} gutter={native} selected={selected} select={select} className="dc-cap">{unit.title}</Line><div className="dc-fig">{unit.from || 'figure'}</div></>;
  if (unit.kind === 'decision') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">decision, {unit.state}</span> {unit.text}{unit.limit && <> <span className="dc-expr">{OPS[unit.limit.op]} {number(unit.limit.value)} {unit.limit.unit}</span></>}</Line>;
  if (unit.kind === 'attachment') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><Paperclip size={12} /> {unit.text}<span className="dc-dim"> · {unit.attachment?.type}{unit.attachment?.bytes ? `, ${Math.max(1, Math.round(unit.attachment.bytes / 1024))} KB` : ''} · stored</span></Line>;
  if (unit.kind === 'statement') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">{unit.statementType}</span> {unit.text}</Line>;
  if (unit.kind === 'parameter_value') return <Line unit={unit} gutter={unit.anchor} selected={selected} select={select}><span className="dc-tag">{unit.role}</span> {unit.title}: <span className="dc-expr">{unit.expression}</span>{unit.from && <span className="dc-dim"> · from {unit.from}</span>}</Line>;
  if (unit.kind === 'procedure_step') return <Line unit={unit} gutter={`${unit.anchor}.`} selected={selected} select={select}><Text unit={unit} /></Line>;
  return <Line unit={unit} gutter={['note', 'caution', 'warning'].includes(unit.kind) ? unit.kind : ''} selected={selected} select={select} className={unit.kind}><Text unit={unit} /></Line>;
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
        <div className="dc-muted">Read the page, then type the line as it is printed. The unit gets the page as its place. The file is not read by the program, so the unit is not machine-checked.</div>
        <label>Page <input type="number" min="1" value={page} onChange={event => setPage(event.target.value)} aria-label="Page number" /></label>
        <label>As <select value={kind} onChange={event => setKind(event.target.value)} aria-label="Kind of unit"><option value="paragraph">paragraph</option><option value="note">note</option><option value="caution">caution</option><option value="warning">warning</option></select></label>
        <textarea rows={3} value={quote} onChange={event => setQuote(event.target.value)} placeholder="The line as the page prints it" aria-label="The line as the page prints it" />
        <button type="submit" disabled={busy || !quote.trim()}>Cite this place</button>
      </form>
    </div>}
  </div>;
}

function Read({ doc, selected, select, verdicts, focus, command, onCite }) {
  const scroller = useRef(null);
  const scrollTo = anchor => window.setTimeout(() => scroller.current?.querySelector(`[data-anchor="${CSS.escape(anchor)}"]`)?.scrollIntoView({ block: 'center', behavior: 'smooth' }), 40);
  useEffect(() => { if (focus?.anchor) scrollTo(focus.anchor); }, [focus?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (command?.name !== 'next' || !doc) return;
    const next = doc.units.find(row => row.review === 'extracted' && (!selected || row.locator.mt_line > selected.locator.mt_line)) || doc.units.find(row => row.review === 'extracted');
    if (next) { select(next); scrollTo(next.anchor); }
  }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!doc) return <div className="dc-pane"><p className="dc-muted">Choose a document on the left.</p></div>;
  if (doc.error) return <div className="dc-pane"><p className="dc-bad">{doc.error}</p><p className="dc-muted">Open it in Write to correct it.</p></div>;
  const d = doc.document.descriptor;
  return <LanguageProvider block={doc.document.languages} path={doc.path}><div className="dc-scroll" ref={scroller}>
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
    <table><thead>{layout.head.map((row, index) => <tr key={index}>{row.map((head, key) => <th key={key} colSpan={head.colSpan} rowSpan={head.rowSpan} title={head.title} className={`dc-h-${head.kind} ${cellParts(head)}`}>{lang.node(head.text)}</th>)}</tr>)}</thead>
      <tbody>{layout.body.map((row, index) => <tr key={index} className={rowParts(row)}>{row.map((cell, key) => cell.kind === 'label'
        ? <th key={key} rowSpan={cell.rowSpan} title={cell.title} className={`dc-h-label ${cellParts(cell)}`}>{lang.node(cell.text)}</th>
        : <td key={key} colSpan={cell.colSpan} onClick={cell.row != null ? event => { event.stopPropagation(); setPick({ anchor: unit.anchor, row: cell.row, column: cell.column }); select(unit); } : undefined} title={[cell.title, cell.means && `means ${cell.means}`, ...(cell.marks || []).map(mark => `${mark.marker}: ${mark.text}`), cell.when?.length && `when ${cell.when.join(' and ')}`].filter(Boolean).join(' · ') || undefined}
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
  return <div className="dc-pack"><h4>Use in the geometry</h4>
    <p className="dc-muted">Compile the reviewed rows into a spec pack. Rows nobody has reviewed keep the built-in numbers.</p>
    <div className="dc-bar"><button type="button" className="button" onClick={() => run('/api/docs/compile-pack', { ref: `${doc.reference}#${unit.anchor}`, project }, done => `${done.entries} rows written to ${done.path}${done.skipped?.length ? `; ${done.skipped.length} unreviewed rows keep the built-in values` : ''}.`)}>Compile reviewed rows</button></div>
    <div className="dc-bar"><input placeholder="Signed off by" value={by} onChange={event => setBy(event.target.value)} />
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
  return <div className="dc-applies"><h4>Applies when</h4>
    <p className={`dc-summary ${report.applies === true ? 'pass' : report.applies === false ? 'fail' : 'unknown'}`}>This unit {state}.</p>
    <ul className="dc-receipts">{report.conditions.map((condition, index) => <li key={index}>
      <span className={`dc-verdict ${condition.applies === true ? 'pass' : condition.applies === false ? 'fail' : 'unknown'}`}>{condition.applies === true ? 'holds' : condition.applies === false ? 'does not hold' : 'open'}</span> {condition.text}
      {condition.inherited && <span className="dc-muted"> (from section {condition.owner})</span>}
      {condition.value !== undefined && <span className="dc-muted"> = {String(condition.value)}</span>}
      {condition.needs && <div className="dc-muted">Needs {condition.needs}</div>}
      {condition.kind === 'text' && !condition.inherited && <div className="dc-bar">{['yes', 'no'].map(answer => <button key={answer} type="button" className="button" onClick={() => say(condition, (unit.applies || []).findIndex(row => row.text === condition.text) + 1, answer)}>{answer}</button>)}
        {condition.answered_by && <span className="dc-muted">answered by {condition.answered_by}</span>}</div>}
    </li>)}</ul></div>;
}

function UnitPanel({ unit, path, onReview, verdict, doc, project, refresh, setNotice }) {
  if (!unit) return <p className="dc-muted dc-pad">Choose a line on the paper to see where it came from.</p>;
  const citedByHand = !!doc?.native && !doc.native.missing && unit.locator?.page != null && !unit.review && !/\.(docx|xlsx|csv|html?)$/i.test(doc.native.file);   // a place cited by hand in a file the program cannot search (a PDF)
  const rows = [['Anchor', unit.native_anchor ? unit.anchor : `${unit.anchor} (given by MT Studio)`], ['Kind', unit.kind], ['Statement', unit.statementType], ['Modality', unit.modality],
    ['Section', (unit.path || []).join(' / ')], ['In the MT file', `line ${unit.locator?.mt_line}`],
    ['In the raw file', Object.entries(unit.locator || {}).filter(([key]) => key !== 'mt_line').map(([key, value]) => `${key} ${value}`).join(', ')],
    ...(citedByHand ? [['Confidence', 'typed by a person from the file'], ['Review', 'not machine-checked: the stored file is not read by the program']]
      : [['Confidence', unit.confidence < 1 ? unit.confidence : 'written in MT'], ['Review', unit.review || (unit.confidence < 1 ? '' : 'not needed: written, not extracted')]])];
  return <div className="dc-unitpanel">
    <dl>{rows.filter(([, value]) => value !== undefined && value !== '' && value !== null).map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{String(value)}</dd></React.Fragment>)}</dl>
    {unit.check && <><h4>Check</h4><dl><dt>Quantity</dt><dd>{unit.check.quantity}</dd><dt>Limit</dt><dd>{OPS[unit.check.op]} {number(unit.check.limit)} {unit.check.unit}</dd>
      <dt>Measured by</dt><dd>{unit.check.evaluator.evaluator}{unit.check.evaluator.args?.name ? ` (${unit.check.evaluator.args.name})` : ''}</dd>
      {verdict && <><dt>Verdict</dt><dd><span className={`dc-verdict ${verdict.verdict}`}>{VERDICT[verdict.verdict] || verdict.verdict}</span>{verdict.value !== null && verdict.value !== undefined ? ` ${number(verdict.value)} ${verdict.unit || ''}` : ''}</dd></>}</dl></>}
    {(unit.values || []).length > 0 && <><h4>Values</h4><ul className="dc-receipts">{unit.values.map((value, index) => <li key={index}><code>{value.expression}</code> = {value.text}
      <div className="dc-muted">{value.resolved ? `${value.kind}, ${value.source}, model revision ${value.revision}` : value.note}</div></li>)}</ul></>}
    {doc && <Applies unit={unit} doc={doc} project={project} />}
    {doc && unit.kind === 'table' && <TablePack unit={unit} doc={doc} project={project} setNotice={setNotice} refresh={refresh} />}
    {unit.kind === 'table' && unit.rows?.length > 0 && doc && <CellStructure unit={unit} doc={doc} project={project} />}
    {unit.kind === 'table' && unit.rows?.length > 0 && doc && <TableLookup unit={unit} doc={doc} project={project} refresh={refresh} setNotice={setNotice} />}
    {unit.review && <div className="dc-bar"><span className="dc-muted">Mark as</span>{['reviewed', 'trusted', 'rejected'].map(state =>
      <button key={state} type="button" className={`button ${unit.review === state ? 'active' : ''}`} onClick={() => onReview(path, unit.locator.mt_line, state)}>{state}</button>)}</div>}
    {unit.kind === 'table' && !unit.review && (unit.rows || []).some(row => row.review === 'extracted') && <div className="dc-bar"><span className="dc-muted">{unit.rows.filter(row => row.review === 'extracted').length} rows wait. Mark them all</span>{['reviewed', 'trusted', 'rejected'].map(state =>
      <button key={state} type="button" className="button" onClick={() => onReview(path, null, state, unit.anchor)}>{state}</button>)}</div>}
  </div>;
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
      return <li key={unit.anchor}><button type="button" onClick={() => select(unit, true)}><i className={`dc-dot ${verdict?.verdict || 'none'}`} /><span className="dc-anchor">{unit.anchor}</span>
        <span className="dc-v-title">{unit.title}</span><span className="dc-v-value">{verdict ? (verdict.value !== null && verdict.value !== undefined ? `${number(verdict.value)} ${verdict.unit || ''}` : VERDICT[verdict.verdict]) : ''}</span></button></li>; })}</ul>
  </div>;
}

function LinkRow({ row, side, open }) {
  const end = row[side];
  const target = end.path && end.type !== 'model' && end.type !== 'element' && end.type !== 'file';
  const text = end.title && end.title !== end.ref ? `${end.ref}: ${end.title}` : end.ref;
  return <li className={row.status}><button type="button" disabled={!target} onClick={() => target && open(end.path, 'read', end.anchor)} title={row.note || row.via}>
    <span className="dc-link-kind">{row.kind}</span><span className="dc-link-text">{text}</span>
    {row.status !== 'resolved' && row.status !== 'mentioned' && <span className={`dc-link-status ${row.status}`}>{row.status}</span>}</button></li>;
}

function LinksPanel({ doc, selected, links, conflicts, open, project }) {
  if (!doc || doc.error) return <p className="dc-muted dc-pad">Choose a document.</p>;
  const issues = doc.issues || [];
  return <div className="dc-links">
    <Requires doc={doc} project={project} open={open} />
    <h4>Issues {issues.length ? `(${issues.length})` : ''}</h4>
    {issues.length === 0 ? <p className="dc-muted">Nothing is broken or outdated.</p> : <ul className="dc-issues">{issues.map((row, index) => <li key={index} className={row.level}><b>{row.kind}</b> {row.message}{row.line ? <span className="dc-dim"> (line {row.line})</span> : null}</li>)}</ul>}
    <h4>Statements that disagree {conflicts?.length ? `(${conflicts.length})` : ''}</h4>
    {!conflicts?.length ? <p className="dc-muted">No other document states a different limit for the same quantity.</p>
      : <ul className="dc-issues">{conflicts.map((row, index) => <li key={index} className={row.kind === 'conflict' ? 'error' : 'warning'}><b>{row.possible ? 'possible ' : ''}{row.kind}</b> {row.message}
        <div className="dc-link-open"><button type="button" className="button" onClick={() => open(row.a.path, 'read', row.a.anchor)}>{row.a.anchor}</button><button type="button" className="button" onClick={() => open(row.b.path, 'read', row.b.anchor)}>{row.b.anchor}</button></div></li>)}</ul>}
    <h4>{selected ? `${selected.anchor} points at` : 'This document points at'}</h4>
    {links?.outgoing?.length ? <ul className="dc-linklist">{links.outgoing.map((row, index) => <LinkRow key={index} row={row} side="to" open={open} />)}</ul> : <p className="dc-muted">Nothing.</p>}
    <h4>{selected ? `Points at ${selected.anchor}` : 'Points at this document'}</h4>
    {links?.backlinks?.length ? <ul className="dc-linklist">{links.backlinks.map((row, index) => <LinkRow key={index} row={row} side="from" open={open} />)}</ul> : <p className="dc-muted">Nothing.</p>}
  </div>;
}

function Write({ doc, save, command }) {
  const [text, setText] = useState(doc?.source || ''), [error, setError] = useState('');
  useEffect(() => { setText(doc?.source || ''); setError(''); }, [doc?.path, doc?.content_hash]);   // eslint-disable-line react-hooks/exhaustive-deps
  const run = async () => { try { setError(''); await save(text); } catch (failure) { setError(failure.message); } };
  useEffect(() => { if (command?.name === 'save') run(); }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!doc) return <div className="dc-pane"><p className="dc-muted">Choose a document on the left, or start one in Library.</p></div>;
  const changed = text !== doc.source;
  return <div className="dc-pane dc-write">
    <div className="dc-bar"><b>{doc.path}</b><button type="button" className="button" disabled={!changed} onClick={run}><Save size={14} /> Save</button>
      {changed && <span className="dc-muted">Not saved</span>}{error && <span className="dc-bad">{error}</span>}</div>
    <textarea spellCheck={false} value={text} onChange={event => setText(event.target.value)} onKeyDown={event => { if ((event.ctrlKey || event.metaKey) && event.key === 's') { event.preventDefault(); run(); } }} />
  </div>;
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
  useEffect(() => { if (!doc || !command?.at) return; if (command.name === 'check') runCheck(); else if (command.name === 'to-brief') toBrief(); else if (command.name === 'publish') publish(); }, [command?.at]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!doc || doc.error) return <div className="dc-pane"><p className="dc-muted">Choose a document on the left.</p></div>;
  const units = doc.units.filter(row => row.kind === 'requirement');
  const verdictOf = anchor => report?.verdicts?.find(row => row.anchor === anchor);
  return <div className="dc-pane">
    <div className="dc-bar">
      <button type="button" className="button" disabled={busy || !!working} onClick={runCheck}><ShieldCheck size={14} /> {busy ? 'Checking…' : 'Check against the model'}</button>
      <button type="button" className="button" disabled={!!working || !project || !doc.summary_row?.project} onClick={toBrief}><Upload size={14} /> Import to Brief</button>
      <button type="button" className="button" disabled={!!working || doc.document.descriptor.profile !== 'norm' || !doc.summary_row?.project} onClick={publish}><Send size={14} /> Publish revision</button>
      <button type="button" className="button" onClick={() => runAction('agentic:brief')}><ClipboardList size={14} /> Open Brief</button>
    </div>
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
    <p className="dc-muted">Verdicts come from the same harness evaluators as the Brief. Checking does not change the Brief; Import to Brief does, and only a person can agree to a requirement there.</p>
  </div>;
}

export default function DocumentsWorkspace({ sourcePath, setNotice: notify, setProblems: problems, assistant }) {
  const callbacks = useRef({ notify, problems });
  callbacks.current = { notify, problems };
  const setNotice = useCallback(text => callbacks.current.notify?.(text), []), setProblems = useCallback(list => callbacks.current.problems?.(list), []);
  const visible = useActive(), visibleRef = useRef(visible);
  visibleRef.current = visible;
  const [page, setPage] = useState(() => { const saved = recall('mt-docs.page', 'library'); return PAGES[saved] ? saved : 'library'; });
  const [side, setSide] = useState(() => recall('mt-docs.side', 'unit'));
  const [kind, setKind] = useState(() => recall('mt-docs.kind', 'all'));
  const [projects, setProjects] = useState([]), [project, setProject] = useState(projectOf(sourcePath));
  const [documents, setDocuments] = useState([]), [filter, setFilter] = useState('');
  const [path, setPath] = useState(() => recall('mt-docs.path', '')), [doc, setDoc] = useState(null), [focus, setFocus] = useState(null);
  const [selected, setSelected] = useState(null), [report, setReport] = useState(null), [checking, setChecking] = useState(false);
  const [pick, setPick] = useState(null);   // the cell of a table a person clicked: the Unit panel and the node view read it
  const [linkRows, setLinkRows] = useState(null), [conflicts, setConflicts] = useState([]);
  const [drawer, setDrawer] = useState(false);   // on a narrow window the document list is a drawer over the page
  const [command, setCommand] = useState({ page: '', name: '', at: 0 });
  useEffect(() => { remember('mt-docs.page', page); setCommand(current => current.page === page ? current : { page: '', name: '', at: 0 }); }, [page]);   // a command belongs to the page it was sent to
  useEffect(() => { remember('mt-docs.side', side); }, [side]);
  useEffect(() => { remember('mt-docs.kind', kind); }, [kind]);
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
    try { const found = await api(`/api/docs/read?${new URLSearchParams({ path: target })}`); if (mine === opened.current) setDoc(found); } catch (error) { if (mine === opened.current) { setDoc(null); setProblems([error.message]); } }
  }, [setProblems]);
  useEffect(() => { load(path); remember('mt-docs.path', path); setSelected(null); setReport(null); }, [path, load]);
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-docs-open', { detail: { reference: doc?.reference || '' } })); }, [doc?.reference]);   // the chat is told which document is open
  useEffect(() => { if (selected && doc) setSelected(doc.units.find(row => sameUnit(row, selected)) || null); }, [doc]);   // eslint-disable-line react-hooks/exhaustive-deps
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
  const open = useCallback((target, nextPage, anchor) => { setPath(target); if (nextPage) setPage(nextPage); setFocus(anchor ? { anchor, at: Date.now() } : null); }, []);
  useEffect(() => {   // a document made elsewhere (File > New MT file > Document) is shown here; a Documents workspace not mounted yet reads it from mt-docs.path
    const show = event => { const target = event.detail?.path; if (!target) return; const owner = projectOf(target); if (owner) setProject(owner); refresh(); open(target, event.detail.page || 'write'); };
    window.addEventListener('mt-docs-show', show);
    return () => window.removeEventListener('mt-docs-show', show);
  }, [open, refresh]);
  const select = useCallback((unit, scroll) => { setSelected(unit); setSide('unit'); if (scroll) { setPage('read'); setFocus({ anchor: unit.anchor, at: Date.now() }); } }, []);
  const goTo = useCallback(unit => { setPage('read'); setFocus({ anchor: unit.anchor, at: Date.now() }); }, []);
  const runCheck = useCallback(async () => {
    if (!doc?.path) return;
    setChecking(true);
    try { setReport(await api('/api/docs/check', { method: 'POST', body: JSON.stringify({ path: doc.path }) })); } catch (error) { setProblems([error.message]); } finally { setChecking(false); }
  }, [doc?.path, setProblems]);
  const onCite = async payload => {   // cite a place in the stored file: the document comes back with the new unit
    try { setDoc(await api('/api/docs/cite-file', { method: 'POST', body: JSON.stringify(payload) })); refresh(); setNotice('Cited: the unit is in the document with its page.'); return true; } catch (error) { setProblems([error.message]); return false; }
  };
  const onReview = async (target, line, state, anchor) => {   // with an anchor: a whole table, every row that waits; either way the review is recorded in the project's ledger
    try { setDoc(await api('/api/docs/review', { method: 'POST', body: JSON.stringify({ path: target, line, state, anchor, project }) })); refresh(); } catch (error) { setProblems([error.message]); }
  };
  const save = async source => {
    const result = await api('/api/docs/save', { method: 'POST', body: JSON.stringify({ path: doc.path, source, content_hash: doc.content_hash }) });
    setDoc(result); refresh(); setNotice(`Saved ${doc.path}.`);
  };
  useEffect(() => {
    const onCommand = event => {
      if (!visibleRef.current) return;
      const { page: target, command: name, at } = event.detail || {};
      if (!PAGES[target]) return;
      setPage(target);
      if (name) setCommand({ page: target, name, at: at || Date.now() });
    };
    const onTab = event => { if (!visibleRef.current) return; const target = PAGE_OF_TAB[event.detail?.tab]; if (target) setPage(target); };
    window.addEventListener('mt-docs', onCommand); window.addEventListener('mt-ribbon-tab', onTab);
    return () => { window.removeEventListener('mt-docs', onCommand); window.removeEventListener('mt-ribbon-tab', onTab); };
  }, []);
  useEffect(() => {
    if (!visible) return undefined;
    const timer = window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab: TAB_OF_PAGE[page] } })), 0);
    return () => window.clearTimeout(timer);
  }, [page, visible]);
  const verdicts = useMemo(() => Object.fromEntries((report?.verdicts || []).map(row => [row.anchor, row])), [report]);
  const pageCommand = command.page === page ? command : null;
  const active = PAGES[page], Icon = active.icon;
  const pickValue = useMemo(() => ({ pick, setPick, doc, project }), [pick, doc, project]);
  const flagged = (doc?.issues?.length || 0) + conflicts.length;
  const sideTabs = [['unit', 'Unit', FileText], ['verdicts', 'Verdicts', ShieldCheck], ['links', flagged ? `Links (${flagged})` : 'Links', Link2], ...(assistant ? [['assistant', 'Assistant', MessageSquare]] : [])];
  const sideTab = sideTabs.some(([id]) => id === side) ? side : 'unit';
  // the Drawing tab: drawings have their own page (list, sheet, source; MT_DRAWINGS.md), on the same documents
  if (page === 'drawing') return <DrawingWorkspace sourcePath={sourcePath} setNotice={setNotice} setProblems={setProblems} />;
  if (page === 'diagrams') return <DiagramsPage sourcePath={sourcePath} setNotice={setNotice} setProblems={setProblems} command={pageCommand} />;   // diagrams of the project (moved from Agentic, 2026-12-08)
  if (page === 'presentations') return <PresentationsPage sourcePath={sourcePath} setNotice={setNotice} setProblems={setProblems} />;   // shot lists and their pictures (View > Render > Shots)
  return <PickContext.Provider value={pickValue}><div className={`documents-workspace-body ${assistant ? '' : 'no-dock'} ${drawer ? 'drawer-open' : ''}`} onKeyDown={event => { if (event.key === 'Escape') setDrawer(false); }}>
    <Rail documents={documents} kind={kind} setKind={setKind} drawer={drawer} setDrawer={setDrawer} />
    <Collection projects={projects} project={project} setProject={setProject} documents={documents} kind={kind} path={path} doc={doc}
      goTo={unit => { goTo(unit); setDrawer(false); }}
      open={target => { open(target, page === 'library' || page === 'drawing' || page === 'presentations' ? 'read' : page); setDrawer(false); }} filter={filter} setFilter={setFilter} />
    {drawer && <button type="button" className="dc-scrim" aria-label="Close the document list" onClick={() => setDrawer(false)} />}
    <div className="dc-main">
      <header className="dc-pagehead"><Icon size={15} aria-hidden="true" /><h2>{page === 'read' && doc && !doc.error ? (doc.document.descriptor.title || doc.document.name) : active.label}</h2>
        <p className="dc-muted">{page === 'read' && doc && !doc.error ? doc.path : active.text}</p>
        <button type="button" className="dc-icon" title="Read the documents again" onClick={() => { refresh(); load(path); }}><RefreshCw size={14} /></button></header>
      {page === 'library' ? <Library project={project} documents={documents} open={open} refresh={refresh} setNotice={setNotice} setProblems={setProblems} command={pageCommand} />
        : page === 'read' ? <Read doc={doc} selected={selected} select={select} verdicts={verdicts} focus={focus} command={pageCommand} onCite={onCite} />
          : page === 'write' ? <Write doc={doc} save={save} command={pageCommand} />
            : page === 'requirements' ? <Requirements doc={doc} project={project} report={report} busy={checking} runCheck={runCheck} setNotice={setNotice} setProblems={setProblems} refresh={refresh} open={open} command={pageCommand} />
              : null}
    </div>
    <aside className="dc-side">
      <div className="dc-side-tabs" role="tablist">{sideTabs.map(([id, label, TabIcon]) => <button key={id} type="button" role="tab" aria-selected={sideTab === id} className={sideTab === id ? 'active' : ''} onClick={() => setSide(id)}><TabIcon size={13} /> {label}</button>)}</div>
      <div className="dc-side-body" hidden={sideTab !== 'unit'}><UnitPanel unit={selected} path={doc?.path} onReview={onReview} verdict={selected ? verdicts[selected.anchor] : null} doc={doc} project={project} refresh={refresh} setNotice={setNotice} /></div>
      <div className="dc-side-body" hidden={sideTab !== 'verdicts'}><Verdicts doc={doc} report={report} busy={checking} runCheck={runCheck} select={select} /></div>
      <div className="dc-side-body" hidden={sideTab !== 'links'}><LinksPanel doc={doc} selected={selected} links={linkRows} conflicts={conflicts} open={open} project={project} /></div>
      {assistant && <div className="dc-side-body dc-assistant" hidden={sideTab !== 'assistant'}>{assistant}</div>}
    </aside>
  </div></PickContext.Provider>;
}

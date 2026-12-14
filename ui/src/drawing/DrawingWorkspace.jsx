// The Drawing tab of the Document workspace (MT_DRAWINGS.md phase 2): the project's drawings on the left, the
// sheet in the middle, the drawing's MT source on the right. The sheet is rendered by the server from the source,
// so what you see is exactly what the PDF prints; edits re-render a moment after you stop typing.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Bot, Check, Eye, FilePlus2, FileText, Maximize, PencilLine, Printer, RefreshCw, Repeat, Save, Snowflake, Stamp, ZoomIn, ZoomOut } from 'lucide-react';
import { api } from '../model.js';
import CodeEditor from '../CodeEditor.jsx';
import { downloadFile } from '../downloadFile.js';
import './drawing.css';

const RENDER_DELAY = 700;
const SELECTED_KEY = 'mt-drawing.selected';   // the open drawing, shared by Documents > Drawing and Review > Drawing check
const remember = path => { try { if (path) localStorage.setItem(SELECTED_KEY, path); } catch { /* not remembered */ } };
const recall = () => { try { return localStorage.getItem(SELECTED_KEY); } catch { return null; } };

// Redraw-test statuses: what each means for the person checking the drawing, worst first
const STATUS = {
  missing: { label: 'Missing', text: 'No view shows it' },
  hidden: { label: 'Hidden', text: 'Only on hidden lines: needs a section' },
  unchecked: { label: 'Not checked', text: 'Not understood by the drawing engine yet' },
  small: { label: 'Small', text: 'Under 3 mm on paper: needs a detail view' },
  shown: { label: 'Shown', text: 'Dimensioned or called out' },
  note: { label: 'Note', text: 'Stated in the notes' },
  datum: { label: 'Datum', text: 'On a datum face' },
  absorbed: { label: 'Not an edge', text: 'Removed by a later operation' },
};
const ORDER = Object.keys(STATUS);

// a descriptor field of the drawing source, set or added (sign-off only: the drawing's content is not changed)
function setDescriptorField(source, key, value) {
  const open = source.search(/descriptor\s*\{/);
  if (open < 0) return source;
  const start = source.indexOf('{', open) + 1, end = source.indexOf('}', start);
  const body = source.slice(start, end);
  const pattern = new RegExp(`(\\b${key}\\s+)("[^"]*"|[^;\\s]+)(\\s*;)`);
  const next = pattern.test(body) ? body.replace(pattern, `$1${value}$3`) : `${body.replace(/\s*$/, '')} ${key} ${value};\n  `;
  return source.slice(0, start) + next + source.slice(end);
}

const SEVERITY = { error: 'To fix', warning: 'Look at', info: 'Note' };

// Layout: what the checker measured on the sheet (always), and what the local vision model says about it (on request).
function AgentPanel({ proposals, trip, onApply, canApply }) {      // what the agents proposed, and whether the sheet round-trips
  if (!proposals && !trip) return null;
  return <section className="agent-panel" aria-label="Agents">
    {proposals && !proposals.available && <p className="layout-critique unavailable">{proposals.reason}</p>}
    {proposals && proposals.available && <div>
      <h4>Agent proposals</h4>
      {proposals.proposals.length === 0 && <p className="drawing-hint">The agents found nothing to change.</p>}
      {proposals.proposals.map((proposal, index) => <div key={index} className={`layout-edit ${proposal.better ? 'better' : 'worse'}`}>
        <span><strong>{proposal.agent}:</strong> {proposal.label}{proposal.reason ? ` (${proposal.reason})` : ''}
          <small> redraw {proposal.after.passed ? 'passes' : 'fails'}, layout {proposal.before.score} to {proposal.after.score}</small></span>
        {proposal.better ? (canApply ? <button type="button" className="button" onClick={() => onApply(proposal)}>Apply</button> : <small>Open it in Documents to apply</small>)
          : <small>not offered: it does not improve the sheet</small>}
      </div>)}
      {proposals.changed && canApply && <button type="button" className="button" onClick={() => onApply({ label: 'All offered proposals', source: proposals.source })}>Apply all offered</button>}
    </div>}
    {trip && !trip.available && <p className="layout-critique unavailable">{trip.reason}</p>}
    {trip && trip.available && <div>
      <h4>Round trip <span className={`layout-badge ${trip.passed ? 'ok' : 'bad'}`}>{trip.passed ? 'rebuilt from the sheet' : 'does not rebuild'}</span></h4>
      {trip.subject && trip.rebuilt && <p className="drawing-hint">Model {trip.subject.box_mm.join(' x ')} mm, {trip.subject.volume_mm3} mm3. From the sheet {trip.rebuilt.box_mm.join(' x ')} mm, {trip.rebuilt.volume_mm3} mm3.</p>}
      {trip.differences.length > 0 && <ul>{trip.differences.map((text, index) => <li key={index}>{text}</li>)}</ul>}
    </div>}
  </section>;
}

function LayoutPanel({ layout, critique, asking, onAsk, onPick, picked, onApply, canApply }) {
  const [open, setOpen] = useState(false);
  if (!layout) return null;
  const findings = layout.findings || [];
  return <section className={`layout-panel ${layout.clean ? 'clean' : 'unclean'}`} aria-label="Layout">
    <header>
      <button type="button" className="layout-toggle" onClick={() => setOpen(value => !value)} aria-expanded={open}>
        <span className={`layout-badge ${layout.clean ? 'ok' : 'bad'}`}>{layout.clean ? 'Layout OK' : 'Layout'}</span> {layout.summary}</button>
      <button type="button" className="button layout-ask" disabled={asking} onClick={onAsk}
        title="A local vision model (Ollama) looks at a picture of the sheet and advises on spacing. Each fix it suggests is tried and measured before it is offered.">
        <Eye size={14} />{asking ? 'Looking…' : 'Ask the vision model'}</button>
    </header>
    {open && <div className="layout-body">
      {findings.length === 0 && <p className="drawing-hint">Nothing overlaps and the spacing is even.</p>}
      <ul>{findings.map((finding, index) => <li key={`${finding.code}${index}`} className={`${finding.severity} ${picked && [].concat(picked).some(role => finding.roles.includes(role)) ? 'picked' : ''}`}
        onClick={() => onPick(finding.roles)}><span className={`redraw-badge ${finding.severity === 'error' ? 'missing' : 'small'}`}>{SEVERITY[finding.severity]}</span> {finding.message}</li>)}</ul>
      {layout.total > findings.length && <p className="drawing-hint">… and {layout.total - findings.length} more.</p>}
    </div>}
    {critique && !critique.available && <p className="layout-critique unavailable">{critique.reason}</p>}
    {critique && critique.available && <div className="layout-critique">
      <p><strong>{critique.critique.model}:</strong> {critique.critique.summary || 'No summary.'} <span className={`layout-badge ${critique.critique.overall === 'good' ? 'ok' : 'bad'}`}>{critique.critique.overall}</span></p>
      {critique.critique.issues.length > 0 && <ul>{critique.critique.issues.map((issue, index) => <li key={index}><strong>{issue.where}:</strong> {issue.problem}</li>)}</ul>}
      {critique.edits.map(edit => <div key={edit.fix} className={`layout-edit ${edit.better ? 'better' : 'worse'}`}>
        <span>{edit.label}: layout score {edit.before} → {edit.after ?? '?'} {edit.better ? '(better)' : '(not better, not offered)'}{edit.redraw_passes === false ? ' · the redraw test would fail' : ''}</span>
        {edit.better && (canApply ? <button type="button" className="button" onClick={() => onApply(edit)}>Apply</button>
          : <small>Change it in Documents &gt; Drawing</small>)}</div>)}
      {critique.edits.length === 0 && <p className="drawing-hint">The model suggested no change the sheet could use.</p>}
    </div>}
  </section>;
}

function RedrawReport({ redraw, onPick, picked }) {
  const [open, setOpen] = useState(() => new Set(['missing', 'hidden', 'unchecked', 'small']));
  if (!redraw) return <p className="drawing-hint">The redraw test runs when the sheet is drawn.</p>;
  const groups = ORDER.map(status => [status, redraw.items.filter(item => item.status === status)]).filter(([, items]) => items.length);
  return <div className="redraw-report">
    <p className={`redraw-summary ${redraw.passed ? 'passed' : 'failed'}`}>{redraw.summary}</p>
    {groups.map(([status, items]) => <section key={status}>
      <button type="button" className={`redraw-group ${status}`} onClick={() => setOpen(current => { const next = new Set(current); next.has(status) ? next.delete(status) : next.add(status); return next; })}>
        <span className={`redraw-badge ${status}`}>{STATUS[status].label}</span> {items.length} <small>{STATUS[status].text}</small></button>
      {open.has(status) && <ul>{items.map((item, index) => <li key={`${item.feature}${item.quantity}${index}`}
        className={item.role && item.role === picked ? 'picked' : ''} onClick={() => item.role && onPick(item.role)} title={item.detail || ''}>
        <strong>{item.feature}</strong> {item.quantity}{item.view ? <small> · {item.view}</small> : null}{item.detail ? <small> · {item.detail}</small> : null}</li>)}</ul>}
    </section>)}
  </div>;
}

function SheetViewer({ svg, sheet, busy }) {
  const box = useRef(null);
  const [view, setView] = useState({ zoom: 1, x: 0, y: 0 });
  const drag = useRef(null);
  const fit = useCallback(() => {
    const host = box.current;
    if (!host || !sheet) return;
    const pad = 24, scale = Math.min((host.clientWidth - pad * 2) / sheet.width, (host.clientHeight - pad * 2) / sheet.height);
    setView({ zoom: scale, x: (host.clientWidth - sheet.width * scale) / 2, y: (host.clientHeight - sheet.height * scale) / 2 });
  }, [sheet?.width, sheet?.height]);
  useEffect(() => { fit(); }, [fit]);
  useEffect(() => {
    const host = box.current;
    if (!host) return undefined;
    const observer = new ResizeObserver(() => fit());
    observer.observe(host);
    const onFit = () => fit();
    window.addEventListener('mt-drawing-fit', onFit);
    return () => { observer.disconnect(); window.removeEventListener('mt-drawing-fit', onFit); };
  }, [fit]);
  const zoomAt = (factor, cx, cy) => setView(current => {
    const zoom = Math.min(40, Math.max(0.2, current.zoom * factor));
    const k = zoom / current.zoom;
    return { zoom, x: cx - (cx - current.x) * k, y: cy - (cy - current.y) * k };
  });
  const onWheel = event => {
    const rect = box.current.getBoundingClientRect();
    zoomAt(event.deltaY < 0 ? 1.15 : 1 / 1.15, event.clientX - rect.left, event.clientY - rect.top);
  };
  const centre = () => ({ cx: (box.current?.clientWidth || 0) / 2, cy: (box.current?.clientHeight || 0) / 2 });
  return <div className="drawing-viewer" ref={box} onWheel={onWheel}
    onPointerDown={event => { drag.current = { x: event.clientX, y: event.clientY, view }; event.currentTarget.setPointerCapture(event.pointerId); }}
    onPointerMove={event => { const start = drag.current; if (start) setView({ ...start.view, x: start.view.x + event.clientX - start.x, y: start.view.y + event.clientY - start.y }); }}
    onPointerUp={() => { drag.current = null; }} onDoubleClick={fit} aria-label="Drawing sheet">
    {svg && sheet ? <div className="drawing-paper" style={{ width: `${sheet.width}px`, height: `${sheet.height}px`, transform: `translate(${view.x}px, ${view.y}px) scale(${view.zoom})` }}
      dangerouslySetInnerHTML={{ __html: svg }} /> : <div className="drawing-empty">{busy ? 'Drawing the sheet…' : 'No sheet to show yet.'}</div>}
    <div className="drawing-viewer-tools" onPointerDown={event => event.stopPropagation()}>
      <button type="button" title="Zoom in" onClick={() => { const { cx, cy } = centre(); zoomAt(1.25, cx, cy); }}><ZoomIn size={15} /></button>
      <button type="button" title="Zoom out" onClick={() => { const { cx, cy } = centre(); zoomAt(1 / 1.25, cx, cy); }}><ZoomOut size={15} /></button>
      <button type="button" title="Fit the sheet (double-click)" onClick={fit}><Maximize size={15} /></button>
      {sheet && <span className="drawing-viewer-label">{sheet.size} {sheet.orientation} · {sheet.scale_label} · {sheet.projection === 'first' ? 'first angle' : 'third angle'}</span>}
    </div>
    {busy && svg && <div className="drawing-busy">Updating…</div>}
  </div>;
}

export default function DrawingWorkspace({ sourcePath, setNotice, setProblems, mode = 'edit' }) {
  const checking = mode === 'check';
  const [drawings, setDrawings] = useState([]);
  const [selected, setSelected] = useState(null);
  const [picked, setPicked] = useState(null);         // the report item highlighted on the sheet (a role, or a list of roles)
  const [critique, setCritique] = useState(null);     // what the local vision model said about the layout
  const [asking, setAsking] = useState(false);
  const [proposals, setProposals] = useState(null);   // the planner, dimensioner and notes agents' proposals
  const [trip, setTrip] = useState(null);             // the round-trip check
  const [agentBusy, setAgentBusy] = useState(false);
  const [file, setFile] = useState(null);             // {source, content_hash} as on disk
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);         // the last render
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const request = useRef(0);
  const agentRequest = useRef(0);   // bumped when the drawing changes, so a late model/agent reply for the old drawing is dropped
  const subject = sourcePath && !/\/Drawings\//.test(sourcePath) ? sourcePath : null;
  const dirty = file !== null && text !== file.source;

  const loadList = useCallback(async () => {
    try {
      const reply = await api('/api/drawings/list');
      setDrawings(reply.drawings || []);
      return reply.drawings || [];
    } catch (error) { setProblems([`Could not list the drawings: ${error.message}`]); return []; }
  }, [setProblems]);

  useEffect(() => {
    loadList().then(rows => {
      const stored = recall();
      setSelected(current => current && rows.some(row => row.source_path === current) ? current
        : stored && rows.some(row => row.source_path === stored) && (!subject || rows.find(row => row.source_path === stored)?.subject_path === subject) ? stored
        : (rows.find(row => row.subject_path === subject) || (sourcePath && rows.find(row => row.source_path === sourcePath)) || null)?.source_path || null);
    });
  }, [loadList, subject, sourcePath]);

  const render = useCallback(async (path, source) => {
    const ticket = ++request.current;
    setBusy(true);
    try {
      const reply = await api('/api/drawings/render', { method: 'POST', body: JSON.stringify({ source_path: path, source }) });
      if (ticket === request.current) setResult(reply);
    } catch (error) {
      if (ticket === request.current) setResult(current => ({ ...(current || {}), problems: [error.message] }));
    } finally { if (ticket === request.current) setBusy(false); }
  }, []);

  useEffect(() => {      // open the selected drawing
    remember(selected);
    setPicked(null);
    setCritique(null);
    // proposals and the round trip belong to the previous drawing: Apply would put its whole source into this one
    agentRequest.current += 1;
    setProposals(null);
    setTrip(null);
    setAsking(false);
    setAgentBusy(false);
    if (!selected) { setFile(null); setText(''); setResult(null); return; }
    let cancelled = false;
    api(`/api/library/source?${new URLSearchParams({ path: selected })}`).then(reply => {
      if (cancelled) return;
      setFile({ source: reply.source, content_hash: reply.content_hash });
      setText(reply.source);
      setResult(null);
      render(selected, reply.source);
    }).catch(error => setProblems([`Could not open ${selected}: ${error.message}`]));
    return () => { cancelled = true; };
  }, [selected, render, setProblems]);

  useEffect(() => {      // re-render a moment after the source stops changing
    if (!selected || file === null || text === file.source && result) return undefined;
    const timer = setTimeout(() => render(selected, text), RENDER_DELAY);
    return () => clearTimeout(timer);
  }, [text]);   // eslint-disable-line react-hooks/exhaustive-deps

  const save = useCallback(async () => {
    if (!selected || file === null || saving) return;
    setSaving(true);
    try {
      const reply = await api('/api/drawings/save', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text, content_hash: file.content_hash }) });
      setFile({ source: text, content_hash: reply.content_hash });
      setNotice(`Saved ${selected.split('/').pop()}${reply.problems?.length ? ' (it still has problems to fix)' : ''}`);
      loadList();
    } catch (error) { setProblems([error.message]); } finally { setSaving(false); }
  }, [selected, file, text, saving, setNotice, setProblems, loadList]);

  const signOff = useCallback(async step => {
    if (!selected || file === null) { setNotice('Open a drawing first.'); return; }
    if (dirty) { setNotice('This drawing has unsaved edits: save or discard them in Documents > Drawing first.'); return; }
    const redraw = result?.redraw;
    if (step === 'release' && !(redraw && redraw.passed)) {
      setProblems([`Not released: ${redraw ? redraw.summary : 'the redraw test has not run'} A released drawing must let someone make the part from it alone.`]);
      return;
    }
    let who = '';
    try { who = (localStorage.getItem('mt-drawing.checker') || '').trim(); } catch { /* not remembered */ }
    who = window.prompt(step === 'release' ? 'Approved by (your name):' : 'Checked by (your name):', who) || '';
    if (!who.trim()) return;
    try { localStorage.setItem('mt-drawing.checker', who.trim()); } catch { /* not remembered */ }
    const quoted = `"${who.trim().replace(/"/g, "'")}"`;
    let next = step === 'release'
      ? setDescriptorField(setDescriptorField(file.source, 'approvedBy', quoted), 'status', 'released')
      : setDescriptorField(setDescriptorField(file.source, 'checkedBy', quoted), 'status', '"in-review"');
    try {
      const reply = await api('/api/drawings/save', { method: 'POST', body: JSON.stringify({ source_path: selected, source: next, content_hash: file.content_hash }) });
      setFile({ source: next, content_hash: reply.content_hash });
      setText(next);
      render(selected, next);
      loadList();
      setNotice(step === 'release' ? `Released ${selected.split('/').pop()}, approved by ${who.trim()}` : `Checked by ${who.trim()}; status in review`);
    } catch (error) { setProblems([error.message]); }
  }, [selected, file, dirty, result, render, loadList, setNotice, setProblems]);

  const askModel = useCallback(async () => {
    if (!selected) { setNotice('Open a drawing first.'); return; }
    const ticket = agentRequest.current;
    setAsking(true);
    try { const reply = await api('/api/drawings/critique', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text }) }); if (ticket === agentRequest.current) setCritique(reply); }
    catch (error) { if (ticket === agentRequest.current) setCritique({ available: false, reason: error.message }); }
    finally { if (ticket === agentRequest.current) setAsking(false); }
  }, [selected, text, setNotice]);

  const bake = useCallback(async () => {          // what the drawing chose by itself becomes statements of its source
    if (!selected) { setNotice('Open a drawing first.'); return; }
    try {
      const reply = await api('/api/drawings/bake', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text }) });
      if (!reply.changed) { setNotice('Nothing to bake: the choices are already written in the source.'); return; }
      setText(reply.source);
      setNotice(`Baked ${reply.statements.length} statements into the source (save the drawing to keep them)`);
    } catch (error) { setProblems([error.message]); }
  }, [selected, text, setNotice, setProblems]);

  const askAgents = useCallback(async () => {
    if (!selected) { setNotice('Open a drawing first.'); return; }
    const ticket = agentRequest.current;
    setAgentBusy(true);
    try { const reply = await api('/api/drawings/propose', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text }) }); if (ticket === agentRequest.current) setProposals(reply); }
    catch (error) { if (ticket === agentRequest.current) setProposals({ available: false, reason: error.message }); }
    finally { if (ticket === agentRequest.current) setAgentBusy(false); }
  }, [selected, text, setNotice]);

  const roundTrip = useCallback(async () => {
    if (!selected) { setNotice('Open a drawing first.'); return; }
    const ticket = agentRequest.current;
    setAgentBusy(true);
    try { const reply = await api('/api/drawings/roundtrip', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text }) }); if (ticket === agentRequest.current) setTrip(reply); }
    catch (error) { if (ticket === agentRequest.current) setTrip({ available: false, reason: error.message }); }
    finally { if (ticket === agentRequest.current) setAgentBusy(false); }
  }, [selected, text, setNotice]);

  const applyProposal = useCallback(proposal => {     // an agent's proposal, already judged on a copy: it becomes an edit of the source
    if (!proposal.source) return;
    setText(proposal.source);
    setProposals(null);
    setNotice(`${proposal.label}: applied (save the drawing to keep it)`);
  }, [setNotice]);

  const applyEdit = useCallback(edit => {      // the vision model's fix, already tried on a copy: it becomes an edit of the source
    if (!edit.source) return;
    setText(edit.source);
    setCritique(null);
    setNotice(`${edit.label}: applied (save the drawing to keep it)`);
  }, [setNotice]);

  const create = useCallback(async () => {
    if (!subject) { setNotice('Open a model first: a new drawing is a drawing of the model that is open.'); return; }
    try {
      const reply = await api('/api/drawings/new', { method: 'POST', body: JSON.stringify({ subject_path: subject }) });
      await loadList();
      setSelected(reply.source_path);
      setNotice(`Made ${reply.source_path}`);
    } catch (error) { setProblems([error.message]); }
  }, [subject, loadList, setNotice, setProblems]);

  const download = useCallback(format => {
    if (!selected) { setNotice('Open a drawing first.'); return; }
    if (dirty) { setNotice('Save the drawing first: the PDF and SVG are made from the saved file.'); return; }
    const name = `${(result?.descriptor?.id || selected.split('/').pop().replace(/\.mt$/, ''))}.${format}`;
    downloadFile(`/api/drawings/render?${new URLSearchParams({ path: selected, format })}`, name, { notify: setNotice, fail: message => setProblems([message]) });
  }, [selected, dirty, result, setNotice, setProblems]);

  useEffect(() => {      // ribbon commands of the Drawing tab
    const onAction = event => {
      const action = event.detail?.action || '';
      if (action === 'drawing:new') create();
      else if (action === 'drawing:save') save();
      else if (action === 'drawing:render' && selected) render(selected, text);
      else if (action === 'drawing:pdf') download('pdf');
      else if (action === 'drawing:svg') download('svg');
      else if (action === 'drawing:dxf') download('dxf');
      else if (action === 'drawing:fit') window.dispatchEvent(new Event('mt-drawing-fit'));
      else if (action === 'drawing:checked' && checking) signOff('checked');
      else if (action === 'drawing:release' && checking) signOff('release');
      else if (action === 'drawing:edit') {   // to Documents > Drawing, on the same drawing
        remember(selected);
        window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'documents' } }));
        window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab: 'drawing' } })), 50);
      }
    };
    window.addEventListener('mt-action', onAction);
    return () => window.removeEventListener('mt-action', onAction);
  }, [create, save, render, download, selected, text, checking, signOff]);

  const groups = useMemo(() => {
    const mine = drawings.filter(row => subject && row.subject_path === subject);
    return [{ title: subject ? `Drawings of ${subject.split('/').pop().replace(/\.mt$/, '')}` : 'Drawings', rows: subject ? mine : drawings },
      ...(subject ? [{ title: 'Other drawings', rows: drawings.filter(row => row.subject_path !== subject) }] : [])];
  }, [drawings, subject]);
  const problems = result?.problems || [], warnings = result?.warnings || [];

  const redraw = result?.redraw;
  const pickedRoles = picked ? [].concat(picked).filter(Boolean) : [];
  const highlight = pickedRoles.map(role => `.drawing-paper [data-role="${role.replace(/"/g, '')}"]`).join(', ');
  const highlightCss = highlight ? `${highlight} { stroke: #e5484d !important; fill: #e5484d; }` : '';
  return <div className={`drawing-workspace ${checking ? 'checking' : ''}`} onKeyDownCapture={event => {
    if (checking) return;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') { event.preventDefault(); event.stopPropagation(); save(); }
  }}>
    <nav className="drawing-list" aria-label="Drawings">
      {!checking && <button type="button" className="drawing-new" onClick={create} disabled={!subject} title={subject ? `A new drawing of ${subject}` : 'Open a model first'}><FilePlus2 size={15} />New drawing</button>}
      {groups.map(group => <section key={group.title}><h3>{group.title}</h3>
        {group.rows.length === 0 && <p className="drawing-hint">{subject && group.title.startsWith('Drawings of') ? 'None yet. New drawing makes one with the standard views.' : 'None.'}</p>}
        {group.rows.map(row => <button type="button" key={row.source_path} className={row.source_path === selected ? 'active' : ''} title={row.source_path}
          onClick={() => { if (dirty && !window.confirm('Leave this drawing without saving your changes?')) return; setSelected(row.source_path); }}>
          <FileText size={14} /><span><strong>{row.id || row.name}</strong><small>{row.title || row.name} · rev {row.revision || '-'} · {row.status || 'draft'}</small></span>
          {row.out_of_date && <em className="drawing-stale" title="The model was saved after this drawing: draw it again and check it">Out of date</em>}</button>)}
      </section>)}
    </nav>
    <main className="drawing-centre">
      {highlightCss && <style>{highlightCss}</style>}
      <SheetViewer svg={result?.svg} sheet={result?.sheet} busy={busy} />
      {!checking && redraw && <p className={`redraw-strip ${redraw.passed ? 'passed' : 'failed'}`} title="Review > Drawing check lists every quantity">{redraw.summary}</p>}
      <AgentPanel proposals={proposals} trip={trip} onApply={applyProposal} canApply={!checking} />
      <LayoutPanel layout={result?.layout} critique={critique} asking={asking} onAsk={askModel} picked={picked} canApply={!checking}
        onPick={roles => setPicked(current => JSON.stringify(current) === JSON.stringify(roles) ? null : roles)} onApply={applyEdit} />
      {(problems.length > 0 || warnings.length > 0) && <ul className="drawing-messages" aria-label="Drawing problems">
        {problems.map(text => <li key={`p${text}`} className="problem">{text}</li>)}
        {warnings.map(text => <li key={`w${text}`} className="warning">{text}</li>)}
      </ul>}
    </main>
    {checking ? <aside className="drawing-source drawing-check" aria-label="Drawing check">
      <header><strong>{selected ? selected.split('/').pop() : 'No drawing open'}</strong>
        <span className="drawing-actions">
          <button type="button" title="Check again" disabled={!selected || busy} onClick={() => render(selected, text)}><RefreshCw size={14} /></button>
          <button type="button" title="Open in Documents > Drawing to change it" disabled={!selected} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'drawing:edit' } }))}><PencilLine size={14} /></button>
        </span></header>
      {selected ? <div className="drawing-check-body">
        <section className="signoff">
          <div><small>Status</small><strong>{result?.descriptor?.status || 'draft'}</strong></div>
          <div><small>Revision</small><strong>{result?.descriptor?.revision || '-'}</strong></div>
          <div><small>Drawn by</small><strong>{result?.descriptor?.drawnBy || '-'}</strong></div>
          <div><small>Checked by</small><strong>{result?.descriptor?.checkedBy || '-'}</strong></div>
          <div><small>Approved by</small><strong>{result?.descriptor?.approvedBy || '-'}</strong></div>
          <span className="signoff-actions">
            <button type="button" className="button" onClick={() => signOff('checked')}><Check size={14} />Mark checked</button>
            <button type="button" className="button" disabled={!redraw?.passed} title={redraw?.passed ? 'Release this revision' : 'The redraw test must pass first'} onClick={() => signOff('release')}><Stamp size={14} />Release</button>
          </span>
        </section>
        <RedrawReport redraw={redraw} picked={picked} onPick={role => setPicked(current => current === role ? null : role)} />
      </div> : <p className="drawing-hint">Pick a drawing on the left to check it. Review only checks and signs off; drawings are changed in Documents &gt; Drawing.</p>}
    </aside> : <aside className="drawing-source" aria-label="Drawing source">
      <header><strong>{selected ? selected.split('/').pop() : 'No drawing open'}</strong>{dirty && <span className="drawing-dirty">unsaved</span>}
        <span className="drawing-actions">
          <button type="button" title="Agents: the planner, dimensioner and notes writer propose edits; only the ones that keep the redraw test and improve the sheet are offered" disabled={!selected || busy || agentBusy} onClick={askAgents}><Bot size={14} /></button>
          <button type="button" title="Round trip: a reader rebuilds the part from the sheet's dimensions alone and it is compared with the model" disabled={!selected || busy || agentBusy} onClick={roundTrip}><Repeat size={14} /></button>
          <button type="button" title="Bake: write the automatic views, sizes and breaks into the source, so the sheet stays as it is" disabled={!selected || busy} onClick={bake}><Snowflake size={14} /></button>
          <button type="button" title="Draw again from the source" disabled={!selected || busy} onClick={() => render(selected, text)}><RefreshCw size={14} /></button>
          <button type="button" title="Save the drawing (Ctrl S)" disabled={!dirty || saving} onClick={save}><Save size={14} /></button>
          <button type="button" title="Download the saved drawing as PDF" disabled={!selected} onClick={() => download('pdf')}><Printer size={14} /></button>
          <button type="button" title="Download the saved drawing as DXF (for CAD, laser and CNC software)" disabled={!selected} onClick={() => download('dxf')}><FileText size={14} />DXF</button>
        </span></header>
      {selected && file !== null ? <CodeEditor value={text} onChange={setText} label="Drawing source" />
        : <p className="drawing-hint">Pick a drawing on the left, or make one of the open model with New drawing. A drawing is MT source: change a view, the sheet size or a note here and the sheet follows.</p>}
    </aside>}
  </div>;
}

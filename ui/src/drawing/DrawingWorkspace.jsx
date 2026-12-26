// Review > Drawing check (MT_DRAWINGS.md): the drawings on the left, the sheet in the middle, what the redraw test found and the sign-off on
// the right. Drawings are changed in Documents > Drawing (useDrawing.js, DrawingCards.jsx); this page never edits more than the sign-off.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Check, FileText, PencilLine, RefreshCw, Stamp } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { changedPaths } from '../documents/documentDraft.js';
import { LayoutPanel } from './DrawingPanels.jsx';
import SheetViewer from './SheetViewer.jsx';
import './drawing.css';
import { t } from '../i18n/index.js';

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

function RedrawReport({ redraw, onPick, picked }) {
  const [open, setOpen] = useState(() => new Set(['missing', 'hidden', 'unchecked', 'small']));
  if (!redraw) return null;   // the redraw test runs when the sheet is drawn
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

export default function DrawingWorkspace({ sourcePath, setNotice, setProblems }) {
  const [drawings, setDrawings] = useState([]);
  const [selected, setSelected] = useState(null);
  const [picked, setPicked] = useState(null);         // the report item highlighted on the sheet (a role, or a list of roles)
  const [critique, setCritique] = useState(null);     // what the local vision model said about the layout
  const [asking, setAsking] = useState(false);
  const [file, setFile] = useState(null);             // {source, content_hash} as on disk
  const [result, setResult] = useState(null);         // the last render
  const [busy, setBusy] = useState(false);
  const request = useRef(0);
  const agentRequest = useRef(0);   // bumped when the drawing changes, so a late model/agent reply for the old drawing is dropped
  const subject = sourcePath && !/\/Drawings\//.test(sourcePath) ? sourcePath : null;
  const text = file?.source ?? '';

  const loadList = useCallback(async () => {
    try {
      const reply = await api('/api/drawings/list');
      setDrawings(reply.drawings || []);
      return reply.drawings || [];
    } catch (error) { setProblems([`Could not list the drawings: ${error.message}`]); return []; }
  }, [setProblems]);

  useEffect(() => {
    loadList().then(rows => {
      const asked = window.mtDrawingPending; window.mtDrawingPending = null;   // the drawing Documents sent here to be checked
      if (asked && rows.some(row => row.source_path === asked)) { setSelected(asked); return; }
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
    agentRequest.current += 1;
    setAsking(false);
    if (!selected) { setFile(null); setResult(null); return; }
    let cancelled = false;
    api(`/api/library/source?${new URLSearchParams({ path: selected })}`).then(reply => {
      if (cancelled) return;
      setFile({ source: reply.source, content_hash: reply.content_hash });
      setResult(null);
      render(selected, reply.source);
    }).catch(error => setProblems([`Could not open ${selected}: ${error.message}`]));
    return () => { cancelled = true; };
  }, [selected, render, setProblems]);

  const signOff = useCallback(async step => {
    if (!selected || file === null) { setNotice('Open a drawing first.'); return; }
    if (changedPaths().has(selected)) { setNotice('This drawing has unsaved changes in Documents. Save or undo them there first.'); return; }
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
      render(selected, next);
      loadList();
      setNotice(step === 'release' ? `Released ${selected.split('/').pop()}, approved by ${who.trim()}` : `Checked by ${who.trim()}; status in review`);
    } catch (error) { setProblems([error.message]); }
  }, [selected, file, result, render, loadList, setNotice, setProblems]);

  const askModel = useCallback(async () => {
    if (!selected) { setNotice('Open a drawing first.'); return; }
    const ticket = agentRequest.current;
    setAsking(true);
    try { const reply = await api('/api/drawings/critique', { method: 'POST', body: JSON.stringify({ source_path: selected, source: text }) }); if (ticket === agentRequest.current) setCritique(reply); }
    catch (error) { if (ticket === agentRequest.current) setCritique({ available: false, reason: error.message }); }
    finally { if (ticket === agentRequest.current) setAsking(false); }
  }, [selected, text, setNotice]);

  useEffect(() => {      // ribbon commands of the Drawing tab
    const onAction = event => {
      const action = event.detail?.action || '';
      if (action === 'drawing:render' && selected) render(selected, text);
      else if (action === 'drawing:fit') window.dispatchEvent(new Event('mt-drawing-fit'));
      else if (action === 'drawing:checked') signOff('checked');
      else if (action === 'drawing:release') signOff('release');
      else if (action === 'drawing:edit') {   // to Documents > Drawing, on the same drawing
        try { localStorage.setItem('mt-docs.path', selected || ''); localStorage.setItem('mt-docs.page', 'drawing'); } catch { /* the event below still carries it */ }
        window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'documents' } }));
        if (selected) window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-docs-show', { detail: { path: selected, page: 'drawing' } })), 50);
      }
    };
    window.addEventListener('mt-action', onAction);
    return () => window.removeEventListener('mt-action', onAction);
  }, [render, selected, text, signOff]);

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
  return <div className="drawing-workspace checking">
    <nav className="drawing-list" aria-label={t('Drawings')}>
      {groups.map(group => <section key={group.title}><h3>{group.title}</h3>
        {group.rows.length === 0 && <p className="drawing-hint">{subject && group.title.startsWith('Drawings of') ? 'None yet. Make one in Documents > Drawing.' : t('None.')}</p>}
        {group.rows.map(row => <button type="button" key={row.source_path} className={row.source_path === selected ? 'active' : ''} title={row.source_path}
          onClick={() => setSelected(row.source_path)}>
          <FileText size={14} /><span><strong>{row.id || row.name}</strong><small>{row.title || row.name} {t('· rev')} {row.revision || '-'} · {row.status || 'draft'}</small></span>
          {row.out_of_date && <em className="drawing-stale" title={`Saved after this drawing: ${(row.changed_parts || []).join(', ') || 'the model'}. Draw it again and check it.`}>{t('Out of date')}</em>}</button>)}
      </section>)}
    </nav>
    <main className="drawing-centre">
      {highlightCss && <style>{highlightCss}</style>}
      <SheetViewer svg={result?.svg} sheet={result?.sheet} busy={busy} />
      <LayoutPanel layout={result?.layout} critique={critique} asking={asking} onAsk={askModel} picked={picked} canApply={false}
        onPick={roles => setPicked(current => JSON.stringify(current) === JSON.stringify(roles) ? null : roles)} />
      {(problems.length > 0 || warnings.length > 0) && <ul className="drawing-messages" aria-label={t('Drawing problems')}>
        {problems.map(text => <li key={`p${text}`} className="problem">{text}</li>)}
        {warnings.map(text => <li key={`w${text}`} className="warning">{text}</li>)}
      </ul>}
    </main>
    <aside className="drawing-source drawing-check" aria-label={t('Drawing check')}>
      <header><strong>{selected ? selected.split('/').pop() : t('No drawing open')}</strong>
        <span className="drawing-actions">
          <button type="button" title={t('Check again')} disabled={!selected || busy} onClick={() => render(selected, text)}><RefreshCw size={14} /></button>
          <button type="button" title="Open in Documents > Drawing to change it" disabled={!selected} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'drawing:edit' } }))}><PencilLine size={14} /></button>
        </span></header>
      {selected ? <div className="drawing-check-body">
        <section className="signoff">
          <div><small>{t('Status')}</small><strong>{result?.descriptor?.status || 'draft'}</strong></div>
          <div><small>{t('Revision')}</small><strong>{result?.descriptor?.revision || '-'}</strong></div>
          <div><small>{t('Drawn by')}</small><strong>{result?.descriptor?.drawnBy || '-'}</strong></div>
          <div><small>{t('Checked by')}</small><strong>{result?.descriptor?.checkedBy || '-'}</strong></div>
          <div><small>{t('Approved by')}</small><strong>{result?.descriptor?.approvedBy || '-'}</strong></div>
          <span className="signoff-actions">
            <button type="button" className="button" onClick={() => signOff('checked')}><Check size={14} />{t('Mark checked')}</button>
            <button type="button" className="button" disabled={!redraw?.passed} title={redraw?.passed ? t('Release this revision') : t('The redraw test must pass first')} onClick={() => signOff('release')}><Stamp size={14} />{t('Release')}</button>
          </span>
        </section>
        <RedrawReport redraw={redraw} picked={picked} onPick={role => setPicked(current => current === role ? null : role)} />
      </div> : <p className="drawing-hint">{t('Pick a drawing on the left.')} <InfoTip about={t('Review')}>Review only checks and signs off. You change a drawing in Documents &gt; Drawing.</InfoTip></p>}
    </aside>
  </div>;
}

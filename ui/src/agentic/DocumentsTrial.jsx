import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, Copy, FileUp, RotateCcw, Sparkles, X } from 'lucide-react';
import { api } from '../model.js';
import useCommand from './useCommand.js';
import { agentLine, leads, pageOf, pieceOf, standing, whenLine } from './documentsTrial.js';
import './documentsTrial.css';
import { t } from '../i18n/index.js';
import { reveal } from '../reveal.js';

// Documents trial: drop a file and see what its MT file would say beside the original, with every piece that is left out marked and counted
// (mtstudio/documents/trial.py). Nothing is saved: the files live in this window until it is closed or they are taken away. Nothing leaves this computer either,
// until the person presses Find statements with Claude, which sends the words of that one file to Anthropic (statement_agent.py).
const held = { files: [], chosen: null, count: 0, model: '' };   // kept while the window is open, so another page of the workspace does not lose them
const MAX_BYTES = 6_000_000;

function readBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] || '');
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function useFiles() {
  const [files, setFiles] = useState(held.files), [chosen, setChosen] = useState(held.chosen);
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const put = useCallback(change => { held.files = change(held.files); if (live.current) setFiles(held.files); }, []);
  const choose = useCallback(key => { held.chosen = key; if (live.current) setChosen(key); }, []);
  const patch = useCallback((key, values) => put(rows => rows.map(row => row.key === key ? { ...row, ...values } : row)), [put]);
  const run = useCallback(async (key, source, claude) => {
    const file = held.files.find(row => row.key === key);
    if (!file) return false;
    patch(key, { reading: true, asking: !!claude, error: '', unanswered: '' });
    try {
      const result = await api('/api/docs/trial', { method: 'POST', body: JSON.stringify({ filename: file.name, content_base64: file.content, ...(source === undefined ? {} : { source }), ...(claude ? { claude } : {}) }) });
      patch(key, { reading: false, asking: false, result, ...(claude ? { byClaude: result } : {}) });
      return true;
    } catch (error) {
      patch(key, { reading: false, asking: false, ...(claude ? { unanswered: error.message } : source === undefined ? { error: error.message } : { refused: error.message }) });   // a text MT cannot read leaves the last count in place
      return false;
    }
  }, [patch]);
  const add = useCallback(async list => {
    const rows = [];
    for (const file of list) {
      const key = `f${held.count += 1}`;
      rows.push(file.size > MAX_BYTES ? { key, name: file.name, error: 'It is larger than 6 MB.' } : { key, name: file.name, content: await readBase64(file).catch(() => '') });
    }
    if (!rows.length) return;
    put(current => [...current, ...rows]);
    if (!held.files.some(row => row.key === held.chosen)) choose(rows[0].key);
    for (const row of rows) if (!row.error) await run(row.key);   // one at a time, in the order they were dropped
  }, [put, choose, run]);
  const remove = useCallback(key => {
    put(rows => rows.filter(row => row.key !== key));
    if (held.chosen === key) choose(held.files[0]?.key || null);
  }, [put, choose]);
  const clear = useCallback(() => { put(() => []); choose(null); }, [put, choose]);
  return { files, chosen, choose, add, remove, clear, run, patch };
}

const brief = text => String(text || '').length <= 18 ? 'brief' : '';   // a short cell, such as a part number, stays on one line
const marked = (piece, at) => `dt-piece ${piece.state || ''} ${at.piece && at.piece === piece.id ? 'chosen' : ''}`;
const STATE = { missing: 'Not in the MT file', part: 'Some words are not in the MT file', picture: 'The picture is not in the MT file', repeated: 'Printed on every page: counted once', kept: 'In the MT file' };

function PrintedPage({ page, at, pick }) {
  const share = (value, whole) => `${(100 * value) / whole}%`;
  return <div className="dt-sheet" style={{ aspectRatio: `${page.width} / ${page.height}` }}>
    {page.image ? <img src={page.image} alt={page.title} draggable="false" /> : <p className="dt-nopicture">{t('This page is not drawn: the file is too large to show every page.')}</p>}
    {page.pieces.map(piece => { const [x0, y0, x1, y1] = piece.box;
      return <button type="button" key={piece.id} id={`dt-${piece.id}`} className={marked(piece, at)} title={`${STATE[piece.state] || ''}${piece.lost ? `: ${piece.lost.join(', ')}` : ''}`} aria-label={piece.text} tabIndex={-1}
        style={{ left: share(x0, page.width), top: share(y0, page.height), width: share(x1 - x0, page.width), height: share(y1 - y0, page.height) }} onClick={() => pick(piece)} />; })}
  </div>;
}

const NOTES = { comment: 'Comment', note: 'Footnote', header: '', quoted: 'From an earlier mail', attachment: 'Attached', formula: 'Formulas' };
function WrittenPage({ page, at, pick }) {
  return <div className={`dt-text ${page.kind}`}>
    {page.hidden && <p className="dt-hidden">{t('This sheet is hidden in the workbook.')}</p>}
    {!page.pieces.length && <p className="ag-muted">{t('Nothing on this')} {page.kind === 'sheet' ? 'sheet' : 'page'}.</p>}
    {page.pieces.map((piece, index) => {
      if (piece.kind === 'table') return <div className="dt-grid" key={index}><table><tbody>{piece.rows.map((row, line) => <tr key={line}>{piece.numbers && <th scope="row">{piece.numbers[line]}</th>}
        {row.map(cell => <td key={cell.id} id={`dt-${cell.id}`} colSpan={cell.span || undefined} className={`${marked(cell, at)} ${brief(cell.text)}`} title={cell.text ? STATE[cell.state] : undefined} onClick={() => cell.text && pick(cell)}>{cell.text}</td>)}</tr>)}</tbody></table></div>;
      const Tag = piece.kind === 'heading' ? 'h4' : piece.kind === 'picture' ? 'figure' : 'p';
      return <Tag key={piece.id} id={`dt-${piece.id}`} className={`${marked(piece, at)} ${piece.kind}`} title={STATE[piece.state]} onClick={() => pick(piece)}>
        {NOTES[piece.kind] && <b>{NOTES[piece.kind]}{piece.where?.cell ? ` on ${piece.where.cell}` : ''}: </b>}{piece.image ? <img src={piece.image} alt={piece.text} /> : null}{piece.kind === 'picture' && piece.image ? null : piece.text}</Tag>;
    })}
  </div>;
}

function Original({ result, at, page, setPage, pick }) {
  const pages = result.original;
  if (!pages) return <p className="ag-muted dt-none">{t('This kind of file cannot be read here, so there is nothing to show beside the MT file.')}</p>;
  const shown = pages[page] || pages[0], Page = shown.kind === 'pdf' ? PrintedPage : WrittenPage;
  return <><Page page={shown} at={at} pick={pick} />
    {pages.length > 1 && <nav className="dt-pages" aria-label={t('Pages of the original')}>
      <button type="button" disabled={!page} onClick={() => setPage(page - 1)} aria-label={t('Page before')}><ChevronLeft size={14} /></button>
      <span>{shown.title}{shown.hidden ? ' (hidden)' : ''}, {page + 1} of {pages.length}</span>
      <button type="button" disabled={page >= pages.length - 1} onClick={() => setPage(page + 1)} aria-label={t('Page after')}><ChevronRight size={14} /></button></nav>}</>;
}

const WHAT = { requirement: 'Rule', procedure_step: 'Step', parameter_value: 'Value', decision: 'Decision', figure: 'Figure', attachment: 'Attached', note: 'Note', warning: 'Warning', caution: 'Caution', table: 'Table' };
function Statement({ unit, at, pick, missing }) {
  const open = { id: `dt-unit-${unit.anchor}`, 'data-chosen': at.unit === unit.anchor || undefined, onClick: () => pick(unit) };
  if (['section', 'clause', 'procedure'].includes(unit.kind)) return <h4 {...open} style={{ marginLeft: unit.depth * 8 }}>{unit.title}</h4>;
  if (unit.kind === 'list') return null;
  const name = WHAT[unit.kind];
  return <div className={`dt-unit ${unit.kind} ${name ? 'said' : ''} ${missing ? 'lacks' : ''}`} {...open} style={{ marginLeft: Math.max(0, unit.depth - 1) * 8 }}>
    {name && <b>{unit.kind === 'table' || unit.kind === 'figure' ? `${name} ${unit.anchor}` : `${unit.anchor} ${unit.modality || [unit.state || unit.role, name.toLowerCase()].filter(Boolean).join(' ')}`} </b>}
    {unit.kind === 'message' ? <><b>{unit.title}</b><small>from {unit.header.from} to {unit.header.to}{unit.header.cc ? t(', copy to {cc}', { cc: unit.header.cc }) : ''}</small></>
      : unit.kind === 'table' ? <>{unit.title}<div className="dt-grid"><table><thead><tr>{unit.columns.map((column, index) => <th key={index}>{column}</th>)}</tr></thead>
        <tbody>{unit.rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column} className={brief(cell)}>{cell}</td>)}</tr>)}</tbody></table></div></> : <span>{unit.text || unit.title}</span>}
    {missing && <em>{t('The picture is not in the MT file.')}</em>}
    {unit.where && name && <small>from {unit.where}{whenLine(unit)}</small>}
  </div>;
}

function MtFile({ file, at, pick, patch, run, setNotice }) {
  const { result } = file, [look, setLook] = useState('statements'), [draft, setDraft] = useState(result.source);
  useEffect(() => { setDraft(result.source); }, [result]);
  useEffect(() => { if (at.unit) setLook('statements'); }, [at]);
  const bare = useMemo(() => new Set(result.gaps.filter(gap => gap.piece && gap.unit).map(gap => gap.unit)), [result]);
  const copy = () => navigator.clipboard.writeText(draft).then(() => setNotice('The MT text is copied.'), () => setNotice('The text could not be copied; select it and copy it by hand.'));
  return <section className="dt-pane"><header><h3>{t('MT file')}{result.edited ? t(', corrected by you') : ''}</h3>
    <div className="dt-switch" role="group" aria-label={t('How the MT file is shown')}>{[['statements', 'Statements'], ['text', 'MT text']].map(([id, label]) => <button type="button" key={id} aria-pressed={look === id} onClick={() => setLook(id)}>{label}</button>)}</div></header>
    {look === 'statements' ? <div className="dt-paper">{result.units.map((unit, index) => <Statement key={index} unit={unit} at={at} pick={pick} missing={bare.has(unit.anchor)} />)}</div>
      : <div className="dt-code"><textarea value={draft} onChange={event => setDraft(event.target.value)} spellCheck="false" aria-label={t('The MT text')} />
        {file.refused && <p className="ag-warning" role="alert">{file.refused}</p>}
        <div className="dt-tools"><button type="button" className="button" disabled={file.reading || draft === result.source} onClick={() => { patch(file.key, { refused: '' }); run(file.key, draft); }}>{t('Count again')}</button>
          <button type="button" className="button" disabled={file.reading || (!result.edited && draft === result.source)} onClick={() => { patch(file.key, { refused: '' }); setDraft(result.source); if (result.edited && file.byClaude) patch(file.key, { result: file.byClaude }); else if (result.edited) run(file.key); }}><RotateCcw size={13} /> {t('Undo my changes')}</button>
          <button type="button" className="button" onClick={copy}><Copy size={13} /> {t('Copy')}</button></div></div>}
  </section>;
}

function AskClaude({ file, run, patch }) {
  const { result } = file, offer = result.claude, [model, setModel] = useState(held.model || offer?.models[0]?.id || '');
  if (!offer) return null;
  const choose = event => { held.model = event.target.value; setModel(event.target.value); };
  return <div className="dt-agent" role="group" aria-label={t('Find statements with Claude')}>
    <button type="button" className="button" disabled={!!offer.why || file.reading} onClick={() => run(file.key, undefined, model)}><Sparkles size={13} aria-hidden="true" /> {file.byClaude ? t('Ask Claude again') : t('Find statements with Claude')}</button>
    <select value={model} onChange={choose} disabled={!!offer.why || file.reading} aria-label={t('Which Claude model')}>{offer.models.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select>
    {file.byClaude && <button type="button" className="button" disabled={file.reading} onClick={() => { patch(file.key, { byClaude: null }); run(file.key); }}>{t('Back to the simple rules')}</button>}
    {file.asking ? <span role="status">{t('Claude is reading {name}. This can take a minute or more.', { name: result.name })}</span> : file.unanswered ? <span className="dt-refused" role="alert">{file.unanswered}</span>
      : offer.why ? <span>{offer.why}</span> : file.byClaude ? <span>{agentLine(file.byClaude.agent)}</span> : <span>{t('This sends the words of this file to Anthropic. Use it only for files you may share.')}</span>}
  </div>;
}

function Counted({ file, names, go, choose }) {
  const { result } = file, look = file.byClaude?.agent.look || [], { counts } = result, led = names.filter(row => row.to && !row.to.own);
  const rows = counts ? [['Numbers kept', `${counts.numbers_kept} of ${counts.numbers}`, counts.numbers_kept === counts.numbers], ['Texts kept', `${counts.texts_kept} of ${counts.texts}`, counts.texts_kept === counts.texts],
    ['Values with a unit', counts.with_unit], ...(names.length ? [['Names that lead to a dropped file', `${led.length} of ${names.length}`]] : [])] : [];
  return <aside className="dt-side">
    {rows.length > 0 && <><h3>{t('Counted')}</h3><dl>{rows.map(([label, value, whole]) => <div key={label}><dt>{label}</dt><dd className={whole === false ? 'short' : ''}>{value}</dd></div>)}</dl></>}
    {look.length > 0 && <><h3>{t('Claude: to look at')}</h3><ul className="dt-gaps">{look.map((row, index) => <li key={index}><button type="button" disabled={!row.unit} onClick={() => go({ unit: row.unit })}><b>{row.title}</b><span>{row.text}</span></button></li>)}</ul></>}
    <h3>{t('Gaps')}</h3>
    {!result.gaps.length && <p className="ag-muted">{t('Nothing was found missing.')}</p>}
    <ul className="dt-gaps">{result.gaps.map((gap, index) => <li key={index}><button type="button" disabled={!gap.piece && !gap.unit} onClick={() => go(gap)}><b>{gap.title}</b>{gap.text && <span>{gap.text}</span>}{gap.where && <small>{gap.where}</small>}</button></li>)}</ul>
    {names.length > 0 && <><h3>{t('Names found')}</h3><ul className="dt-names">{names.map(row => <li key={row.name}><button type="button" onClick={() => go({ unit: row.unit })} title={`${row.times} time${row.times === 1 ? '' : 's'}, first at ${row.where || 'the start'}`}>{row.name}</button>
      {row.to?.own ? <span>{t('in this list')}</span> : row.to ? <button type="button" className="to" onClick={() => choose(row.to.file)}>{row.to.as === 'part' ? t('a part in') : t('the file')} {row.to.name}</button> : <span>{t('not dropped here')}</span>}</li>)}</ul></>}
  </aside>;
}

function Trial({ file, files, choose, run, patch, setNotice }) {
  const { result } = file, [at, setAt] = useState({}), [page, setPage] = useState(0);
  const names = useMemo(() => leads(result, files), [result, files]);
  const show = (id, unit) => window.requestAnimationFrame(() => {
    if (id) reveal(document.getElementById(`dt-${id}`), { block: 'center', behavior: 'smooth' });
    if (unit) reveal(document.getElementById(`dt-unit-${unit}`), { block: 'center', behavior: 'smooth' });
  });
  const go = ({ piece = '', unit = '' }) => {
    const id = piece || pieceOf(result.original, unit), where = pageOf(result.original, id);
    if (where >= 0) setPage(where);
    setAt({ piece: id, unit });
    show(id, unit);
  };
  const mt = <MtFile file={file} at={at} pick={unit => go({ unit: unit.anchor })} patch={patch} run={run} setNotice={setNotice} />;
  return <div className="dt-trial" aria-busy={file.reading || undefined}>
    <div className="dt-top"><ol className="dt-steps">{result.steps.map((step, index) => <li key={step.id} className={step.state}><b>{index + 1} {step.label}</b><span>{step.said}</span><small>{step.by}</small></li>)}</ol>
      <AskClaude file={file} run={run} patch={patch} /></div>
    <div className="dt-sides">
      <section className="dt-pane"><header><h3>{t('Original')}{result.title ? <span> {result.name}</span> : null}</h3></header>
        <div className="dt-paper grey"><Original result={result} at={at} page={page} setPage={setPage} pick={piece => { setAt({ piece: piece.id, unit: piece.unit || '' }); show('', piece.unit); }} /></div></section>
      {mt}
    </div>
    <Counted file={file} names={names} go={go} choose={choose} />
  </div>;
}

export default function DocumentsTrial({ setNotice, command }) {
  const { files, chosen, choose, add, remove, clear, run, patch } = useFiles();
  const [over, setOver] = useState(false), picker = useRef(null);
  const file = files.find(row => row.key === chosen) || null;
  useCommand(command, true, name => { if (name === 'open') picker.current?.click(); if (name === 'clear') clear(); });
  const drop = event => { event.preventDefault(); event.stopPropagation(); setOver(false); add([...(event.dataTransfer?.files || [])]); };
  const hold = event => { event.preventDefault(); event.stopPropagation(); setOver(true); };
  return <div className="dt" onDragOver={hold} onDragLeave={() => setOver(false)} onDrop={drop}>
    <div className="dt-files">
      <button type="button" className={`dt-drop ${over ? 'over' : ''}`} onClick={() => picker.current?.click()}><FileUp size={18} aria-hidden="true" /><b>{t('Drop documents here')}</b><span>{t('or press to choose them')}</span><span>{t('Nothing is saved to the project')}</span></button>
      <input ref={picker} type="file" multiple hidden aria-label={t('Documents to try')} onChange={event => { const list = [...event.target.files]; event.target.value = ''; add(list); }} />
      <ul>{files.map(row => <li key={row.key} className={row.key === chosen ? 'chosen' : ''}><button type="button" onClick={() => choose(row.key)} aria-current={row.key === chosen || undefined}><b>{row.name}</b><span>{standing(row)}</span></button>
        <button type="button" className="dt-away" aria-label={t('Take away {name}', { name: row.name })} title={t('Take it away')} onClick={() => remove(row.key)}><X size={13} /></button></li>)}</ul>
    </div>
    {file?.result ? <Trial key={file.key} file={file} files={files} choose={choose} run={run} patch={patch} setNotice={setNotice} />
      : <div className="dt-empty">{file?.error ? <><h3>{t('{name} could not be read', { name: file.name })}</h3><p className="ag-warning">{file.error}</p></> : file ? <p>{t('Reading {name}…', { name: file.name })}</p>
        : <><h3>{t('See what an MT file keeps of a document')}</h3><p>{t('Drop a PDF, a Word or Excel file, or an email. Its MT file is shown beside it, with everything that was left out marked and counted.')}</p>
          <p className="ag-muted">{t('Programs and simple rules do the work on this computer. If you ask for it, Claude finds the statements of a file instead.')}</p></>}</div>}
  </div>;
}

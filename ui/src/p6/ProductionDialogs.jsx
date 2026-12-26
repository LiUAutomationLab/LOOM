import React, { useEffect, useMemo, useRef, useState } from 'react';   // eslint-disable-line no-unused-vars
import { ArrowDown, ArrowUp, Download } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { exportUrl } from '../actions.js';
import { downloadFile } from '../downloadFile.js';
import { CAM_DEFAULTS, EOL, MODES, POSTS, filamentText, simSummary, gcodePaths, parseCsv, productionQuery, readProduction, saveProduction } from './productionPrefs.js';
import { t } from '../i18n/index.js';

// Production dialogs (Production audit 2026-12-18): the shop and the batch every output uses (P2, PRD-006/029/047), the milling options with a view
// of the toolpath (P3, PRD-017/018), the output preview that shows a table, a layout or a toolpath before it is saved (P7, PRD-045/026), the print
// file and the packaging figures (P5, PRD-022/032). Each takes `Frame` from P6Dialogs so they look alike.

const fetchText = async (path, format, query) => {
  const response = await fetch(exportUrl(path, format, query), { headers: { 'X-Mesh-Quality': 'coarse' } });
  const text = await response.text();
  if (!response.ok) { let message = text; try { message = JSON.parse(text).error || text; } catch { /* plain text */ } throw new Error(message || `the server answered ${response.status}`); }
  return text;
};
const stem = path => path.split('/').pop().replace(/\.mt$/, '');
const save = (sourcePath, format, notify, fail, extension) => downloadFile(exportUrl(sourcePath, format, productionQuery(format)), `${stem(sourcePath)}.${extension}`,
  { notify, fail: message => fail([message]) });

// ---------------------------------------------------------------- shop and batch
export function ShopDialog({ Frame, onClose, notify }) {
  const [state, setState] = useState(readProduction()), [shops, setShops] = useState(null), [problem, setProblem] = useState('');
  useEffect(() => { api('/api/p6/rules?pack=shop').then(data => setShops(data.rules || [])).catch(failure => setProblem(failure.message)); }, []);
  const chosen = (shops || []).find(row => row.name === state.shop) || (shops || [])[0];
  const values = chosen?.values || {};
  const rate = (key, unit) => values[key] != null && <tr key={key}><td>{key.replace(/_/g, ' ')}</td><td><code>{Array.isArray(values[key]) ? values[key].join(' x ') : values[key]}</code> {unit}</td></tr>;
  const keep = () => { saveProduction(state); notify(`Production: shop ${state.shop}, ${state.quantity} made. Cost, nest, cut plan and route use them.`); onClose(); };
  return <Frame title={t('Shop and batch')} onClose={onClose} info="The cost, nest, cut plan, route, footprint, kerf DXF and G-code are worked out for this shop and this many products; the footprint also for the transport and end of life chosen here. Shops are in User Library/Specs/shop.json: Edit shops adds your own rates.">
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    <label>{t('Shop')}<select aria-label={t('Shop')} value={state.shop} onChange={event => setState({ ...state, shop: event.target.value })}>
      {(shops || [{ name: 'default' }]).map(row => <option key={row.name} value={row.name}>{row.values?.label || row.name}</option>)}</select></label>
    <label>{t('Products made')}<input aria-label={t('Products made')} type="number" min="1" step="1" value={state.quantity} onChange={event => setState({ ...state, quantity: event.target.value })} /></label>
    {Number(state.quantity) < 1 && <p className="three-group-error" role="alert">{t('Make at least 1.')}</p>}
    <fieldset className="production-grid"><legend>{t('Footprint')}</legend>
      <label>{t('Transport km')}<input aria-label={t('Transport km')} type="number" min="0" step="50" value={state.lca.distance_km} onChange={event => setState({ ...state, lca: { ...state.lca, distance_km: event.target.value } })} /></label>
      <label>{t('By')}<select aria-label={t('Transport by')} value={state.lca.mode} onChange={event => setState({ ...state, lca: { ...state.lca, mode: event.target.value } })}>{MODES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>{t('End of life')}<select aria-label={t('End of life')} value={state.lca.eol} onChange={event => setState({ ...state, lca: { ...state.lca, eol: event.target.value } })}>{EOL.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
    </fieldset>
    {chosen && <table className="parameter-table"><tbody>
      {rate('currency', '')}{rate('material_per_kg', 'per kg, for a material with no price')}{rate('laser_per_m', 'per m')}{rate('bend', 'per bend')}{rate('weld_per_m', 'per m')}
      {rate('machining_per_h', 'per h')}{rate('print_per_h', 'per h')}{rate('mould_tool', 'per mould')}{rate('overhead', 'share')}{rate('kerf_mm', 'mm')}{rate('sheet_mm', 'mm')}{rate('bar_mm', 'mm')}{rate('rapid_mm_min', 'mm/min, the milling machine\'s rapid moves')}
      {Array.isArray(values.shift) && <tr key="shift"><td>shift</td><td><code>{values.shift.map(hour => `${String(Math.floor(hour)).padStart(2, '0')}:${String(Math.round(hour % 1 * 60)).padStart(2, '0')}`).join(' to ')}</code> {t('on working days, for the work orders')}</td></tr>}
      {values.work_centres && <tr key="centres"><td>{t('work centres')}</td><td><code>{Object.entries(values.work_centres).map(([centre, count]) => `${centre} ${count}`).join(', ')}</code> {t('stations (others 1)')}</td></tr>}
    </tbody></table>}
    <div className="p6-buttons">
      <button type="button" className="button" onClick={() => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'rules:shop' } })); }}>{t('Edit shops')}</button>
      <button type="button" className="button primary" disabled={Number(state.quantity) < 1} onClick={keep}>{t('Use')}</button>
    </div>
  </Frame>;
}

// ---------------------------------------------------------------- milling
function Toolpath({ text }) {
  const { cuts, rapids } = useMemo(() => gcodePaths(text), [text]);
  const all = [...cuts.flat(), ...rapids.flat()];
  if (!all.length) return <p className="dialog-hint">{t('No moves to draw.')}</p>;
  const xs = all.map(p => p[0]), ys = all.map(p => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const pad = Math.max(x1 - x0, y1 - y0) * 0.05 + 1;
  const d = list => list.map(line => 'M' + line.map(p => `${p[0].toFixed(2)} ${(-p[1]).toFixed(2)}`).join('L')).join('');
  return <svg className="production-toolpath" role="img" aria-label={t('Toolpath seen from above')} viewBox={`${x0 - pad} ${-y1 - pad} ${x1 - x0 + 2 * pad} ${y1 - y0 + 2 * pad}`} preserveAspectRatio="xMidYMid meet">
    <path d={d(rapids)} fill="none" stroke="var(--muted, #999)" strokeWidth={pad / 20} strokeDasharray={`${pad / 6} ${pad / 6}`} vectorEffect="non-scaling-stroke" />
    <path d={d(cuts)} fill="none" stroke="var(--accent, #1c7ed6)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
  </svg>;
}

export function CamDialog({ Frame, sourcePath, onClose, notify, fail }) {
  const [cam, setCam] = useState(readProduction().cam), [text, setText] = useState(''), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const field = (key, label, extra = {}) => <label key={key}>{label}<input aria-label={label} type="number" value={cam[key]} onChange={event => setCam({ ...cam, [key]: event.target.value })} {...extra} /></label>;
  const query = () => { const kept = saveProduction({ ...readProduction(), cam }); return productionQuery('camgcode', kept); };
  const preview = async () => { setBusy(true); setProblem(''); try { setText(await fetchText(sourcePath, 'camgcode', query())); } catch (failure) { setProblem(failure.message); setText(''); } finally { setBusy(false); } };
  const [checked, setChecked] = useState(''), [setup, setSetup] = useState('');
  const simulate = async () => {   // the stock cut along the program, checked against the part, and the setup sheet (Production audit PRD-018)
    setBusy(true); setProblem('');
    try { const q = query(); const [svg, sheet] = await Promise.all([fetchText(sourcePath, 'camsim', q), fetchText(sourcePath, 'camsetup', q)]); setChecked(svg); setSetup(sheet); }
    catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  const summary = simSummary(checked);
  const lines = text.split('\n'), moves = lines.filter(line => /^G[0-3]\b/.test(line)).length, left = lines.filter(line => /narrower than|tabs fit|not milled/.test(line));
  const cycle = (lines.find(line => line.startsWith('(cycle time')) || '').replace(/[()]/g, '');
  return <Frame title={t('Milling G-code')} wide onClose={onClose} info="2.5D milling of the solid parts: pockets, holes and the outline with holding tabs, each part beside the last on one work zero at the top front left. Simulate cuts a height map of the stock along the program and compares it with the part: gouges, material left and rapid moves through the stock. It is 2.5D and does not model the holder or the machine: check a first part with care.">
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    <div className="production-grid">
      <label>{t('Machine')}<select aria-label={t('Machine')} value={cam.post} onChange={event => setCam({ ...cam, post: event.target.value })}>{POSTS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      {field('tool', 'Tool diameter mm', { min: 0.1, step: 0.5 })}{field('spindle', 'Spindle rpm (0: from the material)', { min: 0, step: 100 })}
      {field('stepdown', 'Step down mm', { min: 0.1, step: 0.5 })}{field('stepover', 'Step over (share of the tool)', { min: 0.05, max: 1, step: 0.05 })}
      {field('feed', 'Feed mm/min', { min: 1, step: 50 })}{field('plunge', 'Plunge feed mm/min', { min: 1, step: 50 })}
      {field('tabs', 'Holding tabs per outline', { min: 0, step: 1 })}{field('tabheight', 'Tab height mm', { min: 0, step: 0.5 })}{field('through', 'Cut below the bottom mm', { min: 0, step: 0.1 })}
    </div>
    <div className="p6-buttons">
      <button type="button" className="button" onClick={() => setCam({ ...CAM_DEFAULTS })}>{t('Defaults')}</button>
      <button type="button" className="button" disabled={busy} onClick={preview}>{busy ? t('Working…') : t('Show toolpath')}</button>
      <button type="button" className="button" disabled={busy} onClick={simulate}>{t('Simulate and setup sheet')}</button>
      <button type="button" className="button primary" onClick={() => { query(); onClose(); save(sourcePath, 'camgcode', notify, fail, 'nc'); }}><Download size={14} />{t('Save G-code')}</button>
    </div>
    {summary && <p className={summary.gouge_mm2 || summary.rapid_crashes ? 'three-group-error' : 'dialog-hint'} role="status">
      {summary.gouge_mm2 ? `Cuts into the part over ${summary.gouge_mm2} mm2, up to ${summary.gouge_depth_mm} mm deep. ` : summary.rapid_crashes ? `${summary.rapid_crashes} rapid moves run through the stock. ` : 'No gouges and no rapid moves through the stock. '}
      {t('Cycle time about')} {summary.cycle_min} {t('min;')} {summary.removed_cm3} {t('cm3 removed;')} {summary.left_cm3} {t('cm3 left on the part (inner corners under the tool radius).')}</p>}
    {checked && <div className="production-svg"><img alt={t('Milling simulation')} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(checked)}`} /></div>}
    {setup && <><h4>{t('Setup sheet')}</h4><Table text={setup} /><button type="button" className="button" onClick={() => save(sourcePath, 'camsetup', notify, fail, 'csv')}><Download size={14} />{t('Save setup sheet')}</button></>}
    {text && <>
      <p className="dialog-hint" role="status">{moves} moves{cycle ? `, ${cycle}` : ''}. Blue: cutting; dashed: rapid moves above the part.</p>
      {left.length > 0 && <ul className="production-left">{left.slice(0, 6).map(line => <li key={line}>{line.replace(/[()]/g, '')}</li>)}</ul>}
      <Toolpath text={text} />
    </>}
  </Frame>;
}

// ---------------------------------------------------------------- preview of an output
export const PREVIEWS = [
  ['build', 'Product table', 'csv'], ['buy', 'Shopping list', 'csv'], ['steps', 'Work steps', 'csv'], ['nestbest', 'Nest on the best sheets', 'svg'], ['cost', 'Cost estimate', 'csv'], ['route', 'Route (bill of process)', 'csv'], ['workorders', 'Work orders (planned)', 'csv'], ['shopcheck', 'Shop check', 'csv'], ['bom', 'Bill of materials', 'csv'],
  ['cutlist', 'Cut list', 'csv'], ['cutplan', 'Cut plan', 'csv'], ['sheetlist', 'Sheet cut list', 'csv'], ['bends', 'Bend table', 'csv'], ['weldtable', 'Weld table', 'csv'],
  ['nestcsv', 'Nest table', 'csv'], ['nest', 'Nest layout', 'svg'], ['moldcheck', 'Mould check', 'csv'], ['radiuscheck', 'Radius check', 'csv'], ['lca', 'Material footprint', 'csv'],
  ['decals', 'Decal list', 'csv'], ['decalsheet', 'Decal artwork at print size', 'svg'], ['camgcode', 'Milling G-code', 'nc'],
  ['camsim', 'Milling simulation', 'svg'], ['camsetup', 'Milling setup sheet', 'csv'],
];
const MARKABLE = new Set(['shopcheck', 'moldcheck', 'radiuscheck', 'camgcode']);   // checks that can mark faces and places on the model
const STATUS = { fail: 'cannot be made as it is', warn: 'costly or risky', ok: 'fine', 'n/a': 'does not apply' };

function Table({ text, wrap = false }) {
  const { header, rows, notes } = parseCsv(text);
  const status = header.indexOf('status');
  return <>
    <div className={`production-table${wrap ? ' production-build production-list' : ''}`}><table className="parameter-table"><thead><tr>{header.map(cell => <th key={cell}>{cell.replace(/_/g, ' ')}</th>)}</tr></thead>
      <tbody>{rows.slice(0, 300).map((row, index) => <tr key={index} className={status >= 0 ? `production-${row[status]?.replace('/', '')}` : ''}>
        {row.map((cell, k) => <td key={k} title={k === status ? STATUS[cell] : undefined}>{k === status && STATUS[cell] ? <span className={`production-status production-${cell.replace('/', '')}`}>{cell}</span> : cell}</td>)}</tr>)}</tbody></table></div>
    {rows.length > 300 && <p className="dialog-hint">{t('The first 300 of {length} rows; save the file for all.', { length: rows.length })}</p>}
    {notes.map(note => <p key={note} className="dialog-hint">{note}</p>)}
  </>;
}

export function PreviewDialog({ Frame, sourcePath, target, onClose, notify, fail }) {
  const [format, setFormat] = useState(target?.format || 'cost'), [text, setText] = useState(''), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const kind = (PREVIEWS.find(row => row[0] === format) || [])[2] || 'csv';
  useEffect(() => {
    let gone = false;
    setBusy(true); setProblem(''); setText('');
    fetchText(sourcePath, format, productionQuery(format)).then(data => { if (!gone) setText(data); }).catch(failure => { if (!gone) setProblem(failure.message); }).finally(() => { if (!gone) setBusy(false); });
    return () => { gone = true; };
  }, [sourcePath, format]);
  const production = readProduction();
  const [marked, setMarked] = useState(null), [peek, setPeek] = useState(false), drawn = useRef(false);   // peek: the dialog folded to a bar so the marked model shows
  const markable = MARKABLE.has(format);
  const clearMarks = () => {   // only our own marks: an overlay another panel drew stays
    if (drawn.current) window.dispatchEvent(new CustomEvent('mt-analysis-overlay', { detail: null }));
    drawn.current = false; setMarked(null); setPeek(false);
  };
  useEffect(() => clearMarks, [format]);   // a new output, or the dialog closed: the marks go
  const showMarks = async () => {   // the faces and places the check names, coloured in the 3D view (Production audit PRD-026)
    setBusy(true); setProblem('');
    try {
      const data = JSON.parse(await fetchText(sourcePath, 'checkmarks', { ...productionQuery(format), check: format }));
      window.dispatchEvent(new CustomEvent('mt-analysis-overlay', { detail: data.overlay }));
      drawn.current = true; setMarked(data); setPeek(true);
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  const markNote = marked && `${marked.faces ? `${marked.faces} face(s) coloured` : 'No face named'}, ${marked.found.length} finding(s) marked: red cannot be made as it is, amber is costly or risky.`;
  // while the marks show, the dialog folds to a bar: the model stays in view, the table one click away
  if (peek && marked) return <div className="production-marks" role="dialog" aria-label={t('Check marks on the model')}>
    <span>{markNote}</span>
    <button type="button" className="button" onClick={() => setPeek(false)}>{t('Back to the table')}</button>
    <button type="button" className="button" onClick={() => { clearMarks(); onClose(); }}>{t('Clear the marks')}</button>
  </div>;
  return <Frame title={t('Preview')} wide onClose={() => { clearMarks(); onClose(); }} info="See an output before you save it. Cost, nest, cut plan and route are for the shop and the number of products in Shop and batch.">
    <div className="production-head">
      <label>{t('Output')}<select aria-label={t('Output')} value={format} onChange={event => setFormat(event.target.value)}>{PREVIEWS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <span className="dialog-hint">{t('Shop {shop}, {quantity} made', { shop: production.shop, quantity: production.quantity })}</span>
      {target?.from === 'build' && <button type="button" className="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'make:build' } }))}>{t('Back to the product table')}</button>}
      {format === 'buy' && <button type="button" className="button" disabled={!text} onClick={() => setFormat('nestbest')}>{t('Nest on the best sheets')}</button>}
      {format === 'nestbest' && <button type="button" className="button" onClick={() => setFormat('buy')}>{t('Shopping list')}</button>}
      {markable && (marked ? <><button type="button" className="button" onClick={() => setPeek(true)}>{t('See the model')}</button><button type="button" className="button" onClick={clearMarks}>{t('Clear the marks')}</button></>
        : <button type="button" className="button" disabled={busy} onClick={showMarks}>{t('Show on the model')}</button>)}
      <button type="button" className="button primary" disabled={!text} onClick={() => save(sourcePath, format, notify, fail, kind)}><Download size={14} />{t('Save')}</button>
    </div>
    {marked && <p className="dialog-hint" role="status">{markNote}</p>}
    {busy && <p className="dialog-hint" role="status">{t('Working… (the first output of a model builds it)')}</p>}
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {text && kind === 'csv' && <Table text={text} wrap={format === 'buy' || format === 'steps'} />}
    {text && kind === 'svg' && <div className="production-svg"><img alt={format} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(text)}`} /></div>}
    {text && kind === 'nc' && <Toolpath text={text} />}
  </Frame>;
}

// ---------------------------------------------------------------- work steps: the parts, then putting them together
/** The rows of the steps file under their stages: [{ stage, steps: [{ step, do, tools, minutes, note, move: ['up'] }] }]. */
export function readSteps(text) {
  const { header, rows, notes } = parseCsv(text), stages = [];
  for (const cells of rows) {
    const row = Object.fromEntries(header.map((name, k) => [name, cells[k] || '']));
    if (stages.at(-1)?.stage !== row.stage) stages.push({ stage: row.stage, steps: [] });
    stages.at(-1).steps.push({ ...row, move: row.move.split(' ').filter(Boolean) });
  }
  return { stages, notes };
}

export function StepsDialog({ Frame, sourcePath, unsaved, onClose, notify, fail }) {
  const [text, setText] = useState(''), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false), [again, setAgain] = useState(0), [last, setLast] = useState(null);
  useEffect(() => {
    let gone = false;
    fetchText(sourcePath, 'steps', productionQuery('steps')).then(data => { if (!gone) { setText(data); setBusy(false); } }).catch(failure => { if (!gone) { setProblem(failure.message); setBusy(false); } });
    return () => { gone = true; };
  }, [sourcePath, again]);
  const send = async (path, body, then) => {   // the order is saved in the assembly's own file; an open file follows the disk (diskWatch.js)
    setBusy(true); setProblem('');
    try { then(await api(path, { method: 'POST', body: JSON.stringify(body) })); setAgain(count => count + 1); }
    catch (failure) { setProblem(failure.message); setBusy(false); }
  };
  const move = (row, way) => send('/api/p6/build/move', { source_path: sourcePath, step: row?.step, do: row?.do, way, query: productionQuery('steps') }, setLast);
  const undo = () => send('/api/p6/build/undo', { written: last.written }, () => setLast(null));
  const production = readProduction();
  const { stages, notes } = useMemo(() => readSteps(text), [text]);
  return <Frame title={t('Work steps')} wide onClose={onClose} info="First each part that is made, then how the parts go together. The order comes from the MT code and from which parts touch. The arrows change it, and the order is written to the assembly's MT code.">
    <div className="production-head">
      <span className="dialog-hint">{t('Shop {shop}, {quantity} made', { shop: production.shop, quantity: production.quantity })}</span>
      <button type="button" className="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'make:build' } }))}>{t('Back to the product table')}</button>
      {notes.includes('An order you set is used.') && <button type="button" className="button" disabled={busy || unsaved} onClick={() => move(null, 'reset')}>{t('Work out the order again')}</button>}
      <button type="button" className="button primary" disabled={!text} onClick={() => save(sourcePath, 'steps', notify, fail, 'csv')}><Download size={14} />{t('Save')}</button>
    </div>
    {!text && !problem && <p className="dialog-hint" role="status">{t('Working… A large product takes longer the first time: it is measured which parts touch.')}</p>}
    {unsaved && <p className="dialog-hint" role="status">{t('Save the model to change the order: it is written to the MT files.')}</p>}
    {last?.written.length > 0 && <p className="dialog-hint production-written" role="status">{t('The order is written to {files}.', { files: last.written.map(row => row.path.replace(/^User Library\//, '')).join(', ') })}
      <button type="button" className="button" disabled={busy} onClick={undo}>{t('Undo')}</button></p>}
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {text && <div className="production-table production-build production-steps"><table className="parameter-table"><thead><tr>
      {['Step', 'What to do', 'Tools', 'Minutes', 'Note', 'Order'].map(name => <th key={name}>{t(name)}</th>)}</tr></thead>
      {stages.map(({ stage, steps }) => <tbody key={stage}><tr><th colSpan={6} scope="rowgroup">{stage}</th></tr>
        {steps.map(row => <tr key={row.step}><td>{row.step}</td><td>{row.do}</td><td>{row.tools}</td><td>{row.minutes}</td><td>{row.note}</td>
          <td className="production-move">{[['up', ArrowUp, 'Move step {step} up'], ['down', ArrowDown, 'Move step {step} down']].map(([way, Icon, label]) => row.move.includes(way)
            && <button key={way} type="button" title={t(label, { step: row.step })} aria-label={t(label, { step: row.step })} disabled={busy || unsaved} onClick={() => move(row, way)}><Icon size={14} /></button>)}</td></tr>)}</tbody>)}</table></div>}
    {notes.map(note => <p key={note} className="dialog-hint">{note}</p>)}
  </Frame>;
}

// ---------------------------------------------------------------- build: the whole product in one table
const KNOWN = { stated: ['Stated', 'ok'], guessed: ['Guessed', 'na'], choose: ['Choose', 'warn'] };
const MAKE = { make: 'Made', buy: 'Bought', choose: 'To choose' };

/** 'Laser cut: the outline in one go | Bought: ...' as [{ word, why }]. */
export const readChoices = text => (text || '').split(' | ').filter(Boolean).map(piece => { const at = piece.indexOf(': '); return { word: piece.slice(0, at), why: piece.slice(at + 2) }; });

// The process of a part: its suitable ways in a list, each with its reason, or plain text when nothing is left to choose
function ProcessCell({ part, disabled, onChoose }) {
  const choices = readChoices(part.choices);
  if (!choices.length) return t(part.process);
  const now = choices.find(row => row.word === part.process && part.known === 'stated');
  return <select aria-label={t('Process of {part}', { part: part.part })} title={now?.why && t(now.why)} disabled={disabled} value={now ? now.word : ''} onChange={event => event.target.value && onChoose(part, event.target.value)}>
    {!now && <option value="">{part.known === 'guessed' ? t('{process} (guessed)', { process: t(part.process) }) : t(part.process)}</option>}
    {choices.map(row => <option key={row.word} value={row.word}>{t(row.word)}: {t(row.why)}</option>)}</select>;
}

export function BuildDialog({ Frame, sourcePath, unsaved, onClose, notify, fail }) {
  const [text, setText] = useState(''), [problem, setProblem] = useState(''), [show, setShow] = useState('all');
  const [again, setAgain] = useState(0), [busy, setBusy] = useState(false), [last, setLast] = useState(null);
  useEffect(() => {
    let gone = false;
    fetchText(sourcePath, 'build', productionQuery('build')).then(data => { if (!gone) { setText(data); setBusy(false); } }).catch(failure => { if (!gone) { setProblem(failure.message); setBusy(false); } });
    return () => { gone = true; };
  }, [sourcePath, again]);
  const send = async (path, body, then) => {   // the pick is saved in the part's own file; an open file follows the disk (diskWatch.js)
    setBusy(true); setProblem('');
    try { then(await api(path, { method: 'POST', body: JSON.stringify(body) })); setAgain(count => count + 1); }
    catch (failure) { setProblem(failure.message); setBusy(false); }
  };
  const choose = (part, process) => send('/api/p6/build/choose', { source_path: sourcePath, item: part.item, part: part.part, process, query: productionQuery('build') }, setLast);
  const undo = () => send('/api/p6/build/undo', { written: last.written }, () => setLast(null));
  const production = readProduction();
  const { header, rows, notes } = useMemo(() => parseCsv(text), [text]);
  const parts = rows.map(row => Object.fromEntries(header.map((name, k) => [name, row[k] || ''])));
  const count = word => parts.filter(part => part.make_or_buy === word).length;
  const shown = parts.filter(part => show === 'all' || part.make_or_buy === show);
  const go = format => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'make:preview', target: { format, from: 'build' } } }));
  const named = format => t((PREVIEWS.find(row => row[0] === format) || [])[1] || format);
  return <Frame title={t('Product table')} wide onClose={onClose} info="One row for each different part of the open model. Known says where the process comes from: stated in the MT code or the project folders, or guessed from the shape and material. Nothing in the model is changed.">
    <div className="production-head">
      <label>{t('Show')}<select aria-label={t('Show')} value={show} onChange={event => setShow(event.target.value)}>
        <option value="all">{t('All parts')} ({parts.length})</option>{Object.entries(MAKE).map(([value, label]) => <option key={value} value={value}>{t(label)} ({count(value)})</option>)}</select></label>
      <span className="dialog-hint">{t('Shop {shop}, {quantity} made', { shop: production.shop, quantity: production.quantity })}</span>
      <button type="button" className="button" disabled={!text} onClick={() => go('buy')}>{t('Shopping list')}</button>
      <button type="button" className="button" disabled={!text} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'make:steps' } }))}>{t('Work steps')}</button>
      <button type="button" className="button primary" disabled={!text} onClick={() => save(sourcePath, 'build', notify, fail, 'csv')}><Download size={14} />{t('Save')}</button>
    </div>
    {!text && !problem && <p className="dialog-hint" role="status">{t('Working… (the first output of a model builds it)')}</p>}
    {unsaved && <p className="dialog-hint" role="status">{t('Save the model to choose a process: the choice is written to the MT files.')}</p>}
    {last && <p className="dialog-hint production-written" role="status">{t('{part}: {process}, written to {files}.', { part: last.part, process: t(last.process), files: last.written.map(row => row.path.replace(/^User Library\//, '')).join(', ') })}
      <button type="button" className="button" disabled={busy} onClick={undo}>{t('Undo')}</button></p>}
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {text && <div className="production-table production-build"><table className="parameter-table"><thead><tr>
      {['Part', 'Count', 'Made or bought', 'Material', 'Process', 'Stock', 'Known', 'See'].map(name => <th key={name}>{t(name)}</th>)}</tr></thead>
      <tbody>{shown.map(part => { const [word, tone] = KNOWN[part.known] || [part.known, 'na']; return <tr key={part.item} className={`production-${tone}`}>
        <td>{part.item}. {part.part}{part.description && <small>{part.description}</small>}</td>
        <td>{part.quantity}{part.batch !== part.quantity && <small>{t('{count} in the batch', { count: part.batch })}</small>}</td>
        <td>{t(MAKE[part.make_or_buy] || part.make_or_buy)}</td><td>{part.material || t('None')}</td><td><ProcessCell part={part} disabled={busy || unsaved} onChoose={choose} /></td><td>{part.stock}</td>
        <td><span className={`production-status production-${tone}`}>{t(word)}</span><small>{part.why}</small></td>
        <td>{part.see.split(' ').filter(Boolean).map(format => <button key={format} type="button" className="production-link" onClick={() => go(format)}>{named(format)}</button>)}</td></tr>; })}</tbody></table></div>}
    {notes.map(note => <p key={note} className="dialog-hint">{note}</p>)}
  </Frame>;
}

// ---------------------------------------------------------------- print (3D printing)
export function PrintDialog({ Frame, sourcePath, onClose, notify, fail }) {
  const [report, setReport] = useState(null), [problem, setProblem] = useState(''), [slicers, setSlicers] = useState([]), [sliced, setSliced] = useState(null), [slicing, setSlicing] = useState(false);
  useEffect(() => { fetchText(sourcePath, 'analysis', { clearance: '0', sameGroup: 'ignore' }).then(text => setReport(JSON.parse(text))).catch(failure => setProblem(failure.message)); }, [sourcePath]);
  useEffect(() => { api('/api/p6/slicers').then(data => setSlicers((data.slicers || []).filter(name => name !== 'Cura')), () => setSlicers([])); }, []);
  const slice = async () => {   // the real time and filament, from the slicer's own command line
    setSlicing(true); setProblem('');
    try { setSliced(await api('/api/p6/slice', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, slicer: slicers[0] }) })); }
    catch (failure) { setProblem(failure.message); } finally { setSlicing(false); }
  };
  const hours = seconds => seconds == null ? '?' : seconds >= 3600 ? `${Math.floor(seconds / 3600)} h ${Math.round(seconds % 3600 / 60)} min` : `${Math.round(seconds / 60)} min`;
  const mass = report?.mass_properties;
  const volume = mass ? Number(mass.total_volume_m3 || 0) * 1e6 : 0;
  return <Frame title={t('3D print')} onClose={onClose} info="The print file holds the solid parts only: flat patterns of sheet parts are left out. The rough time is 12 cm3 an hour plus 15 % for supports; Real time slices the model in PrusaSlicer, OrcaSlicer or Bambu Studio on this machine with its default settings (MT_SLICER_CONFIG names your own).">
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {!report && !problem && <p className="dialog-hint" role="status">{t('Measuring…')}</p>}
    {report && <table className="parameter-table"><tbody>
      <tr><td>{t('Parts')}</td><td>{mass?.parts ?? '?'}</td></tr>
      <tr><td>{t('Material')}</td><td>{volume.toFixed(1)} cm3{mass?.total_mass_kg ? `, ${(mass.total_mass_kg * 1000).toFixed(0)} g` : ''}</td></tr>
      <tr><td>{t('Time')}</td><td>{sliced?.time_s != null ? <><strong>{hours(sliced.time_s)}</strong> <small>({sliced.slicer}, {sliced.settings})</small></> : t('about {value} h (rough)', { value: (volume * 1.15 / 12).toFixed(1) })}</td></tr>
      {sliced && (sliced.filament_g != null || sliced.filament_cm3 != null) && <tr><td>{t('Filament')}</td><td>{filamentText(sliced, mass)}{sliced.filament_mm ? `, ${(sliced.filament_mm / 1000).toFixed(2)} m` : ''}{sliced.layers ? ` · ${sliced.layers} layers` : ''}</td></tr>}
    </tbody></table>}
    <p className="dialog-hint">{t('Overhangs, supports, thin walls and the best way up:')} <button type="button" className="link-button" onClick={() => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'inspect:print-check' } })); }}>{t('Print check')}</button></p>
    <div className="p6-buttons">
      {slicers.length > 0 && <button type="button" className="button" disabled={slicing} onClick={slice}>{slicing ? t('Slicing in {value}…', { value: slicers[0] }) : t('Real time ({value})', { value: slicers[0] })}</button>}
      <button type="button" className="button" onClick={() => save(sourcePath, 'stlbinary', notify, fail, 'stl')}><Download size={14} />STL</button>
      <button type="button" className="button" onClick={() => save(sourcePath, '3mf', notify, fail, '3mf')}><Download size={14} />3MF</button>
      <button type="button" className="button primary" onClick={() => { onClose(); window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'make:slicer' } })); }}>{t('Send to slicer')}</button>
    </div>
  </Frame>;
}

// ---------------------------------------------------------------- packaging: capacity, stacking, portions
export function PackagingDialog({ Frame, sourcePath, target, onClose }) {
  const [form, setForm] = useState({ portions: '250, 500, 750', pallet_length: 1200, pallet_width: 800, pallet_height: 1500, nest_step: '' });
  const [report, setReport] = useState(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true); setProblem('');
    const query = Object.fromEntries(Object.entries(form).filter(([, value]) => String(value).trim() !== '').map(([key, value]) => [key, String(value)]));
    try { setReport(JSON.parse(await fetchText(sourcePath, 'packaging', query))); } catch (failure) { setProblem(failure.message); setReport(null); } finally { setBusy(false); }
  };
  useEffect(() => { run(); }, [sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  const field = (key, label) => <label key={key}>{label}<input aria-label={label} value={form[key]} onChange={event => setForm({ ...form, [key]: event.target.value })} /></label>;
  const focus = target?.focus || 'capacity';
  return <Frame title={t('Container')} wide onClose={onClose} info="Capacity is the room inside the container's outer shape less its material: right for cups, tubs, boxes and jars, too high for a shape that narrows in (a bottle's shoulder).">
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    <div className="production-grid">
      {field('portions', 'Portions ml (comma between)')}{field('pallet_length', 'Pallet length mm')}{field('pallet_width', 'Pallet width mm')}{field('pallet_height', 'Load height mm')}
      {field('nest_step', 'Nest step mm (empty: they do not nest)')}
    </div>
    <div className="p6-buttons"><button type="button" className="button primary" disabled={busy} onClick={run}>{busy ? t('Working…') : t('Work out')}</button></div>
    {report && <>
      <table className="parameter-table"><tbody>
        <tr className={focus === 'capacity' ? 'production-focus' : ''}><td>{t('Capacity')}</td><td><strong>{t('{capacity_ml} ml', { capacity_ml: report.capacity_ml })}</strong> {t('· outside')} {report.size_mm.join(' x ')} {t('mm · material')} {report.material_cm3} cm3</td></tr>
        <tr className={focus === 'stacking' ? 'production-focus' : ''}><td>{t('On a pallet')}</td><td><strong>{report.per_pallet}</strong> ({report.per_layer} {t('a layer x')} {report.layers} layers{report.nest_step_mm < report.size_mm[2] ? t(', nesting every {nest_step_mm} mm', { nest_step_mm: report.nest_step_mm }) : ''})</td></tr>
      </tbody></table>
      {report.portions.length > 0 && <table className={`parameter-table${focus === 'portions' ? ' production-focus' : ''}`}><thead><tr><th>{t('Portion')}</th><th>{t('Fits')}</th><th>{t('Fills')}</th></tr></thead><tbody>
        {report.portions.map(row => <tr key={row.portion_ml}><td>{t('{portion_ml} ml', { portion_ml: row.portion_ml })}</td><td>{row.fits ? 'yes' : t('no: too big')}</td><td>{row.fill_percent == null ? '' : `${row.fill_percent} %`}</td></tr>)}</tbody></table>}
      <p className="dialog-hint">{report.note} <InfoTip about="sizes">{t('For a range of sizes, save them in Sizes and work this out for each; a portion that fills under about 60 % leaves room that costs material and transport.')}</InfoTip></p>
    </>}
  </Frame>;
}

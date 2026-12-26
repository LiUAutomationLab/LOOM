import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, Gauge, Plus, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { formatValue } from './analysisPanelModel.js';
import { Card } from './ClashReview.jsx';
import { LENGTH_UNITS } from './mtLexicon.js';
import { blankStack, newlyOutside, outside, shownFactor, shownUnit, stackBar, stackForm, stackOf, watchChoices, watchForm, watchOf, exactRows } from './moreChecks.js';
import { t } from './i18n/index.js';

// The result side of the Review checks of 2026-12-13 in the Analysis panel: 3D print check, symmetry, tolerance stack-up and watched values.

async function send(url, payload) {
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' }, body: JSON.stringify(payload) });
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
  return data;
}
const analyse = (path, kind, options, draft) => send('/api/library/analysis', { path, kind, options, ...(draft == null ? {} : { source: draft }) });

// ---- 3D print check -------------------------------------------------------------------------------------------------------------------------------------
const upName = up => { const main = up.findIndex(c => Math.abs(c) > 0.9999); return main < 0 ? `(${up.map(c => Number(c.toFixed(2))).join(', ')})` : `${up[main] > 0 ? '+' : '-'}${'XYZ'[main]}`; };

export function PrintRows({ result, units, decimals, focus, onFocus, onTurn }) {
  const rows = result.rows || [], bad = rows.filter(row => row.problems.length), value = (number, unit) => formatValue(number, unit, units, decimals);
  if (!bad.length) return <p className="find-clear" role="status"><Check size={14} /> {rows.length > 1 ? t('Every body prints as it stands.') : t('It prints as it stands.')}</p>;
  return <><ul className="find-list" aria-label={t('Print problems')}>{bad.map(row => <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone="open" title={row.body}>
    <p className="find-facts"><strong>{row.problems.join(', ').replace(/^\w/, c => c.toUpperCase())}.</strong>{row.support_area_m2 > 1e-8 ? ` ${value(row.support_area_m2, 'm2')} overhangs, about ${value(row.support_volume_m3, 'm3')} of support.` : ''}
      {row.min_wall_m != null && row.problems.includes('a wall is too thin') ? ` Thinnest wall ${value(row.min_wall_m, 'm')}.` : ''} {t('Height')} {value(row.height_m, 'm')}, {value(row.bed_contact_m2, 'm2')} {t('on the bed.')}</p>
    {row.better_up && <div className="find-actions"><button type="button" className="link-button" title={t('Check again with this side up. The model itself is not turned.')} onClick={() => onTurn(row.better_up.up)}>
      {t('Try')} {upName(row.better_up.up)} {t('up:')} {row.better_up.support_area_m2 > 1e-8 ? t('{value} overhangs', { value: value(row.better_up.support_area_m2, 'm2') }) : t('no support')}</button></div>}</Card>)}</ul>
    <p className="dialog-hint">{t('Support is an estimate.')} <InfoTip about={t('the support')}>{t('A short bridge prints without support, but it is counted here all the same.')}</InfoTip></p></>;
}

// ---- symmetry -------------------------------------------------------------------------------------------------------------------------------------------
export function SymmetryRows({ result, units, decimals, focus, onFocus }) {
  const rows = result.rows || [], fine = number => formatValue(number, 'm', units, Math.abs(number) < 1e-4 ? Math.max(decimals, 3) : decimals);
  const level = row => row.level || (row.symmetric ? 'symmetric' : 'nearly');
  const shown = rows.filter(row => level(row) !== 'not'), tried = rows.filter(row => level(row) === 'not');
  // audit REV-001/003: a plane is "Symmetric" only after the exact check; "nearly" only when little differs; the rest are planes tried, folded away
  const card = row => <Card key={row.no} row={row} focus={focus} onFocus={onFocus} tone={level(row) === 'symmetric' ? 'good' : level(row) === 'nearly' ? 'changed' : 'accepted'} title={row.plane}>
    {level(row) === 'symmetric' ? <p className="find-facts">{t('Symmetric')}{row.exact === false ? ' (judged on sampled points only)' : ''}.</p>
      : <p className="find-facts"><strong>{level(row) === 'nearly' ? t('Nearly.') : t('Not symmetric.')}</strong> {Math.floor(row.agree * 100)} {t('% agrees, up to')} {fine(row.deviation_m)} off{row.differ_m3 > 0 ? t(', {value} has no mirror', { value: formatValue(row.differ_m3, 'm3', units, decimals) }) : ''}. Differs: {row.differs.slice(0, 6).join(', ')}{row.differs.length > 6 ? ` and ${row.differs.length - 6} more` : ''}.</p>}</Card>;
  const note = result.exact === 'none' ? <p className="dialog-hint">{t('Too many bodies for the exact check: these planes are judged on sampled points only, so a small feature can be missed.')}</p>
    : result.exact === 'some' ? <p className="dialog-hint">{t('The exact check ran out of time for some planes; those are judged on sampled points only.')}</p> : null;
  if (!shown.length) return <>{<p className="dialog-hint" role="status">{t('No plane of symmetry, nor one that is nearly one.')}</p>}{note}</>;
  return <>{note}<ul className="find-list" aria-label={t('Planes of symmetry')}>{shown.map(card)}</ul>
    {tried.length > 0 && <details className="find-done"><summary>{t('Tried, not symmetric ({length})', { length: tried.length })}</summary><ul className="find-list">{tried.map(card)}</ul></details>}</>;
}

// ---- tolerance stack-up ---------------------------------------------------------------------------------------------------------------------------------
const ownTolerance = (known, size) => known.parameters.find(item => item.name === String(size).trim())?.tolerance || (known.general ? `ISO ${known.general}` : '');
export function StackUp({ path, draft, units, decimals }) {
  const scale = LENGTH_UNITS[units] ?? 0.001;
  const [form, setForm] = useState(blankStack), [known, setKnown] = useState({ stacks: [], parameters: [], can_save: false }), [found, setFound] = useState(null), [problem, setProblem] = useState(''), [note, setNote] = useState('');
  const asked = useRef(0);
  useEffect(() => { analyse(path, 'stack', {}, draft).then(setKnown, failure => setProblem(failure.message)); }, [path, draft]);
  const read = useMemo(() => stackOf(form, known.parameters, scale), [form, known.parameters, scale]);
  useEffect(() => {   // worked out as it is typed
    const ticket = ++asked.current;
    if (!read.stack) { setFound(null); setProblem(read.problem); return undefined; }
    const wait = setTimeout(() => analyse(path, 'stack', { stack: read.stack }, draft).then(data => { if (ticket === asked.current) { setFound(data.found); setProblem(''); } },
      failure => { if (ticket === asked.current) { setFound(null); setProblem(failure.message); } }), 250);
    return () => clearTimeout(wait);
  }, [read, path, draft]);
  const [ends, setEnds] = useState(null);      // the two faces of the gap being clicked (DM-139), or null
  useEffect(() => {
    if (!ends) return undefined;
    window.dispatchEvent(new CustomEvent('mt-analysis-pick', { detail: { active: true } }));
    const onPick = event => setEnds(old => old && old.length < 2 ? [...old, { body: event.detail.body, point: event.detail.point }] : old);
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); window.dispatchEvent(new CustomEvent('mt-analysis-pick', { detail: { active: false } })); };
  }, [Boolean(ends)]);
  useEffect(() => {
    if (ends?.length !== 2) return;
    setEnds(null); setNote('');
    analyse(path, 'stack', { between: ends }, draft).then(data => { setForm(old => stackForm({ ...data.proposed, name: old.name }, scale)); setNote(`The gap is ${formatValue(data.proposed.gap_m, 'm', units, Math.max(decimals, 3))} now.`); }, failure => setNote(failure.message));
  }, [ends]);
  const row = (index, change) => { setNote(''); setForm(old => ({ ...old, rows: old.rows.map((item, at) => (at === index ? { ...item, ...change } : item)) })); };
  const text = key => event => { setNote(''); setForm(old => ({ ...old, [key]: event.target.value })); };
  const keep = async payload => { try { const { stacks } = await send('/api/harness/stack', { path, ...payload }); setKnown(old => ({ ...old, stacks })); setNote(payload.forget ? 'Removed.' : 'Saved with the project.'); } catch (failure) { setProblem(failure.message); } };
  const length = value => formatValue(value, 'm', units, Math.max(decimals, 3)), saved = known.stacks.some(stack => stack.name === form.name.trim()), bar = found && stackBar(found);
  const most = found ? [...found.rows].sort((a, b) => b.share - a.share) : [];
  return <div className="stack-up">
    {known.stacks.length > 0 && <label className="stack-pick">{t('Saved stacks')}<select value={saved ? form.name.trim() : ''} onChange={event => { const stack = known.stacks.find(item => item.name === event.target.value); setNote(''); setForm(stack ? stackForm(stack, scale) : blankStack()); }}>
      <option value="">{t('New stack')}</option>{known.stacks.map(stack => <option key={stack.name} value={stack.name}>{stack.name}</option>)}</select></label>}
    <div className="stack-rows" role="group" aria-label={t('Dimensions')}>
      <div className="stack-row stack-head" aria-hidden="true"><span /><span>{t('Dimension')}</span><span>{t('Size ({units})', { units: units })}</span><span>{t('Tolerance')}</span><span /></div>
      {form.rows.map((item, index) => <div className="stack-row" key={index}>
        <button type="button" className="stack-sign" aria-label={item.adds ? `Row ${index + 1} adds to the result; take it away instead` : `Row ${index + 1} is taken away; add it instead`} title={item.adds ? t('Adds to the result') : t('Takes from the result')} onClick={() => row(index, { adds: !item.adds })}>{item.adds ? '+' : '−'}</button>
        <input type="text" aria-label={`Row ${index + 1} name`} placeholder={index ? t('Board') : t('Box depth')} value={item.name} onChange={event => row(index, { name: event.target.value })} />
        <input type="text" aria-label={`Row ${index + 1} size`} list="stack-parameters" title={t('A number, or a length parameter of the model (the row then follows it)')} value={item.size} onChange={event => row(index, { size: event.target.value })} />
        <input type="text" aria-label={`Row ${index + 1} tolerance`} placeholder={ownTolerance(known, item.size) || '0.1'} title={'0.1 is plus or minus; +0.2 -0.1; ISO m (ISO 2768); H7 or g6 (ISO 286); H7/g6 is the play of a hole and a shaft; position 0.2; tilt 0.5 over this length. Empty: the tolerance the model has.'} value={item.tolerance} onChange={event => row(index, { tolerance: event.target.value })} />
        <button type="button" className="icon-button" aria-label={`Remove row ${index + 1}`} title={t('Remove this row')} disabled={form.rows.length < 2} onClick={() => setForm(old => ({ ...old, rows: old.rows.filter((_, at) => at !== index) }))}><X size={12} /></button></div>)}
      <datalist id="stack-parameters">{known.parameters.map(item => <option key={item.name} value={item.name}>{length(item.size_m)}</option>)}</datalist>
    </div>
    <button type="button" className="link-button stack-add" onClick={() => setForm(old => ({ ...old, rows: [...old.rows, { adds: false, name: '', size: '', tolerance: '' }] }))}><Plus size={12} /> {t('Add a dimension')}</button>
    <button type="button" className="link-button stack-add" aria-pressed={Boolean(ends)} title={t('Click the two faces of the gap. The rows are filled in from the parts between them.')} onClick={() => setEnds(ends ? null : [])}>{ends ? `Click ${ends.length ? 'the second' : 'the first'} face of the gap` : t('From the model')}</button>
    <div className="stack-limits">{t('Result must be from')} <input type="text" aria-label={t('Smallest result allowed, {units}', { units: units })} value={form.low} onChange={text('low')} /> to <input type="text" aria-label={t('Largest result allowed, {units}', { units: units })} value={form.high} onChange={text('high')} /> {units}</div>
    {problem && <p className="dialog-hint" role="status">{problem}</p>}
    {found?.rows.some(item => item.from) && <p className="dialog-hint">{found.rows.filter(item => item.from).map(item => `${item.name}: ${item.from}`).join('. ')}.</p>}
    {found && exactRows(found.rows) && <p className="dialog-hint" role="status">{exactRows(found.rows)}</p>}
    {found && <section className="stack-result" aria-label={t('Result')}>
      <p className="stack-verdict">{found.worst_ok === undefined ? <strong>{length(found.nominal_m)}</strong> : found.worst_ok ? <strong className="good">{t('Always fits')}</strong> : found.statistical_ok ? <strong className="near">{t('Nearly always fits')}</strong> : <strong className="bad">{t('Does not always fit')}</strong>}
        {found.in_limits !== undefined && !found.worst_ok && <span> about {found.in_limits > 0.9999 ? t('more than 99.99') : (found.in_limits * 100).toFixed(found.in_limits > 0.99 ? 2 : 1)} {t('% inside the limits')}</span>}</p>
      <div className="stack-bar" aria-hidden="true">{bar.limit && <i className="limit" style={{ left: `${bar.limit[0]}%`, width: `${bar.limit[1] - bar.limit[0]}%` }} />}<i className="worst" style={{ left: `${bar.worst[0]}%`, width: `${Math.max(bar.worst[1] - bar.worst[0], 0.6)}%` }} />
        <i className="likely" style={{ left: `${bar.likely[0]}%`, width: `${Math.max(bar.likely[1] - bar.likely[0], 0.6)}%` }} />{bar.zero !== null && <i className="zero" style={{ left: `${bar.zero}%` }} />}</div>
      <table className="parameter-table analysis-summary"><tbody>
        <tr><td>{t('At nominal sizes')}</td><td><code>{length(found.nominal_m)}</code></td></tr>
        <tr><td><i className="stack-key worst" />{t('Worst case')}</td><td><code>{length(found.worst_m[0])} to {length(found.worst_m[1])}</code></td></tr>
        <tr title={t('Root sum square: each tolerance taken as three standard deviations of a centred spread')}><td><i className="stack-key likely" />{t('Likely (99.7 %)')}</td><td><code>{length(found.statistical_m[0])} to {length(found.statistical_m[1])}</code></td></tr></tbody></table>
      {most[0]?.share > 0 && most.length > 1 && <p className="find-facts">{t('Most of the spread:')} {most.slice(0, 3).filter(item => item.share > 0).map(item => `${item.name} ${Math.round(item.share * 100)} %`).join(', ')}.</p>}
      {known.can_save ? <form className="stack-save" onSubmit={event => { event.preventDefault(); if (form.name.trim()) keep({ stack: read.stack }); }}>
        <input type="text" aria-label={t('Name of the stack')} placeholder={t('Name, such as Lid gap')} value={form.name} onChange={text('name')} /><button type="submit" className="button primary" disabled={!form.name.trim()}>{t('Save')}</button>
        {saved && <button type="button" className="button" onClick={() => { keep({ forget: true, name: form.name.trim() }); setForm(blankStack()); }}>{t('Remove')}</button>}</form>
        : <p className="dialog-hint">{t('To keep a stack, save this model in a project of your User Library.')}</p>}
    </section>}
    {note && <p className="dialog-hint" role="status">{note}</p>}
  </div>;
}

// ---- watched values -------------------------------------------------------------------------------------------------------------------------------------
const ARGUMENT = { a: 'First part', b: 'Second part', body: 'Part (empty: all)', name: 'Name', at: 'At (m from the origin)' };
const WATCHED = 'mt-watched-values';   // { path, rows }: what was measured last, shared by the panel and the status bar

export function Watched({ path, draft, units, decimals, bodies }) {
  const scale = LENGTH_UNITS[units] ?? 0.001;
  const [rows, setRows] = useState(null), [choices, setChoices] = useState([]), [form, setForm] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(true), [canSave, setCanSave] = useState(true);
  const job = useRef(0);
  const measure = async () => {
    const ticket = ++job.current;
    setBusy(true); setError('');
    try {
      const data = await analyse(path, 'watched', {}, draft);
      if (ticket !== job.current) return;
      setRows(data.rows); setCanSave(data.can_save);
      window.dispatchEvent(new CustomEvent(WATCHED, { detail: { path, rows: data.rows } }));
    } catch (failure) { if (ticket === job.current) setError(failure.message); } finally { if (ticket === job.current) setBusy(false); }
  };
  useEffect(() => { measure(); return () => { job.current += 1; }; }, [path, draft]);
  useEffect(() => { analyse(path, 'watched', { list: true }).then(data => setChoices(watchChoices(data.known || [])), () => {}); }, [path]);
  const all = useMemo(() => choices.flatMap(([, list]) => list), [choices]), choice = form && all.find(item => item.key === form.key);
  const show = (value, row) => (typeof value === 'boolean' ? (value ? 'yes' : 'no') : formatValue(value, row.unit === 'count' ? '' : row.unit, units, Math.max(decimals, row.unit === 'm' ? 3 : 0)));
  const range = row => ('wanted' in row ? `Should be ${row.wanted ? 'yes' : 'no'}` : row.low != null && row.high != null ? `${show(row.low, row)} to ${show(row.high, row)}` : row.low != null ? `At least ${show(row.low, row)}` : row.high != null ? `At most ${show(row.high, row)}` : 'No limits: shown only');
  const save = async event => {
    event.preventDefault();
    const { row, problem } = watchOf(form, choice, path, scale);
    if (problem) { setError(problem); return; }
    try { if (form.was && form.was !== row.name) await send('/api/harness/watch', { path, forget: true, name: form.was }); await send('/api/harness/watch', { path, row }); setForm(null); await measure(); } catch (failure) { setError(failure.message); }
  };
  const drop = async row => { try { await send('/api/harness/watch', { path, forget: true, name: row.name }); await measure(); } catch (failure) { setError(failure.message); } };
  const add = () => { setError(''); setForm({ key: all[0]?.key, name: '', args: {}, low: '', high: '', wanted: 'yes' }); };
  if (!canSave) return <p className="dialog-hint" role="status">{t('Watched values are kept with a project: save this model in your User Library first.')}</p>;
  return <div className="watched">
    {error && <p className="three-group-error" role="alert">{error}</p>}
    {busy && !rows && <p className="dialog-hint" role="status">{t('Measuring…')}</p>}
    {rows?.length === 0 && !form && <p className="dialog-hint">{t('Nothing is watched yet. Add a value and its limits.')} <InfoTip about={t('watched values')}>{t('For example the mass, or the gap between two parts. It is measured again after every change.')}</InfoTip></p>}
    {rows?.length > 0 && <ul className={`find-list${busy ? ' waiting' : ''}`} aria-label={t('Watched values')}>{rows.map(row => <li key={row.name} className={`find-card ${outside(row) ? 'open' : row.state === 'unknown' ? 'changed' : 'good'}`}>
      <div className="watch-line"><span className="find-name">{row.name}</span><strong className={outside(row) ? 'bad' : ''}>{row.state === 'unknown' ? t('not measured') : show(row.value, row)}</strong></div>
      <p className="find-facts">{row.state === 'unknown' ? row.note || t('It could not be measured.') : <>{outside(row) && <strong>{row.state === 'low' ? 'Too low. ' : row.state === 'high' ? 'Too high. ' : 'Not as wanted. '}</strong>}{range(row)}</>}</p>
      <div className="find-actions"><button type="button" className="link-button" onClick={() => { setError(''); setForm({ ...watchForm(row, scale), was: row.name }); }}>{t('Change')}</button><button type="button" className="link-button" onClick={() => drop(row)}>{t('Stop watching')}</button></div></li>)}</ul>}
    {form ? <form className="watch-form" onSubmit={save}>
      <label>{t('Watch')}<select autoFocus value={form.key || ''} onChange={event => setForm({ ...form, key: event.target.value, args: {}, low: '', high: '' })}>
        {choices.map(([group, list]) => <optgroup key={group} label={group}>{list.map(item => <option key={item.key} value={item.key}>{item.label}</option>)}</optgroup>)}</select></label>
      {choice && Object.entries(choice.evaluator.args || {}).map(([name, spec]) => <label key={name} title={spec.description}>{ARGUMENT[name] || name.replace(/_/g, ' ').replace(/^\w/, c => c.toUpperCase())}
        <input type="text" list={['a', 'b', 'body'].includes(name) ? 'watch-bodies' : undefined} placeholder={spec.default == null || spec.default === '' ? '' : String(spec.default)} value={form.args[name] ?? ''} onChange={event => setForm({ ...form, args: { ...form.args, [name]: event.target.value } })} /></label>)}
      <datalist id="watch-bodies">{bodies.map(body => <option key={body.id} value={body.label} />)}</datalist>
      {choice?.output.kind === 'bool' ? <label>{t('Should be')}<select value={form.wanted} onChange={event => setForm({ ...form, wanted: event.target.value })}><option value="yes">yes</option><option value="no">no</option></select></label>
        : choice && <div className="stack-limits">{t('From')} <input type="text" aria-label={t('Lowest value allowed')} value={form.low} onChange={event => setForm({ ...form, low: event.target.value })} /> to <input type="text" aria-label={t('Highest value allowed')} value={form.high} onChange={event => setForm({ ...form, high: event.target.value })} /> {shownUnit(choice.output.unit, units)}</div>}
      <label>{t('Name')}<input type="text" placeholder={choice?.label || ''} value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} /></label>
      <div className="find-actions"><button type="submit" className="button primary">{form.was ? t('Save') : t('Watch it')}</button><button type="button" className="button" onClick={() => { setForm(null); setError(''); }}>{t('Cancel')}</button></div>
    </form> : all.length > 0 && <button type="button" className="link-button stack-add" onClick={add}><Plus size={12} /> {t('Watch a value')}</button>}
  </div>;
}

/** The status bar's word on the watched values: measured again after each build, silent when nothing is watched. `built` changes with every new build. */
export function WatchChip({ path, draft, built, onOpen, notify }) {
  const [rows, setRows] = useState(null), last = useRef(null), job = useRef(0), text = useRef(draft);
  text.current = draft;
  useEffect(() => { last.current = null; setRows(null); }, [path]);
  useEffect(() => {
    const on = event => { if (event.detail?.path === path) { job.current += 1; last.current = event.detail.rows; setRows(event.detail.rows); } };   // the panel measured: the same numbers here
    window.addEventListener(WATCHED, on);
    return () => window.removeEventListener(WATCHED, on);
  }, [path]);
  useEffect(() => {
    if (!path || !built) return undefined;
    const ticket = ++job.current;
    const wait = setTimeout(async () => {
      try {
        if (!(await analyse(path, 'watched', { list: true })).rows.length) { if (ticket === job.current) { last.current = []; setRows([]); } return; }
        const { rows: now } = await analyse(path, 'watched', {}, text.current);
        if (ticket !== job.current) return;
        const left = newlyOutside(last.current, now);
        if (left.length) notify(`${left.join(', ')} left the range you set (Review > Model check > Watched values).`);
        last.current = now; setRows(now);
      } catch { /* the model does not build: the Problems list says so */ }
    }, 1200);
    return () => clearTimeout(wait);
  }, [path, built]);
  if (!rows?.length) return null;
  const bad = rows.filter(outside).length, unknown = rows.filter(row => row.state === 'unknown').length;
  return <button type="button" className={`status-watched${bad ? ' bad' : ''}`} title={rows.map(row => `${row.name}: ${outside(row) ? 'out of range' : row.state === 'unknown' ? 'not measured' : 'in range'}`).join('\n')} onClick={onOpen}>
    <Gauge size={12} aria-hidden="true" /> {bad ? `${bad} watched ${bad === 1 ? 'value' : 'values'} out of range` : unknown ? `${unknown} watched ${unknown === 1 ? 'value' : 'values'} not measured` : t('{length} watched, in range', { length: rows.length })}</button>;
}

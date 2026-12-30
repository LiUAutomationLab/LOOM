import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, Download, Grid3x3, Play, Square, Target, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import SweepChart from './SweepChart.jsx';
import SweepFitted, { checkRows } from './SweepFitted.jsx';
import SweepMeasurePicker from './SweepMeasurePicker.jsx';
import { buildOneByOne, configurationFrom } from './variantGallery.js';
import { useBriefLimits } from './briefLimits.js';
import { briefBroken, briefLines, withBriefMeasures, measureList, partly, resultCsv, studyFromSweep, sweepRange, sweepValues, unitOf } from './sweepValues.js';
import { sweepRowText } from './configurations.js';
import { checkRules } from './p6/configTools.js';
import { t } from './i18n/index.js';

// Parameters > Sweep (also Review > Sweep): build the model at several values of one parameter, or on a grid of two (EXP-051), one value at
// a time with progress and Stop (EXP-021). The range starts inside the parameter's domain and follows the parameter list until typed in
// (EXP-005/006); a count is swept in whole numbers (EXP-003). The last result of each model is kept in this browser (EXP-054): it comes
// back when the window opens again, after a reload too, with the time it was run.
const KEEP = 'mt-studio.sweep.v1:';
const kept = {
  get: path => { try { return JSON.parse(localStorage.getItem(KEEP + path) || 'null'); } catch { return null; } },
  set: (path, value) => { try { localStorage.setItem(KEEP + path, JSON.stringify({ ...value, at: new Date().toISOString() })); } catch { /* full: not kept */ } },
};
const MAX = 41;
const startRange = row => sweepRange(row?.default, { domain: row?.domain, type: row?.type });

export default function SweepPage({ path, parameters, tools, display, rules = [], configs = [], onError, onPreview }) {
  const swept = parameters.filter(row => row.default);
  const [before] = useState(() => kept.get(path));   // read once: the last run of this model, if any
  const [sweep, setSweep] = useState(() => before?.sweep || { parameter: swept[0]?.name || '', ...startRange(swept[0]), steps: '5' });
  const [second, setSecond] = useState(() => before?.second || null);   // { parameter, from, to, steps } for a grid
  const [touched, setTouched] = useState(Boolean(before));
  const [extra, setExtra] = useState(before?.extra || []);
  const [result, setResult] = useState(before?.result || null), [busy, setBusy] = useState(false), [progress, setProgress] = useState(null), [note, setNote] = useState('');
  const stop = useRef(false);
  const brief = useBriefLimits(tools), [useBrief, setUseBrief] = useState(true);
  const asked = useBrief ? withBriefMeasures(extra, brief.limits) : extra;   // the Brief's measures are taken too, so each row says whether it meets it (EXP-052)
  const current = swept.find(row => row.name === sweep.parameter), other = swept.find(row => row.name === second?.parameter);
  useEffect(() => {   // the list arrives late, or a value changes: the range follows until it is typed in (EXP-006)
    if (touched) return;
    const row = current || swept[0];
    if (!row) return;
    const next = { parameter: row.name, ...startRange(row) };
    if (next.parameter !== sweep.parameter || next.from !== sweep.from || next.to !== sweep.to) setSweep(previous => ({ ...next, steps: previous.steps }));
  }, [parameters]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { stop.current = true; }, []);
  const values = (range, row) => sweepValues(range.from, range.to, range.steps, unitOf(row?.default), { integer: row?.type === 'Integer' });
  const why = !sweep.parameter ? 'Choose a parameter.' : sweep.from === '' || sweep.to === '' ? `${sweep.parameter} is ${current?.default ?? 'not a number'}: type a From and To.`
    : second && (second.from === '' || second.to === '') ? `Type a From and To for ${second.parameter}.` : '';

  const run = async event => {
    event.preventDefault();
    setNote('');
    const first = values(sweep, current);
    if (first.error) { onError(first.error); return; }
    let params;
    if (second) {
      const next = values(second, other);
      if (next.error) { onError(`${second.parameter}: ${next.error}`); return; }
      if (first.values.length * next.values.length > MAX) { onError(`${first.values.length} × ${next.values.length} = ${first.values.length * next.values.length} builds: at most ${MAX}. Use fewer steps.`); return; }
      params = { sets: first.values.flatMap(a => next.values.map(b => ({ name: `${a} · ${b}`, values: { [sweep.parameter]: a, [second.parameter]: b }, grid: [a, b] }))) };
    } else params = { parameter: sweep.parameter, values: first.values };
    setNote([first.note, second && values(second, other).note].filter(Boolean).join(' '));
    if (asked.length) params.measures = asked.map(item => item.id);
    stop.current = false;
    setBusy(true);
    const total = (params.sets || params.values).length;
    setProgress({ done: 0, total });
    try {
      const built = await buildOneByOne(tools.sweep, params, { onRow: sofar => { setResult(shape(sofar, params)); setProgress(previous => ({ ...previous, done: (sofar.rows || sofar.sets).filter(row => !row.pending).length })); }, stopped: () => stop.current });
      const out = shape(built, params);
      setResult(out);
      kept.set(path, { sweep, second, extra, result: out });
    } catch (failure) { onError(failure.message || String(failure)); } finally { setBusy(false); setProgress(null); }
  };
  // a grid keeps its two value lists, so the table can be drawn row by column
  const shape = (got, params) => (params.sets ? { grid: { a: sweep.parameter, b: second.parameter, sets: (got.sets || []).map((set, index) => ({ ...set, grid: params.sets[index]?.grid })) }, stopped: got.stopped } : got);

  const rows = result?.rows?.filter(row => !row.pending) || [];
  const measures = measureList(display, asked);
  const broken = row => (rules.length && row.ok ? checkRules(rules, { values: { [result.parameter]: row.value } }, parameters).filter(item => !item.ok) : []);
  const csv = () => {
    const link = document.createElement('a');
    const items = result.grid ? result.grid.sets.filter(set => !set.pending) : rows;
    link.href = URL.createObjectURL(new Blob([resultCsv(items, result.grid ? `${result.grid.a} · ${result.grid.b}` : result.parameter, display, asked)], { type: 'text/csv' }));
    link.download = `${String(path).split('/').pop().replace(/\.mt$/, '')}_sweep.csv`;
    link.click();
  };
  const keep = async row => {
    const made = configurationFrom({ ok: true, variant: { values: { [result.parameter]: row.value } } }, parameters, configs);
    if (!made) return;
    try { await tools.run('configuration.save', { rows: made.rows }); setNote(`Saved as the configuration "${made.name}".`); } catch (failure) { onError(failure.message || String(failure)); }
  };

  if (!swept.length) return <section className="pw-empty"><h4>{t('Nothing to sweep yet')}</h4><p>{t('Add a parameter with a value first.')}</p></section>;
  return <>
    <section className="pw-card"><form className="sweep-form" onSubmit={run}>
      <Range label="" row={current} range={sweep} swept={swept} busy={busy} onChange={(next, typed) => { setTouched(typed); setSweep({ ...sweep, ...next }); setResult(null); }} />
      {second && <Range label="and " row={other} range={second} swept={swept.filter(row => row.name !== sweep.parameter)} busy={busy} onChange={next => setSecond({ ...second, ...next })} />}
      {busy ? <button type="button" className="button" onClick={() => { stop.current = true; }}><Square size={13} />{t('Stop')}</button>
        : <button className="button primary" disabled={Boolean(why)} title={why}><Play size={14} />{t('Run sweep')}</button>}
      {!busy && <button type="button" className="button" aria-pressed={Boolean(second)} title={second ? t('Sweep one parameter') : t('Sweep two parameters on a grid')} disabled={swept.length < 2 && !second}
        onClick={() => { if (second) setSecond(null); else { const row = swept.find(item => item.name !== sweep.parameter); setSecond({ parameter: row.name, ...startRange(row), steps: '3' }); } setResult(null); }}><Grid3x3 size={14} />{second ? t('One parameter') : t('Two parameters')}</button>}
      {!busy && !second && (() => { const study = studyFromSweep(path, sweep, current); return <button type="button" className="button" disabled={!study} title={study ? t('Open Optimise with this parameter as a variable over this range and a design of experiments of as many designs as steps (EXP-070)') : 'Type From and To as numbers in the unit of ' + sweep.parameter + ' to make a study'}
        onClick={() => window.dispatchEvent(new CustomEvent('mt-optimise-from-sweep', { detail: study }))}><Target size={14} />{t('To a study')}</button>; })()}
    </form>
      <div className="gallery-tools"><SweepMeasurePicker tools={tools} value={extra} onChange={setExtra} disabled={busy} />
        {brief.limits.length > 0 && <label className="gallery-check" title={brief.limits.map(limit => `${limit.id} ${limit.title}: ${limit.op} ${limit.limit}${limit.op === 'between' ? `–${limit.limit_high}` : ''} ${limit.unit}`).join('\n')}><input type="checkbox" checked={useBrief} disabled={busy} onChange={event => setUseBrief(event.target.checked)} />{t('Check the Brief (')}{brief.limits.length})</label>}
        {result && !busy && <button type="button" className="button" title={t('Save the results as a CSV file')} onClick={csv}><Download size={14} />CSV</button>}</div>
      {why && !busy && <p className="dialog-hint">{why}</p>}
      {note && <p className="dialog-hint" role="status">{note}</p>}
      {progress && <div className="sweep-progress" role="status"><span style={{ width: `${(100 * progress.done) / Math.max(1, progress.total)}%` }} /><small>{t('{done} of {total} built', { done: progress.done, total: progress.total })}</small></div>}
    </section>
    {result?.grid ? <GridResult result={result} display={display} extra={asked} measures={measures} />
      : result?.rows && <section className="pw-card">
        <p role="status" className={`pw-pill ${result.failed ? 'bad' : result.refused ? '' : 'ok'}`}>{statusLine(result, rows)}</p>
        <SweepChart rows={rows} parameter={result.parameter} current={current?.default} extra={asked} display={display} onPick={onPreview ? value => onPreview(result.parameter, value) : null} limits={useBrief ? briefLines(brief.limits, display) : []} />
        <table className="parameter-table sweep-table"><thead><tr><th>{result.parameter}</th><th>{t('Result')}</th><th>{t('Detail')}</th>{asked.map(item => <th key={item.id}>{item.label}</th>)}<th><span className="pw-sr">{t('Actions')}</span></th></tr></thead><tbody>
          {rows.map((row, index) => {
            const text = sweepRowText(row, { units: display.units, decimals: display.decimals, mass: display.mass }), failing = broken(row), misses = useBrief ? briefBroken(row, brief.limits) : [];
            return <tr key={`${index}:${row.value}`} className={row.ok ? '' : row.refused ? 'sweep-refused' : 'sweep-fail'}>
              <td><code>{row.value}</code>{row.value === current?.default ? <small> now</small> : null}</td>
              <td>{row.ok ? <Check size={13} /> : <X size={13} />} {text.status}</td>
              <td>{text.detail}{row.ok && Number.isFinite(row.mass) ? ` · ${measures[1].label} ${Number((row.mass * measures[1].scale).toPrecision(4))} ${measures[1].unit}${partly(row)}` : ''}
                {row.warnings?.length ? <small className="gallery-warn" title={row.warnings.join('\n')}> · {row.warnings.length} warning{row.warnings.length > 1 ? 's' : ''}</small> : null}
                {failing.length ? <small className="gallery-warn" title={failing.map(item => item.rule).join('\n')}>{t('· breaks {rule}', { rule: failing[0].rule })}</small> : null}
                {misses.length ? <small className="gallery-warn" title={misses.map(item => `${item.id} ${item.title}`).join('\n')}> {t('· misses')} {misses.map(item => item.id).join(', ')}</small> : null}</td>
              {asked.map(item => <td key={item.id}>{cell(row.measures?.[item.id])}</td>)}
              <td>{row.ok && <button type="button" className="button gallery-apply" title={t('Keep this value as a configuration')} onClick={() => keep(row)}>{t('Save')}</button>}</td>
            </tr>;
          })}
        </tbody></table>
      </section>}
    {result && !busy && (() => {
      const items = result.grid ? result.grid.sets.filter(set => !set.pending).map(set => ({ ...set, title: set.name, variant: { values: { [result.grid.a]: set.grid?.[0], [result.grid.b]: set.grid?.[1] } } }))
        : rows.map(row => ({ ...row, title: `${result.parameter} = ${row.value}`, variant: { values: { [result.parameter]: row.value } }, now: row.value === current?.default }));
      return <SweepFitted tools={tools} rows={checkRows(items)} names={items.map(item => item.title)} limits={useBrief ? brief.limits : []} measures={asked.map(item => item.id)} />;
    })()}
    {result && before?.result === result && before.at && <p className="dialog-hint">{t('Kept from')} {new Date(before.at).toLocaleString()}. Run again after a change to the model.</p>}
    {result?.stopped && <p className="dialog-hint" role="status">{t('Stopped before the end: the values built so far are shown.')}</p>}
  </>;
}

function statusLine(result, rows) {
  const failed = rows.filter(row => !row.ok && !row.refused).length, refused = rows.filter(row => row.refused).length;
  if (!failed && !refused) return `All ${rows.length} values build`;
  return [failed ? `${failed} of ${rows.length} values do not build` : '', refused ? `${refused} outside what ${result.parameter} takes` : ''].filter(Boolean).join(' · ');
}
const cell = found => (!found ? '' : Number.isFinite(found.value) ? `${Number(found.value.toPrecision(4))} ${found.unit || ''}` : found.error || found.status || '');

function Range({ label, row, range, swept, busy, onChange }) {
  return <>
    <label>{label}{t('Parameter')}<select aria-label={t('{label}Sweep parameter', { label: label })} value={range.parameter} disabled={busy} onChange={event => { const next = swept.find(item => item.name === event.target.value); onChange({ parameter: next.name, ...startRange(next) }, false); }}>{swept.map(item => <option key={item.name}>{item.name}</option>)}</select></label>
    <label>{t('From')}<input aria-label={t('{label}Sweep from', { label: label })} type="text" inputMode="decimal" value={range.from} disabled={busy} placeholder={row?.domain?.[0] || String(row?.default ?? '')} onChange={event => onChange({ from: event.target.value }, true)} /></label>
    <label>{t('To')}<input aria-label={t('{label}Sweep to', { label: label })} type="text" inputMode="decimal" value={range.to} disabled={busy} placeholder={row?.domain?.[1] || String(row?.default ?? '')} onChange={event => onChange({ to: event.target.value }, true)} /></label>
    <label>{t('Steps')}<input aria-label={t('{label}Sweep steps', { label: label })} type="number" min="2" max="41" value={range.steps} disabled={busy} onChange={event => onChange({ steps: event.target.value }, true)} /></label>
    {row?.domain && <InfoTip about={t('{name}\'s range', { name: row.name })}>{t('{name} takes {value} to {value2}.', { name: row.name, value: row.domain[0], value2: row.domain[1] })}</InfoTip>}
  </>;
}

// A grid sweep: one row per value of the first parameter, one column per value of the second, each cell the measure picked.
function GridResult({ result, display, extra, measures }) {
  const { a, b, sets } = result.grid;
  const usable = measures.filter(measure => sets.some(set => set.ok && Number.isFinite(measure.of(set))));
  const [picked, setPicked] = useState('');
  const measure = usable.find(item => item.id === picked) || usable.find(item => item.id === 'mass') || usable[0];
  const rowsOf = [...new Set(sets.map(set => set.grid?.[0]))], columnsOf = [...new Set(sets.map(set => set.grid?.[1]))];
  const at = (x, y) => sets.find(set => set.grid?.[0] === x && set.grid?.[1] === y);
  return <section className="pw-card">
    <div className="sweep-chart-head">{measure && <label>{t('Show')}<select aria-label={t('Grid measure')} value={measure.id} onChange={event => setPicked(event.target.value)}>{usable.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>}
      <span>{measure ? `${measure.label}${measure.unit ? ` (${measure.unit})` : ''}` : t('Nothing built')}: {a} {t('down,')} {b} across</span></div>
    <table className="parameter-table sweep-grid"><thead><tr><th>{a} \ {b}</th>{columnsOf.map(y => <th key={y}><code>{y}</code></th>)}</tr></thead><tbody>
      {rowsOf.map(x => <tr key={x}><th><code>{x}</code></th>{columnsOf.map(y => { const set = at(x, y);
        return <td key={y} className={!set || set.pending ? 'sweep-pending' : set.ok ? '' : 'sweep-fail'} title={set?.error || set?.warnings?.join('\n') || ''}>
          {!set || set.pending ? '…' : set.ok && measure && Number.isFinite(measure.of(set)) ? Number((measure.of(set) * measure.scale).toPrecision(4)) : set.ok ? '' : set.refused ? 'refused' : 'fails'}</td>; })}</tr>)}
    </tbody></table>
  </section>;
}

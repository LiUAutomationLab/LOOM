import React, { useEffect, useId, useRef, useState } from 'react';
import { Pause, Play, Square } from 'lucide-react';
import { t } from '../i18n/index.js';
import { fixed, frameAt, timeText } from './roboticsApi.js';

// Small pieces every Robotics page is made of: a labelled box, three boxes for a point, a pick list, a table of figures, the run button with
// its progress and Stop, and the player of a run. A page shows labels, values and what to do next; reasons sit under the thing they explain.

export function Field({ label, unit, children, hint }) {
  return <label className="robo-field"><span>{label}{unit ? <em> {unit}</em> : null}</span>{children}{hint ? <small>{hint}</small> : null}</label>;
}

export function NumberBox({ label, unit, value, onChange, step = 'any', min, max, hint, wide }) {
  return <Field label={label} unit={unit} hint={hint}>
    <input type="number" className={wide ? 'wide' : ''} value={value} step={step} min={min} max={max} onChange={event => onChange(event.target.value)} />
  </Field>;
}

export function Vec3({ label, unit = 'mm', value, onChange, names = ['X', 'Y', 'Z'] }) {
  const id = useId();
  return <fieldset className="robo-vec"><legend>{label}{unit ? <em> {unit}</em> : null}</legend>
    {names.map((name, i) => <label key={name} htmlFor={`${id}-${i}`}><span>{name}</span>
      <input id={`${id}-${i}`} type="number" step="any" value={value[i] ?? ''} onChange={event => onChange(value.map((old, n) => (n === i ? event.target.value : old)))} /></label>)}
  </fieldset>;
}

export function Pick({ label, value, onChange, options, empty, hint }) {
  const rows = options.map(option => (typeof option === 'string' ? { id: option, label: option } : option));
  return <Field label={label} hint={hint}>
    <select value={value} onChange={event => onChange(event.target.value)} disabled={!rows.length}>
      {!rows.length && <option value="">{empty || t('Nothing to choose yet')}</option>}
      {rows.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
    </select>
  </Field>;
}

export function Check({ label, checked, onChange }) {
  return <label className="robo-check"><input type="checkbox" checked={checked} onChange={event => onChange(event.target.checked)} /><span>{label}</span></label>;
}

/** Rows of name and value: [[name, value, tone?]]. Rows without a value are left out. */
export function Figures({ rows }) {
  const shown = rows.filter(row => row && row[1] !== '' && row[1] !== null && row[1] !== undefined);
  if (!shown.length) return null;
  return <dl className="robo-figures">{shown.map(([name, value, tone]) => <React.Fragment key={name}><dt>{name}</dt><dd className={tone || ''}>{value}</dd></React.Fragment>)}</dl>;
}

export function Table({ head, rows, onPick, picked, empty }) {
  if (!rows.length) return empty ? <p className="robo-empty">{empty}</p> : null;
  return <div className="robo-table-wrap"><table className="robo-table">
    <thead><tr>{head.map(name => <th key={name} scope="col">{name}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={row.key ?? i} className={`${row.tone || ''}${picked === (row.key ?? i) ? ' picked' : ''}`} onClick={onPick ? () => onPick(row.key ?? i) : undefined}
      tabIndex={onPick ? 0 : undefined} onKeyDown={onPick ? event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onPick(row.key ?? i); } } : undefined}>
      {row.cells.map((cell, n) => <td key={n}>{cell}</td>)}</tr>)}</tbody>
  </table></div>;
}

export const Note = ({ tone, children }) => (children ? <p className={`robo-note ${tone || ''}`} role={tone === 'bad' ? 'alert' : undefined}>{children}</p> : null);
export const Notes = ({ rows }) => (rows?.length ? <ul className="robo-notes">{rows.map(row => <li key={row}>{row}</li>)}</ul> : null);

/** The button that runs a page's tool. While it runs it shows the stage and, for a job, Stop. */
export function Run({ label, busy, stage, onRun, onStop, disabled, why, quiet }) {
  return <div className="robo-run">
    <button type="button" className={quiet ? '' : 'primary'} onClick={onRun} disabled={busy || disabled} title={disabled ? why : undefined}>{busy ? t('Working…') : label}</button>
    {busy && onStop && <button type="button" onClick={onStop}><Square size={12} /> {t('Stop')}</button>}
    {busy && stage ? <span className="robo-stage" aria-live="polite">{stage}</span> : null}
    {!busy && disabled && why ? <small>{why}</small> : null}
  </div>;
}

/** Plays a run: frames are [t, joint values, body poses, tool point]; `onFrame(index)` draws one. Keys: Space plays, the arrows step. */
export function Player({ frames, duration, onFrame, marks = [] }) {
  const [time, setTime] = useState(0), [playing, setPlaying] = useState(true);
  const timeRef = useRef(0), id = useId();
  useEffect(() => { timeRef.current = 0; setTime(0); setPlaying(true); }, [frames]);
  useEffect(() => { if (frames?.length) onFrame(frameAt(frames, time)); }, [frames, time]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!playing || !frames?.length || !(duration > 0)) return undefined;
    let raf = 0, last = performance.now();
    const step = now => {
      const next = timeRef.current + (now - last) / 1000; last = now;
      timeRef.current = next > duration + 0.8 ? 0 : next;      // a short hold at the end, then again
      setTime(Math.min(duration, timeRef.current));
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [playing, frames, duration]);
  if (!frames?.length) return null;
  const seek = value => { timeRef.current = value; setTime(value); };
  return <div className="robo-player">
    <button type="button" className="fold-play" onClick={() => setPlaying(on => !on)} aria-label={playing ? t('Pause') : t('Play')} title={playing ? t('Pause') : t('Play')}>{playing ? <Pause size={14} /> : <Play size={14} />}</button>
    <input id={id} type="range" min="0" max={duration || 1} step="0.01" value={time} aria-label={t('Time in the run')} list={marks.length ? `${id}-marks` : undefined}
      onChange={event => { setPlaying(false); seek(Number(event.target.value)); }} />
    {marks.length > 0 && <datalist id={`${id}-marks`}>{marks.map(mark => <option key={mark} value={mark} />)}</datalist>}
    <span className="robo-clock">{fixed(time, 2)} / {timeText(duration)}</span>
  </div>;
}

/** A small line plot: series are { name, rows: [[x, y]], tone }, drawn on one scale with the largest value named. */
export function Plot({ series, unit, width = 300, height = 84, xUnit = 's' }) {
  const all = series.flatMap(row => row.rows);
  if (!all.length) return null;
  const xs = all.map(p => p[0]), ys = all.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), top = Math.max(1e-9, ...ys.map(Math.abs)), pad = 6;
  const x = value => pad + (value - x0) / ((x1 - x0) || 1) * (width - 2 * pad), y = value => height / 2 - value / top * (height / 2 - pad);
  return <figure className="robo-plot">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={series.map(row => row.name).join(', ')}>
      <line x1={pad} x2={width - pad} y1={height / 2} y2={height / 2} className="axis" />
      {series.map((row, n) => <polyline key={row.name} className={`s${n % 6}`} points={row.rows.map(p => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(' ')} />)}
    </svg>
    <figcaption><span>±{fixed(top, top < 10 ? 2 : 0)} {unit}</span><span>{fixed(x0, 1)} – {fixed(x1, 1)} {xUnit}</span>
      {series.length > 1 && <span className="robo-legend">{series.map((row, n) => <i key={row.name} className={`s${n % 6}`}>{row.name}</i>)}</span>}</figcaption>
  </figure>;
}

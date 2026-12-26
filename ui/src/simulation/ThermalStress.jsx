import React, { useEffect, useState } from 'react';
import { AlertTriangle, Check, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { legendStops } from '../analysisOverlays.js';
import { stressLegend } from './frameCheckModel.js';
import { heatPickText } from './thermalModel.js';
import { THERMAL_SHOW, changesText, sharesText, thermalStressVerdict } from './thermalStressModel.js';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

/** Thermal stress: what makes the part warm, picked on its faces as in Temperature, and the temperature at which it is free of stress. `tool` is shared with
 *  the supports and loads of the panel, so one click places one thing. */
export function HeatSetup({ heat, setHeat, tool, setTool, length, units, words = 'Free of stress at (°C)' }) {
  const [celsius, setCelsius] = useState(80), [watts, setWatts] = useState(5), [reach, setReach] = useState('');
  const set = change => setHeat(value => ({ ...value, ...change }));
  const plain = units === 'in' || units === 'ft' ? 2 : 0;
  useEffect(() => {
    if (tool !== 'hold' && tool !== 'warm') return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => {
      const at = event.detail.point.map(v => Math.round(v * 1e5) / 1e5);
      const region = { ...(event.detail.way ? { normal: event.detail.way.map(v => Math.round(v * 1e4) / 1e4) } : {}), ...(+reach > 0 ? { radius: +reach / 1000 } : {}) };
      setHeat(value => ({ ...value, picked: [...value.picked, tool === 'hold' ? { kind: 'hold', at, celsius: +celsius, ...region } : { kind: 'heat', at, watts: +watts, ...region }] }));
    };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [tool, celsius, watts, reach]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <section aria-label="Heat">
    <div className="frame-tools" role="group" aria-label="Heat on the model">
      <button type="button" aria-pressed={tool === 'hold'} onClick={() => setTool(tool === 'hold' ? '' : 'hold')}>Hold at a temperature</button>
      <button type="button" aria-pressed={tool === 'warm'} onClick={() => setTool(tool === 'warm' ? '' : 'warm')}>Add heat</button>
      <button type="button" title="Remove all heat" aria-label="Clear the heat" disabled={!heat.picked.length} onClick={() => set({ picked: [] })}><Trash2 size={13} /></button>
    </div>
    {tool === 'hold' && <label>Temperature (°C)<input type="number" step="1" value={celsius} onChange={event => setCelsius(event.target.value)} /></label>}
    {tool === 'warm' && <label>Heat (W; negative takes heat out)<input type="number" step="0.5" value={watts} onChange={event => setWatts(event.target.value)} /></label>}
    {(tool === 'hold' || tool === 'warm') && <><label>Reach (mm, empty: the whole face)<input type="number" min="0" step="1" value={reach} onChange={event => setReach(event.target.value)} /></label>
      <small>Click a face of the part in the 3D view.</small></>}
    <ul className="frame-picks">{heat.picked.map((p, i) => <li key={i}>{heatPickText(p)} at ({p.at.map(v => length(v, plain).replace(/ \S+$/, '')).join(', ')}) {units || 'mm'}
      <button type="button" aria-label="Remove" onClick={() => set({ picked: heat.picked.filter((_, j) => j !== i) })}><X size={11} /></button></li>)}</ul>
    <label className="frame-inline"><input type="checkbox" checked={heat.cooling} onChange={event => set({ cooling: event.target.checked })} />Cooled by the air on every outer face</label>
    {heat.cooling && <div className="frame-force"><label>h (W/m²K)<input type="number" min="0.1" step="1" value={heat.film} onChange={event => set({ film: event.target.value })} /></label>
      <label>Air (°C)<input type="number" step="1" value={heat.ambient} onChange={event => set({ ambient: event.target.value })} /></label>
      <InfoTip about="the film coefficient">How easily heat leaves the surface to the air: about 5 to 10 W/m²K in still air, 25 to 100 with a fan, 500 or more in moving water.</InfoTip></div>}
    <label>{words}<input type="number" step="1" value={heat.reference} onChange={event => set({ reference: event.target.value })} /></label>
  </section>;
}

export function ThermalStressResult({ answer, show, setShow, small }) {
  const s = answer.summary, verdict = thermalStressVerdict(s), at = THERMAL_SHOW.some(([value]) => value === show) ? show : 'stress';
  const hot = at === 'temperature', legend = hot ? { type: 'range', ...answer.legend } : stressLegend(answer), unit = hot ? '°C' : 'MPa';
  return <>
    <p className={`frame-verdict ${verdict.tone}`}>{verdict.text}</p>
    {(!s.settled || s.peak_at_support) && s.notes.filter(note => /^(Not settled|The peak stress is at a support)/.test(note)).map(note => <p key={note} className="motion-warning" role="alert"><AlertTriangle size={12} /> {note}</p>)}
    {s.notes.filter(note => / is only good up to /.test(note)).map(note => <p key={note} className="motion-warning" role="alert"><AlertTriangle size={12} /> {note}</p>)}
    <p>{sharesText(s)}</p>
    <dl className="flight-facts">
      <div><dt>Hottest</dt><dd>{s.max_temperature_c.toFixed(1)} °C</dd></div>
      <div><dt>Coldest</dt><dd>{s.min_temperature_c.toFixed(1)} °C</dd></div>
      <div><dt>Free of stress at</dt><dd>{s.reference_c.toFixed(0)} °C</dd></div>
      <div><dt>Most movement</dt><dd>{small(s.max_displacement_m, 3)}</dd></div>
      {s.away_mpa !== null && <div><dt>Most stress away from supports</dt><dd>{s.away_mpa.toFixed(1)} MPa</dd></div>}
      <div><dt>Elements</dt><dd>{s.cells} of {small(s.size_m, 2)}</dd></div>
    </dl>
    {changesText(s) && <small>Changed between the two meshes: {changesText(s)}.</small>}
    <div className="frame-show" role="radiogroup" aria-label="Show in 3D">{THERMAL_SHOW.map(([value, label]) => <label key={value}><input type="radio" name="thermal-stress-show" checked={at === value} onChange={() => setShow(value)} />{label}</label>)}</div>
    <div className="frame-legend" aria-label={hot ? 'Temperature, °C' : 'Von Mises stress, MPa'}><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops(legend).map(stop => stop.color).join(', ')})` }} />
      <span>{legend.min.toFixed(hot ? 1 : 0)}</span><span>{((legend.min + legend.max) / 2).toFixed(1)}</span><span>{legend.max.toFixed(1)} {unit}</span></div>
    {at === 'deformed' && <small>Shape drawn {s.shape_scale.toFixed(0)} times larger than it moves, so it can be seen. Coloured by stress.</small>}
    <small>Solved by {s.solver_name}.</small>
    <details className="frame-hand"><summary>Checks you can make by hand</summary>
      <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table>
      <small>A bar that cannot grow longer has the stress E α ΔT along it. Free to grow, it gets α ΔT L longer and has no stress.</small></details>
    <details><summary>{s.notes.length} note{s.notes.length === 1 ? '' : 's'}</summary><ul>{s.notes.map(note => <li key={note}>{note}</li>)}</ul></details>
  </>;
}

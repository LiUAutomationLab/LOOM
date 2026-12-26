import React, { useEffect, useMemo, useState } from 'react';
import { Check, Play, Trash2, X, AlertTriangle } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { legendStops } from '../analysisOverlays.js';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { heatCaseFromPicks, heatPickText, thermalOverlay, thermalVerdict } from './thermalModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './frameCheck.css';
import { useFloatingPanel } from '../floatingPanel.jsx';

// Analysis > Thermal > Temperature (audit SIM-043): pick faces held at a temperature and faces where heat goes in, choose how the part is
// cooled by the air, see "Ready to run?", and see the steady temperatures on the part. Server: /api/simulation/thermal (studio_simulation.thermal),
// the same solver agents run as thermal.steady and thermal.check.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

async function post(url, body) {
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

export default function ThermalCheck({ path, onClose }) {
  const float = useFloatingPanel('thermal');   // moved by its header, folded to it (floatingPanel.jsx)
  const { units } = useDisplayUnits();
  const length = metres => formatLength(metres, units || 'mm', units === 'in' || units === 'ft' ? 2 : 0).replace(/ \S+$/, '');
  const [picked, setPicked] = useState([]), [tool, setTool] = useState(''), [celsius, setCelsius] = useState(20), [watts, setWatts] = useState(5);
  const [cooling, setCooling] = useState(true), [film, setFilm] = useState(10), [ambient, setAmbient] = useState(20), [reach, setReach] = useState('');
  const [ready, setReady] = useState(null), [answer, setAnswer] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');

  const heatCase = useMemo(() => heatCaseFromPicks(picked, cooling ? { h: +film, ambient: +ambient } : null), [picked, cooling, film, ambient]);
  const body = { path, thermal: heatCase };

  useEffect(() => {   // Ready to run? asked again whenever the case changes (no solve)
    if (!path) { setReady(null); return undefined; }
    let live = true;
    const timer = window.setTimeout(() => post('/api/simulation/thermal/check', body).then(data => { if (live) setReady(data); },
      problem => { if (live) setReady({ ready: false, checks: [{ label: 'Check', ok: false, detail: problem.message }] }); }), 300);
    return () => { live = false; window.clearTimeout(timer); };
  }, [path, heatCase]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {   // a click on a face places a held temperature or a heat input while a tool is on
    if (!tool) return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => {
      const at = event.detail.point.map(v => Math.round(v * 1e5) / 1e5);
      const region = { ...(event.detail.way ? { normal: event.detail.way.map(v => Math.round(v * 1e4) / 1e4) } : {}), ...(+reach > 0 ? { radius: +reach / 1000 } : {}) };
      setAnswer(null);
      setPicked(list => [...list, tool === 'hold' ? { kind: 'hold', at, celsius: +celsius, ...region } : { kind: 'heat', at, watts: +watts, ...region }]);
    };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [tool, celsius, watts, reach]);

  useEffect(() => { fire('mt-analysis-overlay', thermalOverlay(answer, picked)); }, [answer, picked]);
  useEffect(() => () => { fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);

  const run = async () => {
    setBusy(true); setError(''); setTool('');
    try { setAnswer(await post('/api/simulation/thermal', body)); } catch (problem) { setAnswer(null); setError(problem.message); } finally { setBusy(false); }
  };

  const summary = answer?.summary, legend = answer?.legend;
  return <aside ref={float.ref} style={float.style} className={`fold-player frame-check ${float.className}`} aria-label="Temperature">
    <header {...float.grip}><b>Temperature</b><span>{summary ? `${summary.max_temperature_c.toFixed(1)} °C max` : ''}</span>
      <SaveStudyButton workspace="thermal" path={path} disabled={!answer || busy} compact />
      {float.foldButton}<button type="button" aria-label="Close temperature" onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {!path && <p className="flight-error" role="alert">Open a part first.</p>}
      <section aria-label="Heat case">
        <div className="frame-tools" role="group" aria-label="Place on the model">
          <button type="button" aria-pressed={tool === 'hold'} onClick={() => setTool(tool === 'hold' ? '' : 'hold')}>Hold at a temperature</button>
          <button type="button" aria-pressed={tool === 'heat'} onClick={() => setTool(tool === 'heat' ? '' : 'heat')}>Add heat</button>
          <button type="button" title="Remove every picked face" aria-label="Clear the picks" disabled={!picked.length} onClick={() => { setPicked([]); setAnswer(null); }}><Trash2 size={13} /></button>
        </div>
        {tool === 'hold' && <label>Temperature (°C)<input type="number" step="1" value={celsius} onChange={event => setCelsius(event.target.value)} /></label>}
        {tool === 'heat' && <label>Heat (W; negative takes heat out)<input type="number" step="0.5" value={watts} onChange={event => setWatts(event.target.value)} /></label>}
        {tool && <label>Reach (mm, empty: the whole flat face)<input type="number" min="0" step="1" value={reach} onChange={event => setReach(event.target.value)} /></label>}
        {tool && <small>Click a face of the part in the 3D view.</small>}
        <ul className="frame-picks">{picked.map((p, i) => <li key={i}>{heatPickText(p)} at ({p.at.map(length).join(', ')}) {units || 'mm'}
          <button type="button" aria-label="Remove" onClick={() => { setPicked(list => list.filter((_, j) => j !== i)); setAnswer(null); }}><X size={11} /></button></li>)}</ul>
        <label className="frame-inline"><input type="checkbox" checked={cooling} onChange={event => { setCooling(event.target.checked); setAnswer(null); }} />Cooled by the air on every outer face</label>
        {cooling && <div className="frame-force"><label>h (W/m²K)<input type="number" min="0.1" step="1" value={film} onChange={event => setFilm(event.target.value)} /></label>
          <label>Air (°C)<input type="number" step="1" value={ambient} onChange={event => setAmbient(event.target.value)} /></label>
          <InfoTip about="the film coefficient">How easily heat leaves the surface to the air: about 5 to 10 W/m²K in still air, 25 to 100 with a fan, 500 or more in moving water.</InfoTip></div>}
      </section>
      {ready && (picked.length > 0 || cooling) && <section aria-label="Ready to run" className="frame-ready">
        <b>Ready to run?</b>
        <ul>{ready.checks.map(row => <li key={row.label} className={row.ok ? 'ok' : 'bad'}>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}{row.label}{row.detail ? <small> {row.detail}</small> : null}</li>)}</ul>
      </section>}
      <button type="button" className="frame-run" disabled={busy || !ready?.ready} onClick={run}><Play size={13} />{busy ? 'Solving…' : 'Run temperature'}</button>
      {error && <p className="flight-error" role="alert">{error}</p>}
      {summary && <>
        <p className="frame-verdict">{thermalVerdict(summary)}</p>
        <dl className="flight-facts">
          <div><dt>Hottest</dt><dd>{summary.max_temperature_c.toFixed(1)} °C</dd></div>
          <div><dt>Coldest</dt><dd>{summary.min_temperature_c.toFixed(1)} °C</dd></div>
          <div><dt>Heat in</dt><dd>{summary.heat_in_w.toFixed(2)} W</dd></div>
          <div><dt>To the air</dt><dd>{summary.to_air_w.toFixed(2)} W</dd></div>
          <div><dt>Through held faces</dt><dd>{summary.through_held_w.toFixed(2)} W</dd></div>
          <div><dt>Cubes</dt><dd>{summary.cells}</dd></div>
        </dl>
        <div className="frame-legend" aria-label="Temperature, °C"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops({ type: 'range', min: legend.min, max: legend.max }).map(stop => stop.color).join(', ')})` }} />
          <span>{legend.min.toFixed(1)}</span><span>{((legend.min + legend.max) / 2).toFixed(1)}</span><span>{legend.max.toFixed(1)} °C</span></div>
        <details className="frame-hand"><summary>Checks you can make by hand</summary>
          <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table>
          <small>Through a bar held at one end with heat Q at the other: the temperature rise is Q L / (k A).</small>
        </details>
        <details><summary>{summary.notes.length} note{summary.notes.length === 1 ? '' : 's'}</summary><ul>{summary.notes.map(note => <li key={note}>{note}</li>)}</ul></details>
      </>}
      <small>Heat conduction on the same cubes as Solid stress. <InfoTip about="thermal">Each cube is an eight-node brick; the conductivity comes from the material library. Heat on a face is spread by area. Steady state only: no radiation, no heating up over time, no resistance where parts touch. Agents run the same check as thermal.steady.</InfoTip></small>
    </div>
  </aside>;
}

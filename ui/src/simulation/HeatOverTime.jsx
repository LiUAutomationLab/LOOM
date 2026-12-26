import React, { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Check, Pause, Play, X } from 'lucide-react';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { legendStops } from '../analysisOverlays.js';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { HeatSetup } from './ThermalStress.jsx';
import { heatCaseFromPicks } from './thermalModel.js';
import { UNITS, curves, heatOverlay, reachText, timeText } from './heatOverTimeModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './frameCheck.css';

// Analysis > Thermal > Heat over time: the heat of Temperature, a start temperature and a time; then the curves, the colours played over time, and how long
// until a point reaches a temperature. Server: /api/simulation/heat-over-time (studio_simulation.heat_over_time).
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const W = 300, H = 120, INK = { hottest: '#b91c1c', coldest: '#1d4ed8', follow: '#7c3aed' };

async function post(url, body) {
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

export default function HeatOverTime({ path, onClose }) {
  const float = useFloatingPanel('heat-over-time');
  const { units } = useDisplayUnits(), length = (metres, decimals = 2) => formatLength(metres, units || 'mm', decimals);
  const [heat, setHeat] = useState({ picked: [], cooling: true, film: 10, ambient: 20, reference: 20 }), [tool, setTool] = useState(''), [follow, setFollow] = useState(null);
  const [time, setTime] = useState(10), [unit, setUnit] = useState('min'), [size, setSize] = useState('');
  const [ready, setReady] = useState(null), [answer, setAnswer] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [moment, setMoment] = useState(0), [playing, setPlaying] = useState(false);
  const change = setter => value => { setter(value); setAnswer(null); };

  const body = useMemo(() => ({ path, thermal: heatCaseFromPicks(heat.picked, heat.cooling ? { h: +heat.film, ambient: +heat.ambient } : null), start: heat.reference === '' ? 20 : +heat.reference,
    duration: +time * UNITS.find(row => row[0] === unit)[2], follow: follow ? [follow] : [], ...(+size > 0 ? { size: +size / 1000 } : {}) }), [path, heat, time, unit, follow, size]);

  useEffect(() => {   // Ready to run? asked again whenever the set-up changes (no solve)
    if (!path) { setReady(null); return undefined; }
    let live = true;
    const timer = window.setTimeout(() => post('/api/simulation/heat-over-time/check', body).then(data => { if (live) setReady(data); },
      problem => { if (live) setReady({ ready: false, checks: [{ label: 'Check', ok: false, detail: problem.message }] }); }), 300);
    return () => { live = false; window.clearTimeout(timer); };
  }, [body]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {   // the point to follow; faces for heat are picked by HeatSetup
    if (tool !== 'follow') return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => { setFollow(event.detail.point.map(v => Math.round(v * 1e5) / 1e5)); setAnswer(null); setTool(''); };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [tool]);

  useEffect(() => { fire('mt-analysis-overlay', heatOverlay(answer, moment, heat.picked, follow)); }, [answer, moment, heat.picked, follow]);
  useEffect(() => () => { fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);

  const last = answer ? answer.frames.times.length - 1 : 0;
  useEffect(() => {
    if (!playing || !answer) return undefined;
    const timer = window.setTimeout(() => { if (moment >= last) setPlaying(false); else setMoment(moment + 1); }, 250);
    return () => window.clearTimeout(timer);
  }, [playing, moment, answer, last]);

  const run = async () => {
    setBusy(true); setError(''); setTool(''); setPlaying(false);
    try { const data = await post('/api/simulation/heat-over-time', body); setAnswer(data); setMoment(data.frames.times.length - 1); } catch (problem) { setAnswer(null); setError(problem.message); } finally { setBusy(false); }
  };

  return <aside ref={float.ref} style={float.style} className={`fold-player frame-check ${float.className}`} aria-label="Heat over time">
    <header {...float.grip}><b>Heat over time</b><span>{answer ? timeText(answer.frames.times[moment]) : ''}</span>
      <SaveStudyButton workspace="heat-over-time" path={path} disabled={!answer || busy} compact />
      {float.foldButton}<button type="button" aria-label="Close heat over time" onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {!path && <p className="flight-error" role="alert">Open a part first.</p>}
      <HeatSetup heat={heat} setHeat={change(setHeat)} tool={tool} setTool={setTool} length={length} units={units} words="Starts at (°C)" />
      <section aria-label="Time">
        <div className="frame-force"><label>For how long<input type="number" min="0" step="any" value={time} onChange={event => change(setTime)(event.target.value)} /></label>
          <label>Unit<select value={unit} onChange={event => change(setUnit)(event.target.value)}>{UNITS.map(([value, words]) => <option key={value} value={value}>{words}</option>)}</select></label></div>
        <div className="frame-tools"><button type="button" aria-pressed={tool === 'follow'} onClick={() => setTool(tool === 'follow' ? '' : 'follow')}>Pick a point to follow</button>
          {follow && <button type="button" onClick={() => change(setFollow)(null)}>Forget the point</button>}</div>
        {tool === 'follow' && <small>Click a point on the part in the 3D view.</small>}
        <label>Element size (mm, empty: chosen for the part)<input type="number" min="0" step="any" value={size} onChange={event => change(setSize)(event.target.value)} /></label>
      </section>
      {ready && <section aria-label="Ready to run" className="frame-ready"><b>Ready to run?</b>
        <ul>{ready.checks.map(row => <li key={row.label} className={row.ok ? 'ok' : 'bad'}>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}{row.label}{row.detail ? <small> {row.detail}</small> : null}</li>)}</ul></section>}
      <button type="button" className="frame-run" disabled={busy || !ready?.ready} onClick={run}><Play size={13} />{busy ? 'Solving…' : 'Run heat over time'}</button>
      <small>Solved three times, to check the time steps and the mesh. It takes about a minute or two.</small>
      {error && <p className="flight-error" role="alert">{error}</p>}
      {answer && <Result answer={answer} moment={moment} setMoment={value => { setPlaying(false); setMoment(value); }} last={last} playing={playing}
        play={() => { if (!playing && moment >= last) setMoment(0); setPlaying(!playing); }} length={length} />}
      <small>One solid part and one material. No radiation, no contact, no stress. How well the air cools (h) is your own estimate, and the times depend on it. Specific heat comes from the material library and is never guessed.</small>
    </div>
  </aside>;
}

function Result({ answer, moment, setMoment, last, playing, play, length }) {
  const s = answer.summary, { history, legend } = answer, plot = useMemo(() => curves(history, W, H), [history]);
  const [which, setWhich] = useState(history.follow.length ? 'follow' : 'hottest'), [target, setTarget] = useState('');
  const values = which === 'follow' ? history.follow[0]?.values || history.hottest : history[which];
  const steady = history.steady ? which === 'follow' ? history.steady.follow[0] ?? history.steady.hottest : history.steady[which] : null;
  const now = plot.x(answer.frames.times[moment]);
  return <>
    <p className="frame-verdict">After {timeText(s.duration_s)}: from {s.coldest_c.toFixed(1)} to {s.hottest_c.toFixed(1)} °C.</p>
    {s.notes.filter(note => /^(Not settled|The time steps are too long|Some temperatures are)| is only good up to /.test(note)).map(note => <p key={note} className="motion-warning" role="alert"><AlertTriangle size={12} /> {note}</p>)}
    <section aria-label="How long until">
      <b>How long until it reaches a temperature?</b>
      <label>Where<select value={which} onChange={event => setWhich(event.target.value)}>{history.follow.length > 0 && <option value="follow">The picked point</option>}<option value="hottest">The hottest point</option><option value="coldest">The coldest point</option></select></label>
      <label>Temperature (°C)<input type="number" step="1" value={target} onChange={event => setTarget(event.target.value)} /></label>
      {target !== '' && <p role="status">{reachText(history.times, values, +target, steady)}</p>}
    </section>
    <figure className="large-curve"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Temperature against time">
      <line x1="8" y1={H - 8} x2={W - 8} y2={H - 8} /><line x1="8" y1="8" x2="8" y2={H - 8} />
      {plot.lines.map((line, i) => <polyline key={i} points={line.points} style={{ stroke: INK[line.name], fill: 'none', strokeWidth: 1.6 }} />)}
      <line x1={now} x2={now} y1="8" y2={H - 8} style={{ stroke: 'currentColor', strokeDasharray: '3 3', opacity: 0.6 }} />
    </svg><figcaption><small>Up: {plot.min.toFixed(1)} to {plot.max.toFixed(1)} °C. Across: 0 to {timeText(history.times.at(-1))}. <span style={{ color: INK.hottest }}>Hottest</span>, <span style={{ color: INK.coldest }}>coldest</span>{history.follow.length > 0 && <>, <span style={{ color: INK.follow }}>picked point</span></>}.</small></figcaption></figure>
    <div className="frame-tools"><button type="button" aria-label={playing ? 'Stop' : 'Play over time'} onClick={play}>{playing ? <Pause size={13} /> : <Play size={13} />}</button>
      <input type="range" min="0" max={last} step="1" value={moment} aria-label="Moment" style={{ flex: 1 }} onChange={event => setMoment(+event.target.value)} /><span>{timeText(answer.frames.times[moment])}</span></div>
    <div className="frame-legend" aria-label="Temperature, °C"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops({ type: 'range', ...legend }).map(stop => stop.color).join(', ')})` }} />
      <span>{legend.min.toFixed(1)}</span><span>{((legend.min + legend.max) / 2).toFixed(1)}</span><span>{legend.max.toFixed(1)} °C</span></div>
    <dl className="flight-facts">
      {history.steady && <div><dt>Hottest after a long time</dt><dd>{history.steady.hottest.toFixed(1)} °C</dd></div>}
      <div><dt>Heat stored</dt><dd>{Number(s.stored_j.toPrecision(3))} J</dd></div>
      <div><dt>Change, half steps</dt><dd>{(s.step_change * 100).toFixed(1)} %</dd></div>
      <div><dt>Change, two meshes</dt><dd>{(s.mesh_change * 100).toFixed(1)} %</dd></div>
      <div><dt>Elements</dt><dd>{s.cells} of {length(s.size_m)}</dd></div>
    </dl>
    <small>Solved by {s.solver_name}, in {s.steps} time steps.</small>
    <details className="frame-hand"><summary>Checks you can make by hand</summary>
      <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table>
      <small>A small metal part cooling in air loses 63 % of its temperature difference in m c / (h A).</small></details>
    <details><summary>{s.notes.length} note{s.notes.length === 1 ? '' : 's'}</summary><ul>{s.notes.map(note => <li key={note}>{note}</li>)}</ul></details>
  </>;
}

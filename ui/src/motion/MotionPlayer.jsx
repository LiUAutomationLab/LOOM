import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Pause, Play, RefreshCw, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import ClashCheck from './ClashCheck.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import FilmButton from '../FilmButton.jsx';
import { dropScene, loopTime, motionPoses, sampleAt, torquePlot } from './motionPose.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './motion.css';

// Simulation > Motion: the open model as rigid bodies on joints, stepped by MuJoCo on the server (mtstudio/motion). The joints are found by
// nudging the model's angle and length parameters and seeing which parts turn or slide rigidly; that search is cached per saved file.
// Drop lets the model go onto a floor; Sweep holds the base and drives one joint across its range, with the torque every joint needs.
// Only the picture moves: the model is not rebuilt, and closing the panel puts it back. Clashes is the exception: it rebuilds the saved model
// at poses across each joint's range on the server and lists what runs into what (ClashCheck.jsx, mtstudio/motion/clashes.py).
const pose = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));
const view = detail => window.dispatchEvent(new CustomEvent('mt-flight-view', { detail }));
const VERDICTS = { stands: 'Stands', 'falls over': 'Falls over', 'still moving': 'Still moving', swept: 'Swept', ran: 'Ran', stalled: 'Stalled' };
const W = 276, H = 90;

async function simulate(body) {
  const response = await fetch('/api/motion/simulate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

// A step name in the joint list: a click selects that feature, so it lights in 3D, and shows its declaration in the code (the Split view opens
// when the code is not on screen, and the code is asked for the place once it has mounted).
export const StepLink = ({ name, title, onShowCode, children }) => <button type="button" className="motion-step" title={title || `Select ${name}: it lights in 3D and the code opens at it`}
  onClick={() => {
    window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name } }));
    const go = () => window.dispatchEvent(new CustomEvent('mt-code-goto', { detail: { module: name } }));
    if (onShowCode?.()) window.setTimeout(go, 350); else go();
  }}>{children || name}</button>;
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

// What Motion made of the model's steps, grouped by what it does with them: moves, fixes together, holds, or leaves as design parameters.
function JointList({ run, joints, movable, onShowCode }) {
  const fixed = run.fixed || [], held = run.held || [], skipped = run.skipped || [];
  return <details className="motion-joints">
    <summary>{plural(movable.length, 'joint')} found{fixed.length ? `, ${fixed.length} fixed` : ''}{run.cached ? '' : ' (just now)'}</summary>
    <h4>Moves ({joints.length})</h4>
    {joints.length ? <ul>{joints.map(j => <li key={j.parameter}>
      <b>{j.parameter}</b> {j.absorbed ? 'free base' : j.type}{j.parent ? `, on ${j.parent}` : ''}: {plural(j.parts, 'part')}{j.riders ? `, ${j.riders} coupled` : ''}
      <small>{j.source === 'joint step' && j.step ? <>from <StepLink name={j.step} onShowCode={onShowCode} /></>
        : <><span className="motion-guessed">guessed:</span> no joint step, found by nudging the parameter</>}</small>
    </li>)}</ul> : <small>Nothing moves: every part is fixed or held.</small>}
    {fixed.length > 0 && <><h4>Fixed together ({fixed.length})</h4>
      <p>{fixed.map((f, i) => <React.Fragment key={f.step}>{i ? ', ' : ''}<StepLink name={f.step} onShowCode={onShowCode}
        title={`${f.step}: ${plural(f.parts, 'part')}${f.parent ? `, rides on ${f.parent}` : ''}. Select it: it lights in 3D and the code opens at it`} /></React.Fragment>)}</p></>}
    {held.length > 0 && <><h4>Not simulated yet ({held.length})</h4>
      <ul>{held.map(h => <li key={h.step}><StepLink name={h.step} onShowCode={onShowCode} />{h.class ? ` (${h.class})` : ''}<small>{h.why}</small></li>)}</ul></>}
    {skipped.length > 0 && <><h4>Not joints ({skipped.length}) <InfoTip about="these parameters">Design parameters: they drive no joint, or change the shape of a part.</InfoTip></h4>
      <p>{skipped.map(s => s.parameter).join(', ')}</p></>}
  </details>;
}

// Where the panel's left edge goes. The panel is fixed to the window's left edge, which in Split is the code: there it moves into the 3D pane,
// beside the Browser panel when the panel still fits, else at the pane's left edge. It follows the divider and window size. null = the CSS default.
const PANEL_W = 310, GAP = 12;
export function paneLeft(pane, browser) {
  if (!pane || pane.left < 40) return null;   // the 3D view starts at the window's edge: nothing to move off
  if (browser && browser.width > 0 && browser.left >= pane.left - 1 && browser.right + GAP + PANEL_W <= pane.right) return Math.round(browser.right + GAP);
  return Math.round(pane.left + GAP);
}
function usePaneLeft(lens) {
  const [left, setLeft] = useState(null);
  useEffect(() => {
    const shown = selector => [...document.querySelectorAll(selector)].find(element => element.getBoundingClientRect().width > 0);
    const measure = () => { const pane = shown('.three-viewport'), browser = shown('aside.browser-tree');
      setLeft(paneLeft(pane?.getBoundingClientRect(), browser?.getBoundingClientRect())); };
    const frame = requestAnimationFrame(measure), later = window.setTimeout(measure, 400);   // the view switch lays out after this render
    const watch = typeof ResizeObserver === 'function' ? new ResizeObserver(measure) : null;
    const pane = shown('.three-viewport'); if (watch && pane) watch.observe(pane);
    window.addEventListener('resize', measure);
    return () => { cancelAnimationFrame(frame); window.clearTimeout(later); watch?.disconnect(); window.removeEventListener('resize', measure); };
  }, [lens]);
  return left;
}

// Motor runs (Audit AS-027 round 3, 2026-12-09): one motor on the joint chosen at the speed typed; contacts said in words.
export const motorDrives = (joint, speed) => joint ? [{ joint, speed: Number(speed) || 0.5 }] : [];
export const motorContactText = (contacts = []) => contacts.length ? contacts.map(row => `${row.pair[0]} touches ${row.pair[1]} from ${row.from_s.toFixed(2)} s`).join('; ') : 'No parts touched';

export default function MotionPlayer({ path, startMode = 'drop', startJoint = '', lens, onShowCode, onClose }) {
  const [motorSpeed, setMotorSpeed] = useState('0.5');   // Motor (AS-027 round 3): rad/s for a turn, m/s for a slide
  const [mode, setMode] = useState(startMode), [picked, setPicked] = useState({ path: startJoint ? path : '', name: startJoint || '' }), [run, setRun] = useState(null), [error, setError] = useState('');
  const [busy, setBusy] = useState(false), [time, setTime] = useState(0), [refresh, setRefresh] = useState(0);
  const [playing, setPlaying] = useState(() => !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const asked = useRef(0), began = useRef(0), fresh = useRef(false), refreshed = useRef(0);
  const left = usePaneLeft(lens);
  const joint = picked.path === path ? picked.name : '';   // a joint picked on one model means nothing on the next
  const samples = run?.samples, duration = samples?.length ? samples[samples.length - 1][0] : 0;

  useEffect(() => { setMode(startMode); }, [startMode]);
  useEffect(() => { setRun(null); }, [path]);   // another model: its joints are found afresh
  useEffect(() => {
    if (!path) { setRun(null); setError('Open a model first: Simulation > Motion > Bicycle opens an example.'); return undefined; }
    const ticket = ++asked.current;
    setBusy(true); setError('');
    const again = refresh !== refreshed.current; refreshed.current = refresh;
    simulate({ source_path: path, mode: mode === 'clashes' ? 'joints' : mode, joint: mode === 'sweep' ? joint || undefined : undefined, refresh: again,
      ...(mode === 'motors' ? { motors: motorDrives(joint, motorSpeed) } : {}) })
      .then(answer => { if (ticket === asked.current) setRun(answer); })
      .catch(problem => { if (ticket === asked.current) { setRun(null); setError(problem.message); } })
      .finally(() => { if (ticket === asked.current) setBusy(false); });
    return undefined;
  }, [path, mode, joint, refresh, mode === 'motors' ? motorSpeed : '']);

  useEffect(() => { setTime(0); fresh.current = true; }, [run]);
  useEffect(() => {
    if (!playing || !duration) return undefined;
    let frame;
    began.current = performance.now() - (fresh.current ? 0 : time * 1000);
    fresh.current = false;
    const tick = now => { setTime(loopTime(now - began.current, duration)); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, duration, run]);

  const now = useMemo(() => sampleAt(samples, time), [samples, time]);
  const scene = useMemo(() => run?.mode === 'drop' ? dropScene(run) : null, [run]);
  useEffect(() => { pose(run && now ? motionPoses(run, now) : null); }, [run, now]);
  useEffect(() => { view(scene); }, [scene]);
  useEffect(() => () => { pose(null); view(null); }, []);

  const clashes = mode === 'clashes';
  const summary = run?.summary, joints = run?.joints || [], movable = joints.filter(j => !j.absorbed);
  const plot = run?.mode === 'sweep' ? torquePlot(run, run.driven, W, H) : null;
  const cursor = plot && now ? plot.x(now[0]) : null;
  return <aside className="fold-player flight-player motion-player" aria-label="Motion" style={left != null ? { left } : undefined}>
    <header><b>Motion</b><span>{time.toFixed(2)} s</span>
      <SaveStudyButton workspace="motion" path={path} disabled={!run || busy} compact />
      {mode !== 'clashes' && <FilmButton compact className="" name={`${(path || 'model').split('/').pop().replace(/\.mt$/, '')} ${mode}`} seconds={duration} disabled={!run || busy} before={() => setPlaying(false)} fail={setError} show={setTime} />}
      <button type="button" title="Find the joints of the saved model again" aria-label="Refresh" onClick={() => setRefresh(value => value + 1)}><RefreshCw size={13} /></button>
      <button type="button" aria-label="Close motion" onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      <div className="motion-modes" role="radiogroup" aria-label="Run">
        {[['drop', 'Drop'], ['sweep', 'Sweep a joint'], ['motors', 'Motor'], ['clashes', 'Clashes']].map(([value, label]) =>
          <button key={value} type="button" role="radio" aria-checked={mode === value} className={mode === value ? 'active' : ''} onClick={() => setMode(value)}>{label}</button>)}
      </div>
      {mode === 'motors' && <label>Speed<input aria-label="Motor speed" type="number" step="any" value={motorSpeed} onChange={event => setMotorSpeed(event.target.value)} /><small>rad/s (a slide: m/s)</small></label>}
      {(mode === 'sweep' || mode === 'motors') && movable.length > 0 && <label>Joint
        <select value={joint || run?.driven || run?.drives?.[0]?.joint || ''} onChange={event => setPicked({ path, name: event.target.value })}>
          {movable.map(j => <option key={j.parameter} value={j.parameter}>{j.parameter} ({j.type})</option>)}
        </select></label>}
      {error && <p className="flight-error" role="alert">{error}</p>}
      {clashes && run && run.source_path === path && <ClashCheck path={path} joints={movable} onShowCode={onShowCode} />}
      {clashes && run && <JointList run={run} joints={joints} movable={movable} onShowCode={onShowCode} />}
      {busy && <small aria-live="polite">{run?.source_path === path ? 'Running…' : <>Finding the joints (a few minutes the first time)… <InfoTip about="the wait">The model is built once for each angle and length parameter. After that it is remembered for this saved file.</InfoTip></>}</small>}
      {run && !clashes && summary && <>
        <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? 'Pause' : 'Play'} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label="Time" min="0" max={duration} step="0.01" value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} />
        </div>
        {plot && <svg className="flight-plot motion-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Load on ${run.driven} against time; largest ${plot.top.toFixed(2)}`}>
          <line className="ground" x1="0" x2={W} y1={H / 2} y2={H / 2} />
          <polyline className="still" points={plot.still} />
          <polyline className="path" points={plot.moving} />
          {cursor != null && <line className="cursor" x1={cursor} x2={cursor} y1="4" y2={H - 4} />}
        </svg>}
        <p className={`flight-verdict ${summary.verdict.replace(' ', '-')}`}><b>{VERDICTS[summary.verdict] || summary.verdict}.</b> {summary.why}</p>
        {run.mode === 'drop' && <dl className="flight-facts">
          <div><dt>Tilt</dt><dd>{summary.tilt_deg.toFixed(0)}°</dd></div>
          <div><dt>At rest</dt><dd>{summary.settled_s != null ? `${summary.settled_s.toFixed(1)} s` : 'no'}</dd></div>
          <div><dt>Mass</dt><dd>{summary.mass_kg.toFixed(2)} kg</dd></div>
          <div><dt>Peak floor force</dt><dd>{summary.peak_force_per_weight.toFixed(1)} × weight</dd></div>
        </dl>}
        {run.mode === 'sweep' && <table className="motion-loads">
          <thead><tr><th>Joint</th><th>Moving</th><th>Held still</th></tr></thead>
          <tbody>{summary.peaks.map(row => <tr key={row.joint} className={row.joint === run.driven ? 'driven' : ''}><td>{row.joint}</td><td>{row.peak.toFixed(2)} {row.unit}</td><td>{row.hold.toFixed(2)} {row.unit}</td></tr>)}</tbody>
        </table>}
        {run.mode === 'motors' && <table className="motion-loads">
          <thead><tr><th>Motor</th><th>Got to</th><th>Most it gave</th></tr></thead>
          <tbody>{summary.motors.map(row => <tr key={row.joint} className="driven"><td>{row.joint}{row.stalled ? ' (stalled)' : ''}</td><td>{row.reached.toFixed(1)} {row.unit}</td><td>{row.peak.toFixed(3)} {row.peak_unit}</td></tr>)}</tbody>
        </table>}
        {run.mode === 'motors' && <p className="dialog-hint">{motorContactText(summary.contacts)}</p>}
        <JointList run={run} joints={joints} movable={movable} onShowCode={onShowCode} />
        <small>
          {summary.parts_without_material ? `${summary.parts_without_material} part${summary.parts_without_material === 1 ? ' has' : 's have'} no material. ` : ''}
          <InfoTip about="the simulation">{summary.parts_without_material ? 'A part without a material counts as 1000 kg/m³. ' : ''}{run.mode === 'motors' ? 'Rigid parts, the base held; parts collide with each other by their convex hulls.' : 'Rigid parts; each touches the floor by its convex hull and parts do not collide with each other here (Motor: they do).'} Runs the saved model: after a change, save, then refresh here.</InfoTip>
        </small>
      </>}
    </div>
  </aside>;
}

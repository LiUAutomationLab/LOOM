import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Pause, Play, RefreshCw, Square, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import ClashCheck from './ClashCheck.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import FilmButton from '../FilmButton.jsx';
import { dropScene, loopTime, motionPoses, sampleAt, torquePlot } from './motionPose.js';
import { handPicks, jointPick } from '../simulation/frameCheckModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './motion.css';
import { t } from '../i18n/index.js';
import { useFloatingPanel } from '../floatingPanel.jsx';

// Simulation > Dynamics (and Clashes, under Kinematics): the open model as rigid bodies on joints, stepped by MuJoCo on the server (mtstudio/motion). The joints are found by
// nudging the model's angle and length parameters and seeing which parts turn or slide rigidly; that search is cached per saved file.
// Drop lets the model go onto a floor; Sweep holds the base and drives one joint across its range, with the torque every joint needs.
// Only the picture moves: the model is not rebuilt, and closing the panel puts it back. Clashes is the exception: it rebuilds the saved model
// at poses across each joint's range on the server and lists what runs into what (ClashCheck.jsx, mtstudio/motion/clashes.py).
const pose = poses => window.dispatchEvent(new CustomEvent('mt-body-pose', { detail: { poses } }));
const view = detail => window.dispatchEvent(new CustomEvent('mt-flight-view', { detail }));
const VERDICTS = { stands: 'Stands', 'falls over': 'Falls over', 'still moving': 'Still moving', swept: 'Swept', ran: 'Ran', stalled: 'Stalled' };
const W = 276, H = 90;

async function call(url, body) {
  const response = await fetch(url, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

// A run in the background (audit SIM-015): start it, then ask how it goes until it is done; `stage` gets the progress line. `live()` false: a newer run
// took over, so this one stops asking. Stopped runs reject with 'Stopped'.
export async function simulate(body, stage = () => {}, live = () => true) {
  const started = await call('/api/motion/simulate/start', body);
  const ticket = started.ticket;
  for (;;) {
    await new Promise(resolve => window.setTimeout(resolve, 400));
    if (!live()) throw new Error('replaced');
    const state = await call('/api/motion/simulate/status');
    if (state.ticket !== ticket) throw new Error('replaced');
    if (state.state === 'done') return state.result;
    if (state.state === 'error') throw new Error(state.message);
    if (state.state === 'stopped') throw new Error('Stopped');
    stage(`${state.stage}${state.seconds ? ` (${Math.round(state.seconds)} s)` : ''}`);
  }
}
const stopRun = () => call('/api/motion/simulate/cancel', {}).catch(() => {});
// The time of a run and a motor's torque limit (audit SIM-016), as numbers the server takes; an empty or wrong box keeps the default.
// The height and angle last typed for a model stay when Impact opens and Drop comes back.
const FALL = { height: '20', tiltX: '0', tiltY: '0' };   // mm, degrees
let lastFall = { path: '', fall: FALL };
// Drop: the height (typed in mm) and the start angle; an empty or wrong box keeps the default, and the server says what is out of range.
export const dropOptions = ({ height, tiltX, tiltY }) => {
  const value = text => (String(text).trim() !== '' && Number.isFinite(Number(text)) ? Number(text) : null);
  const h = value(height), x = value(tiltX), y = value(tiltY);
  return { ...(h != null && h >= 0 ? { height: h / 1000 } : {}), ...(x ? { tilt_x: x } : {}), ...(y ? { tilt_y: y } : {}) };
};
export const runOptions = text => { const value = Number(text); return text !== '' && Number.isFinite(value) && value > 0 ? { duration: value } : undefined; };

// A step name in the joint list: a click selects that feature, so it lights in 3D, and shows its declaration in the code (the Split view opens
// when the code is not on screen, and the code is asked for the place once it has mounted).
export const StepLink = ({ name, title, onShowCode, children }) => <button type="button" className="motion-step" title={title || t('Select {name}: it lights in 3D and the code opens at it', { name: name })}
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
    <summary>{plural(movable.length, 'joint')} found{fixed.length ? t(', {length} fixed', { length: fixed.length }) : ''}{run.cached ? '' : ' (just now)'}</summary>
    <h4>{t('Moves ({length})', { length: joints.length })}</h4>
    {joints.length ? <ul>{joints.map(j => <li key={j.parameter}>
      <b>{j.parameter}</b> {j.absorbed ? t('free base') : j.type}{j.parent ? t(', on {parent}', { parent: j.parent }) : ''}: {plural(j.parts, 'part')}{j.riders ? t(', {riders} coupled', { riders: j.riders }) : ''}
      <small>{j.source === 'joint step' && j.step ? <>from <StepLink name={j.step} onShowCode={onShowCode} /></>
        : <><span className="motion-guessed">{t('guessed:')}</span> {t('no joint step, found by nudging the parameter')}</>}</small>
    </li>)}</ul> : <small>{t('Nothing moves: every part is fixed or held.')}</small>}
    {fixed.length > 0 && <><h4>{t('Fixed together ({length})', { length: fixed.length })}</h4>
      <p>{fixed.map((f, i) => <React.Fragment key={f.step}>{i ? ', ' : ''}<StepLink name={f.step} onShowCode={onShowCode}
        title={`${f.step}: ${plural(f.parts, 'part')}${f.parent ? `, rides on ${f.parent}` : ''}. Select it: it lights in 3D and the code opens at it`} /></React.Fragment>)}</p></>}
    {held.length > 0 && <><h4>{t('Not simulated yet ({length})', { length: held.length })}</h4>
      <ul>{held.map(h => <li key={h.step}><StepLink name={h.step} onShowCode={onShowCode} />{h.class ? ` (${h.class})` : ''}<small>{h.why}</small></li>)}</ul></>}
    {skipped.length > 0 && <><h4>{t('Not joints (')}{skipped.length}) <InfoTip about={t('these parameters')}>{t('Design parameters: they drive no joint, or change the shape of a part.')}</InfoTip></h4>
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
export function usePaneLeft(lens) {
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
export const motorDrives = (joint, speed, limit) => joint ? [{ joint, speed: Number(speed) || 0.5, ...(Number(limit) > 0 ? { limit: Number(limit) } : {}) }] : [];
export const motorContactText = (contacts = []) => contacts.length ? contacts.map(row => `${row.pair[0]} touches ${row.pair[1]} from ${row.from_s.toFixed(2)} s`).join('; ') : 'No parts touched';

export default function MotionPlayer({ path, startMode = 'drop', startJoint = '', lens, onShowCode, onClose }) {
  const float = useFloatingPanel('motion');   // moved by its header, folded to it (floatingPanel.jsx)
  const [motorSpeed, setMotorSpeed] = useState('0.5');   // Motor (AS-027 round 3): rad/s for a turn, m/s for a slide
  const [runTime, setRunTime] = useState(String(startMode === 'motors' ? 2 : 3)), [motorLimit, setMotorLimit] = useState('10'), [stage, setStage] = useState('');
  const [fall, setFallen] = useState(() => (lastFall.path === path ? lastFall.fall : FALL)), setFall = next => { lastFall = { path, fall: next }; setFallen(next); };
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
    if (!path) { setRun(null); setError('Open a model first, for example Bicycle in the Model Library.'); return undefined; }
    const ticket = ++asked.current;
    const again = refresh !== refreshed.current; refreshed.current = refresh;
    const options = mode === 'clashes' ? undefined : mode === 'drop' ? { ...runOptions(runTime), ...dropOptions(fall) } : runOptions(runTime);
    const timer = window.setTimeout(() => {   // a short wait, so typing a time or a speed runs once
      setBusy(true); setError(''); setStage('');
      simulate({ source_path: path, mode: mode === 'clashes' ? 'joints' : mode, joint: mode === 'sweep' ? joint || undefined : undefined, refresh: again,
        ...(options ? { options } : {}), ...(mode === 'motors' ? { motors: motorDrives(joint, motorSpeed, motorLimit) } : {}) }, setStage, () => ticket === asked.current)
        .then(answer => { if (ticket === asked.current) setRun(answer); })
        .catch(problem => { if (ticket === asked.current) { setRun(null); setError(problem.message === 'Stopped' ? 'Stopped. Change a setting or press Refresh to run again.' : problem.message); } })
        .finally(() => { if (ticket === asked.current) setBusy(false); });
    }, 500);
    return () => window.clearTimeout(timer);
  }, [path, mode, joint, refresh, mode === 'clashes' ? '' : runTime, mode === 'motors' ? `${motorSpeed} ${motorLimit}` : mode === 'drop' ? `${fall.height} ${fall.tiltX} ${fall.tiltY}` : '']);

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
  return <aside ref={float.ref} className={`fold-player flight-player motion-player ${float.className}`} aria-label={clashes ? t('Clashes') : t('Dynamics')} style={{ ...(left != null ? { left } : {}), ...float.style }}>
    <header {...float.grip}><b>{clashes ? t('Clashes') : t('Dynamics')}</b>{!clashes && <span>{time.toFixed(2)} s</span>}
      <SaveStudyButton workspace="motion" path={path} disabled={!run || busy} compact />
      {mode !== 'clashes' && <FilmButton compact className="" name={`${(path || 'model').split('/').pop().replace(/\.mt$/, '')} ${mode}`} seconds={duration} disabled={!run || busy} before={() => setPlaying(false)} fail={setError} show={setTime} />}
      <button type="button" title={t('Find the joints of the saved model again')} aria-label={t('Refresh')} onClick={() => setRefresh(value => value + 1)}><RefreshCw size={13} /></button>
      {float.foldButton}<button type="button" aria-label={t('Close motion')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {!clashes && <div className="motion-modes" role="radiogroup" aria-label={t('Run')}>
        {[['drop', 'Drop'], ['sweep', 'Sweep a joint'], ['motors', 'Motor']].map(([value, label]) =>
          <button key={value} type="button" role="radio" aria-checked={mode === value} className={mode === value ? 'active' : ''} onClick={() => setMode(value)}>{t(label)}</button>)}
      </div>}
      {mode === 'motors' && <label>{t('Speed')}<input aria-label={t('Motor speed')} type="number" step="any" value={motorSpeed} onChange={event => setMotorSpeed(event.target.value)} /><small>rad/s (a slide: m/s)</small></label>}
      {mode === 'motors' && <label>{t('Torque limit')}<input aria-label={t('Motor torque limit')} type="number" min="0" step="any" value={motorLimit} onChange={event => setMotorLimit(event.target.value)} /><small>{t('N m (a slide: N)')}</small></label>}
      {mode === 'drop' && <label>{t('Drop height')}<input aria-label={t('Drop height in mm')} type="number" min="0" max="10000" step="any" value={fall.height} onChange={event => setFall({ ...fall, height: event.target.value })} /><small>mm</small></label>}
      {mode === 'drop' && <label>{t('Start angle')}<span className="motion-angles"><input aria-label={t('Start angle about X in degrees')} title={t('Start angle about X in degrees')} type="number" min="-180" max="180" step="any" value={fall.tiltX} onChange={event => setFall({ ...fall, tiltX: event.target.value })} />
        <input aria-label={t('Start angle about Y in degrees')} title={t('Start angle about Y in degrees')} type="number" min="-180" max="180" step="any" value={fall.tiltY} onChange={event => setFall({ ...fall, tiltY: event.target.value })} /></span><small>{t('° about X, Y')}</small></label>}
      {mode !== 'clashes' && <label>{mode === 'sweep' ? t('Time out and back') : t('Time')}<input aria-label={t('Run time')} type="number" min="0.1" max="30" step="0.5" value={runTime} onChange={event => setRunTime(event.target.value)} /><small>{t('s, 0.1 to 30')}</small></label>}
      {(mode === 'sweep' || mode === 'motors') && movable.length > 0 && <label>{t('Joint')}
        <select value={joint || run?.driven || run?.drives?.[0]?.joint || ''} onChange={event => setPicked({ path, name: event.target.value })}>
          {movable.map(j => <option key={j.parameter} value={j.parameter}>{j.parameter} ({j.type})</option>)}
        </select></label>}
      {error && <p className="flight-error" role="alert">{error}</p>}
      {clashes && run && run.source_path === path && <ClashCheck path={path} joints={movable} onShowCode={onShowCode} />}
      {clashes && run && <JointList run={run} joints={joints} movable={movable} onShowCode={onShowCode} />}
      {busy && <div className="motion-progress"><small aria-live="polite">{stage ? t('{value}{value2}…', { value: stage[0].toUpperCase(), value2: stage.slice(1) }) : t('Starting…')}{!run || run.source_path !== path ? <> <InfoTip about={t('the wait')}>{t('The first run builds the model once for each angle and length parameter to find the joints (a few minutes for a large model). After that it is remembered for this saved file.')}</InfoTip></> : null}</small>
        <button type="button" onClick={stopRun}><Square size={11} />{t('Stop')}</button></div>}
      {run && !clashes && summary && <>
        <div className="fold-time">
          <button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={duration} step="0.01" value={time} onChange={event => { setPlaying(false); setTime(+event.target.value); }} />
        </div>
        {plot && <svg className="flight-plot motion-plot" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Load on {driven} against time; largest {value}', { driven: run.driven, value: plot.top.toFixed(2) })}>
          <line className="ground" x1="0" x2={W} y1={H / 2} y2={H / 2} />
          <polyline className="still" points={plot.still} />
          <polyline className="path" points={plot.moving} />
          {cursor != null && <line className="cursor" x1={cursor} x2={cursor} y1="4" y2={H - 4} />}
          <text className="tick" x="3" y="10">+{plot.top.toFixed(1)} {plot.unit}</text>
          <text className="tick" x="3" y={H - 3}>-{plot.top.toFixed(1)} {plot.unit}</text>
          <text className="tick" x={W - 3} y={H / 2 - 3} textAnchor="end">{plot.t1.toFixed(1)} s</text>
        </svg>}
        {plot && <p className="motion-legend"><span className="moving" />moving<span className="still" />{t('held still (gravity only)')}</p>}
        <p className={`flight-verdict ${summary.verdict.replace(' ', '-')}`}><b>{VERDICTS[summary.verdict] || summary.verdict}.</b> {summary.why}</p>
        {run.mode === 'drop' && <dl className="flight-facts">
          <div><dt>{t('Tilt')}</dt><dd>{summary.tilt_deg.toFixed(0)}°</dd></div>
          <div><dt>{t('At rest')}</dt><dd>{summary.settled_s != null ? `${summary.settled_s.toFixed(1)} s` : 'no'}</dd></div>
          <div><dt>{t('Mass')}</dt><dd>{summary.mass_kg.toFixed(2)} kg</dd></div>
          <div><dt>{t('Peak floor force')}</dt><dd>{summary.peak_force_per_weight.toFixed(1)} {t('× weight')}</dd></div>
        </dl>}
        {run.mode === 'drop' && <p className="motion-warning" role="note">{t('Peak floor force')}: {t('a rough estimate that ignores how stiff the part and the floor are. Do not use it to judge strength.')}</p>}
        {run.mode === 'drop' && run.landing && <button type="button" className="motion-step" disabled={busy} title={t('The stress in the part when it lands like this')} onClick={() => window.dispatchEvent(new CustomEvent('mt-motion', { detail: { command: 'impact' } }))}>{t('Calculate the impact')}</button>}
        {run.mode === 'sweep' && <table className="motion-loads">
          <thead><tr><th>{t('Joint')}</th><th>{t('Moving')}</th><th>{t('Held still')}</th><th title={t('What speeding up and slowing down adds to holding')}>{t('Speed-up part')}</th><th /></tr></thead>
          <tbody>{summary.peaks.map(row => <tr key={row.joint} className={row.joint === run.driven ? 'driven' : ''}><td>{row.joint}</td><td>{row.peak.toFixed(2)} {row.unit}</td><td>{row.hold.toFixed(2)} {row.unit}</td><td>{row.inertia != null ? `${row.inertia.toFixed(2)} ${row.unit}` : ''}</td>
            <td>{joints.find(j => j.parameter === row.joint)?.pos && <button type="button" className="motion-step" title={t('Open Frame check with this joint\'s peak load placed at the joint: add the supports and run')}
              onClick={() => { handPicks([jointPick(joints.find(j => j.parameter === row.joint), row.peak)]); window.dispatchEvent(new CustomEvent('mt-frame-check', { detail: { kind: 'frame' } })); }}>{t('Check')}</button>}</td></tr>)}</tbody>
        </table>}
        {run.mode === 'motors' && <table className="motion-loads">
          <thead><tr><th>{t('Motor')}</th><th>{t('Got to')}</th><th>{t('Most it gave')}</th></tr></thead>
          <tbody>{summary.motors.map(row => <tr key={row.joint} className="driven"><td>{row.joint}{row.stalled ? ' (stalled)' : ''}</td><td>{row.reached.toFixed(1)} {row.unit}</td><td>{row.peak.toFixed(3)} {row.peak_unit}</td></tr>)}</tbody>
        </table>}
        {run.mode === 'motors' && <p className="dialog-hint">{motorContactText(summary.contacts)}</p>}
        {summary.notes?.map(note => <p key={note} className="motion-warning" role="note">{note}</p>)}
        <JointList run={run} joints={joints} movable={movable} onShowCode={onShowCode} />
        <small>
          <InfoTip about={t('the simulation')}>{summary.parts_without_material ? 'A part without a material counts as 1000 kg/m³. ' : ''}{run.mode === 'motors' ? t('Rigid parts, the base held; parts collide with each other by their convex hulls.') : t('Rigid parts; each touches the floor by its convex hull and parts do not collide with each other here (Motor: they do).')} {t('Runs the saved model: after a change, save, then refresh here.')}</InfoTip>
        </small>
      </>}
    </div>
  </aside>;
}

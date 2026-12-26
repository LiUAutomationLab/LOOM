import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Crosshair, Download, Pause, Play, Plus, Square, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import FilmButton from '../FilmButton.jsx';
import { useFloatingPanel } from '../floatingPanel.jsx';
import { useViewBodies } from '../viewBodies.js';
import { t } from '../i18n/index.js';
import { Graph } from './KinematicsPanel.jsx';
import JointStress from './JointStress.jsx';
import { simulate, usePaneLeft } from './MotionPlayer.jsx';
import { loopTime, motionPoses, sampleAt } from './motionPose.js';
import { short } from './kinematicsModel.js';
import { EMPTY, dynamicsRequest, graphsOf, nearest, newRow, sceneOf, unitNames } from './dynamicsModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './motion.css';

// Simulation > Dynamics > Joint forces: the force and torque every joint carries while motors, loads, springs, dampers and friction act on the open model.
// The run is on the server (mtstudio/motion/dynamics.py, MuJoCo) from the saved file; nothing here changes the model. A field left empty is zero.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const TABS = [['motors', 'Motors'], ['loads', 'Loads'], ['springs', 'Springs'], ['joints', 'In joints']];
const HINTS = { motors: 'A motor turns a joint at one speed from the start; speed 0 holds it still. Without a motor the joint is free.', loads: 'A force or a torque on a part, all the time or for a span of time.',
  springs: 'A spring or damper between two points. Leave the length empty for a spring at rest as drawn.', joints: 'A spring, damper or friction in a joint. What you leave empty is zero.' };

const Field = ({ label, unit, value, onChange, hint }) => <label>{label}<input type="text" inputMode="decimal" value={value} placeholder={hint} onChange={event => onChange(event.target.value)} /><small>{unit}</small></label>;

export default function DynamicsPanel({ path, start, lens, onClose }) {
  const float = useFloatingPanel('dynamics'), left = usePaneLeft(lens), bodies = useViewBodies();
  const [tab, setTab] = useState(start?.tab || 'motors'), [set, setSet] = useState({ ...EMPTY, ...start?.set }), [picking, setPicking] = useState(null);      // { key, n, slot }
  const [joints, setJoints] = useState(null), [run, setRun] = useState(null), [stage, setStage] = useState(''), [error, setError] = useState('');
  const [shown, setShown] = useState(''), [directions, setDirections] = useState('world'), [time, setTime] = useState(0), [playing, setPlaying] = useState(false), [stress, setStress] = useState(false);
  const asked = useRef(0), busy = Boolean(stage), kept = useRef(start?.set ? path : '');
  const stop = () => fetch('/api/motion/simulate/cancel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
  const change = more => { setSet(old => ({ ...old, ...more })); setRun(null); setPlaying(false); };
  const edit = (key, n, more) => change({ [key]: set[key].map((row, i) => (i === n ? { ...row, ...more } : row)) });
  const told = problem => (problem.message === 'Stopped' ? t('Stopped. Press Run to run it again.') : problem.message === 'replaced' ? t('Another motion run took over. Press Run to run it again.') : problem.message);

  useEffect(() => { if (start?.tab) { setTab(start.tab); setPicking(null); } }, [start]);
  useEffect(() => {      // another model: its own joints and nothing set; a study opened again keeps its settings
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setRun(null); setJoints(null); setError(''); setPicking(null); setPlaying(false);
    if (kept.current !== path) setSet(EMPTY);
    kept.current = '';
    if (!path) { setError(t('Open a model with a joint first.')); return undefined; }
    setStage(t('Reading the joints'));
    simulate({ source_path: path, mode: 'movable' }, text => { if (live()) setStage(text); }, live).then(answer => { if (live()) setJoints(answer.joints); })
      .catch(problem => { if (live()) setError(problem.message === 'replaced' ? t('Another motion run took over. Close this panel and open it again.') : problem.message); }).finally(() => { if (live()) setStage(''); });
    return () => { asked.current += 1; };
  }, [path]);

  const go = () => {
    const request = dynamicsRequest(set, joints);
    if (request.error) { setError(t(request.error)); return; }
    const ticket = ++asked.current, live = () => ticket === asked.current;
    setError(''); setRun(null); setPlaying(false); setTime(0); setPicking(null); setStage(t('Starting…'));
    simulate({ source_path: path, ...request }, text => { if (live()) setStage(text); }, live).then(answer => {
      if (!live()) return;
      setRun(answer);
      setShown(old => (answer.rows.some(row => row.joint === old) ? old : answer.motors[0]?.joint || answer.rows[0]?.joint || ''));
    }).catch(problem => { if (live()) setError(told(problem)); }).finally(() => { if (live()) setStage(''); });
  };

  // a pick is on the model as it is drawn, so the picture goes back there first
  useEffect(() => {
    if (!picking) return undefined;
    setPlaying(false); setRun(null);
    const on = event => { edit(picking.key, picking.n, { [picking.slot]: { body: event.detail.body, point: event.detail.point } }); setPicking(null); setError(''); };
    fire('mt-analysis-pick', { active: true }); window.addEventListener('mt-measure-pick', on);
    return () => { window.removeEventListener('mt-measure-pick', on); fire('mt-analysis-pick', { active: false }); };
  }, [picking]);

  const duration = run?.samples?.at(-1)?.[0] || 0;
  useEffect(() => {
    if (!playing || !duration) return undefined;
    const began = performance.now() - time * 1000;
    let frame;
    const tick = now => { setTime(loopTime(now - began, duration)); frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, duration]);
  useEffect(() => { if (!run) setStress(false); }, [run]);
  useEffect(() => { if (!stress) fire('mt-body-pose', { poses: run ? motionPoses(run, sampleAt(run.samples, time)) : null }); }, [run, time, stress]);      // the stress section shows the part as drawn
  const scene = useMemo(() => (run ? null : sceneOf(set)), [run, set.loads, set.springs]);
  useEffect(() => { fire('mt-analysis-overlay', scene); }, [scene]);
  const working = useRef(false); working.current = busy;
  useEffect(() => () => { fire('mt-body-pose', { poses: null }); fire('mt-analysis-overlay', null); if (working.current) stop(); }, []);

  const name = (path || 'model').split('/').pop().replace(/\.mt$/, '');
  const saveCsv = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([`\ufeff${run.csv}`], { type: 'text/csv;charset=utf-8' }));
    link.download = `${name} joint forces.csv`; link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  const nameOf = id => { const body = bodies.find(row => String(row.id) === String(id)); return body?.label || String(id).split('.').pop(); };
  const Pick = (key, n, slot, label) => {
    const one = set[key][n][slot], active = picking?.key === key && picking.n === n && picking.slot === slot;
    return <div className="kin-pick"><button type="button" className="button" aria-pressed={active} onClick={() => setPicking(active ? null : { key, n, slot })}><Crosshair size={13} />{active ? t('Click it in the 3D view') : label}</button>
      {one && <small>{nameOf(one.body)} ({one.point.map(v => short(v * 1000)).join(', ')} mm)</small>}</div>;
  };
  const jointSelect = (key, n) => <label>{t('Joint')}<select value={set[key][n].joint} onChange={event => edit(key, n, { joint: event.target.value })}>{joints.map(row => <option key={row.name}>{row.name}</option>)}</select></label>;
  const units = row => unitNames(joints.find(one => one.name === row.joint)?.type);
  const editor = {
    motors: (row, n) => <>{jointSelect('motors', n)}<div className="dyn-fields"><Field label={t('Speed')} unit={units(row).speed} value={row.speed} onChange={speed => edit('motors', n, { speed })} />
      <Field label={t('At most')} unit={units(row).limit} value={row.limit} hint={t('no limit')} onChange={limit => edit('motors', n, { limit })} /></div></>,
    loads: (row, n) => <><div className="dyn-pair"><select aria-label={t('Kind of load')} value={row.kind} onChange={event => edit('loads', n, { kind: event.target.value })}><option value="force">{t('Force')}</option><option value="torque">{t('Torque')}</option></select>
      <select aria-label={t('Directions')} value={row.frame} onChange={event => edit('loads', n, { frame: event.target.value })}><option value="world">{t('Fixed direction')}</option><option value="part">{t('Turns with the part')}</option></select></div>
      {Pick('loads', n, 'pick', t('Pick where it acts'))}
      <div className="dyn-fields three">{['x', 'y', 'z'].map((axis, k) => <Field key={axis} label={axis} unit={row.kind === 'force' ? 'N' : 'N m'} value={row.vector[k]} hint="0" onChange={value => edit('loads', n, { vector: row.vector.map((v, i) => (i === k ? value : v)) })} />)}</div>
      <div className="dyn-fields"><Field label={t('From')} unit="s" value={row.from} hint="0" onChange={from => edit('loads', n, { from })} /><Field label={t('To')} unit="s" value={row.to} hint={t('the end')} onChange={to => edit('loads', n, { to })} /></div></>,
    springs: (row, n) => <>{Pick('springs', n, 'a', t('Pick one end'))}{Pick('springs', n, 'b', t('Pick the other end'))}
      <div className="dyn-fields"><Field label={t('Stiffness')} unit="N/mm" value={row.stiffness} hint="0" onChange={stiffness => edit('springs', n, { stiffness })} /><Field label={t('Damping')} unit="N s/mm" value={row.damping} hint="0" onChange={damping => edit('springs', n, { damping })} />
        <Field label={t('Free length')} unit="mm" value={row.length} hint={t('as drawn')} onChange={length => edit('springs', n, { length })} /></div></>,
    joints: (row, n) => <>{jointSelect('joints', n)}<div className="dyn-fields">{[['stiffness', 'Stiffness'], ['damping', 'Damping'], ['friction', 'Friction'], ['rest', 'At rest at']].map(([key, label]) =>
      <Field key={key} label={t(label)} unit={units(row)[key]} value={row[key]} hint="0" onChange={value => edit('joints', n, { [key]: value })} />)}</div></>,
  };
  const at = run ? nearest(run.time, time) : 0, summary = run?.summary, row = run?.rows.find(one => one.joint === shown), motor = run?.motors.find(one => one.joint === shown);
  const goTo = seconds => { setPlaying(false); setTime(Math.min(seconds, duration)); };
  return <aside ref={float.ref} className={`fold-player flight-player motion-player kin-player dyn-player ${float.className}`} aria-label={t('Joint forces')} style={{ ...(left != null ? { left } : {}), ...float.style }}>
    <header {...float.grip}><b>{t('Joint forces')}</b><span>{time.toFixed(2)} s</span>
      <SaveStudyButton workspace="motion" path={path} disabled={!run || busy || stress} compact />
      <FilmButton compact className="" name={`${name} joint forces`} seconds={duration} disabled={!run || busy || stress} before={() => setPlaying(false)} fail={setError} show={setTime} />
      {float.foldButton}<button type="button" aria-label={t('Close joint forces')} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {joints && !joints.length && <p className="motion-warning" role="note">{t('This model has no joint to drive. A joint, a mate or a coupling must read its angle or offset from a parameter.')}</p>}
      {joints?.length > 0 && !stress && <fieldset className="kin-set" disabled={busy}>
        <div className="motion-modes" role="radiogroup" aria-label={t('What acts on the model')}>{TABS.map(([value, label]) =>
          <button key={value} type="button" role="radio" aria-checked={tab === value} className={tab === value ? 'active' : ''} onClick={() => { setTab(value); setPicking(null); }}>{t(label)}{set[value].length ? ` ${set[value].length}` : ''}</button>)}</div>
        <p className="dialog-hint">{t(HINTS[tab])}</p>
        {set[tab].map((one, n) => <div key={n} className="dyn-row">{editor[tab](one, n)}
          <button type="button" className="dyn-remove" aria-label={t('Remove')} title={t('Remove')} onClick={() => { setPicking(null); change({ [tab]: set[tab].filter((_, i) => i !== n) }); }}><Trash2 size={13} /></button></div>)}
        <button type="button" className="button" onClick={() => change({ [tab]: [...set[tab], newRow[tab](joints[0].name)] })}><Plus size={13} />{t({ motors: 'Add a motor', loads: 'Add a load', springs: 'Add a spring', joints: 'Add to a joint' }[tab])}</button>
        <div className="dyn-options"><Field label={t('Time')} unit="s" value={set.duration} onChange={value => change({ duration: value })} />
          <label><input type="checkbox" checked={set.gravity} onChange={event => change({ gravity: event.target.checked })} />{t('Gravity')}</label>
          <label><input type="checkbox" checked={set.contact} onChange={event => change({ contact: event.target.checked })} />{t('Contact')}</label>
          <InfoTip about={t('contact')}>{t('Off: parts pass through each other and only the joints hold them. On: parts push on each other, with soft contacts on the convex hull of each part, so forces while they touch are estimates.')}</InfoTip></div>
        <button type="button" className="button primary" onClick={go}><Play size={13} />{t('Run')}</button>
      </fieldset>}
      {busy && <div className="motion-progress"><small aria-live="polite">{stage}</small><button type="button" onClick={stop}><Square size={11} />{t('Stop')}</button></div>}
      {error && <p className="flight-error" role="alert">{error}</p>}
      {run && stress && <JointStress path={path} now={time} onClose={() => setStress(false)} />}
      {run && !stress && <>
        <div className="fold-time"><button type="button" className="fold-play" aria-label={playing ? t('Pause') : t('Play')} onClick={() => setPlaying(!playing)}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
          <input type="range" aria-label={t('Time')} min="0" max={duration} step={duration / 200 || 0.01} value={time} onChange={event => goTo(+event.target.value)} /></div>
        {!summary.settled && <p className="motion-warning" role="note">{summary.notes[0]}</p>}
        <table className="motion-loads dyn-peaks"><thead><tr><th>{t('Joint')}</th><th>{t('Largest force')}</th><th>{t('Largest torque')}</th><th>{t('At')}</th></tr></thead>
          <tbody>{run.rows.map(one => <tr key={one.joint} className={one.joint === shown ? 'active' : ''}>
            <td><button type="button" className="link-button" title={t('Show the graphs of this joint')} onClick={() => setShown(one.joint)}>{one.joint}</button></td>
            <td>{short(one.peak_force)} N</td><td>{one.peak_torque == null ? '-' : `${short(one.peak_torque)} N m`}</td>
            <td><button type="button" className="link-button" title={t('Go to the moment of the largest force')} onClick={() => { setShown(one.joint); goTo(one.peak_time); }}>{one.peak_time.toFixed(3)} s</button></td></tr>)}</tbody></table>
        {motor && <dl className="flight-facts"><div><dt>{t(motor.type === 'slider' ? 'Largest motor force' : 'Largest motor torque')}</dt><dd>{short(motor.peak)} {motor.type === 'slider' ? 'N' : 'N m'}</dd></div>
          <div><dt>{t('Largest power')}</dt><dd>{short(motor.peak_power)} W</dd></div><div><dt>{t('Mean power')}</dt><dd>{short(motor.mean_power)} W</dd></div></dl>}
        {run.springs.map((one, n) => <dl key={one.name} className="flight-facts"><div><dt>{t('Largest force in spring {n}', { n: n + 1 })}</dt><dd>{short(one.peak)} N</dd></div></dl>)}
        {row && <><label className="dyn-directions">{t('Directions')}<select value={directions} onChange={event => setDirections(event.target.value)}><option value="world">{t('World x, y, z')}</option><option value="joint">{t('Along and across the joint')}</option></select></label>
          {graphsOf(run, shown, directions).map(graph => <Graph key={graph.key} graph={graph} at={at} times={run.time} />)}</>}
        <button type="button" className="button" title={t('Find the stress in one part at one moment of this run, with its joint forces, weight and acceleration')} onClick={() => { setPlaying(false); setPicking(null); setStress(true); }}><Activity size={13} />{t('Send to Solid stress')}</button>
        <button type="button" className="button" title={t('Save all joints as a CSV file: time in s, forces in N, torques in N m, angles in radians, lengths in m')} onClick={saveCsv}><Download size={13} />{t('Save CSV')}</button>
        {summary.contacts.length > 0 && <p className="dialog-hint">{t('Parts that touch: {pairs}. Forces while they touch are estimates.', { pairs: summary.contacts.slice(0, 6).map(one => `${one.pair.join(' / ')} (${one.from_s.toFixed(2)} s)`).join(', ') })}</p>}
        {summary.notes.slice(summary.settled ? 0 : 1).map(note => <p key={note} className="motion-warning" role="note">{note}</p>)}
        <small>{t('With half the time step the largest forces change by {change} %.', { change: short(Number((summary.step_change * 100).toFixed(3))) })}</small>
      </>}
    </div>
  </aside>;
}

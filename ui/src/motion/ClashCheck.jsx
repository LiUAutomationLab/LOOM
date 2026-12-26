import React, { useEffect, useRef, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { StepLink } from './MotionPlayer.jsx';
import { t } from '../i18n/index.js';

// Simulation > Motion > Clashes: the saved model rebuilt on the server at poses across each joint's range (mtstudio/motion/clashes.py), and
// what the moving parts and the cables run into at each pose. A pose the model cannot be built in is listed with the reason. One check runs
// at a time and keeps running when the panel closes; opening it again on the same model shows the run or its result.
async function call(route, body) {
  const response = await fetch(route, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}
const shown = (value, unit) => unit === 'deg' ? `${+value.toFixed(1)}°` : `${+(value * 1000).toFixed(1)} mm`;
const plural = (n, word, many = `${word}s`) => `${n} ${n === 1 ? word : many}`;
const clashCount = n => plural(n, 'clash', 'clashes');

// One body of a clash: its name, a click lights the step that placed it and opens the code there.
const Body = ({ name, part, onShowCode }) => part ? <StepLink name={part} onShowCode={onShowCode} title={t('{name}: placed by {part}. Select it: it lights in 3D and the code opens at it', { name: name, part: part })}>{name}</StepLink> : <b>{name}</b>;

function ClashList({ clashes, onShowCode }) {
  return <ul>{clashes.map(c => <li key={`${c.a}~${c.b}`}>
    <Body name={c.names[0]} part={c.parts[0]} onShowCode={onShowCode} /> into <Body name={c.names[1]} part={c.parts[1]} onShowCode={onShowCode} />: {c.volume} {t('mm³')}
    <small> at {c.at.map(v => Math.round(v)).join(', ')} mm</small></li>)}</ul>;
}

function JointResult({ joint, onShowCode }) {
  const bad = joint.poses.filter(p => p.error || p.clashes?.length);
  const failed = joint.poses.filter(p => p.error).length, hits = joint.poses.reduce((n, p) => n + (p.clashes?.length || 0), 0);
  return <details open={bad.length > 0}>
    <summary><b>{joint.parameter}</b> ({joint.type}), {plural(joint.poses.length, 'pose')}: {bad.length ? <span className="bad">
      {[hits && clashCount(hits), failed && `${failed} not built`].filter(Boolean).join(', ')}</span> : 'clear'}</summary>
    <ul>{joint.poses.map(p => <li key={p.value}><span className="pose">{shown(p.value, joint.unit)}</span>{' '}
      {p.error ? <span className="unbuilt">{t('does not build: {error}', { error: p.error })}</span>
        : p.clashes.length ? <ClashList clashes={p.clashes} onShowCode={onShowCode} /> : <span className="clear">clear</span>}</li>)}</ul>
  </details>;
}

export default function ClashCheck({ path, joints, onShowCode }) {
  const [job, setJob] = useState(null), [pick, setPick] = useState(''), [error, setError] = useState('');
  const timer = useRef(0);
  const mine = job && job.source_path === path;
  const running = job?.state === 'running';

  const poll = () => {
    window.clearTimeout(timer.current);
    call('/api/motion/clashes/status').then(state => {
      setJob(state);
      if (state.state === 'running') timer.current = window.setTimeout(poll, 1500);
    }).catch(problem => setError(problem.message));
  };
  useEffect(() => { poll(); return () => window.clearTimeout(timer.current); }, [path]);

  const begin = () => {
    setError('');
    call('/api/motion/clashes/start', { source_path: path, joints: pick ? [pick] : [] }).then(state => { setJob(state); poll(); }).catch(problem => setError(problem.message));
  };
  const stop = () => call('/api/motion/clashes/cancel', {}).then(setJob).catch(problem => setError(problem.message));

  const result = mine && job.state === 'done' ? job.result : null;
  return <section className="motion-clashes" aria-label={t('Clashes through the motion')}>
    <div className="clash-run">
      <label>{t('Joints')}
        <select value={pick} disabled={running} onChange={event => setPick(event.target.value)}>
          <option value="">{t('All ({length})', { length: joints.length })}</option>
          {joints.map(j => <option key={j.parameter} value={j.parameter}>{j.parameter} ({j.type})</option>)}
        </select></label>
      {running ? <button type="button" onClick={stop}>{t('Cancel')}</button>
        : <button type="button" disabled={!joints.length} onClick={begin}>{result ? t('Check again') : t('Check')}</button>}
    </div>
    {error && <p className="flight-error" role="alert">{error}</p>}
    {running && <div aria-live="polite">
      {mine ? <>
        <progress max={job.total || 1} value={job.done || 0} />
        <small>{t('Pose {done} of {total}: {stage}. Each pose is a build of the model.', { done: job.done, total: job.total, stage: job.stage })}</small>
      </> : <small>{t('A check of {source_path} is running: wait for it, or cancel it.', { source_path: job.source_path })}</small>}
    </div>}
    {mine && job.state === 'error' && <p className="flight-error" role="alert">{job.message}</p>}
    {mine && job.cancelled && <small>{t('Cancelled.')}</small>}
    {result && <>
      <p className={`flight-verdict verdict ${result.clashes || result.failed ? 'falls-over' : 'stands'}`}>
        <b>{result.clashes || result.failed ? [result.clashes && clashCount(result.clashes), result.failed && plural(result.failed, 'pose') + ' not built'].filter(Boolean).join(', ') : t('No clashes through the motion')}.</b>
        {' '}{result.builds} {t('builds in')} {Math.round(result.seconds)} s.</p>
      {result.at_rest.length > 0 && <details open><summary><b>{t('At rest')}</b>: <span className="bad">{clashCount(result.at_rest.length)}</span> {t('(not repeated below)')}</summary>
        <ClashList clashes={result.at_rest} onShowCode={onShowCode} /></details>}
      {result.joints.map(j => <JointResult key={j.parameter} joint={j} onShowCode={onShowCode} />)}
    </>}
    <small>{t('Six poses per joint, on the saved model.')} <InfoTip about={t('the check')}>{t('The saved model is rebuilt with each joint at six points across its range (a full turn in sevenths), so cables re-route as they would. The parts that move and every cable are checked against the rest; screw threads, chain on teeth and the bodies of one part are expected overlaps and left out. After a change, save first.')}</InfoTip></small>
  </section>;
}

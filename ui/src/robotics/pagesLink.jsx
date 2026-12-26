import React, { useEffect, useRef, useState } from 'react';
import { t } from '../i18n/index.js';
import { api } from '../model.js';
import { call, fixed, mm, numberOf, saveFile, shareText, showPose, sizeText, timeText } from './roboticsApi.js';
import { Check, Field, Figures, Note, Notes, NumberBox, Pick, Run, Table } from './parts.jsx';
import { useRun } from './useRun.js';

// The Digital twin and Learning tabs: the model following a program, a ROS 2 robot or a controller; and tries of a program recorded as data.

const SOURCES = () => [{ id: 'program', label: t('A program of this station, played in a loop') }, { id: 'rosbridge', label: t('A ROS 2 robot, through rosbridge') }, { id: 'rtde', label: t('A Universal Robots controller (read only)') }];

export function LiveLink({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name), saved = ctx.station.twin || {};
  const [source, setSource] = useState(saved.source || (programs.length ? 'program' : 'rosbridge')), [program, setProgram] = useState(programs[0] || '');
  const [address, setAddress] = useState(saved.address || ''), [topic, setTopic] = useState(saved.topic || '/joint_states'), [state, setState] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const timer = useRef(0);
  const poll = () => {
    window.clearInterval(timer.current);
    timer.current = window.setInterval(async () => {
      try { const now = await api('/api/robotics/live/state', {}, true); setState(now); if (now.poses) showPose(now.bodies, now.poses); if (!now.running) window.clearInterval(timer.current); } catch (failure) { setError(failure.message); window.clearInterval(timer.current); }
    }, 100);
  };
  useEffect(() => { api('/api/robotics/live/state', {}, true).then(now => { setState(now); if (now.running && now.model === ctx.path) poll(); }).catch(() => {}); return () => window.clearInterval(timer.current); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const start = async () => {
    setBusy(true); setError('');
    try {
      setState(await call('live/start', { ...ctx.base, source, program: source === 'program' ? program : undefined, address: address.trim(), topic: topic.trim() }));
      if (source !== 'program') await ctx.save({ twin: { ...saved, source, address: address.trim(), topic: topic.trim() } });
      poll();
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  const stop = async () => { window.clearInterval(timer.current); try { setState(await call('live/stop', {})); } catch (failure) { setError(failure.message); } };
  const running = Boolean(state?.running);
  const wrong = source === 'program' ? (!program ? t('Make a program first (Program).') : '') : !address.trim() ? t('Give the address of the robot.') : '';
  return <>
    <Note>{t('The open model moves as its source moves: a program of the station, a robot on ROS 2, or a Universal Robots controller. It only reads: nothing here moves a real robot.')}</Note>
    <Pick label={t('Follow')} value={source} onChange={setSource} options={SOURCES()} />
    {source === 'program' && <Pick label={t('Program')} value={program} onChange={setProgram} options={programs} empty={t('No program yet')} />}
    {source !== 'program' && <Field label={source === 'rosbridge' ? t('rosbridge address') : t('Controller address')} hint={source === 'rosbridge' ? t('Like ws://192.168.0.20:9090: the machine that runs rosbridge_server.') : t('The IP address of the controller or of URSim, like 192.168.0.10.')}>
      <input type="text" className="wide" value={address} spellCheck={false} placeholder={source === 'rosbridge' ? 'ws://localhost:9090' : '192.168.0.10'} onChange={event => setAddress(event.target.value)} /></Field>}
    {source === 'rosbridge' && <Field label={t('Joint state topic')}><input type="text" className="wide" value={topic} spellCheck={false} onChange={event => setTopic(event.target.value)} /></Field>}
    <div className="robo-run">
      {!running ? <button type="button" className="primary" onClick={start} disabled={busy || Boolean(wrong)}>{busy ? t('Working…') : t('Start following')}</button> : <button type="button" onClick={stop}>{t('Stop following')}</button>}
      {!running && wrong ? <small>{wrong}</small> : null}
    </div>
    <Note tone="bad">{error}</Note>
    {running && <>
      <Note tone={state.error ? 'bad' : state.stale ? 'warn' : state.connected ? 'good' : ''}>{state.error ? state.error : !state.connected ? t('Connecting…') : state.stale ? t('No new joint values for {age}: the picture shows the last ones.', { age: timeText(state.age) }) : t('Following: {source}.', { source: state.source_label })}</Note>
      <Figures rows={[[t('Age of the joint values'), state.age === null || state.age === undefined ? '' : timeText(state.age)], [t('Tries to connect again'), state.retries ? String(state.retries) : ''],
        [t('Tool point'), state.tool ? `${state.tool.map(v => fixed(mm(v), 0)).join(', ')} mm` : '']]} />
      {state.values && <Table head={[t('Joint'), t('Value')]} rows={Object.entries(state.values).map(([name, value]) => ({ key: name, cells: [name, fixed(value, 2)] }))} />}
    </>}
    <div className="robo-links"><button type="button" onClick={() => ctx.open('ros')}>{t('ROS 2 bridge')}</button><button type="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-twin-command', { detail: { command: 'open' } }))}>{t('UR monitor')}</button></div>
  </>;
}

export function Ros({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name), saved = ctx.station.twin || {};
  const [address, setAddress] = useState(saved.address?.startsWith('ws') ? saved.address : 'ws://localhost:9090'), [topic, setTopic] = useState('/joint_states');
  const [program, setProgram] = useState(programs[0] || ''), [out, setOut] = useState('/joint_trajectory_controller/joint_trajectory'), [asked, setAsked] = useState(false), [typed, setTyped] = useState(''), [sent, setSent] = useState(null);
  const test = useRun(ctx), build = useRun(ctx);
  const check = () => test.run('ros/test', { address: address.trim(), topic: topic.trim() });
  const make = () => { setAsked(false); setSent(null); return build.run('ros/trajectory', { program }, { slow: true }); };
  const send = async () => {
    const done = await build.run('ros/trajectory', { program, send: true, confirm: 'move the robot', address: address.trim(), topic: out.trim() }, { slow: true, keep: false });
    setAsked(false); setTyped('');
    if (done) setSent(done);
  };
  const seen = test.result, made = build.result;
  return <>
    <Note>{t('Talk to a ROS 2 robot through rosbridge (the rosbridge_server package on the robot side): check that its joints match the model, and hand a program over as a trajectory.')}</Note>
    <Field label={t('rosbridge address')}><input type="text" className="wide" spellCheck={false} value={address} onChange={event => setAddress(event.target.value)} /></Field>
    <Field label={t('Joint state topic')}><input type="text" className="wide" spellCheck={false} value={topic} onChange={event => setTopic(event.target.value)} /></Field>
    <Run label={t('Test the link')} busy={test.busy} onRun={check} disabled={!address.trim()} why={t('Give the address first.')} quiet />
    <Note tone="bad">{test.error}</Note>
    {seen && <>
      <Note tone={seen.unmatched?.length ? 'warn' : 'good'}>{seen.unmatched?.length ? t('Connected, but these joints of the model have no joint of the same name on the robot: {names}', { names: seen.unmatched.join(', ') }) : t('Connected: every joint of the model has a joint of the same name on the robot.')}</Note>
      <Figures rows={[[t('Joints on the robot'), seen.joints.join(', ')]]} />
    </>}
    <fieldset className="robo-group"><legend>{t('Hand a program over')}</legend>
      <Pick label={t('Program')} value={program} onChange={setProgram} options={programs} empty={t('No program yet')} />
      <Run label={t('Build the trajectory')} busy={build.busy && !asked} stage={build.stage} onRun={make} onStop={build.stop} disabled={!program} why={t('Make a program first (Program).')} quiet />
      <Note tone="bad">{build.error}</Note>
      {made && <>
        <Figures rows={[[t('Message'), made.type], [t('Points'), String(made.points)], [t('Lasts'), timeText(made.duration)], [t('Joints'), made.message.joint_names.join(', ')]]} />
        <Field label={t('Send to topic')}><input type="text" className="wide" spellCheck={false} value={out} onChange={event => setOut(event.target.value)} /></Field>
        {!asked && <div className="robo-links"><button type="button" onClick={() => { setAsked(true); setSent(null); }} disabled={!address.trim() || !out.trim()}>{t('Send to the robot…')}</button></div>}
        {asked && <div className="robo-confirm" role="alertdialog" aria-label={t('Send to the robot')}>
          <p><b>{t('This moves a real robot.')}</b> {t('Make sure the cell is clear, the robot is at the start pose of the program, and someone has a hand on the stop. Type MOVE to send.')}</p>
          <input type="text" value={typed} aria-label={t('Type MOVE to send')} onChange={event => setTyped(event.target.value)} autoFocus />
          <div className="robo-links"><button type="button" className="danger" disabled={typed.trim() !== 'MOVE' || build.busy} onClick={send}>{t('Send now')}</button><button type="button" onClick={() => { setAsked(false); setTyped(''); }}>{t('Cancel')}</button></div>
        </div>}
        {sent && <Note tone="good">{t('Sent {bytes} bytes to {topic}.', { bytes: sent.bytes, topic: sent.topic })}</Note>}
      </>}
    </fieldset>
  </>;
}

export function Episodes({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name);
  const [program, setProgram] = useState(programs.includes(ctx.option) ? ctx.option : programs[0] || ''), [count, setCount] = useState('20'), [shift, setShift] = useState('10'), [turn, setTurn] = useState('0'), [seed, setSeed] = useState('0'), [all, setAll] = useState(false);
  const run = useRun(ctx), data = useRun(ctx), n = numberOf(count), by = numberOf(shift), about = numberOf(turn), start = numberOf(seed);
  const go = () => { data.setResult(null); return run.run('learn/episodes', { program, count: Math.round(n), shift: by / 1000, turn: about, seed: Math.round(start) }, { slow: true }); };
  const write = async () => { const out = await data.run('learn/dataset', { only_successes: !all }, { slow: true }); if (out?.file) saveFile(out.file); };
  const out = run.result, made = data.result;
  return <>
    <Note>{t('The program tried many times, each time with the things of the scene moved a little, and every try recorded: joint positions and the next ones asked for, 25 times a second. The data a robot learns a task from by copying.')}</Note>
    <Pick label={t('Program')} value={program} onChange={setProgram} options={programs} empty={t('No program yet')} />
    <div className="robo-row"><NumberBox label={t('Tries')} value={count} onChange={setCount} min="1" max="500" /><NumberBox label={t('Move things by up to')} unit="mm" value={shift} onChange={setShift} min="0" /><NumberBox label={t('Turn them by up to')} unit="°" value={turn} onChange={setTurn} min="0" /></div>
    <NumberBox label={t('Seed')} value={seed} onChange={setSeed} min="0" hint={t('The same seed gives the same tries again.')} />
    <Run label={t('Record the tries')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!program || n === null || n < 1 || n > 500 || by === null || by < 0 || about === null || about < 0 || start === null} why={!program ? t('Make a program first (Program).') : t('1 to 500 tries, and shifts of 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Note tone={out.succeeded === out.of ? 'good' : out.succeeded ? 'warn' : 'bad'}>{t('{good} of {of} tries ran all the way ({share}).', { good: out.succeeded, of: out.of, share: shareText(out.success_share) })}</Note>
      {out.failures?.length > 0 && <Notes rows={out.failures.slice(0, 4).map(row => `${row.count} × ${row.why}`)} />}
      <Table head={['#', t('Ran'), t('Time'), t('Frames')]} rows={out.episodes.slice(0, 40).map((row, i) => ({ key: i, tone: row.ok ? '' : 'bad', cells: [String(i + 1), row.ok ? t('yes') : t('no'), timeText(row.duration), String(row.frames)] }))} />
      <fieldset className="robo-group"><legend>{t('Dataset')}</legend>
        <small>{out.parquet ? t('Written in the LeRobot dataset layout (version 3.0) as Parquet files.') : t('Written in the LeRobot dataset layout (version 3.0) as JSON Lines: this computer has no pyarrow to write Parquet. The README inside says how to convert it.')}</small>
        <Check label={t('Keep the tries that failed too')} checked={all} onChange={setAll} />
        <Run label={t('Write and download the dataset')} busy={data.busy} stage={data.stage} onRun={write} disabled={!out.succeeded && !all} why={t('No try ran all the way.')} quiet />
        <Note tone="bad">{data.error}</Note>
        {made && <><Figures rows={[[t('File'), `${made.file.name} (${sizeText(made.file.bytes)})`], [t('Tries'), String(made.episodes)], [t('Frames'), String(made.frames)]]} /><Notes rows={made.notes} /></>}
      </fieldset>
    </>}
  </>;
}

export function Gym({ ctx }) {
  const [goals, setGoals] = useState('64'), [tolerance, setTolerance] = useState('20'), [steps, setSteps] = useState('400'), [mass, setMass] = useState('10'), [damping, setDamping] = useState('30');
  const run = useRun(ctx), values = [goals, tolerance, steps, mass, damping].map(numberOf);
  const write = async () => { const out = await run.run('learn/gym', { goals: Math.round(values[0]), tolerance: values[1] / 1000, steps: Math.round(values[2]), mass_spread: values[3] / 100, damping_spread: values[4] / 100 }, { slow: true }); if (out?.file) saveFile(out.file); };
  const out = run.result;
  return <>
    <Note>{t('A training environment for this arm, as a Python file for Gymnasium with its MuJoCo model: the arm learns to bring the tool point to goals it can reach. Masses and joint friction change a little every try, so what is learnt does not depend on exact figures.')}</Note>
    <div className="robo-row"><NumberBox label={t('Goals')} value={goals} onChange={setGoals} min="2" max="2000" /><NumberBox label={t('Close enough')} unit="mm" value={tolerance} onChange={setTolerance} min="1" /><NumberBox label={t('Steps in a try')} value={steps} onChange={setSteps} min="10" /></div>
    <div className="robo-row"><NumberBox label={t('Masses change by up to')} unit="%" value={mass} onChange={setMass} min="0" max="90" /><NumberBox label={t('Friction changes by up to')} unit="%" value={damping} onChange={setDamping} min="0" max="90" /></div>
    <Run label={t('Write and download')} busy={run.busy} stage={run.stage} onRun={write} onStop={run.stop} disabled={values.some(value => value === null || value < 0)} why={t('Every box needs a number of 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Figures rows={[[t('File'), `${out.file.name} (${sizeText(out.file.bytes)})`], [t('Environment'), out.env_id], [t('Goals'), String(out.goals)]]} />
      <p className="robo-mono">{out.listing.join('\n')}</p>
      <Notes rows={out.notes} />
      <small>{t('Training itself is not run here: it needs Gymnasium and a learning library on the training computer. The README inside shows the first lines.')}</small>
    </>}
  </>;
}

import React, { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react';
import { t } from '../i18n/index.js';
import { fixed, freeName, lengthText, mm, numberOf, saveText, shareText, showPose, stationLayers, targetLabels, timeText } from './roboticsApi.js';
import { Check, Field, Figures, Note, Notes, NumberBox, Pick, Player, Run, Table } from './parts.jsx';
import { useRun } from './useRun.js';

// The Programs tab: a program is a list of steps over the station's poses, targets and things. It is run offline first; only a program that
// runs is written as robot code.

const KINDS = () => [{ id: 'around', label: t('Move around things to') }, { id: 'joint', label: t('Move the joints straight to') }, { id: 'linear', label: t('Move the tool in a line to') },
  { id: 'open', label: t('Open the gripper') }, { id: 'close', label: t('Close the gripper') }, { id: 'attach', label: t('Take hold of') }, { id: 'detach', label: t('Let go of') },
  { id: 'wait', label: t('Wait') }, { id: 'output', label: t('Set a signal') }, { id: 'comment', label: t('Note') }];
const kindOf = step => (step.do === 'move' ? step.kind || 'joint' : step.do === 'gripper' ? step.state : step.do);
const places = station => { const named = targetLabels(station.targets); return [...(station.poses || []).map(row => ({ id: row.name, label: `${row.name} (${t('pose')})` })), ...(station.targets || []).map(row => ({ id: row.name, label: `${named(row.name)} (${t('target')})` }))]; };

/** A step of the given kind with what it needs filled in from the station. */
export function newStep(kind, station) {
  const place = (kind === 'linear' ? station.targets?.[0]?.name : null) || station.poses?.[0]?.name || station.targets?.[0]?.name || '';
  const thing = station.scene?.objects?.[0]?.name || '';
  if (kind === 'around' || kind === 'joint' || kind === 'linear') return { do: 'move', kind, to: place };
  if (kind === 'open' || kind === 'close') return { do: 'gripper', state: kind };
  if (kind === 'attach' || kind === 'detach') return { do: kind, object: thing };
  if (kind === 'wait') return { do: 'wait', seconds: 1 };
  if (kind === 'output') return { do: 'output', name: 'DO1', value: true };
  return { do: 'comment', text: '' };
}

function StepRow({ step, n, station, result, onChange, onMove, onRemove, last }) {
  const kind = kindOf(step), targetsOnly = kind === 'linear';
  const named = targetLabels(station.targets), options = targetsOnly ? (station.targets || []).map(row => ({ id: row.name, label: named(row.name) })) : places(station);
  const things = (station.scene?.objects || []).map(row => row.name);
  return <li className={`robo-step ${result ? (result.ok ? 'good' : 'bad') : ''}`}>
    <span className="robo-step-n">{n}</span>
    <select value={kind} aria-label={t('What step {n} does', { n })} onChange={event => onChange(newStep(event.target.value, station))}>{KINDS().map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select>
    {step.do === 'move' && <select value={typeof step.to === 'string' ? step.to : ''} aria-label={t('Where step {n} goes', { n })} onChange={event => onChange({ ...step, to: event.target.value })}>
      {!options.length && <option value="">{targetsOnly ? t('add a target first') : t('save a pose or target first')}</option>}
      {typeof step.to !== 'string' && <option value="">{t('a point of its own')}</option>}
      {options.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}</select>}
    {step.do === 'move' && <input type="number" min="0" step="any" className="narrow" aria-label={kind === 'linear' ? t('Tool speed of step {n} in mm/s', { n }) : t('Speed of step {n} in %', { n })} title={kind === 'linear' ? t('Tool speed, mm/s') : t('Speed, % of the joint limits')}
      placeholder={kind === 'linear' ? '250' : '100'} value={step.speed === undefined ? '' : kind === 'linear' ? fixed(step.speed * 1000, 1) : fixed(step.speed * 100, 0)}
      onChange={event => { const value = numberOf(event.target.value); onChange({ ...step, speed: value === null || value <= 0 ? undefined : kind === 'linear' ? value / 1000 : Math.min(1, value / 100) }); }} />}
    {(step.do === 'attach' || step.do === 'detach') && <select value={step.object} aria-label={t('The thing of step {n}', { n })} onChange={event => onChange({ ...step, object: event.target.value })}>
      {!things.length && <option value="">{t('add a thing to the scene first')}</option>}{things.map(name => <option key={name} value={name}>{name}</option>)}</select>}
    {step.do === 'wait' && <><input type="number" min="0" step="any" className="narrow" aria-label={t('Seconds step {n} waits', { n })} value={step.seconds} onChange={event => onChange({ ...step, seconds: numberOf(event.target.value) ?? 0 })} /><em>s</em></>}
    {step.do === 'output' && <><input type="text" className="narrow" maxLength="40" aria-label={t('Signal of step {n}', { n })} value={step.name} onChange={event => onChange({ ...step, name: event.target.value })} />
      <select value={step.value ? 'on' : 'off'} aria-label={t('Value of the signal of step {n}', { n })} onChange={event => onChange({ ...step, value: event.target.value === 'on' })}><option value="on">{t('on')}</option><option value="off">{t('off')}</option></select></>}
    {step.do === 'comment' && <input type="text" maxLength="200" aria-label={t('Text of note {n}', { n })} value={step.text} onChange={event => onChange({ ...step, text: event.target.value })} />}
    <span className="robo-step-tools">
      <button type="button" className="robo-icon" disabled={n === 1} onClick={() => onMove(-1)} aria-label={t('Move step {n} up', { n })} title={t('Move up')}><ArrowUp size={12} /></button>
      <button type="button" className="robo-icon" disabled={last} onClick={() => onMove(1)} aria-label={t('Move step {n} down', { n })} title={t('Move down')}><ArrowDown size={12} /></button>
      <button type="button" className="robo-icon" onClick={onRemove} aria-label={t('Remove step {n}', { n })} title={t('Remove')}><Trash2 size={12} /></button>
    </span>
    {result && !result.ok && <small className="bad">{result.why}</small>}
    {result?.warnings?.map(text => <small key={text} className="warn">{text}</small>)}
  </li>;
}

export function Program({ ctx }) {
  const { station } = ctx, programs = station.programs || [];
  const [name, setName] = useState(programs.some(row => row.name === ctx.option) ? ctx.option : programs[0]?.name || '');
  const saved = programs.find(row => row.name === name);
  const [draft, setDraft] = useState(saved || null), [dirty, setDirty] = useState(false), [error, setError] = useState('');
  const run = useRun(ctx);
  useEffect(() => { if (programs.some(row => row.name === ctx.option)) setName(ctx.option); }, [ctx.option]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setDraft(saved || null); setDirty(false); run.setResult(null); }, [name, saved]);   // eslint-disable-line react-hooks/exhaustive-deps
  const change = next => { setDraft(next); setDirty(true); run.setResult(null); };
  const steps = draft?.steps || [];
  const create = () => {
    const fresh = { name: freeName(t('program'), programs.map(row => row.name)), arm: ctx.arm, steps: [], ...(station.poses?.[0] ? { start: station.poses[0].name } : {}) };
    ctx.save({ set: { programs: fresh } }).then(() => setName(fresh.name), failure => setError(failure.message));
  };
  const store = async () => {
    setError('');
    try { await ctx.save({ programs: programs.map(row => (row.name === name ? draft : row)) }); setDirty(false); if (draft.name !== name) setName(draft.name); return true; } catch (failure) { setError(failure.message); return false; }
  };
  const remove = async () => { setError(''); try { await ctx.save({ remove: { programs: name } }); setName(programs.find(row => row.name !== name)?.name || ''); } catch (failure) { setError(failure.message); } };
  const go = async () => { if (dirty && !(await store())) return; const out = await run.run('program/run', { program: draft.name }, { slow: true }); if (out) ctx.draw({ lines: out.tool_path?.length ? [{ points: out.tool_path, tone: 'path' }] : null }); };
  const out = run.result;
  const results = Object.fromEntries((out?.steps || []).map(row => [row.n, row]));
  const frame = index => {
    const row = out.frames[index];
    if (!row) return;
    showPose(out.bodies, row[2]);
    const moved = Object.fromEntries(Object.entries(out.objects || {}).map(([thing, poses]) => [thing, poses[index]]).filter(([, pose]) => pose));
    ctx.draw({ shapes: stationLayers(station, { moved }).shapes });
  };
  return <>
    <div className="robo-row">
      <Pick label={t('Program')} value={name} onChange={setName} options={programs.map(row => row.name)} empty={t('No program yet')} />
      <button type="button" onClick={create}><Plus size={12} /> {t('New')}</button>
    </div>
    {!draft && <Note>{t('A program is a list of steps: moves to poses and targets, the gripper, and waits. Make one here, or let Pick and place write one.')}</Note>}
    {draft && <>
      <div className="robo-row">
        <Field label={t('Name')}><input type="text" maxLength="60" value={draft.name} onChange={event => change({ ...draft, name: event.target.value })} /></Field>
        <Pick label={t('Starts at')} value={draft.start || ''} onChange={start => change({ ...draft, start: start || undefined })} options={[{ id: '', label: t('as the model is drawn') }, ...(station.poses || []).map(row => ({ id: row.name, label: row.name }))]} />
      </div>
      {steps.length === 0 && <p className="robo-empty">{t('No steps yet. Add the first one below.')}</p>}
      <ol className="robo-steps">{steps.map((step, i) => <StepRow key={i} step={step} n={i + 1} station={station} result={results[i + 1]} last={i === steps.length - 1}
        onChange={next => change({ ...draft, steps: steps.map((old, n) => (n === i ? next : old)) })}
        onMove={by => { const next = [...steps]; [next[i], next[i + by]] = [next[i + by], next[i]]; change({ ...draft, steps: next }); }}
        onRemove={() => change({ ...draft, steps: steps.filter((_, n) => n !== i) })} />)}</ol>
      <div className="robo-links">
        <button type="button" onClick={() => change({ ...draft, steps: [...steps, newStep('around', station)] })}><Plus size={12} /> {t('Add a step')}</button>
        <button type="button" onClick={store} disabled={!dirty}>{t('Save')}</button>
        <button type="button" onClick={remove}>{t('Delete program')}</button>
      </div>
      <Run label={dirty ? t('Save and run offline') : t('Run offline')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!steps.length} why={t('Add a step first.')} />
    </>}
    <Note tone="bad">{error || run.error}</Note>
    {out && <>
      <Note tone={out.ok ? 'good' : 'bad'}>{out.ok ? t('Runs: {steps} steps in {time}.', { steps: out.of, time: timeText(out.duration) }) : t('Stops at step {n} of {of}: {why}', { n: out.done + 1, of: out.of, why: out.why || '' })}</Note>
      <Player frames={out.frames} duration={out.duration} onFrame={frame} marks={out.steps.map(row => row.at)} />
      <Figures rows={[[t('Cycle time'), timeText(out.duration)], [t('Tool travel'), lengthText(out.tool_travel)], [t('Warnings'), String(out.steps.reduce((sum, row) => sum + (row.warnings?.length || 0), 0) || '')]]} />
      {out.ok && <div className="robo-links"><button type="button" onClick={() => ctx.open('code', draft.name)}>{t('Robot code')}</button><button type="button" onClick={() => ctx.open('track', draft.name)}>{t('Tracking')}</button><button type="button" onClick={() => ctx.open('episodes', draft.name)}>{t('Record episodes')}</button></div>}
    </>}
  </>;
}

export function Timing({ ctx }) {
  const poses = (ctx.station.poses || []).map(row => row.name);
  const [route, setRoute] = useState(poses.slice(0, 2)), [mode, setMode] = useState('stops'), [speed, setSpeed] = useState('100'), [play, setPlay] = useState(null);
  const run = useRun(ctx), pace = numberOf(speed);
  const go = async () => { const out = await run.run('time', { poses: route, mode, speed: pace / 100 }); setPlay(out?.play || null); ctx.draw({ lines: out?.play?.tool_path?.length ? [{ points: out.play.tool_path, tone: 'path' }] : null }); };
  const out = run.result;
  return <>
    <Note>{t('How long a move through saved poses takes when every joint keeps inside its speed and speeding-up limits.')}</Note>
    <ol className="robo-steps">{route.map((name, i) => <li key={i} className="robo-step"><span className="robo-step-n">{i + 1}</span>
      <select value={name} aria-label={t('Pose {n} of the move', { n: i + 1 })} onChange={event => setRoute(route.map((old, n) => (n === i ? event.target.value : old)))}>{poses.map(pose => <option key={pose} value={pose}>{pose}</option>)}</select>
      <span className="robo-step-tools"><button type="button" className="robo-icon" disabled={route.length <= 2} onClick={() => setRoute(route.filter((_, n) => n !== i))} aria-label={t('Remove pose {n}', { n: i + 1 })} title={t('Remove')}><Trash2 size={12} /></button></span></li>)}</ol>
    {poses.length < 2 && <p className="robo-empty">{t('Timing needs two saved poses. Save them on Jog joints or Poses.')}</p>}
    <div className="robo-links"><button type="button" disabled={!poses.length} onClick={() => setRoute([...route, poses[0]])}><Plus size={12} /> {t('Add a pose')}</button><button type="button" onClick={() => ctx.open('poses')}>{t('Poses')}</button></div>
    <Pick label={t('Through the poses')} value={mode} onChange={setMode} options={[{ id: 'stops', label: t('Stop at each pose') }, { id: 'smooth', label: t('Pass through without stopping') }]} />
    <NumberBox label={t('Speed')} unit="%" value={speed} onChange={setSpeed} min="1" max="100" hint={t('Of the joint limits.')} />
    <Run label={t('Time the move')} busy={run.busy} onRun={go} disabled={route.length < 2 || pace === null || pace < 1 || pace > 100} why={route.length < 2 ? t('Two poses or more.') : t('A speed from 1 to 100 %.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Player frames={play?.frames} duration={play?.duration} onFrame={index => { const row = play?.frames?.[index]; if (row) showPose(play.bodies, row[2]); }} />
      <Figures rows={[[t('Time'), timeText(out.duration)]]} />
      <Table head={[t('Joint'), t('Top speed'), t('Limit'), t('Speeding up'), t('Limit')]} rows={out.peaks.map(row => ({ key: row.joint, tone: row.speed >= row.speed_limit * 0.999 ? 'warn' : '',
        cells: [row.joint, `${fixed(row.speed, 1)} ${row.unit}`, fixed(row.speed_limit, 1), fixed(row.acceleration, 0), fixed(row.acceleration_limit, 0)] }))} />
      <small>{t('A joint marked yellow runs at its limit: it decides the time.')}</small>
    </>}
  </>;
}

const LANGUAGES = [{ id: 'urscript', label: 'URScript', about: 'Universal Robots' }, { id: 'rapid', label: 'RAPID', about: 'ABB' }, { id: 'krl', label: 'KRL', about: 'KUKA' }, { id: 'csv', label: 'CSV', about: 'joint values against time' }, { id: 'json', label: 'JSON', about: 'the run as data' }];

export function Code({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name);
  const first = LANGUAGES.some(row => row.id === ctx.option) ? ctx.option : 'urscript';
  const [language, setLanguage] = useState(first), [program, setProgram] = useState(programs.includes(ctx.option) ? ctx.option : programs[0] || ''), [open, setOpen] = useState(0);
  const run = useRun(ctx);
  useEffect(() => { if (LANGUAGES.some(row => row.id === ctx.option)) setLanguage(ctx.option); else if (programs.includes(ctx.option)) setProgram(ctx.option); run.setResult(null); }, [ctx.option]);   // eslint-disable-line react-hooks/exhaustive-deps
  const write = async () => { setOpen(0); await run.run('program/export', { program, language }, { slow: true }); };
  const out = run.result, file = out?.files?.[open];
  return <>
    <Note>{t('The program written in a robot maker’s own language, from the run that was checked offline. Try it at low speed on the real robot first: the offline run does not know the real cell.')}</Note>
    <Pick label={t('Program')} value={program} onChange={value => { setProgram(value); run.setResult(null); }} options={programs} empty={t('No program yet')} />
    <Pick label={t('Language')} value={language} onChange={value => { setLanguage(value); run.setResult(null); }} options={LANGUAGES.map(row => ({ id: row.id, label: `${row.label}: ${t(row.about)}` }))} />
    <Run label={t('Write the code')} busy={run.busy} stage={run.stage} onRun={write} onStop={run.stop} disabled={!program} why={t('Make a program first (Program).')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      {!out.ok && <Note tone="bad">{t('The program does not run all the way offline, so this code stops where it stops. Fix the program first.')}</Note>}
      {out.files.length > 1 && <Pick label={t('File')} value={String(open)} onChange={value => setOpen(Number(value))} options={out.files.map((row, i) => ({ id: String(i), label: row.name }))} />}
      {file && <><pre className="robo-code" tabIndex={0} aria-label={file.name}>{file.text}</pre>
        <div className="robo-links"><button type="button" className="primary" onClick={() => saveText(file.name, file.text)}>{t('Download {name}', { name: file.name })}</button>
          <button type="button" onClick={() => navigator.clipboard?.writeText(file.text)}>{t('Copy')}</button></div></>}
      <Notes rows={out.notes} />
    </>}
  </>;
}

export function BasePlace({ ctx }) {
  const [span, setSpan] = useState('600'), [cells, setCells] = useState('7'), [scene, setScene] = useState(true), [picked, setPicked] = useState(-1);
  const run = useRun(ctx), reach = numberOf(span), n = numberOf(cells), targets = ctx.station.targets || [], named = targetLabels(targets);
  const go = async () => { setPicked(-1); await run.run('cell/place_base', { span: reach / 1000, cells: Math.round(n), with_scene: scene }, { slow: true }); };
  const out = run.result;
  const places = useMemo(() => (out ? [...out.places].sort((a, b) => b.reached - a.reached || b.condition - a.condition).slice(0, 12) : []), [out]);
  useEffect(() => { if (out) ctx.draw({ cells: { rows: out.places.map(row => [row.dx, row.dy, row.reached === out.targets, row.condition]), step: out.step, z: (ctx.station.scene?.floor ?? 0) + 0.003 } }); }, [out]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <>
    <Note>{t('Where the robot could stand so that it reaches every target: the base is tried on a grid of places around where it stands now, and each place is scored by how many targets it reaches and how freely.')}</Note>
    <div className="robo-row"><NumberBox label={t('Try places up to')} unit="mm" value={span} onChange={setSpan} min="50" hint={t('each way')} /><NumberBox label={t('Places across')} value={cells} onChange={setCells} min="3" max="21" step="2" /></div>
    <Check label={t('Count the things of the scene')} checked={scene} onChange={setScene} />
    <Run label={t('Try the places')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!targets.length || reach === null || reach < 50 || n === null || n < 3 || n > 21} why={!targets.length ? t('Add targets first (Targets).') : t('A distance of 50 mm or more, and 3 to 21 places across.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Note tone={out.best.reached === out.targets ? 'good' : 'warn'}>{out.best.reached === out.targets
        ? (out.best.dx === 0 && out.best.dy === 0 ? t('Where it stands now is the best place tried: all {n} targets are reached.', { n: out.targets }) : t('Best: move the robot {dx} mm in X and {dy} mm in Y. All {n} targets are reached there.', { dx: fixed(mm(out.best.dx), 0), dy: fixed(mm(out.best.dy), 0), n: out.targets }))
        : t('No place tried reaches all {n} targets. The best reaches {reached}.', { n: out.targets, reached: out.best.reached })}</Note>
      <Figures rows={[[t('Here'), `${out.here.reached} ${t('of')} ${out.targets}`], [t('Places that reach all'), `${out.all_reached_places} ${t('of')} ${out.tried}`]]} />
      <Table head={[t('Move X'), t('Move Y'), t('Reached'), t('Freedom'), t('Missed')]} picked={picked} onPick={setPicked} rows={places.map((row, i) => ({ key: i, tone: row.reached === out.targets ? 'good' : '',
        cells: [`${fixed(mm(row.dx), 0)} mm`, `${fixed(mm(row.dy), 0)} mm`, `${row.reached} / ${out.targets}`, shareText(row.condition), row.missed.map(named).join(', ')] }))} />
      <small>{out.note}</small>
    </>}
  </>;
}

export function Safety({ ctx }) {
  const [guard, setGuard] = useState('light curtain'), [stopping, setStopping] = useState('0.5'), [response, setResponse] = useState('0.03'), [resolution, setResolution] = useState('14'), [height, setHeight] = useState('300'), [tool, setTool] = useState('0');
  const run = useRun(ctx), values = [stopping, response, resolution, height, tool].map(numberOf);
  const go = async () => { const out = await run.run('cell/separation', { guard, stopping_time: values[0], response_time: values[1], resolution_mm: values[2], field_height_mm: values[3], tool_length: values[4] / 1000 }); if (out?.keep_clear_radius) ctx.draw({ ring: { centre: [out.centre[0], out.centre[1], ctx.station.scene?.floor ?? 0], radius: out.keep_clear_radius } }); };
  useEffect(() => { go(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  // Short names in the list, the server's longer description under it (a 70-letter option was cut off in the 360 px panel: UI audit RUI-02)
  const out = run.result, GUARDS = { 'light curtain': t('Light curtain'), scanner: t('Laser scanner or mat'), 'two-hand': t('Two-hand control') };
  const about = (out?.guards || { 'light curtain': 'A light curtain or grid a person reaches through', scanner: 'A laser scanner or mat a person walks onto', 'two-hand': 'A two-hand control station' })[guard];
  return <>
    <Note>{t('How far a guard must stand from the danger so the robot has stopped before a person gets there (ISO 13855). A first figure for laying the cell out: the risk assessment of the real cell decides.')}</Note>
    <Pick label={t('Guard')} value={guard} onChange={setGuard} options={Object.entries(GUARDS).map(([id, label]) => ({ id, label }))} />
    {about && <small>{t(about)}</small>}
    <div className="robo-row"><NumberBox label={t('Robot stopping time')} unit="s" value={stopping} onChange={setStopping} min="0" /><NumberBox label={t('Guard response time')} unit="s" value={response} onChange={setResponse} min="0" /></div>
    {guard === 'light curtain' && <NumberBox label={t('Beam spacing (resolution)')} unit="mm" value={resolution} onChange={setResolution} min="1" />}
    {guard === 'scanner' && <NumberBox label={t('Height of the field above the floor')} unit="mm" value={height} onChange={setHeight} min="0" />}
    <NumberBox label={t('Tool and part beyond the tool point')} unit="mm" value={tool} onChange={setTool} min="0" />
    <Run label={t('Work out the distance')} busy={run.busy} onRun={go} disabled={values.some(value => value === null || value < 0)} why={t('Every box needs a number of 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Figures rows={[[t('Guard at least'), `${fixed(out.S_mm, 0)} mm ${t('from the danger')}`], [t('Approach speed used'), `${fixed(out.K_mm_s, 0)} mm/s`], [t('Time to stop'), `${fixed(out.T_s, 3)} s`], [t('Added for reaching in'), `${fixed(out.C_mm, 0)} mm`],
        [t('Robot reach'), out.reach ? lengthText(out.reach) : ''], [t('Guard from the base'), out.keep_clear_radius ? lengthText(out.keep_clear_radius) : '']]} />
      <Notes rows={out.steps} />
      <small>{out.note}</small>
    </>}
  </>;
}

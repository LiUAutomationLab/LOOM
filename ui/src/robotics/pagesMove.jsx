import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { t } from '../i18n/index.js';
import { fixed, freeName, lengthText, mm, numberOf, pointOf, pointTexts, shareText, showPose, stationLayers, targetLabels, timeText } from './roboticsApi.js';
import { Check, Field, Figures, Note, NumberBox, Pick, Player, Run, Table, Vec3 } from './parts.jsx';
import { useRun } from './useRun.js';
import NumberInput from '../NumberInput.jsx';

// The Kinematics and Manipulation tabs: move the joints, reach a point, and plan moves between poses and targets.

const APPROACH = { down: [0, 0, -1], up: [0, 0, 1], any: null, front: [1, 0, 0], back: [-1, 0, 0], left: [0, 1, 0], right: [0, -1, 0] };
const approachName = approach => (approach ? Object.keys(APPROACH).find(key => APPROACH[key] && APPROACH[key].every((v, i) => Math.abs(v - approach[i]) < 1e-6)) || 'down' : 'any');
const approachOptions = () => [{ id: 'down', label: t('From above (pointing down)') }, { id: 'front', label: t('Along +X') }, { id: 'back', label: t('Along -X') }, { id: 'left', label: t('Along +Y') }, { id: 'right', label: t('Along -Y') }, { id: 'up', label: t('From below (pointing up)') }, { id: 'any', label: t('Any direction') }];

/** What a pose is like: where the tool is, how well it can move from there, and what it runs into. */
function PoseFacts({ result }) {
  if (!result) return null;
  const dexterity = result.dexterity || {};
  return <>
    <Figures rows={[
      [t('Tool point'), result.position ? `${result.position.map(v => fixed(mm(v), 1)).join(', ')} mm` : ''],
      [t('Tool turn'), result.rpy ? `${result.rpy.map(v => fixed(v, 1)).join(', ')} °` : ''],
      [t('Freedom to move'), dexterity.condition === undefined ? '' : dexterity.singular ? t('lost: {what}', { what: dexterity.lost || t('a direction') }) : shareText(dexterity.condition), dexterity.singular ? 'bad' : ''],
      [t('Past a stop'), result.outside_limits?.length ? result.outside_limits.join(', ') : '', 'bad'],
    ]} />
    {result.collisions?.length > 0 && <Note tone="bad">{t('Runs into: {pairs}', { pairs: result.collisions.slice(0, 4).map(row => `${row.a} / ${row.b}`).join('; ') })}{result.collisions.length > 4 ? ` (+${result.collisions.length - 4})` : ''}</Note>}
  </>;
}

function SavePose({ ctx, onError }) {
  const [name, setName] = useState(''), [done, setDone] = useState('');
  const save = async () => {
    const chosen = name.trim() || freeName(t('pose'), (ctx.station.poses || []).map(row => row.name));
    try { await ctx.save({ set: { poses: { name: chosen, values: ctx.current() } } }); setDone(chosen); setName(''); onError?.(''); } catch (failure) { onError?.(failure.message); }
  };
  return <div className="robo-row robo-save">
    <Field label={t('Save this pose as')}><input type="text" maxLength="60" value={name} placeholder={t('a name')} onChange={event => { setName(event.target.value); setDone(''); }} onKeyDown={event => { if (event.key === 'Enter') save(); }} /></Field>
    <button type="button" onClick={save}>{t('Save pose')}</button>
    {done && <small className="good">{t('Saved as {name}.', { name: done })}</small>}
  </div>;
}

export function Jog({ ctx }) {
  const { robot, arm } = ctx;
  const joints = useMemo(() => { const mine = robot.arms.find(row => row.name === arm)?.joints || []; return [...robot.joints.filter(joint => mine.includes(joint.name)), ...robot.joints.filter(joint => !mine.includes(joint.name))]; }, [robot, arm]);      // the chosen arm's joints first
  const [facts, setFacts] = useState(null), [error, setError] = useState('');
  const pending = useRef(null), sending = useRef(false);
  const send = async () => {      // one request at a time: while it is out, only the newest values wait
    if (sending.current) return;
    sending.current = true;
    while (pending.current) {
      const next = pending.current; pending.current = null;
      try { setFacts(await ctx.pose(next)); setError(''); } catch (failure) { setError(failure.message); }
    }
    sending.current = false;
  };
  const move = (name, value) => { pending.current = { ...(pending.current || ctx.current()), [name]: value }; send(); };
  useEffect(() => { pending.current = ctx.current(); send(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  return <>
    <div className="robo-jog">{joints.map(joint => {
      const low = joint.lower ?? (joint.kind === 'revolute' ? -360 : -1), high = joint.upper ?? (joint.kind === 'revolute' ? 360 : 1), value = ctx.values[joint.name] ?? joint.value;
      return <label key={joint.name}><span>{joint.name}</span>
        <input type="range" min={low} max={high} step={joint.kind === 'revolute' ? 0.5 : (high - low) / 400} value={value} onChange={event => move(joint.name, Number(event.target.value))} aria-label={t('{joint} in {unit}', { joint: joint.name, unit: joint.unit })} />
        <NumberInput min={low} max={high} step="any" value={fixed(value, 2)} onNumber={next => move(joint.name, Math.max(low, Math.min(high, next)))} aria-label={t('{joint} in {unit}', { joint: joint.name, unit: joint.unit })} />
        <em>{joint.unit === 'deg' ? '°' : joint.unit}</em></label>;
    })}</div>
    <PoseFacts result={facts} />
    <SavePose ctx={ctx} onError={setError} />
    <Note tone="bad">{error}</Note>
  </>;
}

export function Reach({ ctx }) {
  const [xyz, setXyz] = useState(['600', '0', '400']), [approach, setApproach] = useState('down'), [avoid, setAvoid] = useState(true), [name, setName] = useState(''), [saved, setSaved] = useState('');
  const run = useRun(ctx), point = pointOf(xyz);
  useEffect(() => { ctx.draw({ frames: [...(stationLayers(ctx.station).frames || []), ...(point ? [{ at: point, approach: APPROACH[approach] || undefined, label: t('reach here'), tone: run.result ? (run.result.reached ? 'good' : 'bad') : 'path', size: 8 }] : [])] }); }, [xyz, approach, run.result, ctx.station]);   // eslint-disable-line react-hooks/exhaustive-deps
  const solve = async () => { const out = await run.run('ik', { position: point, approach: APPROACH[approach] || undefined, values: ctx.current(), avoid_collisions: avoid }); if (out) ctx.setPose(out); };
  const keep = async () => {
    const chosen = name.trim() || freeName(t('target'), (ctx.station.targets || []).map(row => row.name));
    try { await ctx.save({ set: { targets: { name: chosen, position: point, ...(APPROACH[approach] ? { approach: APPROACH[approach] } : {}) } } }); setSaved(chosen); setName(''); } catch (failure) { run.setError(failure.message); }
  };
  const out = run.result;
  return <>
    <Vec3 label={t('Point for the tool')} value={xyz} onChange={value => { setXyz(value); run.setResult(null); setSaved(''); }} />
    <Pick label={t('The tool comes')} value={approach} onChange={value => { setApproach(value); run.setResult(null); }} options={approachOptions()} />
    <Check label={t('Avoid running into things')} checked={avoid} onChange={setAvoid} />
    <Run label={t('Reach the point')} busy={run.busy} onRun={solve} disabled={!point} why={t('The point needs three numbers.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Note tone={out.reached ? 'good' : 'bad'}>{out.reached ? t('Reached, {error} off.', { error: lengthText(out.position_error) }) : out.why || t('Not reached.')}</Note>
      {out.on?.length > 0 && <small>{t('The point is on {things}: touching them there is not counted as running into them.', { things: out.on.join(', ') })}</small>}
      {out.reached && <PoseFacts result={out} />}
      {out.reached && <SavePose ctx={ctx} onError={run.setError} />}
    </>}
    <div className="robo-row robo-save">
      <Field label={t('Save the point as a target')}><input type="text" maxLength="60" value={name} placeholder={t('a name')} onChange={event => { setName(event.target.value); setSaved(''); }} /></Field>
      <button type="button" onClick={keep} disabled={!point}>{t('Save target')}</button>
      {saved && <small className="good">{t('Saved as {name}.', { name: saved })}</small>}
    </div>
  </>;
}

export function Poses({ ctx }) {
  const poses = ctx.station.poses || [], [error, setError] = useState(''), [at, setAt] = useState('');
  const go = async name => { setError(''); try { await ctx.pose(poses.find(row => row.name === name).values); setAt(name); } catch (failure) { setError(failure.message); } };
  const remove = async name => { setError(''); try { await ctx.save({ remove: { poses: name } }); } catch (failure) { setError(failure.message); } };
  return <>
    <Note>{t('Named joint positions of this robot: where a program starts, waits and parks. Click one to see the robot there.')}</Note>
    <Table head={[t('Pose'), t('Joint values'), '']} picked={at} onPick={go} empty={t('No pose is saved yet. Move the robot on Jog joints or Reach a point, then save where it stands.')}
      rows={poses.map(row => ({ key: row.name, cells: [row.name, Object.values(row.values).map(v => fixed(v, 1)).join(', '),
        <button type="button" className="robo-icon" onClick={event => { event.stopPropagation(); remove(row.name); }} aria-label={t('Remove {name}', { name: row.name })} title={t('Remove {name}', { name: row.name })}><Trash2 size={13} /></button>] }))} />
    <SavePose ctx={ctx} onError={setError} />
    <Note tone="bad">{error}</Note>
    <div className="robo-links"><button type="button" onClick={() => ctx.open('jog')}>{t('Jog joints')}</button><button type="button" onClick={() => ctx.open('timing')}>{t('Timing')}</button></div>
  </>;
}

export function Envelope({ ctx }) {
  const [samples, setSamples] = useState('4000'), [collide, setCollide] = useState(true);
  const run = useRun(ctx), count = numberOf(samples);
  const go = async () => { const out = await run.run('reach/envelope', { samples: Math.round(count), check_collisions: collide }, { slow: true }); if (out) ctx.draw({ cloud: { points: out.points, low: 0, high: 0.25 } }); };
  const out = run.result;
  return <>
    <Note>{t('Where the tool point can get to: many joint positions spread over their ranges, each drawn as a dot. Green dots are places the tool can still move freely from, red ones are near a lost direction.')}</Note>
    <NumberBox label={t('Positions to try')} value={samples} onChange={setSamples} min="100" max="200000" step="500" />
    <Check label={t('Leave out positions that run into something')} checked={collide} onChange={setCollide} />
    <Run label={t('Show the reach')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={count === null || count < 100 || count > 200000} why={t('Between 100 and 200000 positions.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <><Figures rows={[[t('Farthest'), lengthText(out.reach)], [t('Nearest'), lengthText(out.nearest)], [t('Volume'), `${fixed(out.volume_m3, 2)} m³`],
      [t('Positions that run into something'), shareText(out.colliding_share)], [t('Near a lost direction'), shareText(out.singular_share)], [t('Dots shown'), String(out.points.length)]]} />
      <small>{out.note}</small></>}
  </>;
}

export function Plane({ ctx }) {
  const [height, setHeight] = useState('400'), [approach, setApproach] = useState('down'), [cells, setCells] = useState('21');
  const run = useRun(ctx), z = numberOf(height), n = numberOf(cells);
  const go = async () => { const out = await run.run('reach/plane', { height: z / 1000, approach: APPROACH[approach], cells: Math.round(n) }, { slow: true }); if (out) ctx.draw({ cells: { rows: out.cells, step: out.step, z: out.height } }); };
  const out = run.result;
  return <>
    <Note>{t('Which points of a level surface, such as a table top, the tool can reach with the tool turned the way you choose.')}</Note>
    <NumberBox label={t('Height of the surface')} unit="mm" value={height} onChange={setHeight} />
    <Pick label={t('The tool comes')} value={approach} onChange={setApproach} options={approachOptions()} />
    <NumberBox label={t('Points across')} value={cells} onChange={setCells} min="3" max="61" step="2" />
    <Run label={t('Check the surface')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={z === null || n === null || n < 3 || n > 61} why={t('A height, and 3 to 61 points across.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <Figures rows={[[t('Reached'), `${out.reached} ${t('of')} ${out.of}`], [t('Area reached'), `${fixed(out.area_m2, 2)} m²`], [t('Between points'), lengthText(out.step)]]} />}
  </>;
}

export function Targets({ ctx }) {
  const targets = ctx.station.targets || [];
  const [name, setName] = useState(''), [xyz, setXyz] = useState(['600', '0', '300']), [approach, setApproach] = useState('down'), [picked, setPicked] = useState('');
  const run = useRun(ctx), point = pointOf(xyz), named = targetLabels(targets);
  const rows = Object.fromEntries((run.result?.targets || []).map(row => [row.name, row]));
  const check = async () => { const out = await run.run('reach/targets', { values: ctx.current() }); if (out) ctx.setMarks(Object.fromEntries(out.targets.map(row => [row.name, row.reached]))); };
  const add = async () => {
    const chosen = name.trim() || freeName(t('target'), targets.map(row => row.name));
    try { await ctx.save({ set: { targets: { name: chosen, position: point, ...(APPROACH[approach] ? { approach: APPROACH[approach] } : {}) } } }); setName(''); run.setResult(null); ctx.setMarks({}); } catch (failure) { run.setError(failure.message); }
  };
  const remove = async target => { try { await ctx.save({ remove: { targets: target } }); run.setResult(null); ctx.setMarks({}); } catch (failure) { run.setError(failure.message); } };
  const go = async target => {
    setPicked(target);
    const known = rows[target];
    if (known?.values) { try { await ctx.pose(known.values); } catch (failure) { run.setError(failure.message); } return; }
    const out = await run.run('ik', { target, values: ctx.current() }, { keep: false });
    if (out?.reached) ctx.setPose(out); else if (out) run.setError(out.why || t('Not reached.'));
  };
  return <>
    <Note>{t('Points in the cell where the tool works: where it picks, places, welds or measures. Programs and paths go to targets by name.')}</Note>
    <Table head={[t('Target'), t('Point (mm)'), t('Tool comes'), t('Reached'), '']} picked={picked} onPick={go} empty={t('No target yet. Add one below, or save one from Reach a point.')}
      rows={targets.map(row => { const known = rows[row.name]; return { key: row.name, tone: known ? (known.reached ? 'good' : 'bad') : '', cells: [named(row.name), row.position.map(v => fixed(mm(v), 0)).join(', '), t(approachLabel(row.approach)),
        known ? (known.reached ? t('yes') : t('no')) : '', <button type="button" className="robo-icon" onClick={event => { event.stopPropagation(); remove(row.name); }} aria-label={t('Remove {name}', { name: row.name })} title={t('Remove {name}', { name: row.name })}><Trash2 size={13} /></button>] }; })} />
    {(run.result?.targets || []).filter(row => !row.reached).map(row => <Note key={row.name} tone="bad">{named(row.name)}: {row.why}</Note>)}
    <Run label={t('Check all targets')} busy={run.busy} onRun={check} disabled={!targets.length} why={t('Add a target first.')} quiet />
    {run.result && <Note tone={run.result.reached === run.result.of ? 'good' : 'warn'}>{t('{reached} of {of} targets are reached.', { reached: run.result.reached, of: run.result.of })}</Note>}
    <fieldset className="robo-group"><legend>{t('New target')}</legend>
      <Field label={t('Name')}><input type="text" className="wide" maxLength="60" value={name} placeholder={freeName(t('target'), targets.map(row => row.name))} onChange={event => setName(event.target.value)} /></Field>
      <Vec3 label={t('Point')} value={xyz} onChange={setXyz} />
      <Pick label={t('The tool comes')} value={approach} onChange={setApproach} options={approachOptions()} />
      <button type="button" onClick={add} disabled={!point}>{t('Add target')}</button>
    </fieldset>
    <Note tone="bad">{run.error}</Note>
  </>;
}
const approachLabel = approach => ({ down: 'from above', up: 'from below', any: 'any way', front: 'along +X', back: 'along -X', left: 'along +Y', right: 'along -Y' })[approachName(approach)];

/** The poses and targets a move can go to. */
const goals = station => { const named = targetLabels(station.targets); return [...(station.poses || []).map(row => ({ id: row.name, label: `${row.name} (${t('pose')})` })), ...(station.targets || []).map(row => ({ id: row.name, label: `${named(row.name)} (${t('target')})` }))]; };

function usePlay(ctx) {
  const [play, setPlay] = useState(null);
  const show = out => { setPlay(out?.play || null); ctx.draw({ lines: out?.play?.tool_path?.length ? [{ points: out.play.tool_path, tone: 'path' }] : null }); };
  const frame = index => { const row = play?.frames?.[index]; if (row) showPose(play.bodies, row[2]); };
  return { play, show, frame, last: () => { const row = play?.frames?.[play.frames.length - 1]; return row ? row[1] : null; } };
}

export function PathAround({ ctx }) {
  const options = goals(ctx.station);
  const [goal, setGoal] = useState(options[0]?.id || ''), [clearance, setClearance] = useState('0'), [speed, setSpeed] = useState('100');
  const run = useRun(ctx), player = usePlay(ctx), gap = numberOf(clearance), pace = numberOf(speed);
  const go = async () => { const out = await run.run('plan/path', { values: ctx.current(), goal, clearance: gap / 1000, speed: pace / 100 }, { slow: true }); player.show(out?.found ? out : null); };
  const out = run.result;
  return <>
    <Note>{t('A move from where the robot stands now to a pose or target, going around everything in the scene and around the robot itself.')}</Note>
    <Pick label={t('Go to')} value={goal} onChange={setGoal} options={options} empty={t('Save a pose or a target first')} />
    <NumberBox label={t('Keep clear of things by')} unit="mm" value={clearance} onChange={setClearance} min="0" />
    <NumberBox label={t('Speed')} unit="%" value={speed} onChange={setSpeed} min="1" max="100" hint={t('Of the joint limits.')} />
    <Run label={t('Find a path')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!goal || gap === null || gap < 0 || pace === null || pace < 1 || pace > 100} why={!goal ? t('Save a pose or a target first.') : t('A clearance of 0 or more, and a speed from 1 to 100 %.')} />
    <Note tone="bad">{run.error}</Note>
    {out && !out.found && <Note tone="bad">{out.why || t('No path found.')}</Note>}
    {out?.found && <>
      <Player frames={player.play?.frames} duration={player.play?.duration} onFrame={player.frame} />
      <Figures rows={[[t('Way'), out.direct ? t('straight there: nothing is in the way') : t('around, through {n} points', { n: out.waypoints.length })], [t('Joint travel'), `${fixed(out.length_deg, 1)} °`], [t('Time'), timeText(out.duration)], [t('Poses checked'), String(out.checks)]]} />
      <div className="robo-links"><button type="button" onClick={() => { const last = player.last(); if (last) ctx.pose(last); }}>{t('Stand at the end')}</button></div>
    </>}
  </>;
}

export function Straight({ ctx }) {
  const named = targetLabels(ctx.station.targets), options = (ctx.station.targets || []).map(row => ({ id: row.name, label: named(row.name) }));
  const [goal, setGoal] = useState(options[0]?.id || ''), [speed, setSpeed] = useState('250'), [clearance, setClearance] = useState('0');
  const run = useRun(ctx), player = usePlay(ctx), pace = numberOf(speed), gap = numberOf(clearance);
  const go = async () => { const out = await run.run('plan/linear', { values: ctx.current(), goal, speed: pace / 1000, clearance: gap / 1000 }); player.show(out?.found ? out : null); };
  const out = run.result;
  return <>
    <Note>{t('The tool point goes in a straight line from where it is now to a target, as for a weld seam, a glue bead or the last bit down onto a part.')}</Note>
    <Pick label={t('Go to target')} value={goal} onChange={setGoal} options={options} empty={t('Add a target first')} />
    <NumberBox label={t('Tool speed')} unit="mm/s" value={speed} onChange={setSpeed} min="1" />
    <NumberBox label={t('Keep clear of things by')} unit="mm" value={clearance} onChange={setClearance} min="0" />
    <Run label={t('Plan the straight move')} busy={run.busy} onRun={go} disabled={!goal || pace === null || pace <= 0 || gap === null || gap < 0} why={!goal ? t('Add a target first.') : t('A speed above 0 and a clearance of 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && !out.found && <Note tone="bad">{out.why || t('The line cannot be followed all the way.')}{out.reached_share !== undefined ? ` ${t('{share} of the line can be followed.', { share: shareText(out.reached_share) })}` : ''}</Note>}
    {out?.found && <>
      <Player frames={player.play?.frames} duration={player.play?.duration} onFrame={player.frame} />
      <Figures rows={[[t('Length'), lengthText(out.length)], [t('Tool turns by'), `${fixed(out.turn_deg, 1)} °`], [t('Time'), timeText(out.duration)]]} />
      <div className="robo-links"><button type="button" onClick={() => { const last = player.last(); if (last) ctx.pose(last); }}>{t('Stand at the end')}</button></div>
    </>}
  </>;
}

export function PickPlace({ ctx }) {
  const things = (ctx.station.scene?.objects || []).map(row => row.name);
  const [thing, setThing] = useState(things[0] || ''), [place, setPlace] = useState(() => { const found = (ctx.station.scene?.objects || [])[0]; return found ? pointTexts([found.at[0], found.at[1] + 0.3, found.at[2] + found.size[found.size.length - 1] / 2]) : ['500', '300', '100']; });
  const [backOff, setBackOff] = useState('100'), [speed, setSpeed] = useState('100'), [name, setName] = useState('');
  const run = useRun(ctx), to = pointOf(place), lift = numberOf(backOff), pace = numberOf(speed);
  const make = async () => {
    const out = await run.run('program/pick_place', { thing, place: { position: to, approach: [0, 0, -1] }, back_off: lift / 1000, speed: pace / 1000, name: name.trim() || undefined });
    if (out?.station) ctx.setStation(out.station);
  };
  const out = run.result;
  return <>
    <Note>{t('Writes a program that takes a thing of the scene from above, lifts it, carries it around what is in the way and sets it down at a new place.')}</Note>
    <Pick label={t('Pick up')} value={thing} onChange={setThing} options={things} empty={t('Add a thing to the scene first')} />
    <Vec3 label={t('Set it down with the tool point at')} value={place} onChange={setPlace} />
    <NumberBox label={t('Lift above pick and place')} unit="mm" value={backOff} onChange={setBackOff} min="1" />
    <NumberBox label={t('Speed of the last bit down')} unit="mm/s" value={speed} onChange={setSpeed} min="1" />
    <Field label={t('Program name')}><input type="text" className="wide" maxLength="60" value={name} placeholder={t('pick and place')} onChange={event => setName(event.target.value)} /></Field>
    <Run label={t('Write the program')} busy={run.busy} onRun={make} disabled={!thing || !to || lift === null || lift <= 0 || pace === null || pace <= 0} why={!thing ? t('Add a thing to the scene first (Scene).') : t('A place, a lift and a speed above 0.')} />
    <Note tone="bad">{run.error}</Note>
    {out?.program && <>
      <Note tone="good">{t('Saved the program {name} with {steps} steps and {targets} targets.', { name: out.program.name, steps: out.program.steps.length, targets: out.targets.length })}</Note>
      <div className="robo-links"><button type="button" className="primary" onClick={() => ctx.open('program', out.program.name)}>{t('Run it')}</button></div>
    </>}
    {!things.length && <div className="robo-links"><button type="button" onClick={() => ctx.open('scene')}>{t('Scene')}</button></div>}
  </>;
}

export function Grasps({ ctx }) {
  const things = [...(ctx.station.scene?.objects || []).map(row => row.name)];
  const [thing, setThing] = useState(things[0] || ''), [opening, setOpening] = useState('80'), [finger, setFinger] = useState('40'), [friction, setFriction] = useState('0.5'), [reachable, setReachable] = useState(true), [picked, setPicked] = useState(-1), [saved, setSaved] = useState('');
  const run = useRun(ctx), wide = numberOf(opening), long = numberOf(finger), grip = numberOf(friction);
  const go = async () => { setPicked(-1); setSaved(''); await run.run('grasp/plan', { thing, max_opening: wide / 1000, finger_length: long / 1000, friction: grip, reachable_only: reachable }, { slow: true }); };
  const out = run.result, grasps = out?.grasps || [];
  useEffect(() => { ctx.draw({ frames: [...(stationLayers(ctx.station).frames || []), ...grasps.map((row, i) => ({ at: row.position, approach: row.approach, tone: i === picked ? 'path' : 'good', size: i === picked ? 9 : 5 }))] }); }, [out, picked]);   // eslint-disable-line react-hooks/exhaustive-deps
  const show = async i => { setPicked(i); const row = grasps[i]; if (row?.values) { try { await ctx.pose(row.values); } catch (failure) { run.setError(failure.message); } } };
  const keep = async () => { const row = grasps[picked]; try { await ctx.save({ set: { targets: { name: row.name, position: row.position, rpy: row.rpy } } }); setSaved(row.name); } catch (failure) { run.setError(failure.message); } };
  return <>
    <Note>{t('Ways a two-finger gripper can take hold of a thing: pairs of opposite faces the fingers fit over, best first.')}</Note>
    <Pick label={t('Take hold of')} value={thing} onChange={setThing} options={things} empty={t('Add a thing to the scene first')} />
    <div className="robo-row"><NumberBox label={t('Gripper opens to')} unit="mm" value={opening} onChange={setOpening} min="1" /><NumberBox label={t('Finger length')} unit="mm" value={finger} onChange={setFinger} min="1" /></div>
    <NumberBox label={t('Friction of the fingers')} value={friction} onChange={setFriction} min="0.05" max="2" step="0.05" hint={t('0.5 for rubber on metal; lower for smooth fingers.')} />
    <Check label={t('Only grasps the arm can reach')} checked={reachable} onChange={setReachable} />
    <Run label={t('Find grasps')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!thing || wide === null || wide <= 0 || long === null || long <= 0 || grip === null || grip <= 0} why={!thing ? t('Add a thing to the scene first (Scene).') : t('Opening, finger length and friction above 0.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Table head={['#', t('Score'), t('Opening width'), t('Off centre'), t('Reached')]} picked={picked} onPick={show} empty={t('No grasp fits: the thing is wider than the gripper opens, or the arm cannot get to any of them.')}
        rows={grasps.map((row, i) => ({ key: i, cells: [String(i + 1), fixed(row.score, 2), lengthText(row.width), lengthText(row.off_centre), row.reached === undefined ? '' : row.reached ? t('yes') : t('no')] }))} />
      <small>{t('{found} of {tried} tries gave a grasp. Click one to see the arm there.', { found: out.found, tried: out.tried })}</small>
      {picked >= 0 && <div className="robo-links"><button type="button" onClick={keep}>{t('Save as a target')}</button>{saved && <small className="good">{t('Saved as {name}.', { name: saved })}</small>}</div>}
    </>}
  </>;
}

import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { t } from '../i18n/index.js';
import { api } from '../model.js';
import { fixed, freeName, lengthText, massText, metres, mm, numberOf, pointOf, pointTexts, saveFile, sizeText, stationLayers } from './roboticsApi.js';
import { Check, Field, Figures, Note, Notes, NumberBox, Pick, Run, Table, Vec3 } from './parts.jsx';
import { useRun } from './useRun.js';

// The Robot tab: what the model is as a robot, and how it is set up to be used.

export function Overview({ ctx }) {
  const { robot, station } = ctx;
  const reach = Object.fromEntries((robot.reach || []).map(row => [row.name, row.reach]));
  if (!robot.joints.length) return <>
    <Figures rows={[[t('Parts'), String(robot.bodies.reduce((sum, body) => sum + body.parts.length, 0))], [t('Mass'), massText(robot.mass_kg)],
      [t('Parts without a material'), robot.parts_without_material ? `${robot.parts_without_material} (${t('weighed as aluminium')})` : '', 'warn'],
      [t('Set-up'), station?.saved ? t('saved beside the model') : t('not saved yet: the defaults')]]} />
    <Note>{t('Nothing in this model moves: it has no joints. It is read as a place, such as a hall or a cell: a mobile robot can map it and plan routes across it, and sensors can be set in it. The arm pages need a model with joints, such as UR10e.')}</Note>
    <div className="robo-links">
      <button type="button" className="primary" onClick={() => ctx.open('map')}>{t('Floor map')}</button>
      <button type="button" onClick={() => ctx.open('sensors')}>{t('Sensors')}</button>
      <button type="button" onClick={() => ctx.open('scene')}>{t('Scene')}</button>
    </div>
  </>;
  return <>
    <Figures rows={[
      [t('Joints'), String(robot.joints.length)],
      [t('Arms'), robot.arms.length ? robot.arms.map(arm => `${arm.name} (${arm.dof} ${t('joints')}, ${t('reach')} ${lengthText(reach[arm.name])})`).join('; ') : t('none')],
      [t('Mass'), `${massText(robot.mass_kg)} (${massText(robot.moving_mass_kg)} ${t('moving')})`],
      [t('Parts without a material'), robot.parts_without_material ? `${robot.parts_without_material} (${t('weighed as aluminium')})` : '', 'warn'],
      [t('Set-up'), station?.saved ? t('saved beside the model') : t('not saved yet: the defaults')],
    ]} />
    <Table head={[t('Joint'), t('Kind'), t('Range'), t('On'), t('From')]} rows={robot.joints.map(joint => ({ key: joint.name, cells: [
      joint.name, joint.kind === 'revolute' ? t('turns') : t('slides'),
      joint.lower === null ? t('no stops') : <span className="robo-nowrap">{rangeText(joint)}</span>,
      joint.parent || t('the base'), joint.source === 'joint step' ? joint.step : t('found by nudging'),
    ] }))} />
    {robot.held?.length > 0 && <Note tone="warn">{t('Not moved here: {names}', { names: robot.held.map(row => row.step || row.parameter).join(', ') })}</Note>}
    {robot.skipped?.length > 0 && <details className="robo-more"><summary>{t('{n} parameters are not joints', { n: robot.skipped.length })}</summary>
      <p>{robot.skipped.map(row => row.parameter).join(', ')}</p></details>}
    <Notes rows={robot.notes} />
    <div className="robo-links">
      <button type="button" onClick={() => ctx.open('tool')}>{t('Tool point')}</button>
      <button type="button" onClick={() => ctx.open('jog')}>{t('Jog joints')}</button>
      <button type="button" onClick={() => ctx.open('scene')}>{t('Scene')}</button>
    </div>
  </>;
}

/** A joint's stops, short enough for a narrow table: "±360°", "-143.5 … 43.5°", "0 … 150 mm". */
function rangeText(joint) {
  const unit = joint.unit === 'deg' ? '°' : joint.unit === 'm' ? ' mm' : ` ${joint.unit}`, scale = joint.unit === 'm' ? 1000 : 1;
  const low = fixed(joint.lower * scale, 1), high = fixed(joint.upper * scale, 1);
  return Math.abs(joint.lower + joint.upper) < 1e-9 && joint.upper > 0 ? `±${high}${unit}` : `${low} … ${high}${unit}`;
}

export function ToolPoint({ ctx }) {
  const { robot, station, arm } = ctx, saved = station?.arms?.[arm] || {};
  const about = robot.arms.find(row => row.name === arm);
  const [xyz, setXyz] = useState(pointTexts(saved.tcp?.xyz)), [rpy, setRpy] = useState((saved.tcp?.rpy || [0, 0, 0]).map(String));
  const [payload, setPayload] = useState(saved.payload_kg === undefined ? '' : String(saved.payload_kg));
  const run = useRun(ctx);
  const point = pointOf(xyz), turn = rpy.map(numberOf), mass = payload === '' ? null : numberOf(payload);
  const wrong = !point ? t('The tool point needs three numbers.') : turn.some(value => value === null) ? t('The turn needs three numbers.') : payload !== '' && (mass === null || mass < 0) ? t('The payload is a mass in kg, 0 or more.') : '';
  const save = async () => {
    run.setError('');
    try {
      await ctx.save({ arms: { ...(station.arms || {}), [arm]: { ...saved, tcp: { xyz: point, rpy: turn }, ...(mass === null ? { payload_kg: undefined } : { payload_kg: mass }) } } });
      const out = await ctx.pose(ctx.current());
      ctx.draw({ frames: [...(stationLayers(station).frames || []), { at: out.position, rotation: out.rotation, label: t('tool point'), tone: 'path', size: 9 }] });
    } catch (failure) { run.setError(failure.message); }
  };
  return <>
    <Note>{t('Where the tool does its work, measured from the end of the arm (the flange): the point every target and path is for.')}</Note>
    <Vec3 label={t('Tool point from the flange')} value={xyz} onChange={setXyz} />
    <Vec3 label={t('Tool turn')} unit="°" value={rpy} onChange={setRpy} names={[t('Roll'), t('Pitch'), t('Yaw')]} />
    <NumberBox label={t('Payload')} unit="kg" value={payload} onChange={setPayload} min="0" hint={t('What the tool and its load weigh: used for the joint loads.')} />
    {about?.tool_from && <small>{t('Without a tool point the end of the arm is used: {where}.', { where: about.tool_from })}</small>}
    <Run label={t('Save tool point')} busy={run.busy} onRun={save} disabled={Boolean(wrong)} why={wrong} />
    <Note tone="bad">{run.error}</Note>
  </>;
}

export function Limits({ ctx }) {
  const { robot, station } = ctx, defaults = robot.defaults?.limits || {};
  const start = () => Object.fromEntries(robot.joints.map(joint => { const row = station?.limits?.[joint.name] || {}; return [joint.name, { speed: row.speed ?? '', acceleration: row.acceleration ?? '', torque: row.torque ?? '' }]; }));
  const [rows, setRows] = useState(start), [error, setError] = useState(''), [saved, setSaved] = useState(false);
  const set = (joint, field, value) => { setSaved(false); setRows(old => ({ ...old, [joint]: { ...old[joint], [field]: value } })); };
  const save = async () => {
    setError('');
    const limits = {};
    for (const joint of robot.joints) {
      const kept = {};
      for (const field of ['speed', 'acceleration', 'torque']) {
        const text = rows[joint.name][field];
        if (text === '') continue;
        const value = numberOf(text);
        if (value === null || value <= 0) { setError(t('{joint}: {field} is a number above 0, or empty for the usual value.', { joint: joint.name, field: t(field) })); return; }
        kept[field] = value;
      }
      if (Object.keys(kept).length) limits[joint.name] = kept;
    }
    try { await ctx.save({ limits }); setSaved(true); } catch (failure) { setError(failure.message); }
  };
  return <>
    <Note>{t('How fast each joint may turn, how hard it may speed up and how much load its drive takes. Empty boxes use the usual values shown in grey. Timing, programs and the load checks all keep inside these.')}</Note>
    <div className="robo-table-wrap"><table className="robo-table robo-edit">
      <thead><tr><th scope="col">{t('Joint')}</th><th scope="col">{t('Speed')}</th><th scope="col">{t('Speeding up')}</th><th scope="col">{t('Load limit')}</th></tr></thead>
      <tbody>{robot.joints.map(joint => { const usual = defaults[joint.kind] || {}, unit = joint.kind === 'revolute' ? '°' : 'm'; return <tr key={joint.name}>
        <th scope="row">{joint.name}</th>
        <td><input type="number" min="0" step="any" aria-label={t('{joint} speed in {unit}/s', { joint: joint.name, unit })} placeholder={String(usual.speed ?? '')} value={rows[joint.name].speed} onChange={event => set(joint.name, 'speed', event.target.value)} /><em>{unit}/s</em></td>
        <td><input type="number" min="0" step="any" aria-label={t('{joint} speeding up in {unit}/s²', { joint: joint.name, unit })} placeholder={String(usual.acceleration ?? '')} value={rows[joint.name].acceleration} onChange={event => set(joint.name, 'acceleration', event.target.value)} /><em>{unit}/s²</em></td>
        <td><input type="number" min="0" step="any" aria-label={t('{joint} load limit', { joint: joint.name })} placeholder={t('none')} value={rows[joint.name].torque} onChange={event => set(joint.name, 'torque', event.target.value)} /><em>{joint.kind === 'revolute' ? 'N m' : 'N'}</em></td>
      </tr>; })}</tbody>
    </table></div>
    <Run label={t('Save limits')} onRun={save} />
    {saved && <Note tone="good">{t('Saved.')}</Note>}
    <Note tone="bad">{error}</Note>
  </>;
}

const SIZE_NAMES = { box: ['X', 'Y', 'Z'], cylinder: ['Ø', 'H'], sphere: ['Ø'] };
const NEW_SIZE = { box: ['200', '200', '200'], cylinder: ['100', '200'], sphere: ['100'] };

export function Scene({ ctx }) {
  const { station } = ctx, scene = station?.scene || {};
  const draft = () => ({ floor: typeof scene.floor === 'number', height: String(mm(scene.floor || 0)),
    things: (scene.objects || []).map(thing => ({ name: thing.name, kind: thing.kind, size: thing.size.map(v => String(mm(v))), at: pointTexts(thing.at), rpy: (thing.rpy || [0, 0, 0]).map(String) })) });
  const [form, setForm] = useState(draft), [error, setError] = useState(''), [saved, setSaved] = useState(false), [open, setOpen] = useState(0);
  const change = next => { setSaved(false); setForm(next); };
  const built = useMemo(() => {      // the draft as the server takes it, or the first thing that is wrong
    const height = numberOf(form.height);
    if (form.floor && height === null) return { wrong: t('The floor height is a number.') };
    const objects = [];
    for (const thing of form.things) {
      const size = thing.size.map(numberOf), at = pointOf(thing.at), rpy = thing.rpy.map(numberOf);
      if (!thing.name.trim()) return { wrong: t('Every thing needs a name.') };
      if (size.some(value => value === null || value <= 0)) return { wrong: t('{name}: every size is a number above 0.', { name: thing.name }) };
      if (!at || rpy.some(value => value === null)) return { wrong: t('{name}: the place and the turn are numbers.', { name: thing.name }) };
      objects.push({ name: thing.name.trim(), kind: thing.kind, size: size.map(metres), at, rpy });
    }
    if (new Set(objects.map(row => row.name)).size !== objects.length) return { wrong: t('Two things have the same name.') };
    return { scene: { floor: form.floor ? metres(height) : null, objects, attached: scene.attached || [] } };
  }, [form, scene.attached]);
  useEffect(() => { if (built.scene) ctx.draw(stationLayers({ ...station, scene: built.scene })); }, [built]);   // eslint-disable-line react-hooks/exhaustive-deps
  const add = kind => { const name = freeName(t(kind), form.things.map(row => row.name)); change({ ...form, things: [...form.things, { name, kind, size: NEW_SIZE[kind], at: ['500', '0', kind === 'sphere' ? '50' : '100'], rpy: ['0', '0', '0'] }] }); setOpen(form.things.length); };
  const edit = (i, field, value) => change({ ...form, things: form.things.map((row, n) => (n === i ? { ...row, [field]: value } : row)) });
  const save = async () => { setError(''); try { await ctx.save({ scene: built.scene }); setSaved(true); } catch (failure) { setError(failure.message); } };
  return <>
    <Note>{t('What stands around the robot. Paths go around these things, reach checks count them, and a program can pick them up.')}</Note>
    <div className="robo-row"><Check label={t('Floor')} checked={form.floor} onChange={floor => change({ ...form, floor })} />
      {form.floor && <NumberBox label={t('Height')} unit="mm" value={form.height} onChange={height => change({ ...form, height })} />}</div>
    {form.things.length === 0 && <p className="robo-empty">{t('Nothing stands here yet. Add a table, a fixture or a part to pick up.')}</p>}
    {form.things.map((thing, i) => <details key={i} className="robo-thing" open={open === i} onToggle={event => { if (event.currentTarget.open) setOpen(i); else if (open === i) setOpen(-1); }}>
      <summary><b>{thing.name || t('(no name)')}</b> <span>{t(thing.kind)}</span>
        <button type="button" className="robo-icon" onClick={event => { event.preventDefault(); change({ ...form, things: form.things.filter((_, n) => n !== i) }); }} aria-label={t('Remove {name}', { name: thing.name })} title={t('Remove {name}', { name: thing.name })}><Trash2 size={13} /></button></summary>
      <Field label={t('Name')}><input type="text" className="wide" maxLength="60" value={thing.name} onChange={event => edit(i, 'name', event.target.value)} /></Field>
      <Vec3 label={thing.kind === 'box' ? t('Size') : thing.kind === 'cylinder' ? t('Diameter and height') : t('Diameter')} value={thing.size} names={SIZE_NAMES[thing.kind]} onChange={size => edit(i, 'size', size)} />
      <Vec3 label={t('Centre at')} value={thing.at} onChange={at => edit(i, 'at', at)} />
      <Vec3 label={t('Turn')} unit="°" value={thing.rpy} names={[t('Roll'), t('Pitch'), t('Yaw')]} onChange={rpy => edit(i, 'rpy', rpy)} />
    </details>)}
    <div className="robo-links">
      <button type="button" onClick={() => add('box')}><Plus size={12} /> {t('Box')}</button>
      <button type="button" onClick={() => add('cylinder')}><Plus size={12} /> {t('Cylinder')}</button>
      <button type="button" onClick={() => add('sphere')}><Plus size={12} /> {t('Sphere')}</button>
    </div>
    <Run label={t('Save scene')} onRun={save} disabled={Boolean(built.wrong)} why={built.wrong} />
    {saved && <Note tone="good">{t('Saved.')}</Note>}
    <Note tone="bad">{error}</Note>
  </>;
}

export function Pairs({ ctx }) {
  const table = ctx.robot.collision_table || {}, never = table.never_reported || [];
  return <>
    <Note>{t('Parts are checked against each other as simple convex pieces. Pairs that always touch, such as the two sides of a joint, are left out so they are not reported at every pose.')}</Note>
    <Figures rows={[[t('Pieces'), String(table.pieces ?? '')], [t('Pairs checked'), String(table.checked ?? '')], [t('Pairs in one moving part'), String(table.same_body ?? '')], [t('Pairs left out'), String(never.length)]]} />
    <Table head={[t('Part'), t('Part'), t('Why it is left out')]} rows={never.map((row, i) => ({ key: i, cells: [row.a, row.b, row.why] }))} empty={t('No pair is left out.')} />
  </>;
}

const FORMATS = [
  { id: 'urdf', label: 'URDF', about: 'ROS, MoveIt and most simulators' },
  { id: 'mjcf', label: 'MJCF', about: 'MuJoCo' },
  { id: 'sdf', label: 'SDF', about: 'Gazebo' },
  { id: 'ros2', label: 'ROS 2 package', about: 'a description package with a launch file' },
];

export function Describe({ ctx }) {
  const [format, setFormat] = useState(FORMATS.some(row => row.id === ctx.option) ? ctx.option : 'urdf');
  const run = useRun(ctx);
  useEffect(() => { if (FORMATS.some(row => row.id === ctx.option)) { setFormat(ctx.option); run.setResult(null); } }, [ctx.option]);   // eslint-disable-line react-hooks/exhaustive-deps
  const write = async () => { const out = await run.run('describe/export', { format }); if (out?.file) saveFile(out.file); };
  const out = run.result;
  return <>
    <Note>{t('The robot written for other tools: its links with their masses, the joints with their axes and stops, the meshes, and the tool point.')}</Note>
    <Pick label={t('Format')} value={format} onChange={value => { setFormat(value); run.setResult(null); }} options={FORMATS.map(row => ({ id: row.id, label: `${row.label}: ${t(row.about)}` }))} />
    <Run label={t('Write and download')} busy={run.busy} onRun={write} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Figures rows={[[t('File'), `${out.file.name} (${sizeText(out.file.bytes)})`], [t('Links'), String(out.links ?? '')], [t('Joints'), String(out.joints ?? '')], [t('Tool frames'), (out.tools || []).join(', ')]]} />
      <Notes rows={out.notes} />
      <details className="robo-more"><summary>{out.listing.length === 1 ? t('1 file inside') : t('{n} files inside', { n: out.listing.length })}</summary><p className="robo-mono">{out.listing.join('\n')}</p></details>
    </>}
  </>;
}

export function Import({ ctx }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [made, setMade] = useState(null), [name, setName] = useState('');
  const input = useRef(null);
  const read = async () => {
    const file = input.current?.files?.[0];
    if (!file) { setError(t('Choose a .urdf or MuJoCo .xml file first.')); return; }
    if (file.size > 5e6) { setError(t('That file is over 5 MB: a robot description is a small text file. Meshes are not read.')); return; }
    setBusy(true); setError(''); setMade(null);
    try {
      const text = await file.text();
      const out = await api('/api/robotics/import', { method: 'POST', body: JSON.stringify({ text, file: file.name, name: name.trim() || undefined }) }, true);
      setMade(out);
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  return <>
    <Note>{t('Bring a robot in from a URDF or MuJoCo file. It becomes an MT model with the same links, joints and stops, which you can open and change like any other.')}</Note>
    <Field label={t('File')}><input ref={input} type="file" accept=".urdf,.xml,.mjcf,.xacro" className="wide" onChange={() => { setMade(null); setError(''); }} /></Field>
    <Field label={t('Name')} hint={t('Empty: the name in the file.')}><input type="text" className="wide" maxLength="60" value={name} onChange={event => setName(event.target.value)} /></Field>
    <Run label={t('Bring in')} busy={busy} onRun={read} />
    <Note tone="bad">{error}</Note>
    {made && <>
      <Note tone="good">{t('Written as {path}.', { path: made.path })}</Note>
      <Figures rows={[[t('Links'), String(made.links)], [t('Joints'), String(made.joints)]]} />
      <Notes rows={made.notes} />
      <div className="robo-links"><button type="button" className="primary" onClick={() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: made.path } }))}>{t('Open it')}</button></div>
    </>}
  </>;
}

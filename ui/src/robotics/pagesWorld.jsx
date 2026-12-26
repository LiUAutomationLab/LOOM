import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { t } from '../i18n/index.js';
import { call, fixed, freeName, lengthText, mm, numberOf, pointOf, pointTexts, saveFile, shareText, showPose, sizeText, stationLayers, timeText } from './roboticsApi.js';
import { Check, Field, Figures, Note, Notes, NumberBox, Pick, Player, Plot, Run, Table, Vec3 } from './parts.jsx';
import { useRun } from './useRun.js';

// The Navigation, Control and Sensing tabs: the floor a mobile robot drives on, the loads the joints carry, and what the sensors would see.

// ---------------------------------------------------------------- navigation
/** The floor map as a picture: taken cells dark, the route, the start and the goal. A click gives the place under the pointer in metres. */
function MapView({ map, path, start, goal, stops = [], radius, onPick, label }) {
  const canvas = useRef(null);
  const scale = Math.max(2, Math.floor(296 / Math.max(map.columns, map.rows)));
  const width = map.columns * scale, height = map.rows * scale;
  const px = ([x, y]) => [(x - map.origin[0]) / map.cell * scale, height - (y - map.origin[1]) / map.cell * scale];
  useEffect(() => {
    const ctx = canvas.current.getContext('2d'), style = getComputedStyle(canvas.current);
    ctx.fillStyle = style.getPropertyValue('--robo-map-free') || '#f4f6f8'; ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = style.getPropertyValue('--robo-map-taken') || '#38404c';
    map.cells.forEach((row, r) => { for (let c = 0; c < row.length; c += 1) if (row[c] === '1') ctx.fillRect(c * scale, height - (r + 1) * scale, scale, scale); });
    if (path?.length > 1) {
      ctx.strokeStyle = '#14876a'; ctx.lineWidth = Math.max(2, (radius || 0) / map.cell * scale * 2); ctx.globalAlpha = 0.25; ctx.lineJoin = ctx.lineCap = 'round';
      ctx.beginPath(); path.forEach((p, i) => { const [x, y] = px(p); if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }); ctx.stroke();
      ctx.globalAlpha = 1; ctx.lineWidth = 2; ctx.stroke();
    }
    const dot = (at, colour, text) => { if (!at) return; const [x, y] = px(at); ctx.fillStyle = colour; ctx.beginPath(); ctx.arc(x, y, 5, 0, Math.PI * 2); ctx.fill(); ctx.fillStyle = style.color; ctx.font = '11px sans-serif'; ctx.fillText(text, x + 7, y + 4); };
    stops.forEach((stop, i) => dot(stop.at, '#7c3aed', String(i + 1)));
    dot(start, '#2e9e5b', t('start')); dot(goal, '#d0352f', t('goal'));
  }, [map, path, start, goal, stops, radius, width, height, scale]);   // eslint-disable-line react-hooks/exhaustive-deps
  const pick = event => {
    const box = canvas.current.getBoundingClientRect(), x = (event.clientX - box.left) / box.width * width, y = (event.clientY - box.top) / box.height * height;
    onPick?.([Math.round((map.origin[0] + x / scale * map.cell) * 100) / 100, Math.round((map.origin[1] + (height - y) / scale * map.cell) * 100) / 100]);
  };
  return <canvas ref={canvas} className="robo-map" width={width} height={height} onClick={pick} role="img" aria-label={label} />;
}

const xyOf = texts => { const values = texts.map(numberOf); return values.every(value => value !== null) ? values : null; };

export function FloorMap({ ctx }) {
  const saved = ctx.station.navigation || {};
  const [cell, setCell] = useState(String(Math.round((saved.cell || 0.05) * 1000))), [low, setLow] = useState(String(Math.round((saved.band?.[0] ?? 0.05) * 1000))), [high, setHigh] = useState(String(Math.round((saved.band?.[1] ?? 1.8) * 1000))), [margin, setMargin] = useState(String(Math.round((saved.margin ?? 0.5) * 1000)));
  const run = useRun(ctx), values = [cell, low, high, margin].map(numberOf);
  const body = () => ({ cell: values[0] / 1000, band: [values[1] / 1000, values[2] / 1000], margin: values[3] / 1000 });
  const go = async () => { const out = await run.run('nav/map', { ...body(), fresh: true }, { slow: true }); if (out) ctx.draw({ map: { origin: out.origin, cell: out.cell, cells: out.cells, z: ctx.station.scene?.floor ?? 0 } }); };
  const keep = async () => { try { await ctx.save({ navigation: { ...saved, ...body() } }); } catch (failure) { run.setError(failure.message); } };
  const out = run.result, wrong = values.some(value => value === null || value < 0) || values[0] < 5 || values[1] >= values[2];
  return <>
    <Note>{t('The floor as a mobile robot sees it: a grid where a square is taken when any part of the model or the scene stands in it, between two heights above the floor.')}</Note>
    <NumberBox label={t('Square size')} unit="mm" value={cell} onChange={setCell} min="5" />
    <div className="robo-row"><NumberBox label={t('Count what stands from')} unit="mm" value={low} onChange={setLow} min="0" /><NumberBox label={t('up to')} unit="mm" value={high} onChange={setHigh} min="0" /></div>
    <NumberBox label={t('Free floor around the model')} unit="mm" value={margin} onChange={setMargin} min="0" />
    <Run label={t('Make the map')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={wrong} why={t('A square of 5 mm or more, and a lower height below the upper one.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <MapView map={out} label={t('Floor map: {share} of the floor is taken', { share: shareText(out.taken_share) })} />
      <Figures rows={[[t('Floor'), `${fixed(out.size[0], 2)} × ${fixed(out.size[1], 2)} m`], [t('Squares'), `${out.columns} × ${out.rows}`], [t('Taken'), shareText(out.taken_share)]]} />
      <div className="robo-links"><button type="button" onClick={keep}>{t('Keep these settings')}</button><button type="button" className="primary" onClick={() => ctx.open('route')}>{t('Plan a route')}</button></div>
    </>}
  </>;
}

export function Route({ ctx }) {
  const saved = ctx.station.navigation || {};
  const [map, setMap] = useState(null), [start, setStart] = useState(['', '']), [goal, setGoal] = useState(['', '']), [stops, setStops] = useState([]), [next, setNext] = useState('start');
  const [radius, setRadius] = useState(String(Math.round((saved.radius ?? 0.25) * 1000))), [keepOff, setKeepOff] = useState(String(Math.round((saved.keep_off ?? 0.3) * 1000))), [speed, setSpeed] = useState('0.8'), [back, setBack] = useState(false), [time, setTime] = useState(0);
  const maps = useRun(ctx), run = useRun(ctx);
  useEffect(() => { maps.run('nav/map', {}, { slow: true }).then(out => { if (out) { setMap(out); ctx.draw({ map: { origin: out.origin, cell: out.cell, cells: out.cells, z: ctx.station.scene?.floor ?? 0 } }); } }); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const from = xyOf(start), to = xyOf(goal), size = numberOf(radius), off = numberOf(keepOff), pace = numberOf(speed);
  const pick = at => {
    run.setResult(null);
    if (next === 'start') { setStart(at.map(String)); setNext('goal'); } else if (next === 'goal') { setGoal(at.map(String)); setNext('start'); } else { setStops([...stops, { name: freeName(`${t('stop')} ${stops.length + 1}`, stops.map(row => row.name)), at }]); }
  };
  const go = async () => {
    const tour = stops.length > 0;
    const out = await run.run('nav/route', { start: from, ...(tour ? { stops, back } : { goal: to }), radius: size / 1000, keep_off: off / 1000, speed: pace }, { slow: true });
    if (out?.found) { const z = (ctx.station.scene?.floor ?? 0) + 0.01; ctx.draw({ lines: [{ points: out.path.map(p => [p[0], p[1], z]), tone: 'route' }] }); setTime(0); }
  };
  const keep = async () => { try { await ctx.save({ navigation: { ...saved, radius: size / 1000, keep_off: off / 1000 } }); } catch (failure) { run.setError(failure.message); } };
  const out = run.result, drive = out?.drive;
  const at = useMemo(() => { if (!drive?.frames?.length) return null; const row = drive.frames.reduce((best, frame) => (frame[0] <= time ? frame : best), drive.frames[0]); return [row[1], row[2]]; }, [drive, time]);
  const wrong = !from ? t('Give the start: click the map or type it.') : (!stops.length && !to) ? t('Give the goal: click the map or type it.') : size === null || size <= 0 || off === null || off < 0 || pace === null || pace <= 0 ? t('Robot size and speed above 0.') : '';
  return <>
    <Note>{t('A way across the floor map for a round robot of a given size, keeping off walls where it can, then driven by a two-wheel robot to see how long it takes and how far it strays.')}</Note>
    {maps.busy && <div className="robo-reading" aria-live="polite"><progress /><small>{maps.stage || t('Making the floor map…')}</small></div>}
    <Note tone="bad">{maps.error}</Note>
    {map && <>
      <MapView map={map} path={out?.found ? out.path : null} start={at || from} goal={stops.length ? null : to} stops={stops} radius={size / 1000} onPick={pick} label={t('Floor map. Click to set the {what}.', { what: t(next) })} />
      <Pick label={t('A click on the map sets')} value={next} onChange={setNext} options={[{ id: 'start', label: t('the start') }, { id: 'goal', label: t('the goal') }, { id: 'stop', label: t('a stop on a round') }]} />
      <div className="robo-row"><Field label={t('Start')} unit="m"><span className="robo-pair"><input type="number" step="any" aria-label={t('Start X in metres')} value={start[0]} onChange={event => setStart([event.target.value, start[1]])} /><input type="number" step="any" aria-label={t('Start Y in metres')} value={start[1]} onChange={event => setStart([start[0], event.target.value])} /></span></Field>
        {!stops.length && <Field label={t('Goal')} unit="m"><span className="robo-pair"><input type="number" step="any" aria-label={t('Goal X in metres')} value={goal[0]} onChange={event => setGoal([event.target.value, goal[1]])} /><input type="number" step="any" aria-label={t('Goal Y in metres')} value={goal[1]} onChange={event => setGoal([goal[0], event.target.value])} /></span></Field>}</div>
      {stops.length > 0 && <><Table head={['#', t('Stop'), t('At (m)'), '']} rows={stops.map((row, i) => ({ key: i, cells: [String(i + 1), row.name, row.at.map(v => fixed(v, 2)).join(', '),
        <button type="button" className="robo-icon" onClick={() => setStops(stops.filter((_, n) => n !== i))} aria-label={t('Remove {name}', { name: row.name })} title={t('Remove {name}', { name: row.name })}><Trash2 size={13} /></button>] }))} />
        <Check label={t('Come back to the start')} checked={back} onChange={setBack} /></>}
      <div className="robo-row"><NumberBox label={t('Robot radius')} unit="mm" value={radius} onChange={setRadius} min="1" /><NumberBox label={t('Keep off walls by')} unit="mm" value={keepOff} onChange={setKeepOff} min="0" /><NumberBox label={t('Speed')} unit="m/s" value={speed} onChange={setSpeed} min="0.01" /></div>
      <Run label={stops.length ? t('Plan the round') : t('Plan the route')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={Boolean(wrong)} why={wrong} />
      <Note tone="bad">{run.error}</Note>
      {out && !out.found && <Note tone="bad">{out.why}</Note>}
      {out?.found && <>
        <Figures rows={[[t('Length'), `${fixed(out.length, 2)} m`], [t('Order'), out.order ? out.order.join(' → ') : ''], [t('Nearest wall'), out.nearest_wall === undefined ? '' : lengthText(out.nearest_wall)],
          [t('Drive time'), drive ? timeText(drive.duration) : ''], [t('Strays from the route by'), drive ? lengthText(drive.strayed) : ''], [t('Arrives'), drive ? (drive.arrived ? t('yes') : t('no')) : '', drive && !drive.arrived ? 'bad' : '']]} />
        {drive?.why && <Note tone="warn">{drive.why}</Note>}
        {drive && <label className="robo-field"><span>{t('Where the robot is at')} {timeText(time)}</span><input type="range" min="0" max={drive.duration} step="0.05" value={time} onChange={event => setTime(Number(event.target.value))} /></label>}
        <div className="robo-links"><button type="button" onClick={keep}>{t('Keep the robot size')}</button><button type="button" onClick={() => ctx.open('navexport', JSON.stringify(out.path))}>{t('Nav2 files')}</button></div>
      </>}
    </>}
  </>;
}

export function NavExport({ ctx }) {
  const run = useRun(ctx);
  const route = useMemo(() => { try { const path = JSON.parse(ctx.option || 'null'); return Array.isArray(path) ? path : null; } catch { return null; } }, [ctx.option]);
  const write = async () => { const out = await run.run('nav/export', route ? { route } : {}, { slow: true }); if (out?.file) saveFile(out.file); };
  const out = run.result;
  return <>
    <Note>{t('The floor map as the files ROS 2 Nav2 loads (a picture and its settings), with the route as a list of poses when one was planned.')}</Note>
    <Figures rows={[[t('Floor route'), route ? t('{n} points, from the Floor route page', { n: route.length }) : t('none: the map only')]]} />
    <Run label={t('Write and download')} busy={run.busy} stage={run.stage} onRun={write} onStop={run.stop} />
    <Note tone="bad">{run.error}</Note>
    {out && <><Figures rows={[[t('File'), `${out.file.name} (${sizeText(out.file.bytes)})`], [t('Squares'), `${out.columns} × ${out.rows}`]]} />
      <p className="robo-mono">{out.listing.join('\n')}</p></>}
  </>;
}

// ---------------------------------------------------------------- control
export function Holding({ ctx }) {
  const [payload, setPayload] = useState(''), [worst, setWorst] = useState(ctx.option === 'worst');
  const run = useRun(ctx), mass = payload === '' ? undefined : numberOf(payload);
  useEffect(() => { setWorst(ctx.option === 'worst'); run.setResult(null); }, [ctx.option]);   // eslint-disable-line react-hooks/exhaustive-deps
  const go = () => run.run('control/holding', worst ? { worst: true, payload: mass } : { values: ctx.current(), payload: mass }, { slow: worst });
  const show = async joint => { const row = run.result.joints.find(item => item.joint === joint); if (row?.pose) { try { await ctx.pose(row.pose); } catch (failure) { run.setError(failure.message); } } };
  const out = run.result;
  return <>
    <Note>{worst ? t('The largest load each joint must hold against gravity over many poses inside the stops: the figure to size a drive or a brake by.') : t('What each joint must hold against gravity in the pose the robot stands in now.')}</Note>
    <Check label={t('Search for the worst pose of each joint')} checked={worst} onChange={value => { setWorst(value); run.setResult(null); }} />
    <NumberBox label={t('Payload')} unit="kg" value={payload} onChange={setPayload} min="0" hint={t('Empty: the payload saved with the tool point.')} />
    <Run label={worst ? t('Find the worst loads') : t('Work out the loads')} busy={run.busy} stage={run.stage} onRun={go} onStop={worst ? run.stop : undefined} disabled={mass === null || mass < 0} why={t('The payload is a mass in kg, 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      {out.over?.length > 0 && <Note tone="bad">{t('Over its load limit: {joints}', { joints: out.over.join(', ') })}</Note>}
      <Table head={[t('Joint'), t('Holding load'), t('Limit'), t('Share of limit')]} onPick={worst ? show : undefined} rows={out.joints.map(row => ({ key: row.joint, tone: row.limit && Math.abs(row.load) > row.limit ? 'bad' : '',
        cells: [row.joint, `${fixed(row.load, 1)} ${row.unit}`, row.limit ? fixed(row.limit, 1) : t('none set'), row.limit ? shareText(Math.abs(row.load) / row.limit) : ''] }))} />
      <small>{out.note}{worst ? ` ${t('Click a joint to see its worst pose.')}` : ''}</small>
      {!out.joints.some(row => row.limit) && <div className="robo-links"><button type="button" onClick={() => ctx.open('limits')}>{t('Set load limits')}</button></div>}
    </>}
  </>;
}

export function Track({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name);
  const [program, setProgram] = useState(programs.includes(ctx.option) ? ctx.option : programs[0] || ''), [bandwidth, setBandwidth] = useState('5'), [payload, setPayload] = useState(''), [known, setKnown] = useState('');
  const run = useRun(ctx), stiff = numberOf(bandwidth), real = payload === '' ? undefined : numberOf(payload), model = known === '' ? undefined : numberOf(known);
  const go = () => run.run('control/track', { program, bandwidth: stiff, payload: real, model_payload: model }, { slow: true });
  const out = run.result;
  return <>
    <Note>{t('The program driven by joint controllers in a physics run: how closely the joints follow, the load each drive gives, and whether any drive runs out of load.')}</Note>
    <Pick label={t('Program')} value={program} onChange={setProgram} options={programs} empty={t('No program yet')} />
    <NumberBox label={t('Controller stiffness')} unit="Hz" value={bandwidth} onChange={setBandwidth} min="0.5" max="50" hint={t('How quickly a joint pulls back to its path: 3 to 10 Hz for an arm.')} />
    <div className="robo-row"><NumberBox label={t('Payload carried')} unit="kg" value={payload} onChange={setPayload} min="0" /><NumberBox label={t('Payload the controller expects')} unit="kg" value={known} onChange={setKnown} min="0" /></div>
    <small>{t('Empty: the payload saved with the tool point. A controller that expects the wrong payload follows worse: try it.')}</small>
    <Run label={t('Run with controllers')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!program || stiff === null || stiff < 0.5 || stiff > 50 || real === null || model === null} why={!program ? t('Make a program first (Program).') : t('A stiffness from 0.5 to 50 Hz, and payloads of 0 or more.')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      {out.at_limit?.length > 0 && <Note tone="bad">{t('Ran out of load: {joints}. The drive cannot follow the program at this speed or payload.', { joints: out.at_limit.join(', ') })}</Note>}
      {out.hits?.length > 0 && <Note tone="warn">{t('{a} ran into {b} at {time}: the errors after that come from the contact, not the controller.', { a: out.hits[0].a, b: out.hits[0].b, time: timeText(out.hits[0].at) })}</Note>}
      <Player frames={out.frames} duration={out.duration} onFrame={index => { const row = out.frames[index]; if (row) showPose(out.bodies, row[2]); }} />
      <Figures rows={[[t('Tool point strays by at most'), lengthText(out.tool_error)], [t('Energy'), `${fixed(out.energy_j, 0)} J`]]} />
      <Table head={[t('Joint'), t('Largest error'), t('Usual error'), t('Peak load'), t('Limit')]} rows={out.joints.map(row => ({ key: row.joint, tone: row.at_limit ? 'bad' : '',
        cells: [row.joint, `${fixed(row.max_error, 3)} ${row.unit === 'deg' ? '°' : row.unit}`, fixed(row.rms_error, 3), `${fixed(row.peak_load, 1)} ${row.load_unit}`, row.limit ? fixed(row.limit, 1) : t('none set')] }))} />
      <small>{out.note}</small>
    </>}
  </>;
}

// ---------------------------------------------------------------- sensing
const SENSOR_KINDS = () => [{ id: 'lidar', label: t('Laser scanner (lidar)') }, { id: 'camera', label: t('Depth camera') }, { id: 'imu', label: t('Inertial unit') }];
const sensorDraft = (kind, taken) => ({ name: freeName(t(kind === 'lidar' ? 'scanner' : kind === 'camera' ? 'camera' : 'inertial unit'), taken), kind, at: ['600', '0', '300'], rpy: ['0', '0', '0'], on: '',
  fov: '360', rays: '360', rings: '1', range: '12', vfov: '58', width: '160', height: '120' });

export function Sensors({ ctx }) {
  const sensors = ctx.station.sensors || [], bodies = ctx.robot.bodies.map(row => row.name);
  const [draft, setDraft] = useState(null), [error, setError] = useState('');
  const edit = row => setDraft({ ...sensorDraft(row.kind, []), name: row.name, kind: row.kind, at: pointTexts(row.at), rpy: row.rpy.map(String), on: row.on || '',
    ...(row.kind === 'lidar' ? { fov: String(row.fov), rays: String(row.rays), rings: String(row.rings), range: String(row.range) } : row.kind === 'camera' ? { vfov: String(row.vfov), width: String(row.width), height: String(row.height), range: String(row.range) } : {}) });
  const save = async () => {
    setError('');
    const at = pointOf(draft.at), rpy = draft.rpy.map(numberOf);
    if (!draft.name.trim() || !at || rpy.some(value => value === null)) { setError(t('A sensor needs a name, a place and a turn.')); return; }
    const own = draft.kind === 'lidar' ? { fov: numberOf(draft.fov), rays: numberOf(draft.rays), rings: numberOf(draft.rings), range: numberOf(draft.range) } : draft.kind === 'camera' ? { vfov: numberOf(draft.vfov), width: numberOf(draft.width), height: numberOf(draft.height), range: numberOf(draft.range) } : {};
    if (Object.values(own).some(value => value === null)) { setError(t('Every box of the sensor needs a number.')); return; }
    try { await ctx.save({ set: { sensors: { name: draft.name.trim(), kind: draft.kind, at, rpy, on: draft.on, ...own } } }); setDraft(null); } catch (failure) { setError(failure.message); }
  };
  const remove = async name => { setError(''); try { await ctx.save({ remove: { sensors: name } }); } catch (failure) { setError(failure.message); } };
  const set = (field, value) => setDraft({ ...draft, [field]: value });
  const page = { lidar: 'lidar', camera: 'depth', imu: 'imu' };
  return <>
    <Note>{t('The sensors of the cell or of the robot. Each has a place and a turn; one fixed to a moving part goes with it. Click a sensor to see what it would measure.')}</Note>
    <Table head={[t('Sensor'), t('Kind'), t('On'), '']} onPick={name => { const row = sensors.find(item => item.name === name); ctx.open(page[row.kind], name); }} empty={t('No sensor yet. Add a scanner, a depth camera or an inertial unit below.')}
      rows={sensors.map(row => ({ key: row.name, cells: [row.name, SENSOR_KINDS().find(kind => kind.id === row.kind)?.label, row.on || t('the cell'),
        <span className="robo-step-tools"><button type="button" onClick={event => { event.stopPropagation(); edit(row); }}>{t('Change')}</button>
          <button type="button" className="robo-icon" onClick={event => { event.stopPropagation(); remove(row.name); }} aria-label={t('Remove {name}', { name: row.name })} title={t('Remove {name}', { name: row.name })}><Trash2 size={13} /></button></span>] }))} />
    {!draft && <div className="robo-links">{SENSOR_KINDS().map(kind => <button key={kind.id} type="button" onClick={() => setDraft(sensorDraft(kind.id, sensors.map(row => row.name)))}><Plus size={12} /> {kind.label}</button>)}</div>}
    {draft && <fieldset className="robo-group"><legend>{SENSOR_KINDS().find(kind => kind.id === draft.kind)?.label}</legend>
      <Field label={t('Name')}><input type="text" className="wide" maxLength="60" value={draft.name} onChange={event => set('name', event.target.value)} /></Field>
      <Pick label={t('Fixed to')} value={draft.on} onChange={value => set('on', value)} options={[{ id: '', label: t('the cell (it does not move)') }, ...bodies.map(name => ({ id: name, label: name }))]} />
      <Vec3 label={draft.on ? t('Place on that part') : t('Place')} value={draft.at} onChange={value => set('at', value)} />
      <Vec3 label={t('Turn')} unit="°" value={draft.rpy} names={[t('Roll'), t('Pitch'), t('Yaw')]} onChange={value => set('rpy', value)} />
      <small>{draft.kind === 'camera' ? t('With no turn the camera looks along +X with Z up. Pitch 90 points it straight down, yaw turns it about the upright.')
        : draft.kind === 'lidar' ? t('With no turn the rings lie level and the middle ray points along +X. Yaw turns the scanner about the upright.')
        : t('With no turn its X, Y and Z are those of the cell, or of the part it is fixed to.')}</small>
      {draft.kind === 'lidar' && <><div className="robo-row"><NumberBox label={t('Sweep')} unit="°" value={draft.fov} onChange={value => set('fov', value)} min="1" max="360" /><NumberBox label={t('Rays in a ring')} value={draft.rays} onChange={value => set('rays', value)} min="2" max="3600" /></div>
        <div className="robo-row"><NumberBox label={t('Rings')} value={draft.rings} onChange={value => set('rings', value)} min="1" max="128" /><NumberBox label={t('Range')} unit="m" value={draft.range} onChange={value => set('range', value)} min="0.1" /></div></>}
      {draft.kind === 'camera' && <><div className="robo-row"><NumberBox label={t('View, top to bottom')} unit="°" value={draft.vfov} onChange={value => set('vfov', value)} min="1" max="170" /><NumberBox label={t('Range')} unit="m" value={draft.range} onChange={value => set('range', value)} min="0.1" /></div>
        <div className="robo-row"><NumberBox label={t('Picture width')} unit="px" value={draft.width} onChange={value => set('width', value)} min="4" max="640" /><NumberBox label={t('Picture height')} unit="px" value={draft.height} onChange={value => set('height', value)} min="4" max="480" /></div></>}
      <div className="robo-links"><button type="button" className="primary" onClick={save}>{t('Save sensor')}</button><button type="button" onClick={() => setDraft(null)}>{t('Cancel')}</button></div>
    </fieldset>}
    <Note tone="bad">{error}</Note>
  </>;
}

function useSensor(ctx, kind) {
  const names = (ctx.station.sensors || []).filter(row => row.kind === kind).map(row => row.name);
  const [sensor, setSensor] = useState(names.includes(ctx.option) ? ctx.option : names[0] || '');
  useEffect(() => { if (names.includes(ctx.option)) setSensor(ctx.option); }, [ctx.option]);   // eslint-disable-line react-hooks/exhaustive-deps
  return { names, sensor, setSensor };
}
const NoSensor = ({ ctx, what }) => <><Note>{what}</Note><div className="robo-links"><button type="button" className="primary" onClick={() => ctx.open('sensors')}>{t('Sensors')}</button></div></>;

export function Lidar({ ctx }) {
  const { names, sensor, setSensor } = useSensor(ctx, 'lidar'), run = useRun(ctx);
  const go = async () => {
    const out = await run.run('sense/lidar', { sensor, values: ctx.current() });
    if (out) ctx.draw({ cloud: { points: out.points.map(p => [...p, 1]), low: 0, high: 1 }, lines: out.points.filter((_, i) => i % Math.max(1, Math.ceil(out.points.length / 120)) === 0).map(p => ({ points: [out.origin, p], tone: 'ray' })) });
  };
  useEffect(() => { if (sensor) go(); }, [sensor]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!names.length) return <NoSensor ctx={ctx} what={t('No laser scanner yet. Add one on Sensors, then come back to see what it measures.')} />;
  const out = run.result, ring = out?.ranges?.[0] || [];
  return <>
    <Pick label={t('Scanner')} value={sensor} onChange={setSensor} options={names} />
    <Run label={t('Scan again')} busy={run.busy} onRun={go} quiet />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Figures rows={[[t('Rays that hit something'), `${out.hits} ${t('of')} ${out.of}`], [t('Nearest'), lengthText(out.nearest)], [t('Farthest'), lengthText(out.farthest)],
        [t('Hit'), Object.entries(out.hit || {}).map(([thing, count]) => `${thing} (${count})`).join(', ')]]} />
      <Plot unit="m" xUnit="°" series={[{ name: t('range'), rows: ring.map((value, i) => [out.angle_min_deg + i * out.angle_step_deg, value ?? 0]) }]} />
      <small>{t('The first ring: distance against angle. Rays that hit nothing read 0. The scan is taken with the robot in the pose it stands in now.')}</small>
    </>}
  </>;
}

export function Depth({ ctx }) {
  const { names, sensor, setSensor } = useSensor(ctx, 'camera'), run = useRun(ctx), canvas = useRef(null);
  const go = () => run.run('sense/depth', { sensor, values: ctx.current() });
  useEffect(() => { if (sensor) go(); }, [sensor]);   // eslint-disable-line react-hooks/exhaustive-deps
  const out = run.result;
  useEffect(() => {
    if (!out || !canvas.current) return;
    const { width, height } = out.intrinsics, picture = canvas.current.getContext('2d'), image = picture.createImageData(width, height);
    const all = out.depth.flat().filter(value => value !== null), near = Math.min(...all), far = Math.max(...all);
    out.depth.forEach((row, r) => row.forEach((value, c) => { const i = (r * width + c) * 4, k = value === null ? 0 : 255 - Math.round((value - near) / ((far - near) || 1) * 215); image.data[i] = image.data[i + 1] = image.data[i + 2] = k; image.data[i + 3] = 255; }));
    picture.putImageData(image, 0, 0);
  }, [out]);
  if (!names.length) return <NoSensor ctx={ctx} what={t('No depth camera yet. Add one on Sensors, then come back to see its picture.')} />;
  return <>
    <Pick label={t('Camera')} value={sensor} onChange={setSensor} options={names} />
    <Run label={t('Take the picture again')} busy={run.busy} onRun={go} quiet />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <canvas ref={canvas} className="robo-depth" width={out.intrinsics.width} height={out.intrinsics.height} role="img" aria-label={t('Depth picture: near is light, far is dark, nothing is black')} />
      <Figures rows={[[t('Picture'), `${out.intrinsics.width} × ${out.intrinsics.height} px`], [t('View'), `${fixed(out.intrinsics.hfov, 1)} × ${fixed(out.intrinsics.vfov, 1)} °`], [t('Focal length'), `${fixed(out.intrinsics.fx, 1)} px`], [t('Sees something in'), shareText(out.covered)]]} />
      <Table head={[t('Sees'), t('Pixels'), t('Nearest')]} rows={out.seen.map(row => ({ key: row.thing, cells: [row.thing, String(row.pixels), lengthText(row.nearest)] }))} empty={t('Nothing is in view.')} />
      <div className="robo-links"><button type="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-camera-command', { detail: { command: 'open' } }))}>{t('Camera page with colour and detections')}</button></div>
    </>}
  </>;
}

export function Imu({ ctx }) {
  const programs = (ctx.station.programs || []).map(row => row.name), bodies = ctx.robot.bodies.filter(row => !row.fixed).map(row => row.name);
  const [program, setProgram] = useState(programs[0] || ''), [body, setBody] = useState(bodies[bodies.length - 1] || '');
  const run = useRun(ctx);
  const go = () => run.run('sense/imu', { program, body }, { slow: true });
  const out = run.result;
  const series = (rows, names) => names.map((name, n) => ({ name, rows: out.times.map((time, i) => [time, rows[i][n]]) }));
  return <>
    <Note>{t('What an inertial unit fixed to a part would read while a program runs: the push it feels (gravity included) and how fast it turns.')}</Note>
    <Pick label={t('Program')} value={program} onChange={setProgram} options={programs} empty={t('No program yet')} />
    <Pick label={t('Fixed to')} value={body} onChange={setBody} options={bodies} />
    <Run label={t('Read the inertial unit')} busy={run.busy} stage={run.stage} onRun={go} onStop={run.stop} disabled={!program} why={t('Make a program first (Program).')} />
    <Note tone="bad">{run.error}</Note>
    {out && <>
      <Figures rows={[[t('Largest reading'), `${fixed(out.peak_g * 9.80665, 2)} m/s² (${fixed(out.peak_g, 2)} g)`], [t('Of that, the part speeding up'), `${fixed(out.peak_accel, 2)} m/s²`],
        [t('Fastest turn'), `${fixed(out.peak_rate, 1)} °/s`], [t('Top speed of the part'), `${fixed(out.peak_speed, 2)} m/s`]]} />
      <small>{t('The reading has gravity in it: a unit at rest reads 1 g, straight up.')}</small>
      <Plot unit="m/s²" series={series(out.accel, ['X', 'Y', 'Z'])} />
      <Plot unit="°/s" series={series(out.gyro, ['X', 'Y', 'Z'])} />
    </>}
  </>;
}

export function HandEye({ ctx }) {
  const [camera, setCamera] = useState('on tool'), [text, setText] = useState(''), [error, setError] = useState('');
  const run = useRun(ctx), [truth, setTruth] = useState(null);
  // The example is made by the server so that its samples agree: a camera at a known pose, whose place the calculation should give back.
  const example = async () => {
    setError('');
    try { const made = await call('sense/hand_eye_example', { camera }); setText(JSON.stringify(made.samples, null, 1)); setTruth(made.truth); run.setResult(null); } catch (failure) { setError(failure.message); }
  };
  const go = () => {
    setError('');
    let samples;
    try { samples = JSON.parse(text); } catch { setError(t('The samples are not valid JSON: a list of { "tool": { "position", "rpy" }, "marker": { "position", "rpy" } }.')); return; }
    run.run('sense/hand_eye', { samples, camera });
  };
  const out = run.result;
  return <>
    <Note>{t('Where a camera sits, worked out from pairs of robot poses and marker sightings: move the robot to a few different poses, and at each write down the tool pose and where the camera sees a marker.')}</Note>
    <Pick label={t('The camera is')} value={camera} onChange={value => { setCamera(value); setTruth(null); }} options={[{ id: 'on tool', label: t('on the tool (the marker stays in the cell)') }, { id: 'fixed', label: t('fixed in the cell (the tool carries the marker)') }]} />
    <Field label={t('Samples (JSON, metres and degrees)')} hint={t('Three or more, with the tool turned about two or more directions between them.')}>
      <textarea className="robo-text" rows={7} spellCheck={false} value={text} onChange={event => { setText(event.target.value); setTruth(null); }} placeholder='[{ "tool": { "position": [x, y, z], "rpy": [r, p, y] }, "marker": { ... } }, ...]' /></Field>
    <div className="robo-links"><button type="button" onClick={example}>{t('Fill in an example')}</button></div>
    {truth && <Note>{t('Made-up samples that agree with each other. The camera they were made with is at {place} mm, turned {turn} °: the answer should say the same.', { place: truth.position.map(v => fixed(mm(v), 1)).join(', '), turn: truth.rpy.map(v => fixed(v, 1)).join(', ') })}</Note>}
    <Run label={t('Work out the camera pose')} busy={run.busy} onRun={go} disabled={!text.trim()} why={t('Paste the samples first.')} />
    <Note tone="bad">{error || run.error}</Note>
    {out && <>
      <Figures rows={[[t('Camera place in {frame}', { frame: t(out.frame) }), `${out.position.map(v => fixed(mm(v), 1)).join(', ')} mm`], [t('Camera turn'), `${out.rpy.map(v => fixed(v, 2)).join(', ')} °`],
        [t('Samples used'), String(out.samples)], [t('Fit: place'), lengthText(out.position_error), out.position_error > 0.005 ? 'warn' : ''], [t('Fit: turn'), `${fixed(out.turn_error_deg, 2)} °`, out.turn_error_deg > 1 ? 'warn' : '']]} />
      {(out.position_error > 0.005 || out.turn_error_deg > 1) && <Note tone="warn">{t('The samples do not agree well: check the marker readings, or add poses with more different turns.')}</Note>}
    </>}
  </>;
}

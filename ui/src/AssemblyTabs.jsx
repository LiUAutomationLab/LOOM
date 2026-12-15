import React, { useEffect, useState } from 'react';
import JointTimeline from './JointTimeline.jsx';   // AS-027 round 3: several joints on one timeline
import { timelineTracks } from './jointTimeline.js';
import { Check, Crosshair, Hand, Play, Save, Undo2, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { reachTarget, scrubFrame, tracePath } from './motionViewport.js';
import { saveStudyGif, studyFrameAt } from './motionStudyExport.js';
import FilmButton from './FilmButton.jsx';

function StudyPlot({ study, name }) {
  const values = study.frames.map(frame => frame.value);
  const min = Math.min(...values), max = Math.max(...values);
  const points = values.map((v, i) => [60 + 325 * i / (values.length - 1), 110 - 87 * (v - min) / (max - min || 1)]);
  const save = format => {
    const uri = format === 'svg' ? document.getElementById('study-plot').outerHTML : format === 'json' ? JSON.stringify(study, null, 2) :
      ['step,joint,value,unit,builds,gap_m,overlaps', ...study.frames.map((f, i) => [i + 1, study.parameter, f.value, study.unit, f.ok, f.gap, (f.contacts || []).filter(c => c.state === 'overlap').length].join(','))].join('\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([uri], { type: { svg: 'image/svg+xml', json: 'application/json', csv: 'text/csv' }[format] }));
    link.download = (name.trim() || study.parameter) + '.' + format;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  };
  return <><svg id="study-plot" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 410 145" width="410" role="img" aria-label={`${study.parameter} by study step`}>
    <rect width="410" height="145" fill="white" /><g fill="#27313b" fontSize="11">
      <text x="8" y="14">{study.parameter} ({study.unit})</text><text x="6" y="29">{max}</text><text x="6" y="110">{min}</text>
      <text x="58" y="127">1</text><text x="375" y="127">{values.length}</text><text x="190" y="138">Step</text></g>
    <path d="M60 23 V110 H385" fill="none" stroke="#747e86" />
    <polyline points={points.map(p => p.join(',')).join(' ')} fill="none" stroke="#007763" strokeWidth="2" /></svg>
    <div className="row-actions">{['svg', 'csv', 'json'].map(format => <button key={format} className="button" onClick={() => save(format)}>Export {format === 'svg' ? 'plot' : format.toUpperCase()}</button>)}</div></>;
}

// Assemble > Position, Motion and Contact, as tabs of the Parameters dialog. Everything goes through the studio commands of
// mtstudio/motion/assembly_study.py: positions are JointPosition modules in the file, Reach point and Keep as curve edit the draft
// (one undo step each), the study, the trace and the contact check only read. What they find is also shown in the 3D view (ui/src/motionViewport.js):
// contact markers, a slider that steps the parts through the study's frames, the traced path, the reach target (typed or picked in the view), and
// Drag parts, where dragging a jointed part turns or slides its joint and writes the value it ends on.
export const ASSEMBLY_TABS = [['positions', 'Positions'], ['reach', 'Reach point'], ['study', 'Motion study'], ['trace', 'Motion trace'], ['contact', 'Contact'], ['drag', 'Drag parts']];

// Why a study frame did not build, as a status (audit AS-028): an enabled contact set stopping the parts is not a failure, nor is a joint stop.
export const stopWords = stop => stop === 'contact' ? 'stopped by contact' : stop === 'limit' ? 'at a joint limit' : 'the model stops';
const mm = metres => `${Number((metres * 1000).toPrecision(6))} mm`;
const point = p => p ? `(${p.map(v => Number((v * 1000).toPrecision(6))).join(', ')}) mm` : '';

function useJoints(tools, refresh) {
  const [listed, setListed] = useState({ positions: [], joints: [], placements: [] });
  useEffect(() => {
    let live = true;
    tools.run('position.list', {}).then(result => { if (live && result) setListed({ positions: result.positions || [], joints: result.joints || [], placements: result.placements || [] }); }).catch(() => {});
    return () => { live = false; };
  }, [tools, refresh]);
  return listed;
}

function Range({ joints, form, setForm }) {
  return <>
    <label>Joint<select aria-label="Joint parameter" value={form.parameter} onChange={event => setForm({ ...form, parameter: event.target.value })}>
      {joints.map(row => <option key={row.name} value={row.name}>{row.name} ({row.default})</option>)}</select></label>
    <label>From<input aria-label="From" type="number" step="any" value={form.from} onChange={event => setForm({ ...form, from: event.target.value })} /></label>
    <label>To<input aria-label="To" type="number" step="any" value={form.to} onChange={event => setForm({ ...form, to: event.target.value })} /></label>
    <label>Steps<input aria-label="Steps" type="number" min="2" max="61" value={form.steps} onChange={event => setForm({ ...form, steps: event.target.value })} /></label>
  </>;
}

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const overlay = detail => fire('mt-motion-overlay', detail);
const pose = poses => fire('mt-body-pose', { poses });
const millimetres = value => (value === '' || value === undefined || !Number.isFinite(Number(value)) ? null : Number(value) / 1000);

// Reach point and Motion trace follow a point picked on a part (AS-026): { mesh, at } rides on that part as the joints move it; a name is a point output.
export const pickedPoint = detail => detail?.objectId && Array.isArray(detail.point) && detail.point.length === 3 && detail.point.every(Number.isFinite)
  ? { mesh: String(detail.objectId), at: detail.point } : null;
export const pointParam = value => (value && typeof value === 'object' ? value : String(value ?? '').trim());

function PointField({ label, value, picking, busy, onPick, onChange }) {
  const picked = value && typeof value === 'object';
  return <label className="point-field"><span>{label}</span>{picked
    ? <span className="dialog-hint">picked on the part at {point(value.at)} <button type="button" className="button" onClick={() => onChange('')}>Clear</button></span>
    : <input aria-label={`${label} (a point output)`} value={value} placeholder="pick it, or a point output" onChange={event => onChange(event.target.value)} />}
    <button type="button" className={picking ? 'button active' : 'button'} aria-pressed={picking} disabled={busy} title="Click the point on the moving part in the 3D view: it moves with that part" onClick={onPick}><Crosshair size={14} />{picking ? 'Click the part…' : 'Pick on part'}</button></label>;
}

const rangeParams = form => ({ parameter: form.parameter, from: Number(form.from), to: Number(form.to), steps: Number(form.steps) });

export default function AssemblyTab({ tab, tools, parameters, busy, guarded, onNeedsView }) {
  const { positions, joints, placements } = useJoints(tools, parameters);
  const first = joints[0];
  const [name, setName] = useState('Home');
  const [range, setRange] = useState({ parameter: '', from: '', to: '', steps: '13' });
  const [checkContacts, setCheckContacts] = useState(true);   // on by default: pairs that keep their relative place are measured once per study, so the check costs a fraction of the rebuilds
  const [reach, setReach] = useState({ point: 'tip', x: '', y: '', z: '', target: '' });
  const [tracePoint, setTracePoint] = useState('tip');
  const [result, setResult] = useState(null);
  const [sets, setSets] = useState([]);
  useEffect(() => { if (first && !range.parameter) setRange(previous => ({ ...previous, parameter: first.name, from: String(first.value ?? 0), to: String((first.value ?? 0) + (first.unit === 'deg' ? 90 : 50)) })); }, [first, range.parameter]);
  const [frameIndex, setFrameIndex] = useState(0);
  const [studyName, setStudyName] = useState('Motion study'), [keys, setKeys] = useState([]);
  const [tracks, setTracks] = useState([]);   // AS-027 round 3: the timeline's tracks [{parameter, text}]
  const [picking, setPicking] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [handles, setHandles] = useState([]);
  const [motionAxis, setMotionAxis] = useState('free'), [lockedJoints, setLockedJoints] = useState([]);
  const allowed = joints.filter(row => !lockedJoints.includes(row.name));
  const eligible = handles.filter(handle => !lockedJoints.includes(handle.parameter) &&
    (motionAxis === 'free' || Math.abs(handle.axis?.['xyz'.indexOf(motionAxis)] || 0) > 0.99999));
  const [live, setLive] = useState(null);
  useEffect(() => { onNeedsView?.(Boolean(dragging || picking)); return () => onNeedsView?.(false); }, [dragging, picking]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setResult(null); setFrameIndex(0); setPicking(false); setDragging(false); setLive(null); }, [tab]);
  useEffect(() => () => { overlay(null); pose(null); fire('mt-joint-drag', null); }, []);   // the dialog closed: the view shows the model again
  useEffect(() => {   // what the open tab's result looks like in the 3D view
    if (tab === 'study' && result?.frames) {
      const shown = scrubFrame(result, frameIndex);
      pose(shown?.poses || null); overlay({ contacts: shown?.frame.contacts || null, trace: null, target: null });
      return;
    }
    if (tab !== 'drag') pose(null);
    if (tab === 'contact' && result?.contacts) overlay({ contacts: result.contacts, trace: null, target: null });
    else if (tab === 'trace' && result?.path) overlay({ contacts: null, trace: tracePath(result), target: null });
    else if (tab === 'reach') {
      const target = [reach.x, reach.y, reach.z].map(millimetres);
      overlay({ contacts: null, trace: null, target: !reach.target.trim() && target.every(v => v !== null) ? target : null });
    } else overlay(null);
  }, [tab, result, frameIndex, reach.x, reach.y, reach.z, reach.target]);
  useEffect(() => {   // Pick in view: the next point clicked in the 3D view is the reach target ('target'), or the point that moves ('reach', 'trace': AS-026)
    if (!picking) return undefined;
    const picked = event => {
      if (picking === 'target') { const target = reachTarget(event.detail); if (target) setReach(previous => ({ ...previous, ...target, target: '' })); }
      else { const spec = pickedPoint(event.detail); if (spec) (picking === 'trace' ? setTracePoint : point => setReach(previous => ({ ...previous, point })))(spec); }
      setPicking(false);
    };
    window.addEventListener('mt-point-picked', picked);
    fire('mt-pick-points', { active: true });
    return () => { window.removeEventListener('mt-point-picked', picked); fire('mt-pick-points', { active: false, close: true }); };
  }, [picking]);
  useEffect(() => {   // Drag parts: the joint handles of the model as it is now (fetched again after every change)
    if (!dragging) { fire('mt-joint-drag', null); setHandles([]); return undefined; }
    let alive = true;
    tools.run('motion.handles', {}).then(found => { if (alive) setHandles(found?.handles || []); }).catch(() => {});
    return () => { alive = false; };
  }, [dragging, tools, parameters]);
  useEffect(() => {
    if (dragging) fire('mt-joint-drag', { handles: eligible });
    setLive(null);
  }, [dragging, handles, lockedJoints, motionAxis]);
  useEffect(() => {
    if (!dragging) return undefined;
    const moving = event => setLive(event.detail);
    const dropped = event => {
      const { parameter, text } = event.detail || {};
      setLive(event.detail);
      guarded(async () => { try { await tools.run('parameter.edit', { name: parameter, default: text }); } finally { pose(null); } });
    };
    window.addEventListener('mt-joint-dragging', moving); window.addEventListener('mt-joint-dragged', dropped);
    return () => { window.removeEventListener('mt-joint-dragging', moving); window.removeEventListener('mt-joint-dragged', dropped); };
  }, [dragging, tools, guarded]);
  useEffect(() => {
    if (tab !== 'contact') return undefined;
    let live = true;
    tools.run('contact.list', {}).then(found => { if (live && found) setSets(found.contact_sets || []); }).catch(() => {});
    return () => { live = false; };
  }, [tab, tools, parameters]);
  const noJoints = !joints.length && <p className="dialog-hint">No joint parameters yet. <InfoTip about="joint parameters">Bind a joint&apos;s angle or offset to a parameter, and it appears here.</InfoTip></p>;
  const motionOptions = <fieldset><legend>Allowed motion</legend>
    <label>Axis lock <select value={motionAxis} onChange={event => setMotionAxis(event.target.value)}>
      <option value="free">Free</option>{['x', 'y', 'z'].map(axis => <option key={axis} value={axis}>{axis.toUpperCase()}</option>)}</select></label>
    {joints.map(row => <label key={row.name}><input type="checkbox" aria-label={`Allow ${row.name}`} checked={!lockedJoints.includes(row.name)}
      onChange={event => setLockedJoints(event.target.checked ? lockedJoints.filter(name => name !== row.name) : [...lockedJoints, row.name])} />{row.name}</label>)}
  </fieldset>;

  if (tab === 'positions') return <>
    {!placements.length && noJoints}
    <form className="parameter-add" onSubmit={event => { event.preventDefault(); guarded(() => tools.run('position.capture', { name: name.trim() })); }}>
      <input aria-label="Position name" placeholder="Capture position as…" value={name} maxLength={40} onChange={event => setName(event.target.value)} />
      <button className="button primary" disabled={busy || !name.trim() || !(joints.length || placements.length)}><Save size={14} />Capture position</button>
    </form>
    {positions.length ? <table className="parameter-table"><thead><tr><th>Position</th><th>Reverting changes</th><th /></tr></thead><tbody>{positions.map(row => <tr key={row.module}>
      <td>{row.name}</td><td className="used-by">{row.missing?.length ? `Missing: ${row.missing.join(', ')}` :
        [...Object.entries(row.changes).map(([key, value]) => `${key} → ${value}`), ...Object.keys(row.moves || {})].join(', ') || <em>same as now</em>}</td>
      <td className="row-actions"><button type="button" className="button" disabled={busy || Boolean(row.missing?.length) || !(Object.keys(row.changes).length || Object.keys(row.moves || {}).length)} onClick={() => guarded(() => tools.run('position.revert', { name: row.name }))}><Undo2 size={13} />Revert</button></td></tr>)}</tbody></table>
      : <p className="dialog-hint">No positions captured yet.</p>}
  </>;

  if (tab === 'reach') return <>
    <p className="dialog-hint">Moves a point to a target. <InfoTip about="Reach">Drives the joints so a point on a moving part (pick it on the part, or name a point output of the model) reaches a target, within the joints&apos; stops, and writes the values it finds.</InfoTip></p>
    {noJoints}
    <form className="sweep-form" onSubmit={event => { event.preventDefault(); guarded(async () => {
      const target = reach.target.trim() ? { targetPoint: reach.target.trim() } : { target: [reach.x, reach.y, reach.z].map(value => Number(value) / 1000) };
      setResult(await tools.run('motion.reach', { point: pointParam(reach.point), axis: motionAxis, parameters: allowed.map(row => row.name), ...target }));
    }); }}>
      <PointField label="Point that moves" value={reach.point} picking={picking === 'reach'} busy={busy} onPick={() => setPicking(picking === 'reach' ? false : 'reach')} onChange={point => setReach({ ...reach, point })} />
      {['x', 'y', 'z'].map(axis => <label key={axis}>{axis.toUpperCase()} (mm)<input aria-label={`Target ${axis}`} type="number" step="any" value={reach[axis]} disabled={Boolean(reach.target.trim())} onChange={event => setReach({ ...reach, [axis]: event.target.value })} /></label>)}
      <label>or a named point<input aria-label="Target named point" value={reach.target} placeholder="a point output of the model" onChange={event => setReach({ ...reach, target: event.target.value })} /></label>
      <button type="button" className={picking === 'target' ? 'button active' : 'button'} aria-pressed={picking === 'target'} disabled={busy} title="Click a point on a part in the 3D view to reach for" onClick={() => setPicking(picking === 'target' ? false : 'target')}><Crosshair size={14} />{picking === 'target' ? 'Click in the view…' : 'Pick target in view'}</button>
      {motionOptions}
      <button className="button primary" disabled={busy || !allowed.length || !pointParam(reach.point)}><Play size={14} />{busy ? 'Solving…' : 'Reach'}</button>
    </form>
    {result && <p role="status" className={result.reached ? 'dialog-hint' : 'three-group-error'}>{result.summary}{result.values ? ': ' + Object.entries(result.values).map(([key, value]) => `${key} = ${value}`).join(', ') : ''} ({result.builds} rebuilds)</p>}
  </>;

  if (tab === 'study') return <>
    <p className="dialog-hint">Runs one joint and finds where parts touch. <InfoTip about="the motion study">Rebuilds the model at each value of one joint: where a limit or an enabled contact set stops it, and which parts touch or run into each other at each frame (exact shapes). The model is not changed.</InfoTip></p>
    {noJoints}
    <form className="sweep-form" onSubmit={event => { event.preventDefault(); const timeline = timelineTracks(tracks, Number(range.steps) || 13);
      if (timeline.error) { guarded(async () => { throw new Error(timeline.error); }); return; }
      guarded(async () => setResult(await tools.run('motion.study', { ...rangeParams(range), contacts: checkContacts, keys: keys.map(k => ({ step: Number(k.step), value: Number(k.value) })),
        ...(timeline.tracks.length ? { tracks: timeline.tracks, keys: undefined } : {}) }))); }}>
      <label>Study name<input value={studyName} onChange={event => setStudyName(event.target.value)} /></label>
      <Range joints={joints} form={range} setForm={setRange} />
      <label className="check-row"><input type="checkbox" checked={checkContacts} onChange={event => setCheckContacts(event.target.checked)} /> Check contacts at each frame</label>
      {keys.map((key, index) => <div className="row-actions" key={index}>
        {['step', 'value'].map(field => <label key={field}>Key {field}<input type="number" aria-label={`Key ${index + 1} ${field}`} required
          min={field === 'step' ? 1 : undefined} max={field === 'step' ? range.steps : undefined} step={field === 'step' ? 1 : 'any'} value={key[field]}
          onChange={event => setKeys(keys.map((k, i) => i === index ? { ...k, [field]: event.target.value } : k))} /></label>)}
        <button type="button" className="button" onClick={() => setKeys(keys.filter((_, i) => i !== index))}>Remove key</button></div>)}
      <button type="button" className="button" onClick={() => setKeys([...keys, { step: keys.length ? range.steps : '1', value: keys.length ? range.to : range.from }])}>Add key</button>
      <JointTimeline joints={joints} rows={tracks} setRows={setTracks} steps={Number(range.steps) || 13} />
      <button className="button primary" disabled={busy || !range.parameter || range.from === '' || range.to === ''}><Play size={14} />{busy ? 'Running…' : 'Run study'}</button>
    </form>
    {result?.frames?.length > 1 && <div className="sweep-form">
      <label>Frame<input aria-label="Study frame" type="range" min="0" max={result.frames.length - 1} step="1" value={frameIndex} onChange={event => setFrameIndex(Number(event.target.value))} /></label>
      <span role="status" className="dialog-hint">{scrubFrame(result, frameIndex)?.label} (shown in the 3D view)</span>
      <button type="button" className="button" disabled={busy || result.failed > 0} onClick={() => guarded(() => saveStudyGif(result, studyName, scrubFrame(result, frameIndex)?.poses))}>Save GIF</button>
      <FilmButton name={studyName || result.parameter} seconds={Math.min(60, result.frames.length * 0.15)} disabled={busy || result.failed > 0} fail={message => guarded(async () => { throw new Error(message); })}
        show={t => showPoses(scrubFrame(result, studyFrameAt(result, t))?.poses)} after={() => showPoses(scrubFrame(result, frameIndex)?.poses)} />
      <StudyPlot study={result} name={studyName} />
    </div>}
    {result?.frames && <><p role="status" className={result.overlaps || result.failed ? 'three-group-error' : 'dialog-hint'}>
      {result.first_overlap ? `Parts run into each other from ${result.first_overlap} (${result.overlaps} of ${result.frames.length} frames)` : 'No parts run into each other'}
      {result.stops_at ? `; ${stopWords(result.stop)} at ${result.stops_at}` : ''}</p>
      <table className="parameter-table sweep-table"><thead><tr><th>{result.parameter}</th><th>Builds</th><th>Contact</th></tr></thead><tbody>
        {result.frames.map(frame => <tr key={frame.text} className={frame.ok && !(frame.contacts || []).some(c => c.state === 'overlap') ? '' : 'sweep-fail'}><td><code>{frame.text}</code></td>
          <td title={frame.error || undefined}>{frame.ok ? <Check size={13} /> : frame.stop === 'contact' || frame.stop === 'limit' ? <em>{stopWords(frame.stop)}</em> : <X size={13} />}</td>
          <td className="used-by">{frame.ok ? ((frame.contacts || []).length ? frame.contacts.map(c => `${c.a} ${c.state === 'overlap' ? 'runs into' : 'touches'} ${c.b}${c.state === 'overlap' ? ` (${Number((c.volume * 1e9).toPrecision(3))} mm³)` : ''}`).join('; ') : `clear${frame.gap != null ? `, gap ${mm(frame.gap)}` : ''}`) : frame.error}</td></tr>)}
      </tbody></table></>}
  </>;

  if (tab === 'trace') return <>
    <p className="dialog-hint">Follows a point while one joint moves. <InfoTip about="the trace">Follows a point on a moving part (pick it on the part, or name a point output) while one joint moves. Keep as curve writes the path into the model as a Motion trace curve.</InfoTip></p>
    {noJoints}
    <form className="sweep-form" onSubmit={event => { event.preventDefault(); guarded(async () => setResult(await tools.run('motion.trace', { point: pointParam(tracePoint), ...rangeParams(range) }))); }}>
      <PointField label="Point to follow" value={tracePoint} picking={picking === 'trace'} busy={busy} onPick={() => setPicking(picking === 'trace' ? false : 'trace')} onChange={setTracePoint} />
      <Range joints={joints} form={range} setForm={setRange} />
      <button className="button primary" disabled={busy || !range.parameter || !pointParam(tracePoint)}><Play size={14} />Trace</button>
      <button type="button" className="button" disabled={busy || !result?.path?.length} onClick={() => guarded(() => tools.run('motion.trace_write', { point: pointParam(tracePoint), ...rangeParams(range) }))}>Keep as curve</button>
    </form>
    {result?.path && <><p role="status" className="dialog-hint">{result.path.length} points, path length {mm(result.length)}{result.skipped.length ? `; ${result.skipped.length} frames did not build` : ''}</p>
      {/* Audit AS-027 (2026-12-08): speed and acceleration by differencing the frames, per unit of the joint (not per second) */}
      <table className="parameter-table sweep-table"><thead><tr><th>{result.parameter}</th><th>{result.point}</th><th title={`How far the point moves per ${result.unit} of ${result.parameter}`}>Speed (mm per {result.unit})</th><th title={`How fast the speed changes per ${result.unit}`}>Acceleration (mm per {result.unit}²)</th></tr></thead><tbody>
        {result.path.map(row => <tr key={row.value}><td><code>{Number(row.value.toPrecision(6))} {result.unit}</code></td><td>{point(row.point)}</td>
          <td>{Number.isFinite(row.speed) ? Number((row.speed * 1000).toPrecision(4)) : ''}</td><td>{Number.isFinite(row.acceleration) ? Number((row.acceleration * 1000).toPrecision(4)) : ''}</td></tr>)}</tbody></table></>}
  </>;

  if (tab === 'drag') return <>
    <p className="dialog-hint">Drag a jointed part in the 3D view. <InfoTip about="dragging parts">With Drag in the 3D view on, drag a jointed part: a hinge turns about its axis, a slider moves along its own, within the joint&apos;s stops. Letting go writes the joint&apos;s value (one undo step).</InfoTip></p>
    {noJoints}
    {motionOptions}
    <label className="row-actions"><input type="checkbox" aria-label="Drag in the 3D view" checked={dragging} disabled={!joints.length} onChange={event => setDragging(event.target.checked)} /><Hand size={14} />Drag in the 3D view</label>
    {dragging && <p role="status" className="dialog-hint">{live ? `${live.parameter} = ${live.text}` : eligible.length ? `Drag a part: ${eligible.map(row => `${row.parameter} (${row.kind === 'revolute' ? 'turns' : 'slides'})`).join(', ')}` : 'No movable joint matches the selected axis and joints'}</p>}
  </>;

  if (tab === 'contact') return <>
    <div className="row-actions">
      <button type="button" className="button primary" disabled={busy} onClick={() => guarded(async () => setResult(await tools.run('contact.check', {})))}><Play size={14} />Check contact</button><InfoTip about="contact">Check contact lists the parts that touch or overlap now. A contact set (Assemble &gt; Contact &gt; New contact set) makes its parts stop each other while it is enabled.</InfoTip>
      <button type="button" className="button" disabled={busy || !sets.length} onClick={() => guarded(() => tools.run('contact.enable', { all: true, enabled: true }))}>Enable all</button>
      <button type="button" className="button" disabled={busy || !sets.some(row => row.enabled)} onClick={() => guarded(() => tools.run('contact.enable', { all: true, enabled: false }))}>Disable all</button>
    </div>
    {result?.contacts && <p role="status" className={result.contacts.some(c => c.state === 'overlap') ? 'three-group-error' : 'dialog-hint'}>
      {result.contacts.length ? result.contacts.map(c => `${c.a} ${c.state === 'overlap' ? 'runs into' : 'touches'} ${c.b}`).join('; ') : `No parts touch${result.gap != null ? `; the nearest are ${mm(result.gap)} apart` : ''}`}</p>}
    {sets.length ? <table className="parameter-table"><thead><tr><th>Contact set</th><th>Parts</th><th>Enabled</th></tr></thead><tbody>{sets.map(row => <tr key={row.module}>
      <td>{row.name} <small>{row.module}</small></td><td>{row.parts}</td>
      <td><input type="checkbox" aria-label={`Enable ${row.name}`} checked={row.enabled} disabled={busy} onChange={event => guarded(() => tools.run('contact.enable', { name: row.module, enabled: event.target.checked }))} /></td></tr>)}</tbody></table>
      : <p className="dialog-hint">No contact sets in this model.</p>}
  </>;
  return null;
}

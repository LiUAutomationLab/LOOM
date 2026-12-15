import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Play, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { keptMeasurement } from './keepMeasurement.js';
import { useDisplayUnits } from './documentSettings.js';
import { legendStops } from './analysisOverlays.js';
import { BODY_SUBSET_KINDS, DEFAULT_OPTIONS, FRAME_KINDS, DIRECTIONS, KIND_GROUPS, KIND_LABEL, OWN_KINDS, PICK_KINDS, addPick, toggleExcluded, togglePick, analysisKindOf, analysisUrl, columnLabel, columnUnit, formatValue, readyToRun, requestOptions, targetPick } from './analysisPanelModel.js';
import ClashReview, { HoleRows } from './ClashReview.jsx';
import { PrintRows, StackUp, SymmetryRows, Watched } from './MoreChecks.jsx';
import { QualityResult } from './QualityCard.jsx';
import { overlayOf } from './clashReview.js';
import { runAction } from './actions.js';
import { LENGTH_UNITS } from './mtLexicon.js';
import './analysisPanel.css';

export { analysisKindOf };

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const ROWS_SHOWN = 200;

import { measureContext } from './inPlace.js';
async function fetchAnalysis(path, kind, options, draft = null) {
  if (kind === 'measure') options = { ...options, ...measureContext(path) };      // the parts around one edited in its assembly
  // the draft on screen (not yet saved) goes in the body, so the numbers are of what the 3D view shows; otherwise the saved file is read
  const response = draft == null && !options.context ? await fetch(analysisUrl(path, kind, options))
    : await fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path, kind, options, ...(draft == null ? {} : { source: draft }) }) });
  let data = null;
  try { data = await response.json(); } catch { /* not JSON */ }
  if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`);
  return data;
}

function Vector({ label, value, onChange, step = 'any' }) {
  return <label className="analysis-vector">{label}{[0, 1, 2].map(i => <input key={i} type="number" step={step} aria-label={`${label} ${'xyz'[i]}`} value={value?.[i] ?? 0}
    onChange={event => { const next = [...(value || [0, 0, 0])]; next[i] = Number(event.target.value); onChange(next); }} />)}</label>;
}

function NumberField({ label, value, onChange, step = 'any', min }) {
  return <label>{label}<input type="number" step={step} min={min} value={value ?? 0} onChange={event => onChange(Number(event.target.value))} /></label>;
}

// The options of one analysis, as a small form. Lengths in millimetres.
function Options({ kind, form, set, bodies, versions, features, units }) {
  const field = key => value => set({ ...form, [key]: value });
  switch (kind) {
    case 'design': return <fieldset><legend>Include in report</legend>{[['measures', 'Measures'], ['sketchCounts', 'Sketch counts'], ['timeline', 'Timeline'], ['bodyList', 'Bodies']].map(([key, label]) =>
      <label key={key}><input type="checkbox" checked={Boolean(form[key])} onChange={event => field(key)(event.target.checked)} />{label}</label>)}</fieldset>;
    case 'measure': return <><label>Pick<select value={form.pickKind} onChange={event => set({ ...form, pickKind: event.target.value })}>
      {[['auto', 'nearest vertex, edge or face'], ['face', 'face'], ['edge', 'edge'], ['vertex', 'vertex'], ['body', 'whole body']].map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>
      {/* audit PF-061: how the distance is taken, and seen on a plane, as SolidWorks' Measure */}
      <label>Distance<select value={form.mode || 'min'} onChange={event => set({ ...form, mode: event.target.value })}>
        {[['min', 'shortest'], ['centre', 'centre to centre'], ['max', 'largest']].map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>
      <label>Seen on<select value={form.project || ''} onChange={event => set({ ...form, project: event.target.value })}>
        {[['', 'true distance'], ['xy', 'XY plane'], ['yz', 'YZ plane'], ['zx', 'ZX plane']].map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label></>;
    case 'section': return <><label>Plane<select value={form.plane || ''} onChange={event => set({ ...form, plane: event.target.value })}>
        <option value="">by its normal</option>{['XY', 'YZ', 'XZ'].map(name => <option key={name} value={name}>{name} plane</option>)}</select></label>
      <label className="analysis-check"><input type="checkbox" checked={form.centre !== false} onChange={event => set({ ...form, centre: event.target.checked })} />{form.plane ? 'Through the origin' : 'Through the middle of the model'}</label>
      {form.centre === false && <Vector label="Point (mm)" value={form.origin} onChange={field('origin')} />}{!form.plane && <Vector label="Normal" value={form.normal} onChange={field('normal')} />}
      <NumberField label="Offset (mm)" value={form.offset_mm} onChange={field('offset_mm')} />
      <label className="analysis-check"><input type="checkbox" checked={Boolean(form.flip)} onChange={event => set({ ...form, flip: event.target.checked })} />Flip (keep the other side)</label>
      <NumberField label="Hatch spacing (mm, 0: none)" value={form.hatch_mm} min="0" onChange={field('hatch_mm')} />
      <label className="analysis-check"><input type="checkbox" checked={Boolean(form.second)} onChange={event => set({ ...form, second: event.target.checked })} />A second section too</label>
      {form.second && <><Vector label="Second point (mm)" value={form.origin2} onChange={field('origin2')} /><Vector label="Second normal" value={form.normal2} onChange={field('normal2')} /></>}</>;
    case 'draft': return <><Vector label="Pull" value={form.pull} onChange={field('pull')} /><NumberField label="Minimum draft (°)" value={form.minimum_deg} min="0" onChange={field('minimum_deg')} /></>;
    case 'thickness': return <NumberField label="Minimum wall (mm, 0: none)" value={form.minimum_mm} min="0" onChange={field('minimum_mm')} />;
    case 'accessibility': return <><fieldset className="analysis-directions"><legend>Tool comes from</legend>{Object.keys(DIRECTIONS).map(name =>
      <label key={name}><input type="checkbox" checked={form.directions.includes(name)} onChange={event => set({ ...form, directions: event.target.checked ? [...form.directions, name] : form.directions.filter(d => d !== name) })} />{name}</label>)}
      <label><input type="checkbox" checked={Boolean(form.other)} onChange={event => set({ ...form, other: event.target.checked })} />other</label></fieldset>
      {form.other && <Vector label="Direction (toward the tool)" value={form.vector || [1, 1, 1]} onChange={field('vector')} />}</>;
    case 'mass': return <><label className="analysis-check"><input type="checkbox" checked={Boolean(form.about)} onChange={event => set({ ...form, about: event.target.checked })} />Inertia about a point too</label>
      {form.about && <Vector label="Point (mm)" value={form.point || [0, 0, 0]} onChange={field('point')} />}
      <label>Rows<select value={form.per || 'body'} onChange={event => set({ ...form, per: event.target.value })}>
        <option value="body">one per body</option><option value="component">one per component, with its children</option><option value="subcomponent">one per child component</option></select></label></>;
    case 'curvature': return <label>Curvature<select value={form.type} onChange={event => set({ ...form, type: event.target.value })}>
      {['gaussian', 'mean', 'maximum', 'minimum', 'radius'].map(type => <option key={type} value={type}>{type === 'radius' ? 'radius of curvature' : type}</option>)}</select></label>;
    case 'min-radius': return <NumberField label="Limit radius (mm, 0: none)" value={form.limit_mm} min="0" onChange={field('limit_mm')} />;
    case 'zebra': return <><NumberField label="Stripes" value={form.stripes} min="4" step="1" onChange={field('stripes')} /><Vector label="Stripe axis" value={form.direction} onChange={field('direction')} /></>;
    case 'isocurves': return <NumberField label="Lines per direction" value={form.count} min="1" step="1" onChange={field('count')} />;
    case 'comb': return <><NumberField label="Teeth per edge" value={form.samples} min="4" step="1" onChange={field('samples')} /><NumberField label="Scale (0: automatic)" value={form.scale} min="0" onChange={field('scale')} /></>;
    case 'continuity': return <><NumberField label="Angle tolerance (°)" value={form.angle_tolerance_deg} min="0" onChange={field('angle_tolerance_deg')} />
      <NumberField label="Samples per edge" value={form.samples ?? 12} min="3" step="1" onChange={field('samples')} /></>;
    case 'contact': return <><NumberField label="Touching within (mm)" value={form.tolerance_mm} min="0" onChange={field('tolerance_mm')} />
      <NumberField label="Time budget (seconds, 0 for unlimited)" value={form.budget_seconds} min="0" onChange={field('budget_seconds')} />
      <label className="analysis-check"><input type="checkbox" checked={Boolean(form.sets)} onChange={event => set({ ...form, sets: event.target.checked })} />Contact sets: one set against the other</label>
      {form.sets && ['setA', 'setB'].map((key, index) => <label key={key}>Set {index + 1}<select multiple aria-label={`Contact set ${index + 1}`} value={form[key] || []}
        onChange={event => set({ ...form, [key]: [...event.target.selectedOptions].map(option => option.value) })}>
        {bodies.map(body => <option key={body.id} value={body.label}>{body.label}</option>)}</select></label>)}
      {(form.exclude || []).length > 0 && <p className="dialog-hint">Skipped pairs: {form.exclude.map(pair => pair.join(' / ')).join('; ')}
        <button type="button" className="link-button" onClick={() => set({ ...form, exclude: [] })}>Check them all again</button></p>}</>;
    case 'interference': {
      const scale = (LENGTH_UNITS[units] ?? 0.001) * 1000, skipped = form.exclude || [];   // the clearance is typed in the document's unit (audit AS-007), kept in mm
      return <><NumberField label={`Clearance (${units})`} value={Number((form.clearance_mm / scale).toPrecision(8))} min="0" onChange={value => set({ ...form, clearance_mm: value * scale })} />
        <details><summary>More options</summary><div>
          <NumberField label="Time limit (s)" value={form.budget_seconds} min="1" step="1" onChange={field('budget_seconds')} />
          <label className="analysis-check"><input type="checkbox" checked={Boolean(form.same_group)} onChange={event => field('same_group')(event.target.checked)} />Also check bodies inside one part</label>
          <label className="analysis-check"><input type="checkbox" checked={Boolean(form.touching)} disabled={!(form.clearance_mm > 0)} onChange={event => field('touching')(event.target.checked)} />With a clearance, count parts that touch too</label></div></details>
        <p className="dialog-hint"><button type="button" className="link-button" title="Rebuild the model with every joint across its range and list what runs into what (Simulation > Motion > Clashes)"
          onClick={() => runAction('motion:clashes')}>Check across the range of every joint</button></p>{/* one Interference: now, or across the range (AS-021) */}
        {skipped.length > 0 && <p className="dialog-hint">Skipped pairs: {skipped.map(pair => pair.join(' / ')).join('; ')} <button type="button" className="link-button" onClick={() => set({ ...form, exclude: [] })}>Check them all again</button></p>}</>;
    }
    case 'hole-alignment': return <><NumberField label="In line within (mm)" value={form.tolerance_mm} min="0" onChange={field('tolerance_mm')} />
      <details><summary>More options</summary><div>
        <NumberField label="Furthest offset (mm, 0: automatic)" value={form.reach_mm} min="0" onChange={field('reach_mm')} />
        <NumberField label="Furthest gap between the parts (mm)" value={form.gap_mm} min="0" onChange={field('gap_mm')} /></div></details></>;
    case 'by-value': return <label>Colour by<select value={form.by} onChange={event => set({ ...form, by: event.target.value })}>
      {[['mass', 'mass'], ['material', 'material'], ['density', 'density'], ['volume', 'volume'], ['area', 'surface area'], ['size', 'largest size']].map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>;
    case 'print-check': { const side = Object.keys(DIRECTIONS).find(name => DIRECTIONS[name].every((c, i) => c === form.up[i])) || '';
      return <><label>Side up<select value={side} onChange={event => set({ ...form, up: DIRECTIONS[event.target.value] })}>{!side && <option value="">tilted</option>}{Object.keys(DIRECTIONS).map(name => <option key={name} value={name}>{name}</option>)}</select></label>
        <NumberField label="Thinnest wall (mm, 0: skip)" value={form.minimum_mm} min="0" onChange={field('minimum_mm')} />
        <details><summary>More options</summary><div><NumberField label="Steepest overhang (° from vertical)" value={form.limit_deg} min="1" onChange={field('limit_deg')} />
          <Vector label="Printer size (mm, 0: skip)" value={form.bed_mm} onChange={field('bed_mm')} /></div></details></>; }
    case 'quality': return <><label className="analysis-check"><input type="checkbox" checked={form.resize !== false} onChange={event => set({ ...form, resize: event.target.checked })} />Change every size on a copy</label>
      {form.resize !== false && <NumberField label="Time for that (s)" value={form.seconds} min="1" step="10" onChange={field('seconds')} />}</>;
    case 'symmetry': return <NumberField label="Same within (mm)" value={form.tolerance_mm} min="0" onChange={field('tolerance_mm')} />;
    case 'proximity': return <NumberField label="Closer than (mm)" value={form.distance_mm} min="0" onChange={field('distance_mm')} />;
    case 'repair': return <NumberField label="Small solid size (mm, 0: automatic)" value={form.minimum_size_mm} min="0" onChange={field('minimum_size_mm')} />;
    case 'compare': return <>
      <label>Compare<select value={form.against} onChange={event => set({ ...form, against: event.target.value })}>
        <option value="bodies">two bodies of this model</option><option value="version">this model with a saved version</option><option value="file">this model with another model</option></select></label>
      {form.against === 'bodies' && ['a', 'b'].map(key => <label key={key}>{key === 'a' ? 'Before' : 'After'}<select value={form[key]} onChange={event => set({ ...form, [key]: event.target.value })}>
        <option value="">choose a body</option>{bodies.map(body => <option key={body.id} value={body.id}>{body.label}</option>)}</select></label>)}
      {form.against === 'version' && <label>Version<select value={form.revision} onChange={event => set({ ...form, revision: event.target.value })}>
        <option value="">choose a version</option>{versions.map(row => <option key={row.hash} value={row.hash}>{row.short} {row.subject} ({row.ago})</option>)}</select></label>}
      {form.against === 'file' && <label>Other model<input type="text" placeholder="User Library/Project/Model.mt" value={form.other} onChange={event => set({ ...form, other: event.target.value })} /></label>}
      <label>Show<select value={form.show || 'both'} onChange={event => set({ ...form, show: event.target.value })}>
        <option value="both">what was added and removed</option><option value="added">only what is in the after body</option><option value="removed">only what is in the before body</option></select></label>
      <NumberField label="Ignore changes under (mm³)" value={form.tolerance_mm3} min="0" onChange={field('tolerance_mm3')} />
      <label className="analysis-colour">Added colour<input type="color" value={form.addedColor || '#3aa05a'} onChange={event => set({ ...form, addedColor: event.target.value })} /></label>
      <label className="analysis-colour">Removed colour<input type="color" value={form.removedColor || '#d9453b'} onChange={event => set({ ...form, removedColor: event.target.value })} /></label>
      <label className="analysis-check"><input type="checkbox" checked={Boolean(form.deviation)} onChange={event => set({ ...form, deviation: event.target.checked })} />Deviation map (distance of the after surface from the before one)</label>
      {form.deviation && <NumberField label="Sample spacing (mm, 0: automatic)" value={form.spacing_mm} min="0" onChange={field('spacing_mm')} />}
      <label className="analysis-check"><input type="checkbox" checked={Boolean(form.meshMetrics)} onChange={event => set({ ...form, meshMetrics: event.target.checked })} />Compare meshes</label> <InfoTip about="comparing meshes">For triangular meshes: the XY footprint, the vertex spacing and the shared volume.</InfoTip></>;
    case 'dependents': return <label>Feature<select value={form.feature} onChange={event => set({ ...form, feature: event.target.value })}>
      {(features.length ? features : [form.feature || '']).map(name => <option key={name} value={name}>{name || 'the first feature'}</option>)}</select></label>;
    default: return null;
  }
}

function Legend({ legend, units, decimals }) {
  const stops = legendStops(legend);
  if (!stops.length) return null;
  if (legend.type === 'range') {
    const unit = legend.unit === 'm' ? 'm' : legend.unit;
    return <div className="analysis-legend" aria-label="Legend"><div className="analysis-ramp" style={{ background: `linear-gradient(to right, ${stops.map(s => s.color).join(', ')})` }} />
      <div className="analysis-ramp-labels"><span>{formatValue(legend.min, unit, units, decimals)}</span><span>{legend.label}</span><span>{formatValue(legend.max, unit, units, decimals)}</span></div></div>;
  }
  return <ul className="analysis-legend analysis-classes" aria-label="Legend">{stops.map(stop => <li key={stop.label + stop.color}><i style={{ background: stop.color }} />{stop.label}</li>)}</ul>;
}

// Inspect analyses (P5): a panel beside the 3D view that runs one analysis on the exact shapes and draws its result over the part.
export default function AnalysisPanel({ path, request, onClose, unsaved = false, draft = null, tools = null }) {
  const { units, decimals, dual, fractions } = useDisplayUnits();
  const [kept, setKept] = useState('');      // the last measurement kept on the model (DM-121)
  const [kind, setKind] = useState(request.kind), [forms, setForms] = useState(DEFAULT_OPTIONS), [picks, setPicks] = useState([]), [pieces, setPieces] = useState({});
  const [result, setResult] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [bodies, setBodies] = useState([]), [versions, setVersions] = useState([]), [features, setFeatures] = useState([]);
  const [frames, setFrames] = useState([]);   // the model's coordinate systems (audit PF-038)
  const form = forms[kind] || {}, setForm = value => setForms(all => ({ ...all, [kind]: value }));
  const job = useRef(0);
  const [focus, setFocus] = useState(null);   // the one finding shown in the 3D view (interference, hole alignment); null: all
  useEffect(() => {   // a new request from the ribbon or a right-click menu: that analysis, and its target as the first pick
    setKind(request.kind);
    const first = targetPick(request.target);
    setPicks(request.kind === 'measure' && first ? [first] : []);
  }, [request.at]);
  const run = useCallback(async () => {
    // not ready: forget any run still in flight, so its late reply does not draw over the cleared view
    if (OWN_KINDS.includes(kind) || !readyToRun(kind, form, picks)) { job.current += 1; setBusy(false); setResult(null); fire('mt-analysis-overlay', null); return; }
    const ticket = ++job.current;
    setBusy(true); setError(''); setFocus(null);
    try {
      const data = await fetchAnalysis(path, kind, requestOptions(kind, form, kind === 'measure' ? picks : pieces[kind] || []), draft);
      if (ticket !== job.current) return;
      setResult(data);
      if (data.bodies) setBodies(data.bodies);
      if (data.frames) setFrames(data.frames);
      if (data.features) setFeatures(data.features);
      fire('mt-analysis-overlay', data.overlay && Object.keys(data.overlay).length ? data.overlay : null);
      if (kind === 'section') fire('mt-view-command', { action: 'section:plane', origin: data.overlay.section.origin, normal: data.overlay.section.normal });
    } catch (failure) {
      if (ticket === job.current) { setError(failure.message); setResult(null); fire('mt-analysis-overlay', null); }
    } finally { if (ticket === job.current) setBusy(false); }
  }, [path, kind, form, picks, pieces, draft]);
  const drawn = data => fire('mt-analysis-overlay', data?.overlay && Object.keys(data.overlay).length ? data.overlay : null);
  const look = (no, from = result) => {   // one finding alone, with the camera on it; null: all of them again, the camera stays
    setFocus(no); drawn({ overlay: overlayOf(from?.overlay, no) });
    const row = no == null ? null : from?.rows?.find(item => item.no === no);
    if (row?.at_m) fire('mt-view-command', { action: 'view:zoomPoint', at: row.at_m, radius: row.reach_m });
  };
  useEffect(() => { setKept(''); }, [picks, kind]);
  const keep = async () => {
    const made = keptMeasurement(picks, result?.report?.items || [], form);
    if (made.problem) { setError(made.problem); return; }
    try { const done = await tools.run('module.insert', { class: 'Geometry.Operations.MeasuredValue', bindings: made.bindings, expose: false }); setKept(`Kept as ${done?.name || 'a Measured value'}.`); }
    catch (failure) { setError(failure.message); }
  };
  const changed = next => { setResult(next); setFocus(null); drawn(next); };
  useEffect(() => { run(); }, [kind, picks, pieces, path]);   // options wait for Run; a new analysis or pick runs at once
  const choice = kind === 'dependents' ? form.feature : kind === 'curvature' ? form.type : kind === 'by-value' ? form.by : kind === 'print-check' ? form.up.join() : kind === 'compare' ? `${form.against}|${form.a}|${form.b}|${form.revision}` : null;
  const firstChoice = useRef(true);
  const firstSkip = useRef(true), [again, setAgain] = useState(0), skipped = (forms.interference?.exclude || []).length;
  useEffect(() => { if (firstSkip.current) { firstSkip.current = false; return; } if (kind === 'interference') run(); }, [skipped, again]);   // a skipped pair, or a longer search asked for
  useEffect(() => { if (firstChoice.current) { firstChoice.current = false; return; } if (choice !== null) run(); }, [choice]);   // a choice from a list runs at once too
  useEffect(() => {   // the bodies (to compare) and the versions (to compare with) are listed once
    fetchAnalysis(path, 'versions', {}).then(data => setVersions(data.versions || []), () => setVersions([]));
    fetchAnalysis(path, 'bodies', {}).then(data => { setBodies(data.bodies || []); setFrames(data.frames || []); }, () => {});
  }, [path]);
  useEffect(() => {   // Measure: clicks on a solid in the 3D view become picks; the surface-quality analyses and the section: picked faces or edges
    if (kind !== 'measure' && !PICK_KINDS[kind]) return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = kind === 'measure' ? event => setPicks(list => addPick(list, { ...event.detail, kind: (forms.measure || {}).pickKind || 'auto' }))
      : event => setPieces(all => ({ ...all, [kind]: togglePick(all[kind] || [], { ...event.detail, kind: PICK_KINDS[kind] }, kind) }));
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [kind, forms.measure?.pickKind]);
  // on close, also forget a run in flight: its reply must not draw an overlay or a section plane after the panel is gone
  useEffect(() => () => { job.current += 1; fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);
  useEffect(() => (kind === 'section' ? () => fire('mt-view-command', { action: 'section:clear' }) : undefined), [kind]);   // another check looks at the whole model again
  const close = () => { if (kind === 'section') fire('mt-view-command', { action: 'section:clear' }); onClose(); };
  const rows = result?.rows || [], columns = result?.columns?.length ? result.columns : Object.keys(rows[0] || {});
  return <aside className="analysis-panel" role="dialog" aria-label="Analysis" onKeyDown={event => { if (event.key === 'Escape') close(); }}>
    <div className="analysis-heading">
      <select aria-label="Analysis" value={kind} onChange={event => { setKind(event.target.value); setResult(null); }}>
        {KIND_GROUPS.map(([group, list]) => <optgroup key={group} label={group}>{list.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</optgroup>)}</select>
      <button type="button" className="icon-button" title="Run again with these options" aria-label="Run" disabled={busy} onClick={() => { if (OWN_KINDS.includes(kind)) setAgain(value => value + 1); else run(); }}><Play size={14} /></button>
      <button type="button" className="icon-button" title="Close and clear the view" aria-label="Close" onClick={close}><X size={15} /></button>
    </div>
    {unsaved && draft != null && <p className="dialog-hint analysis-draft" role="status">With unsaved changes</p>}
    {unsaved && draft == null && <p className="dialog-hint analysis-unsaved" role="status">Saved file only: save first to include your changes.</p>}
    {!OWN_KINDS.includes(kind) && <form className="analysis-options" onSubmit={event => { event.preventDefault(); run(); }}>
      <Options kind={kind} form={form} set={setForm} bodies={bodies} versions={versions} features={features} units={units} />
      {FRAME_KINDS.includes(kind) && frames.length > 0 && <label>Relative to<select aria-label="Relative to" value={form.relativeTo || ''} onChange={event => setForm({ ...form, relativeTo: event.target.value })}>
        <option value="">model origin</option>{frames.map(name => <option key={name} value={name}>{name}</option>)}</select></label>}
      {BODY_SUBSET_KINDS.includes(kind) && bodies.length > 1 && <label>Bodies<select multiple aria-label="Bodies to analyse (none chosen: all)" value={form.bodies || []}
        onChange={event => setForm({ ...form, bodies: [...event.target.selectedOptions].map(option => option.value) })}>
        {bodies.map(body => <option key={body.id} value={body.id}>{body.label}</option>)}</select></label>}
      {kind === 'measure' && <label className="analysis-check"><input type="checkbox" checked={Boolean(form.namesOnly)} onChange={event => setForm({ ...form, namesOnly: event.target.checked })} />Names only</label>}
      {kind === 'measure' && <p className="dialog-hint">{picks.length ? `${picks.length} picked` : 'Click a face, edge or corner.'} <InfoTip about="measuring">Click more items to add them, up to 16. Lengths and areas add up. Each distance is from the pick before.</InfoTip>
        {picks.length > 0 && <button type="button" className="link-button" onClick={() => setPicks([])}>Clear picks</button>}</p>}
      {PICK_KINDS[kind] && <p className="dialog-hint">{kind === 'section'
        ? ((pieces.section || []).length ? 'Cut on the plane of the picked face. ' : 'Click a face to cut on its plane. ')
        : ((pieces[kind] || []).length ? `${pieces[kind].length} ${PICK_KINDS[kind]}${pieces[kind].length === 1 ? '' : 's'} picked: click more to add them, click one again to drop it. `
          : `Click ${PICK_KINDS[kind] === 'face' ? 'faces' : 'edges'} to analyse only those (none: every body). `)}
        {(pieces[kind] || []).length > 0 && <button type="button" className="link-button" onClick={() => setPieces(all => ({ ...all, [kind]: [] }))}>Clear picks</button>}</p>}
      {kind === 'section' && <p className="dialog-hint"><button type="button" className="link-button" onClick={() => fire('mt-view-command', { action: 'section:clear' })}>Show the whole model</button></p>}
      {!['measure', 'components', 'geometry', 'self-intersection', 'environment'].includes(kind) && <button type="submit" className="button" disabled={busy}>Run</button>}
    </form>}
    <div className="analysis-body">
      {kind === 'stack' && <StackUp key={again} path={path} draft={draft} units={units} decimals={decimals} />}
      {kind === 'watched' && <Watched key={again} path={path} draft={draft} units={units} decimals={decimals} bodies={bodies} />}
      {error && <p className="three-group-error" role="alert">{error}</p>}
      {busy && <p className="dialog-hint" role="status">{kind === 'quality' && form.resize !== false ? 'Building it again with each size changed. A large model takes a while…' : `Analysing ${KIND_LABEL[kind]?.toLowerCase()}…`}</p>}
      {result && !busy && <>
        <Legend legend={result.overlay?.legend} units={units} decimals={decimals} />
        {kind === 'measure' && form.namesOnly ? <ul aria-label="Measured items">{result.summary?.filter(([label]) => label.startsWith('Pick ')).map(([label], index) =>
          <li key={index}>{bodies.find(body => body.id === picks[index]?.body)?.label || picks[index]?.body} · {label}</li>)}</ul>
          : result.summary?.length > 0 && <table className="parameter-table analysis-summary"><tbody>{result.summary.map(([label, value, unit], index) =>
          <tr key={index}><td>{label}</td><td><code>{formatValue(value, unit, units, decimals)}</code></td></tr>)}</tbody></table>}
        {kind === 'measure' && tools && (kept ? <p className="dialog-hint" role="status">{kept}</p> : <p><button type="button" className="button" onClick={keep}>Keep on the model</button> <InfoTip about="keeping a measurement">A Measured value step is added. Its value stays on the model, follows it, and other sizes can use it, such as measured1.distance / 2.</InfoTip></p>)}
        {result.matrix && <><p className="dialog-hint">Inertia about the centre of mass ({result.matrix_unit}, model axes)</p>
          <table className="parameter-table inertia-table"><tbody>{result.matrix.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}><code>{Number(cell.toPrecision(5))}</code></td>)}</tr>)}</tbody></table></>}
        {(result.notes || []).map(note => <p key={note} className="three-group-error" role="alert">{note}</p>)}
        {kind === 'interference' && result.kind === kind && <ClashReview path={path} result={result} units={units} decimals={decimals} display={{ dual, fractions }} focus={focus} onFocus={look} onResult={changed}
          onSkip={(a, b) => setForm(toggleExcluded(form, a, b))} onFurther={() => { setForm({ ...form, budget_seconds: Math.min(600, Math.max(Number(form.budget_seconds) || 30, 30) * 4) }); setAgain(value => value + 1); }} />}
        {kind === 'hole-alignment' && result.kind === kind && <HoleRows result={result} units={units} decimals={decimals} focus={focus} onFocus={look} />}
        {kind === 'print-check' && result.kind === kind && <PrintRows result={result} units={units} decimals={decimals} focus={focus} onFocus={look} onTurn={up => setForm({ ...form, up })} />}
        {kind === 'symmetry' && result.kind === kind && <SymmetryRows result={result} units={units} decimals={decimals} focus={focus} onFocus={look} />}
        {kind === 'quality' && result.kind === kind && <QualityResult result={result} path={path} />}
        {rows.length > 0 && !['interference', 'hole-alignment', 'print-check', 'symmetry'].includes(kind) && <div className="analysis-rows"><table className="parameter-table"><thead><tr>{columns.map(column => <th key={column}>{columnLabel(column)}</th>)}</tr></thead>
          <tbody>{rows.slice(0, ROWS_SHOWN).map((row, index) => <tr key={index} className={row.status === 'fail' ? 'sweep-fail' : ''}>{columns.map(column =>
            <td key={column}>{formatValue(row[column], columnUnit(column), units, decimals)}</td>)}
            {kind === 'contact' && row.a && row.b && <td><button type="button" className="link-button" title="Leave this pair out of the check" onClick={() => setForm(toggleExcluded(form, row.a, row.b))}>Skip pair</button></td>}</tr>)}</tbody></table>
          {rows.length > ROWS_SHOWN && <p className="dialog-hint">{rows.length - ROWS_SHOWN} more rows not shown.</p>}</div>}
        {result.digest && <details className="analysis-digest"><summary>Compact reading of the code</summary><pre>{result.digest}</pre></details>}
        {(result.warnings || []).slice(0, 3).map(note => <p key={note} className="dialog-hint">{note}</p>)}
        {result.skipped?.length > 0 && <p className="dialog-hint">Not analysed (no exact shape): {result.skipped.join(', ')}</p>}
      </>}
    </div>
  </aside>;
}

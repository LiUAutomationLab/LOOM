import React, { useEffect, useMemo, useState } from 'react';
import { Check, Play, Trash2, X, AlertTriangle } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { legendStops } from '../analysisOverlays.js';
import { useDisplayUnits } from '../documentSettings.js';
import { formatLength } from '../format.js';
import { t } from '../i18n/index.js';
import { FIXITIES, QUICK_NOTE, SHOW, SOLID_SHOW, SOLVERS, USE_LEGEND, awayLife, changeText, coarseText, caseFromPicks, frameOverlay, pickText, snapToLines, solidCaseFromPicks, solidOverlay, solidVerdict, stressLegend, stressText, takePicks, timeText, verdict, whyNot } from './frameCheckModel.js';
import LargeResult from './LargeResult.jsx';
import { largeOverlay } from './largeBendingModel.js';
import BucklingResult from './BucklingResult.jsx';
import { bucklingOverlay } from './bucklingModel.js';
import { HeatSetup, ThermalStressResult } from './ThermalStress.jsx';
import { heatCaseFromPicks } from './thermalModel.js';
import { thermalStressOverlay } from './thermalStressModel.js';
import '../forming/forming.css';
import '../flight/flight.css';
import './frameCheck.css';
import { useFloatingPanel } from '../floatingPanel.jsx';

// Analysis > Strength > Frame check and Solid stress (audit SIM-002, SIM-003, SIM-034, SIM-042, SIM-045): pick supports and loads on the model,
// see "Ready to run?", run the solver and see the result in the 3D view, with checks a person can make by hand.
//   kind 'frame': the beam solver on weldment members; members coloured by use, deformed and buckling shapes (structure.frame)
//   kind 'solid': linear finite elements on cubes (Quick) or a fitted mesh (Gmsh and CalculiX, on two mesh sizes); the part coloured by stress, the
//   deformed shape (structure.solid)
//   kind 'large': bending and yielding of one part (Gmsh and CalculiX), the load put on in steps and taken off again
//   kind 'thermal-stress': the temperatures of one part and the stress from its expansion (Gmsh and CalculiX)
//   kind 'buckling': the load at which one part folds, and the shapes it folds to (Gmsh and CalculiX)
// Cases are the project's harness/loadcases.json, the same ones agents and requirements use. A solid pick keeps the face it was on.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

async function post(url, body) {
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

const projectOf = path => { const parts = String(path || '').split('/'); return parts[0] === 'User Library' && parts.length > 2 ? parts[1] : ''; };
// Lengths in the document's display units (audit SIM-026): the picks, the movement and the cube size.
const SMALL = { m: 'mm', cm: 'mm', mm: 'mm', in: 'in', ft: 'in' };   // movement is small: mm or inches
const lengthIn = units => (metres, decimals = 2) => formatLength(metres, units || 'mm', decimals);

export default function FrameCheck({ path, onClose, kind = 'frame' }) {
  const float = useFloatingPanel('frame-check');   // moved by its header, folded to it (floatingPanel.jsx)
  const project = projectOf(path), large = kind === 'large', buckling = kind === 'buckling', thermal = kind === 'thermal-stress', special = large || buckling || thermal, solid = kind === 'solid' || special;
  const { units } = useDisplayUnits(), length = lengthIn(units), small = lengthIn(SMALL[units] || 'mm');
  const title = thermal ? 'Thermal stress' : buckling ? 'Buckling' : large ? 'Bending and yielding' : solid ? 'Solid stress' : 'Frame check';
  const [cases, setCases] = useState({}), [caseName, setCaseName] = useState(''), [picked, setPicked] = useState(takePicks);
  const [tool, setTool] = useState(''), [fixity, setFixity] = useState('fixed'), [force, setForce] = useState({ x: 0, y: 0, z: -100 });
  const [gravity, setGravity] = useState(!thermal), [factor, setFactor] = useState(1), [saveAs, setSaveAs] = useState('');
  const [ready, setReady] = useState(null), [answer, setAnswer] = useState(null), [show, setShow] = useState(solid ? 'stress' : 'use'), [reach, setReach] = useState('');
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [lines, setLines] = useState([]);
  const [repeat, setRepeat] = useState(() => window.mtFatigueNext ? (delete window.mtFatigueNext, 'pulsating') : ''), [cycles, setCycles] = useState(1e6);   // fatigue (audit SIM-044); Simulation > Fatigue opens with it on

  const [solver, setSolver] = useState('fitted'), [size, setSize] = useState('');   // Solid stress: which solver, and the cube or element size in mm (empty: chosen from the part)

  const [expected, setExpected] = useState(null), [agreed, setAgreed] = useState(false);   // Fitted: { minutes, least, long } or { problem }; the yes to a long run

  const [heat, setHeat] = useState({ picked: [], cooling: true, film: 10, ambient: 20, reference: 20 });   // Thermal stress: what makes the part warm
  const heatCase = useMemo(() => heatCaseFromPicks(heat.picked, heat.cooling ? { h: +heat.film, ambient: +heat.ambient } : null), [heat]);
  const warming = tool === 'hold' || tool === 'warm';
  const heatChange = value => { setHeat(value); setAnswer(null); };

  const loadCases = async () => {
    if (!project) return;
    try {
      const response = await fetch(`/api/harness/loadcases?project=${encodeURIComponent(project)}`);
      const data = await response.json();
      setCases(data.cases || {});
    } catch { setCases({}); }
  };
  useEffect(() => { loadCases(); }, [project]);

  // The case being set up: a saved one, or the points picked here.
  const draft = useMemo(() => (solid ? solidCaseFromPicks : caseFromPicks)(picked, gravity, factor), [picked, gravity, factor, solid]);
  const body = { path, ...(caseName ? { case: caseName } : { case_def: draft }), ...(solid ? { ...(special ? {} : { solver }), ...(+size > 0 ? { size: +size / 1000 } : {}) } : {}), ...(thermal ? { thermal: heatCase, reference: heat.reference === '' ? 20 : +heat.reference } : {}) };
  const runBody = repeat && !special ? { ...body, fatigue: { loading: repeat, cycles: +cycles || 1e6 }, ...(agreed ? { long: true } : {}) } : agreed ? { ...body, long: true } : body;
  const fitted = solid && !special && solver === 'fitted', placed = Boolean(caseName || picked.length);

  useEffect(() => {   // Ready to run? asked again whenever the case changes (no solve)
    if (!path) { setReady(null); return undefined; }
    let live = true;
    const timer = window.setTimeout(() => post(`/api/simulation/${kind}/check`, body).then(data => { if (live) { setReady(data); if (data.lines?.length) setLines(data.lines); } }, problem => { if (live) setReady({ ready: false, checks: [{ label: 'Check', ok: false, detail: problem.message }] }); }), 250);
    return () => { live = false; window.clearTimeout(timer); };
  }, [path, caseName, draft, solver, size, heatCase]);

  const asked = fitted && placed && ready?.ready;
  useEffect(() => {   // how long a Fitted run takes: the server makes its first mesh, once for each part and size
    setExpected(null); setAgreed(false);
    if (!asked) return undefined;
    let live = true;
    const timer = window.setTimeout(() => post('/api/simulation/solid/expected', { path, solver, ...(+size > 0 ? { size: +size / 1000 } : {}) }).then(data => { if (live) setExpected(data); }, problem => { if (live) setExpected({ problem: problem.message }); }), 400);
    return () => { live = false; window.clearTimeout(timer); };
  }, [asked, path, size, solver]);
  const toQuick = () => { setSolver('quick'); setSize(''); setAnswer(null); setError(''); };
  const setUp = fitted && ready && !ready.ready ? ready.checks.find(row => !row.ok && /Quick solver/.test(row.detail || '')) : null;
  const offer = fitted && (setUp || expected?.problem || error);      // said, never done by itself

  useEffect(() => {   // a click on the model places a support or a load while a tool is on
    if (!tool || warming) return undefined;
    fire('mt-analysis-pick', { active: true });
    const onPick = event => {
      const at = (solid ? event.detail.point : snapToLines(event.detail.point, lines)).map(v => Math.round(v * 1e5) / 1e5);
      const region = solid ? { ...(event.detail.way ? { normal: event.detail.way.map(v => Math.round(v * 1e4) / 1e4) } : {}), ...(+reach > 0 ? { radius: +reach / 1000 } : {}) } : {};
      setCaseName(''); setAnswer(null);
      setPicked(list => [...list, tool === 'support' ? { kind: 'support', at, fixity, ...region } : { kind: 'load', at, force: [+force.x, +force.y, +force.z], ...region }]);
    };
    window.addEventListener('mt-measure-pick', onPick);
    return () => { window.removeEventListener('mt-measure-pick', onPick); fire('mt-analysis-pick', { active: false }); };
  }, [tool, fixity, force, lines, reach, solid]);

  useEffect(() => { fire('mt-analysis-overlay', thermal ? thermalStressOverlay(answer, show, picked, heat.picked) : buckling ? bucklingOverlay(answer, show, (value, how) => solidOverlay(value, how, picked)) : large ? largeOverlay(answer, show, (value, how) => solidOverlay(value, how, picked)) : (solid ? solidOverlay : frameOverlay)(answer, show, picked)); }, [answer, show, picked, solid, heat.picked]);
  useEffect(() => () => { fire('mt-analysis-overlay', null); fire('mt-analysis-pick', { active: false }); }, []);

  const run = async () => {
    setBusy(true); setError(''); setTool('');
    try { setAnswer(await post(`/api/simulation/${kind}`, runBody)); } catch (problem) { setAnswer(null); setError(problem.message); } finally { setBusy(false); }
  };
  const save = async () => {
    const name = saveAs.trim();
    if (!name) return;
    try { await post('/api/harness/loadcases/save', { project, name, case: draft }); await loadCases(); setCaseName(name); setPicked([]); setSaveAs(''); } catch (problem) { setError(problem.message); }
  };

  const summary = answer?.summary;
  return <aside ref={float.ref} style={float.style} className={`fold-player frame-check ${float.className}`} aria-label={title}>
    <header {...float.grip}><b>{title}</b><span>{summary?.safety_factor != null ? `SF ${summary.safety_factor.toFixed(2)}` : ''}</span>
      <SaveStudyButton workspace={special ? kind : solid ? 'solid' : 'beam'} path={path} disabled={!answer || busy} compact />
      {float.foldButton}<button type="button" aria-label={`Close ${title.toLowerCase()}`} onClick={onClose}><X size={14} /></button></header>
    <div className="fold-body">
      {!project && <p className="flight-error" role="alert">Open a {solid ? 'part' : 'weldment frame'} inside a User Library project: the load cases are kept with the project.</p>}
      <section aria-label="Load case">
        <label>Load case
          <select value={caseName} onChange={event => { setCaseName(event.target.value); setAnswer(null); }}>
            <option value="">Picked here ({picked.length} point{picked.length === 1 ? '' : 's'})</option>
            {Object.keys(cases).map(name => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>
        {!caseName && <>
          <div className="frame-tools" role="group" aria-label="Place on the model">
            <button type="button" aria-pressed={tool === 'support'} onClick={() => setTool(tool === 'support' ? '' : 'support')}>Add support</button>
            <button type="button" aria-pressed={tool === 'load'} onClick={() => setTool(tool === 'load' ? '' : 'load')}>Add load</button>
            <button type="button" title="Remove every picked point" aria-label="Clear the picks" disabled={!picked.length} onClick={() => { setPicked([]); setAnswer(null); }}><Trash2 size={13} /></button>
          </div>
          {tool === 'support' && <label>Support<select value={fixity} onChange={event => setFixity(event.target.value)}>{FIXITIES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}
          {tool === 'load' && <div className="frame-force">Force (N){['x', 'y', 'z'].map(axis => <label key={axis}>{axis.toUpperCase()}<input type="number" step="10" value={force[axis]} onChange={event => setForce(value => ({ ...value, [axis]: event.target.value }))} /></label>)}</div>}
          {tool && !warming && solid && <label>Reach (mm, empty: the whole flat face)<input type="number" min="0" step="1" value={reach} onChange={event => setReach(event.target.value)} /></label>}
          {tool && !warming && <small>{solid ? 'Click a face of the part in the 3D view: the support or load covers that face.' : 'Click a member in the 3D view to place it.'}</small>}
          <ul className="frame-picks">{picked.map((p, i) => <li key={i}>{p.kind === 'support' ? FIXITIES.find(f => f[0] === p.fixity)?.[1] : `${p.from ? `${p.from} peak` : 'Load'} ${pickText(p)}`} at ({p.at.map(v => length(v, units === 'in' || units === 'ft' ? 2 : 0).replace(/ \S+$/, '')).join(', ')}) {units || 'mm'}
            <button type="button" aria-label="Remove" onClick={() => { setPicked(list => list.filter((_, j) => j !== i)); setAnswer(null); }}><X size={11} /></button></li>)}</ul>
          <label className="frame-inline"><input type="checkbox" checked={gravity} onChange={event => setGravity(event.target.checked)} />Self-weight</label>
          <label>Load factor<input type="number" min="0.1" max="10" step="0.05" value={factor} onChange={event => setFactor(+event.target.value || 1)} /></label>
          <div className="frame-save"><input placeholder="name_to_keep_it (letters, digits, _)" value={saveAs} onChange={event => setSaveAs(event.target.value)} aria-label="Case name" />
            <button type="button" disabled={!saveAs.trim() || !picked.length} onClick={save}>Keep</button></div>
        </>}
      </section>
      {thermal && <HeatSetup heat={heat} setHeat={heatChange} tool={tool} setTool={setTool} length={length} units={units} />}
      {ready && (caseName || picked.length > 0) && <section aria-label="Ready to run" className="frame-ready">
        <b>Ready to run?</b>
        <ul>{ready.checks.map(row => <li key={row.label} className={row.ok ? 'ok' : 'bad'}>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}{row.label}{row.detail ? <small> {whyNot(row.detail)}</small> : null}</li>)}</ul>
      </section>}
      {!special && <section aria-label="Fatigue" className="frame-fatigue">
        <label>Repeated load (fatigue)<select value={repeat} onChange={event => setRepeat(event.target.value)}>
          <option value="">No: a single load</option><option value="pulsating">From nothing to the load and back</option><option value="reversed">The load one way, then the other</option></select></label>
        {repeat && <label>Cycles it must last<input type="number" min="1000" max="1e10" step="any" value={cycles} onChange={event => setCycles(event.target.value)} /></label>}
      </section>}
      {special && <section aria-label="Mesh">
        <label>Element size (mm, empty: chosen for the part)<input type="number" min="0" step="any" value={size} onChange={event => { setSize(event.target.value); setAnswer(null); }} /></label>
        <small>{thermal ? 'Solved on two mesh sizes. It takes from about half a minute to a few minutes.' : buckling ? 'Solved on two mesh sizes, and once with the load turned round. It takes from about half a minute to a few minutes.' : 'The load is put on in steps and taken off again. It can take several minutes.'}</small>
      </section>}
      {solid && !special && <section aria-label="Solver">
        <label>{t('Solver')}<select value={solver} onChange={event => { setSolver(event.target.value); setSize(''); setAnswer(null); setError(''); }}>{SOLVERS.map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}</select></label>
        <label>{t(fitted ? 'Element size (mm, empty: chosen for the part)' : 'Cube size (mm, empty: chosen for the part)')}<input type="number" min="0" step="any" value={size} onChange={event => { setSize(event.target.value); setAnswer(null); }} /></label>
        {fitted ? <small>{t('Solves on two mesh sizes to see whether the peak stress has settled.')}</small> : <small>{t(QUICK_NOTE)}</small>}
        {asked && !answer && !busy && !expected?.problem && <small aria-live="polite">{expected ? timeText(expected) : t('Working out how long it takes…')}</small>}
        {expected?.long && !answer && !busy && <label className="frame-inline"><input type="checkbox" checked={agreed} onChange={event => setAgreed(event.target.checked)} />{t('Run it anyway')}</label>}
        {expected?.problem && !error && <p className="flight-error" role="alert">{whyNot(expected.problem)}</p>}
      </section>}
      <button type="button" className="frame-run" disabled={busy || !ready?.ready || (fitted && (Boolean(expected?.problem) || (expected?.long && !agreed)))} onClick={run}><Play size={13} />{busy ? 'Solving…' : `Run ${title.toLowerCase()}`}</button>
      {error && <p className="flight-error" role="alert">{whyNot(error)}</p>}
      {offer && !busy && <button type="button" className="frame-run" onClick={toQuick}>{t('Use Quick instead')}</button>}
      {summary && large && <LargeResult answer={answer} show={show} setShow={setShow} small={small} />}
      {summary && thermal && <ThermalStressResult answer={answer} show={show} setShow={setShow} small={small} />}
      {summary && buckling && <BucklingResult answer={answer} show={show} setShow={setShow} small={small} />}
      {summary && solid && !special && <SolidResult answer={answer} show={show} setShow={setShow} small={small} />}
      {summary?.fatigue && <Fatigue fatigue={summary.fatigue} solver={solid ? summary.solver === 'fitted' ? 'Fitted mesh' : 'Quick (cubes)' : 'Frame check'} />}
      {summary && !solid && <>
        <p className={`frame-verdict ${summary.safety_factor >= 1.5 ? 'ok' : summary.safety_factor >= 1 ? 'close' : 'bad'}`}>{verdict(summary)}</p>
        <dl className="flight-facts">
          <div><dt>Yield factor</dt><dd>{summary.yield_safety_factor.toFixed(2)}</dd></div>
          <div><dt>Buckling factor</dt><dd>{summary.buckling_factor === null ? 'no compression' : summary.buckling_factor.toFixed(2)}</dd></div>
          <div><dt>Most stress</dt><dd>{summary.max_von_mises_mpa.toFixed(1)} MPa</dd></div>
          <div><dt>Most movement</dt><dd>{small(summary.max_deflection_m, 2)}</dd></div>
          <div><dt>Mass</dt><dd>{summary.mass_kg.toFixed(2)} kg</dd></div>
          <div><dt>Members</dt><dd>{summary.members}</dd></div>
        </dl>
        <div className="frame-show" role="radiogroup" aria-label="Show in 3D">{SHOW.map(([value, label]) => <label key={value}><input type="radio" name="frame-show" checked={show === value} disabled={value === 'buckling' && !answer.buckling?.nodes?.length} onChange={() => setShow(value)} />{label}</label>)}</div>
        {show === 'use' && <div className="frame-legend" aria-label="Use of the material: stress over yield"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops(USE_LEGEND).map(stop => stop.color).join(', ')})` }} /><span>0</span><span>50 %</span><span>yield</span></div>}
        {show !== 'use' && <small>Shape drawn larger than it is, so it can be seen.</small>}
        <details className="frame-hand"><summary>Checks you can make by hand</summary>
          <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}{row.note ? <InfoTip about="this check">{row.note}</InfoTip> : null}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok === true ? <Check size={12} /> : row.ok === false ? <AlertTriangle size={12} /> : ''}</td></tr>)}</tbody></table>
          <small>Moment balance {summary.equilibrium_moment_error_nm.toExponential(1)} N m, force balance {summary.equilibrium_error_n.toExponential(1)} N.</small>
        </details>
        {summary.notes?.length > 0 && <details><summary>{summary.notes.length} note{summary.notes.length === 1 ? '' : 's'}</summary><ul>{summary.notes.map(note => <li key={note}>{note}</li>)}</ul></details>}
      </>}
      {thermal ? <small>One solid part and one material. Steady state: no heating up over time, no radiation, no contact. Supports are perfectly stiff, which makes the stress beside them too high. Expansion comes from the material library and is never guessed.</small> : buckling ? <small>One solid part, no contact. All loads grow together, self-weight too. Real parts fold below the ideal load, because of small imperfections.</small> : large ? <small>One solid part, no contact, and no hardening when only a yield strength is known. The load keeps its direction while the part bends. Yield data comes from the material library and is never guessed.</small> : solid ? <small>Linear finite elements, on a mesh that follows the exact shape (Fitted) or on small cubes (Quick). <InfoTip about="solid stress">Fitted: curved ten-node tetrahedra, smaller at small radii, made by Gmsh and solved by CalculiX, two programs of their own on this computer. Quick: each cube is an eight-node brick with incompatible modes, so bending is not too stiff. Stress is carried out to the surface and compared with the material's yield. Steps of the cube surface raise stress at sharp corners; a smaller cube size shows how much an answer moves. Agents run the same check as structure.solid.</InfoTip></small>
        : <small>Beams along each weldment member, joined at welds. For solid parts use Solid stress. <InfoTip about="the frame check">Members are Euler-Bernoulli beams: stress from axial force, bending (round tubes about the resultant moment) and torsion, compared with the material's yield. Buckling is the whole frame's first linear buckling load. Agents run the same check as structure.frame.</InfoTip></small>}
    </div>
  </aside>;
}

export function SolidResult({ answer, show, setShow, small }) {
  const summary = answer.summary, sf = summary.safety_factor, legend = stressLegend(answer), fitted = summary.solver === 'fitted';
  return <>
    <p className={`frame-verdict ${sf == null ? '' : sf >= 1.5 ? summary.settled === false || summary.coarse?.length ? 'close' : 'ok' : sf >= 1 ? 'close' : 'bad'}`}>{solidVerdict(summary)}</p>
    {summary.settled === false && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {changeText(summary)}</p>}
    {fitted && Math.abs(summary.movement_change) > 0.05 && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {t('The movement changed by {n} % between the two meshes, so it has not settled either.', { n: Math.abs(summary.movement_change * 100).toFixed(0) })}</p>}
    {(summary.coarse || []).map(row => <p key={row.kind} className="motion-warning" role="alert"><AlertTriangle size={12} /> {coarseText(row)}</p>)}
    {summary.caution && <p className="motion-warning"><AlertTriangle size={12} /> {t(summary.caution)}</p>}
    <dl className="flight-facts">
      <div><dt>{t('Most stress')}</dt><dd>{stressText(summary.max_von_mises_mpa)} MPa</dd></div>
      {fitted && summary.clear_mpa != null && summary.peak_kind && summary.peak_kind !== 'mesh' && <div><dt>{t('Away from supports and corners')} <InfoTip about={t('Away from supports and corners')}>{t('The most stress more than about one element away from every support and sharp inside corner. The stress at those has no true value: it grows with every finer mesh.')}</InfoTip></dt><dd>{stressText(summary.clear_mpa)} MPa <small>{Math.abs(summary.clear_change) > 0.05 ? t('not settled: changed by {n} %', { n: Math.abs(summary.clear_change * 100).toFixed(0) }) : t('settled')}</small></dd></div>}
      <div><dt>{t('Most movement')}</dt><dd>{summary.max_displacement_m > 0 && summary.max_displacement_m < 5e-7 ? `< ${small(1e-6, 3)}` : small(summary.max_displacement_m, 3)}</dd></div>
      <div><dt>{t('First frequency')}</dt><dd>{summary.frequencies_hz?.length ? `${summary.frequencies_hz[0].toFixed(0)} Hz` : '-'}</dd></div>
      <div><dt>{t(fitted ? 'Elements' : 'Cubes')}</dt><dd>{t('{n} of {size}', { n: summary.cells, size: small(summary.size_m, 2) })}</dd></div>
      {fitted && <div><dt>{t('Peak change')}</dt><dd>{(summary.peak_change * 100).toFixed(1)} %</dd></div>}
    </dl>
    <small>{t('Solved by {name}.', { name: summary.solver_name || 'Quick (cubes)' })}{fitted ? ` ${t('Peak stress:')} ${summary.mesh_levels.map(level => t('{stress} MPa on {n} elements', { stress: stressText(level.max_von_mises_mpa), n: level.elements })).join(', ')}.` : ''}</small>
    <div className="frame-show" role="radiogroup" aria-label={t('Show in 3D')}>{SOLID_SHOW.map(([value, label]) => <label key={value}><input type="radio" name="solid-show" checked={show === value} onChange={() => setShow(value)} />{t(label)}</label>)}</div>
    <div className="frame-legend" aria-label="Von Mises stress, MPa"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops(legend).map(stop => stop.color).join(', ')})` }} /><span>0</span><span>{legend.max < 10 ? stressText(legend.max / 2) : (legend.max / 2).toFixed(0)}</span><span>{legend.max < 10 ? stressText(legend.max) : legend.max.toFixed(0)} MPa</span></div>
    {show === 'deformed' && <small>{t('Shape drawn {n} times larger than it moves, so it can be seen.', { n: summary.shape_scale.toFixed(0) })}</small>}
    {summary.frequencies_hz?.length > 1 && <small>Natural frequencies: {summary.frequencies_hz.map(f => `${f.toFixed(0)} Hz`).join(', ')}.</small>}
    <details className="frame-hand"><summary>{t('Checks you can make by hand')}</summary>
      <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>{t('Hand:')} {row.hand}</td><td>{t('Solver:')} {row.solver}</td><td>{row.ok === true ? <Check size={12} /> : row.ok === false ? <AlertTriangle size={12} /> : ''}</td></tr>)}</tbody></table>
    </details>
    {summary.notes?.length > 0 && <details><summary>{t(summary.notes.length === 1 ? '1 note' : '{n} notes', { n: summary.notes.length })}</summary><ul>{summary.notes.map(note => <li key={note}>{note}</li>)}</ul></details>}
  </>;
}

function Fatigue({ fatigue, solver }) {
  if (fatigue.factor === null && !fatigue.loading) return <p className="motion-warning">Fatigue not rated: {(fatigue.skipped || []).join(' ')}</p>;
  const life = fatigue.life_cycles === null ? 'no limit (below the endurance limit)' : `${Number(fatigue.life_cycles).toPrecision(2)} cycles`;
  const factor = fatigue.factor === null ? 'no limit' : fatigue.factor.toFixed(2);
  return <div className="frame-fatigue-result">
    <p className={`frame-verdict ${fatigue.factor === null || fatigue.factor >= 1.5 ? fatigue.caution ? 'close' : 'ok' : fatigue.factor >= 1 ? 'close' : 'bad'}`}>
      Fatigue factor {factor} at {Number(fatigue.cycles).toPrecision(2)} cycles ({fatigue.material}); life at this load {life}.</p>
    {fatigue.caution && <p className="motion-warning"><AlertTriangle size={12} /> {t(fatigue.caution)}</p>}
    {fatigue.away && <p className="joint-stress-free">{awayLife(fatigue)}</p>}
    <small>{t('Peak stress from {solver}.', { solver: t(solver) })} Stress swings {fatigue.amplitude_mpa.toFixed(1)} MPa about {fatigue.mean_mpa.toFixed(1)} MPa; endurance limit {fatigue.endurance_mpa.toFixed(0)} MPa. <InfoTip about="the fatigue check">{fatigue.note} Endurance limit from {fatigue.endurance_from}.</InfoTip></small>
  </div>;
}

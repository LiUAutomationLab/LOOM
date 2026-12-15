import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Calculator, FileSpreadsheet, FlaskConical, Gauge, Grid3x3, LineChart, Play, Printer, ScatterChart, Square, Table2, Target, Trash2, Plus, Workflow as WorkflowIcon, Cpu, Box, SlidersHorizontal, Parentheses, Layers, Search, Repeat, ChevronDown, ChevronRight, FolderOpen } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { formatVolume } from '../format.js';
import { optimiseTarget, setOptimiseTarget, subscribeOptimiseTarget } from './optimizeTarget.js';
import { fileName, projectGroups, recentModels, studyNote } from './optimizeStart.js';
import { readRecent } from '../workspaceMemory.js';
import { ALGORITHMS, ALGORITHM_NOTES, CLASS_LABEL, DOE_METHODS, bestDesign, columns, defaultStudy, designAssignments, designClass, designsCsv, doeCount, exportName, formatNumber, responseNames, sourceLabel, studyProblems, totalDesigns, valueOf } from './optimizeModel.js';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { takePendingStudy } from '../studyOpen.js';
import { runReport } from './report.js';
import Sensitivity from './Sensitivity.jsx';
import { Correlation, History, Parallel, Scatter } from './Charts.jsx';
import Surface from './Surface.jsx';
import './optimize.css';

const VIEWS = [['workflow', 'Workflow', WorkflowIcon], ['table', 'Design table', Table2], ['scatter', 'Scatter', ScatterChart], ['parallel', 'Parallel', Parentheses], ['history', 'History', LineChart], ['correlation', 'Correlation', Grid3x3], ['sensitivity', 'Sensitivity', Gauge], ['surface', 'Response surface', Layers]];
const GRID_DOE = new Set(['full_factorial', 'central_composite']);
function saveText(text, name, type) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([text], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
const num = v => (v === '' || v === '-' ? v : Number(v));

function Field({ label, children, wide }) { return <label className={`opt-field${wide ? ' wide' : ''}`}><span>{label}</span>{children}</label>; }
function Section({ id, open, onToggle, icon: Icon, title, count, children }) {
  return <details className="opt-section" open={open === id} onToggle={e => { if (e.currentTarget.open !== (open === id)) onToggle(e.currentTarget.open ? id : null); }}>
    <summary><Icon size={15} />{title}{count !== undefined && <em>{count}</em>}</summary><div className="opt-section-body">{children}</div></details>;
}

function Setup({ study, setStudy, info, designs, section, setSection, locked }) {
  const set = (key, value) => setStudy(s => ({ ...s, [key]: value }));
  const patch = (key, i, change) => setStudy(s => ({ ...s, [key]: s[key].map((row, j) => j === i ? { ...row, ...change } : row) }));
  const drop = (key, i) => setStudy(s => ({ ...s, [key]: s[key].filter((_, j) => j !== i) }));
  const used = new Set(study.variables.map(v => v.target)), free = (info?.parameters || []).filter(p => !used.has(p.id));
  const responses = responseNames(study, info, designs), describe = Object.fromEntries((info?.responses || []).map(r => [r.name, r.description]));
  const method = study.algorithm.method, grid = GRID_DOE.has(study.doe.method);
  const addVariable = id => {
    const p = info.parameters.find(x => x.id === id); if (!p) return;
    let name = p.label.replace(/[^A-Za-z0-9_]/g, '_'); while (study.variables.some(v => v.name === name)) name += '_';
    set('variables', [...study.variables, { name, target: p.id, low: p.minimum, high: p.maximum, kind: p.kind, baseline: p.default }]);
  };
  const dis = locked ? { disabled: true } : {};
  return <aside className="opt-setup" aria-label="Study setup">
    <Section id="variables" open={section} onToggle={setSection} icon={SlidersHorizontal} title="Design variables" count={study.variables.length}>
      {study.variables.map((v, i) => <div className="opt-row" key={v.target + i}>
        <input aria-label="Variable name" value={v.name} onChange={e => patch('variables', i, { name: e.target.value })} {...dis} />
        <input aria-label="Lower bound" type="number" step="any" value={v.low} onChange={e => patch('variables', i, { low: num(e.target.value) })} {...dis} />
        <input aria-label="Upper bound" type="number" step="any" value={v.high} onChange={e => patch('variables', i, { high: num(e.target.value) })} {...dis} />
        <button className="icon-button" title="Remove variable" onClick={() => drop('variables', i)} {...dis}><Trash2 size={14} /></button>
        <small>{(info?.parameters || []).find(p => p.id === v.target)?.label || v.target}{v.kind === 'int' ? ' · whole numbers' : ''} · {(info?.parameters || []).find(p => p.id === v.target)?.unit || ''}</small>
      </div>)}
      {free.length > 0 && <select aria-label="Add variable" value="" onChange={e => addVariable(e.target.value)} {...dis}><option value="">+ Add a model parameter…</option>{free.map(p => <option key={p.id} value={p.id}>{p.label} ({formatNumber(p.minimum)} – {formatNumber(p.maximum)} {p.unit})</option>)}</select>}
    </Section>
    <Section id="derived" open={section} onToggle={setSection} icon={Calculator} title="Calculated responses" count={(study.derived || []).length}>
      {(study.derived || []).map((d, i) => <div className="opt-row calc" key={i}>
        <input aria-label="Name" value={d.name} onChange={e => patch('derived', i, { name: e.target.value })} {...dis} />
        <input aria-label="Expression" placeholder="mass_kg / volume_m3" value={d.expression} onChange={e => patch('derived', i, { expression: e.target.value })} {...dis} />
        <button className="icon-button" title="Remove" onClick={() => drop('derived', i)} {...dis}><Trash2 size={14} /></button></div>)}
      <button className="button" onClick={() => set('derived', [...(study.derived || []), { name: 'result' + ((study.derived || []).length + 1), expression: '' }])} {...dis}><Plus size={14} />Add calculation</button> <InfoTip about="calculations">Combine variables and responses, for example <code>mass_kg / volume_m3</code>. Functions: sqrt, abs, min, max, sin, cos, exp, log, pow.</InfoTip>
    </Section>
    <Section id="goals" open={section} onToggle={setSection} icon={Target} title="Objectives & constraints" count={study.objectives.length + study.constraints.length}>
      {study.objectives.map((o, i) => <div className="opt-row goal" key={'o' + i}>
        <select aria-label="Goal" value={o.goal} onChange={e => patch('objectives', i, { goal: e.target.value })} {...dis}><option value="min">Minimise</option><option value="max">Maximise</option></select>
        <select aria-label="Objective response" value={o.response} onChange={e => patch('objectives', i, { response: e.target.value })} {...dis}>{responses.map(r => <option key={r} title={describe[r]}>{r}</option>)}</select>
        <button className="icon-button" title="Remove objective" onClick={() => drop('objectives', i)} {...dis}><Trash2 size={14} /></button></div>)}
      <button className="button" onClick={() => set('objectives', [...study.objectives, { response: responses[0] || 'mass_kg', goal: 'min' }])} {...dis}><Plus size={14} />Add objective</button>
      {[...study.objectives, ...study.constraints].some(g => ['interference_count', 'interference_volume_m3', 'min_clearance_m'].includes(g.response)) && <p className="opt-hint">Interference makes each design slower. <InfoTip about="interference">Interference and clearance compare every part with its neighbours.</InfoTip></p>}
      <h4>Constraints</h4>
      {study.constraints.map((c, i) => <div className="opt-row con" key={'c' + i}>
        <select aria-label="Constraint response" value={c.response} onChange={e => patch('constraints', i, { response: e.target.value })} {...dis}>{responses.map(r => <option key={r}>{r}</option>)}</select>
        <select aria-label="Operator" value={c.op} onChange={e => patch('constraints', i, { op: e.target.value })} {...dis}><option value="<=">≤</option><option value=">=">≥</option></select>
        <input aria-label="Limit" type="number" step="any" value={c.value} onChange={e => patch('constraints', i, { value: num(e.target.value) })} {...dis} />
        <button className="icon-button" title="Remove constraint" onClick={() => drop('constraints', i)} {...dis}><Trash2 size={14} /></button></div>)}
      <button className="button" onClick={() => set('constraints', [...study.constraints, { response: responses[0] || 'mass_kg', op: '<=', value: 0 }])} {...dis}><Plus size={14} />Add constraint</button>
    </Section>
    <Section id="doe" open={section} onToggle={setSection} icon={FlaskConical} title="Design of experiments">
      <Field label="Method"><select value={study.doe.method} onChange={e => set('doe', { ...study.doe, method: e.target.value })} {...dis}>{DOE_METHODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
      <Field label={study.doe.method === 'full_factorial' ? 'Samples (rounded to a full grid)' : 'Samples'}><input type="number" min="1" value={study.doe.method === 'central_composite' ? doeCount(study) : study.doe.samples} onChange={e => set('doe', { ...study.doe, samples: num(e.target.value) })} disabled={locked || study.doe.method === 'central_composite'} /></Field>
      {grid && <p className="opt-hint">{study.doe.method === 'central_composite' ? 'Corners, face centres and the centre point' : 'A full grid'}: {doeCount(study)} designs for {study.variables.length} variables.</p>}
      <Field label="Random seed"><input type="number" value={study.doe.seed} onChange={e => set('doe', { ...study.doe, seed: num(e.target.value) })} {...dis} /></Field>
    </Section>
    <Section id="algorithm" open={section} onToggle={setSection} icon={Cpu} title="Optimiser">
      <Field label="Algorithm"><select value={study.algorithm.method} onChange={e => set('algorithm', { ...study.algorithm, method: e.target.value })} {...dis}>{ALGORITHMS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
      <p className="opt-hint">{ALGORITHM_NOTES[method]}</p>
      {method !== 'none' && <Field label={method === 'simplex' ? 'Evaluations after DOE (at most)' : 'Evaluations after DOE'}><input type="number" min="1" value={study.algorithm.budget} onChange={e => set('algorithm', { ...study.algorithm, budget: num(e.target.value) })} {...dis} /></Field>}
      {(method === 'nsga2' || method === 'random_search' || method === 'surrogate') && <Field label={method === 'surrogate' ? 'Population (a quarter is built per round)' : 'Population'}><input type="number" min="4" value={study.algorithm.population} onChange={e => set('algorithm', { ...study.algorithm, population: num(e.target.value) })} {...dis} /></Field>}
      {method !== 'none' && method !== 'simplex' && <Field label="Random seed"><input type="number" value={study.algorithm.seed} onChange={e => set('algorithm', { ...study.algorithm, seed: num(e.target.value) })} {...dis} /></Field>}
    </Section>
  </aside>;
}

function Node({ id, icon: Icon, title, lines, onClick, tone, active, ports = {} }) {
  const rows = lines.filter(Boolean);
  return <button type="button" data-node={id} className={`opt-node ${tone || ''}${active ? ' active' : ''}`} onClick={onClick}>
    {ports.in && <span className="opt-port in" data-port={`${id}:in`} aria-hidden="true" />}
    <span className="opt-node-head"><Icon size={14} aria-hidden="true" /><span className="opt-node-name">{title}</span></span>
    {rows.length > 0 && <span className="opt-node-body">{rows.map((l, i) => <span key={i} className="opt-node-line">{l}</span>)}</span>}
    {ports.out && <span className="opt-port out" data-port={`${id}:out`} aria-hidden="true" />}
  </button>;
}

/* Curved wires from a card's output port to the next card's input port. They are measured from the page, so they follow the layout
   whatever the font, the window or the number of cards does. */
function Wires({ rootRef, edges, running }) {
  const [shape, setShape] = useState({ width: 0, height: 0, paths: [] });
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const measure = () => {
      const box = root.getBoundingClientRect();
      const centre = key => {
        const el = root.querySelector(`[data-port="${key}"]`);
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return [r.left - box.left + root.scrollLeft + r.width / 2, r.top - box.top + root.scrollTop + r.height / 2];
      };
      const paths = [];
      for (const [from, to, live] of edges) {
        const a = centre(`${from}:out`), b = centre(`${to}:in`);
        if (!a || !b) continue;
        const bend = Math.max(36, (b[0] - a[0]) * 0.5);
        paths.push({ key: `${from}>${to}`, live, d: `M${a[0].toFixed(1)} ${a[1].toFixed(1)} C${(a[0] + bend).toFixed(1)} ${a[1].toFixed(1)} ${(b[0] - bend).toFixed(1)} ${b[1].toFixed(1)} ${b[0].toFixed(1)} ${b[1].toFixed(1)}` });
      }
      const next = { width: root.scrollWidth, height: root.scrollHeight, paths };
      setShape(prev => (JSON.stringify(prev) === JSON.stringify(next) ? prev : next));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(root);
    root.querySelectorAll('.opt-node').forEach(node => observer.observe(node));
    window.addEventListener('resize', measure);
    return () => { observer.disconnect(); window.removeEventListener('resize', measure); };
  });
  return <svg className="opt-wires" width={shape.width} height={shape.height} aria-hidden="true">
    {shape.paths.map(p => <path key={p.key} d={p.d} className={p.live && running ? 'live' : ''} />)}
  </svg>;
}

function Flow({ study, run, sourcePath, setSection }) {
  const rootRef = useRef(null);
  const total = run?.budget || totalDesigns(study), done = run?.count || 0;
  const ok = (run?.designs || []).filter(d => d.status === 'ok').length, failed = (run?.designs || []).filter(d => d.status !== 'ok').length;
  const front = (run?.designs || []).filter(d => designClass(d) === 'front').length;
  const running = run?.state === 'running';
  const hasCalc = (study.derived || []).length > 0, hasConstraints = study.constraints.length > 0;
  // who feeds whom: the variables feed the DOE; the DOE and the optimiser feed the model; the model feeds every result
  const results = [hasCalc && 'calc', 'obj', hasConstraints && 'con'].filter(Boolean);
  const edges = [
    ...study.variables.map(v => [`var:${v.name}`, 'doe', false]),
    ['doe', 'model', true], ['opt', 'model', true],
    ...results.map(r => ['model', r, true]),
  ];
  return <div className="opt-flow" ref={rootRef} role="group" aria-label="Optimisation workflow">
    <Wires rootRef={rootRef} edges={edges} running={running} />
    <div className="opt-col"><div className="opt-col-title">Inputs</div>
      {study.variables.map(v => <Node key={v.name} id={`var:${v.name}`} tone="input" ports={{ out: true }} icon={SlidersHorizontal} title={v.name} lines={[`${formatNumber(Number(v.low))} → ${formatNumber(Number(v.high))}`]} onClick={() => setSection('variables')} />)}
      {!study.variables.length && <Node id="var:none" icon={SlidersHorizontal} title="No variables" lines={['Add one in the setup panel']} tone="warn" onClick={() => setSection('variables')} />}</div>
    <div className="opt-col"><div className="opt-col-title">Sampling</div>
      <Node id="doe" tone="sampling" ports={{ in: true, out: true }} icon={FlaskConical} title="DOE" lines={[DOE_METHODS.find(m => m[0] === study.doe.method)?.[1].split(' (')[0], `${doeCount(study)} designs`]} onClick={() => setSection('doe')} />
      <Node id="opt" tone="sampling" ports={{ out: true }} icon={Cpu} title="Optimiser" lines={study.algorithm.method === 'none' ? ['None', 'DOE only'] : [ALGORITHMS.find(m => m[0] === study.algorithm.method)?.[1].split(' (')[0], `+${study.algorithm.budget} designs`]} onClick={() => setSection('algorithm')} /></div>
    <div className="opt-col"><div className="opt-col-title">Model</div>
      <Node id="model" ports={{ in: true, out: true }} icon={Box} title={sourcePath.split('/').pop()} lines={[run ? `${done} / ${total} evaluated` : 'Rebuilds geometry per design', failed ? `${failed} failed` : run ? `${ok} succeeded` : '']} tone="model" active={running} onClick={() => setSection(null)} /></div>
    <div className="opt-col"><div className="opt-col-title">Results</div>
      {hasCalc && <Node id="calc" tone="result" ports={{ in: true }} icon={Calculator} title="Calculator" lines={study.derived.map(d => d.name)} onClick={() => setSection('derived')} />}
      <Node id="obj" tone="result" ports={{ in: true }} icon={Target} title="Objectives" lines={study.objectives.map(o => `${o.goal === 'max' ? 'max' : 'min'} ${o.response}`)} onClick={() => setSection('goals')} />
      {hasConstraints && <Node id="con" tone="result" ports={{ in: true }} icon={Target} title="Constraints" lines={study.constraints.map(c => `${c.response} ${c.op === '<=' ? '\u2264' : '\u2265'} ${formatNumber(Number(c.value))}`)} onClick={() => setSection('goals')} />}
      {front > 0 && <div className="opt-front-count">{front} on the Pareto front</div>}</div>
  </div>;
}

function DesignTable({ study, designs, selected, onSelect, onExport, saveStudy = null }) {
  const cols = columns(study), [sort, setSort] = useState({ key: 'id', dir: 1 }), [onlyFront, setOnlyFront] = useState(false);
  const rows = useMemo(() => {
    const list = onlyFront ? designs.filter(d => designClass(d) === 'front') : designs;
    return [...list].sort((a, b) => { const x = valueOf(a, sort.key), y = valueOf(b, sort.key); return ((x ?? Infinity) > (y ?? Infinity) ? 1 : (x ?? Infinity) < (y ?? Infinity) ? -1 : 0) * sort.dir; });
  }, [designs, sort, onlyFront]);
  const show = (d, c) => c.key === 'kind' ? sourceLabel(d) : typeof valueOf(d, c.key) === 'number' ? formatNumber(valueOf(d, c.key)) : (valueOf(d, c.key) ?? '–');
  return <div className="opt-table-wrap">
    <div className="opt-controls"><label className="opt-check"><input type="checkbox" checked={onlyFront} onChange={e => setOnlyFront(e.target.checked)} />Pareto front only</label><span className="opt-hint">{rows.length} of {designs.length} designs</span>
      <button className="button" onClick={() => onExport('csv')} title="Download every design with its inputs and responses, for Excel, MATLAB or Python"><FileSpreadsheet size={14} />Export CSV</button>
      <button className="button" onClick={() => onExport('report')} title="Download a report of this run as a web page; print it to PDF from the browser"><Printer size={14} />Report</button>{saveStudy}</div>
    <div className="opt-scroll"><table className="opt-table"><thead><tr><th>Status</th>{cols.map(c => <th key={c.key} className={c.group} aria-sort={sort.key === c.key ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}>
      <button onClick={() => setSort(s => ({ key: c.key, dir: s.key === c.key ? -s.dir : 1 }))}>{c.label}{sort.key === c.key ? (sort.dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>)}</tr></thead>
      <tbody>{rows.map(d => { const cls = designClass(d); return <tr key={d.id} className={d.id === selected ? 'selected' : ''} onClick={() => onSelect(d.id)} title={d.error || ''}>
        <td><span className={`opt-badge c-${cls}`}>{CLASS_LABEL[cls]}</span></td>{cols.map(c => <td key={c.key} className={c.group}>{show(d, c)}</td>)}</tr>; })}</tbody></table></div>
  </div>;
}

function OptimizeStudy({ sourcePath, openPath, onChange, setProblems, setNotice, onApplyDesign: applyToOpen }) {
  const onApplyDesign = sourcePath === openPath ? applyToOpen : null;   // a design can only be written into the model that is open
  const [info, setInfo] = useState(null), [study, setStudy] = useState(null), [run, setRun] = useState(null);
  const [loadError, setLoadError] = useState(''), [attempt, setAttempt] = useState(0);
  const [view, setView] = useState('workflow'), [section, setSection] = useState('variables'), [selected, setSelected] = useState(null), [busy, setBusy] = useState(false);
  const loaded = useRef(false), saveTimer = useRef(null), poll = useRef(null), studyRoot = useRef(null);
  const pollGen = useRef(0);   // bumped on unmount, model change or a new follow: a tick still awaiting its fetch then stops instead of re-arming
  const q = encodeURIComponent(sourcePath);

  const [studyNote, setStudyNote] = useState('');
  // A saved study (Studies > Open in Optimise): its own run from output/ when that is still kept, else the copy the study holds.
  const showStudy = async (pending, runs, alive = () => true) => {
    const wanted = pending.run, title = pending.title || wanted;
    if (runs.some(row => row.id === wanted)) {
      const snap = await api(`/api/optimization/run?id=${wanted}&path=${q}`);
      if (alive()) { setRun(snap); setStudyNote(`Showing run ${wanted} of the study "${title}".`); }
    } else if (pending.snapshot?.designs) {
      setRun(pending.snapshot); setStudyNote(`Showing run ${wanted} as saved in the study "${title}": its working copy in output/optimization is no longer kept.`);
    } else setStudyNote(`The run ${wanted} of the study "${title}" is no longer kept, and the study holds no copy of it.`);
  };
  useEffect(() => {   // a study opened while this screen already shows its model
    const onPending = event => {
      if (event.detail?.path !== sourcePath) return;
      const pending = takePendingStudy(sourcePath);
      if (pending) api('/api/optimization/runs?path=' + q).then(r => showStudy(pending, r.runs)).catch(e => setLoadError(e.message));
    };
    window.addEventListener('mt-study-pending', onPending);
    return () => window.removeEventListener('mt-study-pending', onPending);
  });

  useEffect(() => {   // load parameters, the saved study and the latest run for this model
    let alive = true; loaded.current = false; setLoadError('');
    (async () => {
      try {
        const [p, s, r] = await Promise.all([api('/api/optimization/parameters?path=' + q), api('/api/optimization/study?path=' + q), api('/api/optimization/runs?path=' + q)]);
        if (!alive) return;
        setInfo(p); setStudy(s.study ? { ...defaultStudy(p, sourcePath), ...s.study } : defaultStudy(p, sourcePath));
        const pending = takePendingStudy(sourcePath);   // a study opened from Studies shows its own run
        if (pending) { await showStudy(pending, r.runs, () => alive); loaded.current = true; return; }
        setStudyNote('');
        const chosen = r.runs[0];
        if (chosen) { const snap = await api(`/api/optimization/run?id=${chosen.id}&path=${q}`); if (alive) { setRun(snap); if (snap.state === 'running' || snap.state === 'pending') follow(snap.id); } }   // a run still going when this screen opens keeps updating
        loaded.current = true;
      } catch (e) { if (alive) setLoadError(e.message); }   // say so on screen: a silent failure looked like an endless load
    })();
    return () => { alive = false; pollGen.current += 1; clearTimeout(poll.current); };
  }, [sourcePath, attempt]);

  useEffect(() => {   // keep the study on the server so it survives a reload
    if (!study || !loaded.current || studyProblems(study).length) return undefined;
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => api('/api/optimization/study', { method: 'POST', body: JSON.stringify({ path: sourcePath, study }) }).catch(() => {}), 600);
    return () => clearTimeout(saveTimer.current);
  }, [study]);

  const follow = useCallback(id => {
    clearTimeout(poll.current);
    const gen = ++pollGen.current;
    const tick = async () => {
      try {
        const snap = await api(`/api/optimization/run?id=${id}&path=${q}`);
        if (gen !== pollGen.current) return;   // stopped while this fetch was out
        setRun(snap);
        if (snap.state === 'pending' || snap.state === 'running') poll.current = setTimeout(tick, 700);
        else if (snap.state === 'failed') setProblems?.([snap.message]);
        else setNotice?.(snap.state === 'cancelled' ? 'Optimisation cancelled.' : `Optimisation finished: ${snap.count} designs.`);
      } catch (e) { if (gen === pollGen.current) setProblems?.([e.message]); }
    };
    tick();
  }, [sourcePath]);

  const problems = study ? studyProblems(study) : [];
  const running = run && (run.state === 'pending' || run.state === 'running');
  const start = async () => {
    setBusy(true);
    try {
      const { id } = await api('/api/optimization/start', { method: 'POST', body: JSON.stringify({ study: { ...study, model: sourcePath } }) });
      clearPreview(); setSelected(null); setView(v => (v === 'workflow' ? 'history' : v)); follow(id);
    } catch (e) { setProblems?.([e.message]); } finally { setBusy(false); }
  };
  const cancel = () => api('/api/optimization/cancel', { method: 'POST', body: JSON.stringify({ id: run.id }) }).catch(e => setProblems?.([e.message]));

  const applyDesign = async design => {
    const values = designAssignments(run?.study || study, design, info);
    try {
      await onApplyDesign(values);
      setNotice?.(`Design ${design.id} applied to the model as an unsaved change. Check the 3D view, then Save, or undo.`);
    } catch (e) { setProblems?.([e.message]); }
  };

  // Preview a design in 3D (built once, when it is clicked, never while a run explores), and compare it with the start. Apply is still the only thing that
  // changes the model. The 3D view draws what mt-design-preview carries; null puts the model back.
  const [preview, setPreview] = useState({ state: 'off' }), [compare, setCompare] = useState(false), previewGen = useRef(0);
  const clearPreview = useCallback(() => { previewGen.current += 1; setPreview({ state: 'off' }); window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })); }, []);
  const showPreview = useCallback(async (design, withCompare) => {
    const variables = (run?.study || study)?.variables || [];
    const values = Object.fromEntries(variables.filter(v => v.target && Number.isFinite(design.inputs?.[v.name])).map(v => [v.target, v.kind === 'int' ? Math.round(design.inputs[v.name]) : design.inputs[v.name]]));
    const gen = ++previewGen.current;
    setPreview({ state: 'building', id: design.id });
    try {
      const reply = await api('/api/optimization/preview', { method: 'POST', body: JSON.stringify({ path: sourcePath, values, compare: withCompare }) });
      if (gen !== previewGen.current) return;   // another design was clicked meanwhile
      window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: { label: `Design ${design.id}`, meshes: reply.meshes, baseline: withCompare ? reply.baseline : null, difference: withCompare ? reply.difference : null } }));
      setPreview({ state: 'shown', id: design.id, difference: withCompare ? reply.difference : null });
    } catch (e) { if (gen === previewGen.current) setPreview({ state: 'error', id: design.id, message: e.message }); }
  }, [run, study, sourcePath]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-design-preview', { detail: null })), []);   // leaving Optimise puts the model back
  const firstOpen = useRef(true);
  useEffect(() => { if (firstOpen.current) { firstOpen.current = false; return; } clearPreview(); }, [openPath]);   // another model opened: a preview must not stay drawn over it
  useEffect(() => {   // clicking a design (a row, a chart point, Select best) shows it: one build, kept by the server, and only when no run is going
    const design = (run?.designs || []).find(d => d.id === selected);
    if (!design || design.status !== 'ok' || running) return;
    showPreview(design, compare);
  }, [selected]);   // eslint-disable-line react-hooks/exhaustive-deps

  const exportRun = kind => {
    if (!run?.designs?.length) { setNotice?.('Nothing to export yet. Run the study first.'); return; }
    const stem = exportName(sourcePath, run.study, run.id);
    if (kind === 'csv') { saveText('\ufeff' + designsCsv(run.study, run.designs), stem + '.csv', 'text/csv;charset=utf-8'); setNotice?.(`Saved ${stem}.csv: ${run.designs.length} designs.`); }
    else { saveText(runReport({ run, info, modelName: sourcePath.split('/').pop() }), stem + '-report.html', 'text/html;charset=utf-8'); setNotice?.(`Saved ${stem}-report.html. Open it in a browser and print it to get a PDF.`); }
  };

  useEffect(() => {   // the Optimise ribbon (Study, Run, Results) sends its commands here
    const onCommand = event => {
      const command = event.detail?.command || '';
      if (!study || !studyRoot.current?.isConnected || studyRoot.current.offsetParent === null) return;   // the window may keep more than one Optimise page; only the one on screen answers the ribbon (a hidden copy started a second run)
      if (command.startsWith('view:')) setView(command.slice(5));
      else if (command.startsWith('section:')) setSection(command.slice(8));
      else if (command === 'run') {
        if (running) { setProblems?.([`A run is already in progress on ${sourcePath.split('/').pop()} (${run.count} of ${run.budget} designs). Cancel it or wait for it to finish.`]); return; }   // say so instead of ignoring the click
        if (problems.length) setProblems?.(problems); else start();
      }
      else if (command === 'cancel') { if (running) cancel(); }
      else if (command.startsWith('export:')) exportRun(command.slice(7));
      else if (command === 'best') {
        const best = bestDesign(run?.designs || [], run?.study || study);
        if (best) { setSelected(best.id); setNotice?.(`Design ${best.id} is the best feasible design so far.`); } else setNotice?.('No feasible design yet. Run the study first.');
      } else if (command === 'apply') {
        const design = (run?.designs || []).find(d => d.id === selected);
        if (!design || design.status !== 'ok') setNotice?.('Select a design first: click a row in the design table or a point in a chart, or use Select best.');
        else if (!onApplyDesign) setNotice?.(sourcePath !== openPath ? `This study is bound to ${sourcePath.split('/').pop()}, which is not the open model. Open it to apply a design.` : 'Finish the current edit first.');
        else applyDesign(design);
      }
    };
    window.addEventListener('mt-opt-command', onCommand);
    return () => window.removeEventListener('mt-opt-command', onCommand);
  });

  if (!study && loadError) {
    const oldServer = /unknown endpoint/i.test(loadError);
    return <div className="opt-root"><div className="opt-empty" role="alert">
      <p><strong>The optimisation setup could not be loaded.</strong></p>
      <p>{oldServer ? 'This Studio server does not have the optimisation API. It is most likely an older server that was started before this feature was added. Stop it and start Studio again, then retry.' : loadError}</p>
      {oldServer && <p className="opt-hint">Server answered: {loadError}</p>}
      <button className="button" onClick={() => setAttempt(n => n + 1)}>Retry</button></div></div>;
  }
  if (!study) return <div className="opt-root"><p className="opt-empty">Loading optimisation setup…</p></div>;
  const designs = run?.designs || [], runStudy = run?.study || study, hasDesigns = designs.length > 0;
  const chosen = designs.find(d => d.id === selected);
  const chart = { study: runStudy, designs, selected, onSelect: setSelected };
  return <div className="opt-root" ref={studyRoot}>
    <header className="opt-bar">
      <input className="opt-title" aria-label="Study name" value={study.name} onChange={e => setStudy(s => ({ ...s, name: e.target.value }))} disabled={running} />
      <button type="button" className="opt-target" onClick={onChange} disabled={running} title={running ? 'A run is going: cancel it or let it finish before changing the model' : 'Choose a different model for this study'}><Box size={14} aria-hidden="true" /><span>Model: <strong>{sourcePath.split('/').pop()}</strong></span><Repeat size={13} aria-hidden="true" /><span className="opt-target-change">Change</span></button>
      <h2 className="opt-heading">{VIEWS.find(v => v[0] === view)?.[1]}</h2>
      <div className="opt-run">
        {run && <span className={`opt-state s-${run.state}`}>{run.state === 'running' ? `Running ${run.count} / ${run.budget}` : run.state === 'done' ? `Done · ${run.count} designs` : run.state}</span>}
        {running && <span className="opt-state">Use Run → Cancel in the ribbon to stop</span>}
      </div>
    </header>
    {run && <div className="opt-progress" role="progressbar" aria-valuemin="0" aria-valuemax={run.budget} aria-valuenow={run.count}><div style={{ width: `${Math.min(100, run.count / run.budget * 100)}%` }} /></div>}
    {problems.length > 0 && <ul className="opt-problems" role="alert">{problems.map(p => <li key={p}>{p}</li>)}</ul>}
    <div className="opt-body">
      <main className="opt-main">
        {studyNote && <p className="opt-study-note" role="status">{studyNote} <button type="button" className="button" onClick={() => setStudyNote('')}>Dismiss</button></p>}
        {view === 'workflow' && <><Flow study={study} run={run} sourcePath={sourcePath} setSection={setSection} />
          {!hasDesigns && <p className="opt-empty">No results yet. Press <strong>Run</strong>. <InfoTip about="a run">The DOE samples the design space{study.algorithm.method === 'none' ? '.' : ', then the optimiser searches for better designs.'} Each design rebuilds the model's solids and measures them.</InfoTip></p>}
          {hasDesigns && <Summary study={runStudy} designs={designs} onSelect={d => { setSelected(d); setView('table'); }} />}</>}
        {view !== 'workflow' && !hasDesigns && <p className="opt-empty">No results yet. Run the study first.</p>}
        {hasDesigns && view === 'table' && <DesignTable study={runStudy} designs={designs} selected={selected} onSelect={setSelected} onExport={exportRun}
          saveStudy={<SaveStudyButton workspace="optimise" path={sourcePath} run={run?.id} className="button" disabled={run?.state === 'running'} />} />}
        {hasDesigns && view === 'scatter' && <Scatter {...chart} />}
        {hasDesigns && view === 'parallel' && <Parallel {...chart} />}
        {hasDesigns && view === 'history' && <History {...chart} />}
        {hasDesigns && view === 'correlation' && <Correlation study={runStudy} designs={designs} />}
        {hasDesigns && view === 'sensitivity' && <Sensitivity key={run.id} study={runStudy} designs={designs} />}
        {hasDesigns && view === 'surface' && <Surface key={run.id} run={run} sourcePath={sourcePath} setProblems={setProblems} setNotice={setNotice} locked={running}
          onVerified={(snap, id) => { setRun(snap); setSelected(id); }}
          onApplyDesign={onApplyDesign ? inputs => onApplyDesign(designAssignments(run.study, { inputs }, info)) : null} />}
        {chosen && <div className="opt-selected"><strong>Design {chosen.id}</strong> · {CLASS_LABEL[designClass(chosen)]}
          {runStudy.variables.map(v => <span key={v.name}>{v.name} = {formatNumber(chosen.inputs[v.name])}</span>)}
          {runStudy.objectives.map(o => <span key={o.response}>{o.response} = {formatNumber(chosen.outputs?.[o.response])}</span>)}
          {chosen.error && <span className="err">{chosen.error}</span>}
          {chosen.status === 'ok' && <button className="button primary" disabled={!onApplyDesign} title={onApplyDesign ? 'Write these values into the model as an unsaved change' : sourcePath !== openPath ? "Open this study's model to apply a design" : 'Finish the current edit first'} onClick={() => { clearPreview(); applyDesign(chosen); }}>Apply to model</button>}</div>}
        {chosen && chosen.status === 'ok' && <div className="opt-preview" role="status">
          {preview.state === 'building' && preview.id === chosen.id && <span>Building design {chosen.id} to show it…</span>}
          {preview.state === 'shown' && preview.id === chosen.id && <span><b>Showing design {chosen.id} in 3D</b> · not applied</span>}
          {preview.state === 'shown' && preview.id === chosen.id && !document.querySelector('.three-scene canvas') && <span className="opt-hint">The 3D view has nothing open to draw in. <button type="button" className="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: sourcePath } }))}>Open {sourcePath.split('/').pop()}</button></span>}
          {preview.state === 'error' && preview.id === chosen.id && <span className="err">Design {chosen.id} could not be shown: {preview.message}</span>}
          {(preview.state === 'off' || preview.id !== chosen.id) && <span>Design {chosen.id} is not shown in 3D.</span>}
          {running ? <span className="opt-hint">Previews wait until the run ends.</span> : <>
            {(preview.state === 'off' || preview.id !== chosen.id || preview.state === 'error') && <button type="button" className="button" onClick={() => showPreview(chosen, compare)}>Preview in 3D</button>}
            <label className="opt-inline"><input type="checkbox" checked={compare} onChange={e => { setCompare(e.target.checked); if (preview.state === 'shown' || preview.state === 'building') showPreview(chosen, e.target.checked); }} />Compare with the start</label>
            {preview.state !== 'off' && <button type="button" className="button" onClick={clearPreview}>Stop preview</button>}
            {!document.querySelector('.split-view') && <button type="button" className="button" title="Optimise and the 3D view side by side" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:view:split' } }))}>Show in 3D</button>}
          </>}
        </div>}
        {chosen && compare && preview.state === 'shown' && preview.id === chosen.id && <table className="opt-compare" aria-label={`Design ${chosen.id} against the start`}>
          <thead><tr><th>Parameter</th><th>Start</th><th>Design {chosen.id}</th></tr></thead>
          <tbody>{runStudy.variables.map(v => <tr key={v.name}><td>{v.name}</td><td>{formatNumber(v.baseline)}</td><td>{formatNumber(chosen.inputs[v.name])}</td></tr>)}</tbody>
          <tfoot><tr><td colSpan={3}>{preview.difference?.exact
            ? <>In 3D: <span className="opt-removed">red is removed</span>{preview.difference.removed_volume ? ` (${formatVolume(preview.difference.removed_volume, 'cm', 0)})` : ''}, <span className="opt-added">green is added</span>{preview.difference.added_volume ? ` (${formatVolume(preview.difference.added_volume, 'cm', 0)})` : ''}; the start is faint.</>
            : <>The start is shown faint; the removed and added material could not be coloured ({preview.difference?.why || 'no exact difference'}).</>}
            {preview.difference?.not_compared > 0 && ` ${preview.difference.not_compared} bod${preview.difference.not_compared === 1 ? 'y was' : 'ies were'} not compared (made by a pattern or a library class).`}</td></tr></tfoot>
        </table>}
      </main>
      <Setup study={study} setStudy={setStudy} info={info} designs={designs} section={section} setSection={setSection} locked={running} />
    </div>
  </div>;
}

function Summary({ study, designs, onSelect }) {
  const front = designs.filter(d => designClass(d) === 'front');
  const infeasible = designs.filter(d => d.status === 'ok' && !d.feasible).length, failed = designs.filter(d => d.status !== 'ok').length;
  const best = study.objectives.length === 1 && front.length ? front[0] : null;
  return <section className="opt-summary" aria-label="Result summary">
    <div className="opt-stat"><b>{designs.length}</b><span>designs</span></div>
    <div className="opt-stat"><b>{front.length}</b><span>on the Pareto front</span></div>
    <div className="opt-stat"><b>{infeasible}</b><span>break a constraint</span></div>
    <div className="opt-stat"><b>{failed}</b><span>failed to build</span></div>
    {best && <button className="button" onClick={() => onSelect(best.id)}>Best design: #{best.id} · {study.objectives[0].response} = {formatNumber(best.outputs[study.objectives[0].response])}</button>}
  </section>;
}

/* The start page (no model chosen yet): the open model first, your studies to continue, small examples to try, and every other model
   behind a search, three recent ones, and a folded list by project. Nothing is loaded, started or followed until one is chosen. */
function Chooser({ openPath, current, onPick, onCancel }) {
  const [data, setData] = useState(null), [error, setError] = useState(''), [query, setQuery] = useState(''), [all, setAll] = useState(false), [open, setOpen] = useState({}), [trying, setTrying] = useState('');
  useEffect(() => { let alive = true; api('/api/optimization/studies').then(r => { if (alive) setData(r); }).catch(e => { if (alive) setError(e.message); }); return () => { alive = false; }; }, []);
  const models = data?.models || [];
  const openModel = openPath ? models.find(model => model.path === openPath) : null;
  const recent = useMemo(() => recentModels({ models, recent: readRecent(), openPath }), [models, openPath]);
  const groups = useMemo(() => projectGroups(models, query), [models, query]);
  const searching = Boolean(query.trim());
  const flip = key => setOpen(state => ({ ...state, [key]: !state[key] }));
  const tryExample = async example => {
    setTrying(example.id);
    try { const result = await api('/api/optimization/example', { method: 'POST', body: JSON.stringify({ id: example.id }) }); onPick(result.model); }
    catch (e) { setError(e.message); setTrying(''); }
  };
  const row = model => <li key={model.path}><button type="button" className={`opt-pick-row${model.path === current ? ' current' : ''}`} onClick={() => onPick(model.path)} title={model.path}>
    <Box size={13} aria-hidden="true" /><span>{model.name}</span>{model.part && <em className="opt-tag">part</em>}<small>{model.parameters.length} parameter{model.parameters.length === 1 ? '' : 's'}</small><b>Choose</b></button></li>;
  return <div className="opt-root"><div className="opt-chooser opt-start" role="region" aria-label="Choose a model to optimise">
    <h2>Optimise</h2>
    <p className="opt-hint">A study varies a model's parameters to meet your goals.</p>
    {openPath && <div className="opt-hero">
      <Box size={22} aria-hidden="true" />
      <div className="opt-hero-text"><b>{fileName(openPath)}</b>
        <small>{openModel ? `Open now · ${openModel.parameters.length} parameter${openModel.parameters.length === 1 ? '' : 's'} to vary` : data ? 'Open now · it has no parameters to vary yet: add one in its parameters section' : 'Open now'}</small>
        {openModel && <span className="opt-chips">{openModel.parameters.slice(0, 3).map(name => <i key={name}>{name}</i>)}{openModel.parameters.length > 3 && <i>+{openModel.parameters.length - 3}</i>}</span>}</div>
      <button type="button" className="button primary" disabled={Boolean(data) && !openModel} onClick={() => onPick(openPath)}>Start a study</button>
    </div>}
    <div className="opt-cards">
      <section className="opt-card" aria-label="Continue a study"><h3><Play size={14} aria-hidden="true" />Continue a study</h3>
        {!data ? <p className="opt-hint">Loading…</p> : data.studies.length ? <ul>{data.studies.slice(0, 4).map(study => <li key={study.model}>
          <button type="button" className="opt-card-row" onClick={() => onPick(study.model)} title={study.model}><span>{fileName(study.model).replace(/\.mt$/, '')}</span><small>{studyNote(study)}</small><b>Open</b></button></li>)}</ul>
          : <p className="opt-hint">No studies yet: start one above, or try an example.</p>}</section>
      <section className="opt-card" aria-label="Try an example"><h3><FlaskConical size={14} aria-hidden="true" />Try an example</h3>
        {data && <ul>{data.examples.map(example => <li key={example.id}><button type="button" className="opt-card-row" disabled={Boolean(trying)} onClick={() => tryExample(example)} title={example.model}>
          <span>{example.title}</span><b>{trying === example.id ? 'Opening…' : 'Try'}</b></button></li>)}</ul>}</section>
    </div>
    <h3 className="opt-section">Or choose another model</h3>
    <div className="opt-search-row">
      <label className="opt-search"><Search size={14} aria-hidden="true" /><input type="search" aria-label="Search models" placeholder="Search models and parts with parameters…" value={query} onChange={e => setQuery(e.target.value)} /></label>
      <button type="button" className="button" title="Open an .mt file from your computer (as File > Open)" onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:open-file' } }))}><FolderOpen size={14} aria-hidden="true" />Open a file…</button>
    </div>
    {error && <p className="opt-hint" role="alert">{error}</p>}
    {!searching && !all && <ul className="opt-pick-list">{recent.map(row)}</ul>}
    {!searching && !all && models.length > recent.length && <button type="button" className="opt-show-all" onClick={() => setAll(true)}><ChevronDown size={13} aria-hidden="true" />Show all models ({models.filter(model => !model.part).length} models, {models.filter(model => model.part).length} parts, by project)</button>}
    {(searching || all) && <div className="opt-groups">
      {data && !groups.length && <p className="opt-hint">No model with parameters matches “{query}”.</p>}
      {groups.map(group => { const unfolded = searching || open[group.project];
        return <section key={group.project}>
          <button type="button" className="opt-group-head" aria-expanded={unfolded} onClick={() => flip(group.project)}>{unfolded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<span>{group.project}</span>
            <small>{group.models.length} model{group.models.length === 1 ? '' : 's'}{group.parts.length ? ` · ${group.parts.length} part${group.parts.length === 1 ? '' : 's'}` : ''}</small></button>
          {unfolded && <ul className="opt-pick-list opt-indent">{group.models.map(row)}
            {group.parts.length > 0 && <li><button type="button" className="opt-group-head opt-parts-head" aria-expanded={searching || Boolean(open[`${group.project}/parts`])} onClick={() => flip(`${group.project}/parts`)}>
              {searching || open[`${group.project}/parts`] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<span>Parts of {group.project}</span><small>optimise one part on its own</small></button>
              {(searching || open[`${group.project}/parts`]) && <ul className="opt-pick-list opt-indent">{group.parts.map(row)}</ul>}</li>}
          </ul>}
        </section>; })}
      {!searching && <button type="button" className="opt-show-all" onClick={() => setAll(false)}><ChevronRight size={13} aria-hidden="true" />Show fewer</button>}
    </div>}
    {current && onCancel && <button type="button" className="button" onClick={onCancel}>Keep {fileName(current)}</button>}
  </div></div>;
}

/** The Optimise screen. It never attaches to whatever model is open: the user chooses the model, and only then is its study loaded. */
export default function OptimizeWorkspace({ sourcePath, setProblems, setNotice, onApplyDesign }) {
  const [target, setTarget] = useState(optimiseTarget), [choosing, setChoosing] = useState(false);
  useEffect(() => subscribeOptimiseTarget(setTarget), []);
  useEffect(() => {   // with no model chosen, the ribbon's Run says why it did nothing
    if (target) return undefined;
    const onCommand = e => {
      const c = e.detail?.command || '';
      if (c === 'run') setProblems?.(['Choose a model first. In the Optimise screen pick the model or part this study runs on, then press Run again.']);
      else if (c !== 'cancel') setNotice?.('Choose a model first: nothing is loaded until you do.');
    };
    window.addEventListener('mt-opt-command', onCommand);
    return () => window.removeEventListener('mt-opt-command', onCommand);
  }, [target, setProblems, setNotice]);
  if (!target || choosing) return <Chooser openPath={sourcePath} current={target} onPick={p => { setOptimiseTarget(p); setChoosing(false); }} onCancel={target ? () => setChoosing(false) : null} />;
  return <OptimizeStudy key={target} sourcePath={target} openPath={sourcePath} onChange={() => setChoosing(true)} setProblems={setProblems} setNotice={setNotice} onApplyDesign={onApplyDesign} />;
}

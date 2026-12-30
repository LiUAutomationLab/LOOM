import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Shapes, LayoutGrid, Calculator, FileSpreadsheet, FlaskConical, Gauge, Grid3x3, LineChart, Play, Printer, ScatterChart, Square, Table2, Target, Trash2, Plus, Workflow as WorkflowIcon, Cpu, Box, SlidersHorizontal, Parentheses, Layers, Search, Repeat, ChevronDown, ChevronRight, FolderOpen, FileText } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { t, useLanguage } from '../i18n/index.js';
import { formatVolume } from '../format.js';
import { optimiseTarget, setOptimiseTarget, subscribeOptimiseTarget, takePendingSweep } from './optimizeTarget.js';
import { fileName, projectGroups, recentModels, studyNote } from './optimizeStart.js';
import { readRecent } from '../workspaceMemory.js';
import { BeforeRun, FittedChoice, FittedTable } from './FittedResult.jsx';
import { FITTED_USUAL, QUICK_RUN, QUICK_TABLE, beforeRun, bestOf, fittedSaid, solvedBy, solvedText, usesQuick, ALGORITHMS, ALGORITHM_NOTES, CLASS_LABEL, DOE_METHODS, ONE_GOAL, SEEDLESS, columns, configurationOf, defaultStudy, designAssignments, designClass, designsCsv, doeCount, exportName, extraSeconds, formatNumber, formatSeconds, mergeRun, responseGroups, responseInfo, shownInput, sourceLabel, startRange, studyProblems, totalDesigns, unitsFor, valueOf } from './optimizeModel.js';
import { CheckPanel, CompareRuns, DecisionPanel, HowSure, Margins, RunBar, StoppedBanner } from './RunPanels.jsx';
import { keepSession, sendPreview, sessionOf } from './optimizeSession.js';
import PanelHandle from '../PanelHandle.jsx';
import usePanelSize from '../usePanelSize.js';
import { useActive } from '../Slots.jsx';
import { publishWorkspaceTab, showWorkspaceTab } from '../workspaceTabs.js';
import SaveStudyButton from '../SaveStudyButton.jsx';
import { takePendingStudy } from '../studyOpen.js';
import { runReport } from './report.js';
import Sensitivity from './Sensitivity.jsx';
import { Correlation, History, Parallel, Scatter, ScatterMatrix } from './Charts.jsx';
import { Clusters, Pareto3D, SomMap } from './Groups.jsx';
import Surface from './Surface.jsx';
import './optimize.css';

// The result views, in the strip under the 3D view
const VIEWS = [['workflow', 'Workflow', WorkflowIcon], ['table', 'Design table', Table2], ['scatter', 'Scatter', ScatterChart], ['matrix', 'Scatter matrix', Grid3x3], ['parallel', 'Parallel', Parentheses], ['pareto3d', '3D trade-off', Box], ['groups', 'Groups', Shapes], ['som', 'Map (SOM)', LayoutGrid], ['history', 'History', LineChart], ['correlation', 'Correlation', Grid3x3], ['sensitivity', 'Sensitivity', Gauge], ['surface', 'Response surface', Layers]];
const GRID_DOE = new Set(['full_factorial', 'central_composite']);
function saveText(text, name, type) {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([text], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
const tidy = v => (typeof v === 'number' && Number.isFinite(v) ? Number(v.toPrecision(10)) : v);   // 2.4, not 2.4000000000000004
const num = v => (v === '' || v === '-' ? v : Number(v));

function Field({ label, children, wide }) { return <label className={`opt-field${wide ? ' wide' : ''}`}><span>{label}</span>{children}</label>; }
function Section({ id, open, onToggle, icon: Icon, title, count, children }) {
  return <details className="opt-section" open={open === id} onToggle={e => { if (e.currentTarget.open !== (open === id)) onToggle(e.currentTarget.open ? id : null); }}>
    <summary><Icon size={15} />{title}{count !== undefined && <em>{count}</em>}</summary><div className="opt-section-body">{children}</div></details>;
}

/* A variable's range drawn over the model's allowed values (P4, OPT-010): the bar is the allowed span, the filled part the search range, the tick
   the model's own value. */
function DomainBar({ v, p }) {
  if (!p || !(p.maximum > p.minimum) || v.kind === 'set' || v.kind === 'choice') return null;
  const at = x => Math.max(0, Math.min(100, (Number(x) - p.minimum) / (p.maximum - p.minimum) * 100));
  const outside = Number(v.low) < p.minimum - 1e-12 || Number(v.high) > p.maximum + 1e-12;
  return <span className={`opt-domain${outside ? ' bad' : ''}`} title={`${p.declared ? t('Allowed') : t('Suggested')}: ${formatNumber(p.minimum)} to ${formatNumber(p.maximum)} ${p.unit || ''}`}>
    <i style={{ left: `${at(v.low)}%`, width: `${Math.max(1, at(v.high) - at(v.low))}%` }} /><b style={{ left: `${at(p.default)}%` }} />
    <small>{formatNumber(p.minimum)}</small><small>{formatNumber(p.maximum)}</small></span>;
}

const KINDS = [['real', 'Range'], ['int', 'Whole numbers'], ['set', 'Listed values']];

function VariableRow({ v, p, configurations, patch, drop, dis }) {
  const setKind = kind => {
    if (kind === 'set') patch({ kind, values: v.values?.length ? v.values : [v.low, v.baseline ?? (Number(v.low) + Number(v.high)) / 2, v.high].map(Number).filter((x, i, all) => Number.isFinite(x) && all.indexOf(x) === i) });
    else patch({ kind, ...(kind === 'int' ? { low: Math.ceil(Number(v.low)), high: Math.floor(Number(v.high)) } : {}) });
  };
  if (v.kind === 'choice') return <div className="opt-row choice">
    <input aria-label={t('Variable name')} value={v.name} onChange={e => patch({ name: e.target.value })} {...dis} />
    <span className="opt-options">{configurations.map(name => <label key={name} className="opt-inline"><input type="checkbox" checked={(v.options || []).includes(name)} {...dis}
      onChange={e => patch({ options: e.target.checked ? [...(v.options || []), name] : (v.options || []).filter(x => x !== name) })} />{name}</label>)}</span>
    <button className="icon-button" title={t('Remove variable')} onClick={drop} {...dis}><Trash2 size={14} /></button>
    <small>{t('Chooses one of the model\'s configurations for each design')}</small></div>;
  return <div className="opt-row">
    <input aria-label={t('Variable name')} value={v.name} onChange={e => patch({ name: e.target.value })} {...dis} />
    {v.kind === 'set'
      ? <input className="opt-values" aria-label={t('Values to choose from')} value={(v.values || []).join(', ')} placeholder="3, 4, 6" {...dis}
          onChange={e => patch({ values: e.target.value.split(/[,;\s]+/).filter(Boolean).map(Number).filter(Number.isFinite) })} />
      : <><input aria-label={t('Lower bound')} type="number" step={v.kind === 'int' ? 1 : 'any'} value={tidy(v.low)} onChange={e => patch({ low: num(e.target.value) })} {...dis} />
        <input aria-label={t('Upper bound')} type="number" step={v.kind === 'int' ? 1 : 'any'} value={tidy(v.high)} onChange={e => patch({ high: num(e.target.value) })} {...dis} /></>}
    <button className="icon-button" title={t('Remove variable')} onClick={drop} {...dis}><Trash2 size={14} /></button>
    <small><select aria-label={t('Kind of values')} className="opt-kind" value={v.kind || 'real'} onChange={e => setKind(e.target.value)} {...dis}>{KINDS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select>
      {p?.label || v.target}{p?.unit ? ` · ${p.unit}` : ''}</small>
    <DomainBar v={v} p={p} />
  </div>;
}

/** A response picker grouped by where the number comes from and what it costs a design (P5, OPT-064). */
function ResponseSelect({ value, groups, onChange, label, dis }) {
  const known = groups.some(g => g.rows.some(r => r.name === value));
  return <select aria-label={label} value={value} onChange={e => onChange(e.target.value)} {...dis}>
    {!known && <option value={value}>{value}</option>}
    {groups.map(g => <optgroup key={g.label} label={t(g.label)}>{g.rows.map(r => <option key={r.name} value={r.name} title={t(r.about || '')}>{r.name}{r.unit ? ` (${r.unit})` : ''}</option>)}</optgroup>)}
  </select>;
}

function UnitSelect({ row, siUnit, onChange, dis }) {
  const units = unitsFor(siUnit);
  if (!units) return null;
  return <select aria-label={t('Unit')} className="opt-unit" value={row.unit || siUnit} {...dis}
    onChange={e => onChange(e.target.value === siUnit && !row.unit ? {} : { unit: e.target.value, entered: Number(row.entered ?? row.value), value: Number(row.entered ?? row.value) })}>
    {units.map(([u]) => <option key={u} value={u}>{u}</option>)}</select>;
}

function Setup({ study, setStudy, info, designs, section, setSection, locked, sourcePath, setProblems }) {
  const set = (key, value) => setStudy(s => ({ ...s, [key]: value }));
  const patch = (key, i, change) => setStudy(s => ({ ...s, [key]: s[key].map((row, j) => j === i ? { ...row, ...change } : row) }));
  const drop = (key, i) => setStudy(s => ({ ...s, [key]: s[key].filter((_, j) => j !== i) }));
  const used = new Set(study.variables.map(v => v.target)), free = (info?.parameters || []).filter(p => !used.has(p.id));
  const groups = responseGroups(study, info, designs), first = groups[0]?.rows[0]?.name || 'mass_kg';
  const method = study.algorithm.method, grid = GRID_DOE.has(study.doe.method), configurations = info?.configurations || [];
  const param = v => (info?.parameters || []).find(p => p.id === v.target);
  const addVariable = id => {
    if (id === '__configuration') { set('variables', [...study.variables, { name: 'configuration', target: 'configuration', kind: 'choice', options: configurations.slice(0, 4) }]); return; }
    const p = info.parameters.find(x => x.id === id); if (!p) return;
    let name = p.label.replace(/[^A-Za-z0-9_]/g, '_'); while (study.variables.some(v => v.name === name)) name += '_';
    const [low, high] = startRange(p);
    set('variables', [...study.variables, { name, target: p.id, low, high, kind: p.kind, baseline: Math.min(Math.max(p.default, low), high) }]);
  };
  const shown = row => row.entered ?? row.value;
  const setLimit = (key, i, row, text) => { const n = num(text); patch(key, i, row.unit ? { entered: n, value: n } : { value: n }); };
  const extra = extraSeconds(study, info);
  const dis = locked ? { disabled: true } : {};
  const algo = study.algorithm, setAlgo = change => set('algorithm', { ...algo, ...change });
  return <div className="opt-setup" role="group" aria-label={t('Study setup')}>
    <Section id="variables" open={section} onToggle={setSection} icon={SlidersHorizontal} title={t('Design variables')} count={study.variables.length}>
      {study.variables.map((v, i) => <VariableRow key={v.target + i} v={v} p={param(v)} configurations={configurations} patch={change => patch('variables', i, change)} drop={() => drop('variables', i)} dis={dis} />)}
      {(free.length > 0 || (configurations.length > 1 && !used.has('configuration'))) && <select aria-label={t('Add variable')} value="" onChange={e => addVariable(e.target.value)} {...dis}><option value="">{t('+ Add a model parameter…')}</option>
        {free.map(p => <option key={p.id} value={p.id}>{p.label} ({formatNumber(p.minimum)} – {formatNumber(p.maximum)} {p.unit})</option>)}
        {configurations.length > 1 && !used.has('configuration') && <option value="__configuration">{t('Choose between configurations ({n})', { n: configurations.length })}</option>}</select>}
    </Section>
    <Section id="derived" open={section} onToggle={setSection} icon={Calculator} title={t('Calculated responses')} count={(study.derived || []).length}>
      {(study.derived || []).map((d, i) => <div className="opt-row calc" key={i}>
        <input aria-label={t('Name')} value={d.name} onChange={e => patch('derived', i, { name: e.target.value })} {...dis} />
        <input aria-label={t('Expression')} placeholder={t('mass_kg / volume_m3')} value={d.expression} onChange={e => patch('derived', i, { expression: e.target.value })} {...dis} />
        <button className="icon-button" title={t('Remove')} onClick={() => drop('derived', i)} {...dis}><Trash2 size={14} /></button></div>)}
      <button className="button" onClick={() => set('derived', [...(study.derived || []), { name: 'result' + ((study.derived || []).length + 1), expression: '' }])} {...dis}><Plus size={14} />{t('Add calculation')}</button> <InfoTip about={t('calculations')}>{t('Combine variables and responses, for example mass_kg / volume_m3. Functions: sqrt, abs, min, max, sin, cos, exp, log, pow.')}</InfoTip>
    </Section>
    <Section id="goals" open={section} onToggle={setSection} icon={Target} title={t('Objectives & constraints')} count={study.objectives.length + study.constraints.length}>
      {study.objectives.map((o, i) => { const unit = responseInfo(info, o.response)?.unit; return <div className="opt-row goal" key={'o' + i}>
        <select aria-label={t('Goal')} value={o.goal} onChange={e => patch('objectives', i, { goal: e.target.value, ...(e.target.value === 'target' && o.value === undefined ? { value: 0 } : {}) })} {...dis}><option value="min">{t('Minimise')}</option><option value="max">{t('Maximise')}</option><option value="target">{t('Come close to')}</option></select>
        <ResponseSelect label={t('Objective response')} value={o.response} groups={groups} onChange={r => patch('objectives', i, { response: r, unit: undefined, entered: undefined })} dis={dis} />
        {o.goal === 'target' && <><input aria-label={t('Target value')} type="number" step="any" value={shown(o) ?? ''} onChange={e => setLimit('objectives', i, o, e.target.value)} {...dis} />
          <UnitSelect row={o} siUnit={unit} onChange={change => patch('objectives', i, change)} dis={dis} /></>}
        <button className="icon-button" title={t('Remove objective')} onClick={() => drop('objectives', i)} {...dis}><Trash2 size={14} /></button></div>; })}
      <button className="button" onClick={() => set('objectives', [...study.objectives, { response: first, goal: 'min' }])} {...dis}><Plus size={14} />{t('Add objective')}</button>
      {extra > 0 && <p className="opt-hint">{t('The goals and limits add about {time} to each design.', { time: formatSeconds(extra) })} <InfoTip about={t('slow responses')}>{t('Part-against-part responses compare every part with its neighbours; checks run the Studio\'s check on every design.')}</InfoTip></p>}
      {[...study.objectives, ...study.constraints].some(g => g.response === 'mass_kg') && designs.some(d => d.status === 'ok' && d.outputs?.mass_kg === 0) && <p className="opt-hint">{t('Mass is 0 for these designs: give the model a material (Properties), or use volume instead.')}</p>}
      <h4>{t('Constraints')}</h4>
      {study.constraints.map((c, i) => { const unit = responseInfo(info, c.response)?.unit; return <div className="opt-row con" key={'c' + i}>
        <ResponseSelect label={t('Constraint response')} value={c.response} groups={groups} onChange={r => patch('constraints', i, { response: r, unit: undefined, entered: undefined })} dis={dis} />
        <select aria-label={t('Operator')} value={c.op} onChange={e => patch('constraints', i, { op: e.target.value })} {...dis}><option value="<=">≤</option><option value=">=">≥</option><option value="=">=</option></select>
        <input aria-label={t('Limit')} type="number" step="any" value={shown(c)} onChange={e => setLimit('constraints', i, c, e.target.value)} {...dis} />
        <UnitSelect row={c} siUnit={unit} onChange={change => patch('constraints', i, change)} dis={dis} />
        {c.op === '=' && <input aria-label={t('Tolerance')} className="opt-tol" type="number" min="0" step="any" placeholder="±" title={t('How close counts as equal, in the same unit')} value={c.tolerance ?? ''} onChange={e => patch('constraints', i, { tolerance: num(e.target.value) })} {...dis} />}
        <button className="icon-button" title={t('Remove constraint')} onClick={() => drop('constraints', i)} {...dis}><Trash2 size={14} /></button>
        {!unitsFor(unit) && unit && <small>{t('in {unit}', { unit })}</small>}</div>; })}
      <button className="button" onClick={() => set('constraints', [...study.constraints, { response: first, op: '<=', value: 0 }])} {...dis}><Plus size={14} />{t('Add constraint')}</button>
    </Section>
    <Section id="doe" open={section} onToggle={setSection} icon={FlaskConical} title={t('Design of experiments')}>
      <Field label={t('Method')}><select value={study.doe.method} onChange={e => set('doe', { ...study.doe, method: e.target.value })} {...dis}>{DOE_METHODS.map(([v, l]) => <option key={v} value={v}>{t(l)}</option>)}</select></Field>
      <Field label={study.doe.method === 'full_factorial' ? t('Samples (rounded to a full grid)') : t('Samples')}><input type="number" min="1" value={study.doe.method === 'central_composite' ? doeCount(study) : study.doe.samples} onChange={e => set('doe', { ...study.doe, samples: num(e.target.value) })} disabled={locked || study.doe.method === 'central_composite'} /></Field>
      {(grid || doeCount(study) !== Number(study.doe.samples)) && <p className="opt-hint">{study.doe.method === 'central_composite' ? t('Corners, face centres and the centre point') : grid ? t('A full grid') : t('Every combination of the listed values, each once')}: {t('{n} designs for {variables} variables.', { n: doeCount(study), variables: study.variables.length })}</p>}
      {!SEEDLESS.has(study.doe.method) && <Field label={t('Random seed')}><input type="number" value={study.doe.seed} onChange={e => set('doe', { ...study.doe, seed: num(e.target.value) })} {...dis} /></Field>}
    </Section>
    <Section id="algorithm" open={section} onToggle={setSection} icon={Cpu} title={t('Optimiser')}>
      <Field label={t('Algorithm')}><select value={method} onChange={e => setAlgo({ method: e.target.value })} {...dis}>{ALGORITHMS.map(([v, l]) => <option key={v} value={v} disabled={ONE_GOAL.has(v) && study.objectives.length > 1}>{t(l)}</option>)}</select></Field>
      <p className="opt-hint">{t(ALGORITHM_NOTES[method])}</p>
      {method !== 'none' && <Field label={method === 'simplex' || method === 'slsqp' ? t('Evaluations after DOE (at most)') : t('Evaluations after DOE')}><input type="number" min="1" value={algo.budget} onChange={e => setAlgo({ budget: num(e.target.value) })} {...dis} /></Field>}
      {['nsga2', 'random_search', 'surrogate', 'cmaes', 'auto'].includes(method) && <Field label={method === 'surrogate' ? t('Population (a quarter is built per round)') : t('Population')}><input type="number" min="4" value={algo.population} onChange={e => setAlgo({ population: num(e.target.value) })} {...dis} /></Field>}
      {!['none', 'simplex', 'slsqp'].includes(method) && <Field label={t('Random seed')}><input type="number" value={algo.seed} onChange={e => setAlgo({ seed: num(e.target.value) })} {...dis} /></Field>}
      <h4>{t('Stop sooner')}</h4>
      <Field label={t('After minutes (empty: no limit)')}><input type="number" min="0" step="any" value={algo.max_minutes ?? ''} onChange={e => setAlgo({ max_minutes: e.target.value === '' ? undefined : num(e.target.value) })} {...dis} /></Field>
      {method !== 'none' && <Field label={t('After designs with no gain (empty: never)')}><input type="number" min="1" value={algo.patience ?? ''} onChange={e => setAlgo({ patience: e.target.value === '' ? undefined : num(e.target.value) })} {...dis} /></Field>}
      <Field label={t('Designs built side by side')}><select value={algo.parallel || 1} onChange={e => setAlgo({ parallel: Number(e.target.value) })} {...dis}>{[1, 2, 3, 4].map(n => <option key={n} value={n}>{n}</option>)}</select></Field>
      {(algo.parallel || 1) > 1 && <p className="opt-hint">{t('Each design builds in its own worker process. Starting the workers takes a few seconds, so this pays off on runs of dozens of designs or more (the Table: 48 designs in 13 s with 4, 22 s with 1). Each worker holds its own copy of the model in memory.')}</p>}
      {usesQuick(study) && <FittedChoice value={{ ...FITTED_USUAL, ...(study.fitted || {}) }} onChange={fitted => set('fitted', fitted)} dis={dis} />}
      <CheckPanel sourcePath={sourcePath} study={study} setProblems={setProblems} />
    </Section>
  </div>;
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
  return <div className="opt-flow" ref={rootRef} role="group" aria-label={t('Optimisation workflow')}>
    <Wires rootRef={rootRef} edges={edges} running={running} />
    <div className="opt-col"><div className="opt-col-title">{t('Inputs')}</div>
      {study.variables.map(v => <Node key={v.name} id={`var:${v.name}`} tone="input" ports={{ out: true }} icon={SlidersHorizontal} title={v.name} lines={[v.kind === 'set' ? (v.values || []).join(', ') : v.kind === 'choice' ? (v.options || []).join(' / ') : `${formatNumber(Number(v.low))} → ${formatNumber(Number(v.high))}`]} onClick={() => setSection('variables')} />)}
      {!study.variables.length && <Node id="var:none" icon={SlidersHorizontal} title={t('No variables')} lines={[t('Add one in the Study tab')]} tone="warn" onClick={() => setSection('variables')} />}</div>
    <div className="opt-col"><div className="opt-col-title">{t('Sampling')}</div>
      <Node id="doe" tone="sampling" ports={{ in: true, out: true }} icon={FlaskConical} title={t('DOE')} lines={[t(DOE_METHODS.find(m => m[0] === study.doe.method)?.[1] || '').split(' (')[0], t('{study} designs', { study: doeCount(study) })]} onClick={() => setSection('doe')} />
      <Node id="opt" tone="sampling" ports={{ out: true }} icon={Cpu} title={t('Optimiser')} lines={study.algorithm.method === 'none' ? [t('None'), t('DOE only')] : [t(ALGORITHMS.find(m => m[0] === study.algorithm.method)?.[1] || '').split(' (')[0], t('+{budget} designs', { budget: study.algorithm.budget })]} onClick={() => setSection('algorithm')} /></div>
    <div className="opt-col"><div className="opt-col-title">{t('Model')}</div>
      <Node id="model" ports={{ in: true, out: true }} icon={Box} title={sourcePath.split('/').pop()} lines={[run ? t('{done} / {total} evaluated', { done, total }) : t('Rebuilds geometry per design'), failed ? t('{failed} failed', { failed }) : run ? t('{ok} succeeded', { ok }) : '']} tone="model" active={running} onClick={() => setSection(null)} /></div>
    <div className="opt-col"><div className="opt-col-title">{t('Results')}</div>
      {hasCalc && <Node id="calc" tone="result" ports={{ in: true }} icon={Calculator} title={t('Calculator')} lines={study.derived.map(d => d.name)} onClick={() => setSection('derived')} />}
      <Node id="obj" tone="result" ports={{ in: true }} icon={Target} title={t('Objectives')} lines={study.objectives.map(o => (o.goal === 'target' ? t('{response} near {value}{value2}', { response: o.response, value: formatNumber(Number(o.entered ?? o.value)), value2: o.unit ? ' ' + o.unit : '' }) : `${o.goal === 'max' ? t('max') : t('min')} ${o.response}`))} onClick={() => setSection('goals')} />
      {hasConstraints && <Node id="con" tone="result" ports={{ in: true }} icon={Target} title={t('Constraints')} lines={study.constraints.map(c => `${c.response} ${c.op === '<=' ? '\u2264' : c.op === '>=' ? '\u2265' : '='} ${formatNumber(Number(c.entered ?? c.value))}${c.unit ? ' ' + c.unit : ''}`)} onClick={() => setSection('goals')} />}
      {front > 0 && <div className="opt-front-count">{t('{n} on the Pareto front', { n: front })}</div>}</div>
  </div>;
}

function DesignTable({ study, run, designs, selected, onSelect, onExport, saveStudy = null }) {
  const cols = columns(study), [sort, setSort] = useState({ key: 'id', dir: 1 }), [onlyFront, setOnlyFront] = useState(false);
  const rows = useMemo(() => {
    const list = onlyFront ? designs.filter(d => designClass(d) === 'front') : designs;
    return [...list].sort((a, b) => { const x = valueOf(a, sort.key), y = valueOf(b, sort.key); return ((x ?? Infinity) > (y ?? Infinity) ? 1 : (x ?? Infinity) < (y ?? Infinity) ? -1 : 0) * sort.dir; });
  }, [designs, sort, onlyFront]);
  const choiceOf = key => study.variables.find(v => 'in:' + v.name === key && v.kind === 'choice');
  const show = (d, c) => c.key === 'kind' ? (d.kind === 'doe' || d.kind === 'verify' ? t(sourceLabel(d)) : t('Gen {n}', { n: d.generation })) : choiceOf(c.key) ? shownInput(choiceOf(c.key), d) : typeof valueOf(d, c.key) === 'number' ? formatNumber(valueOf(d, c.key)) : (valueOf(d, c.key) ?? '–');
  return <div className="opt-table-wrap">
    <div className="opt-controls"><label className="opt-check"><input type="checkbox" checked={onlyFront} onChange={e => setOnlyFront(e.target.checked)} />{t('Pareto front only')}</label><span className="opt-hint">{t('{shown} of {n} designs', { shown: rows.length, n: designs.length })}</span>
      {usesQuick(study) && run?.fitted?.mode !== 'every' && study.fitted?.mode !== 'every' && <span className="opt-hint" role="note">{t(run?.fitted?.rows?.length ? QUICK_TABLE : QUICK_RUN)}</span>}
      <button className="button" onClick={() => onExport('csv')} title={t('Download every design with its inputs and responses, for Excel, MATLAB or Python')}><FileSpreadsheet size={14} />{t('Export CSV')}</button>
      <button className="button" onClick={() => onExport('report')} title={t('Download a report of this run as a web page; print it to PDF from the browser')}><Printer size={14} />{t('Report')}</button>
      <button className="button" onClick={() => onExport('document')} title={t('Write a report document into the project\'s Documents (MT), with the best designs and every limit')}><FileText size={14} />{t('Report document')}</button>{saveStudy}</div>
    <div className="opt-scroll"><table className="opt-table"><thead><tr><th>{t('Status')}</th>{usesQuick(study) && <th>{t('Stress from')}</th>}{cols.map(c => <th key={c.key} className={c.group} aria-sort={sort.key === c.key ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}>
      <button onClick={() => setSort(s => ({ key: c.key, dir: s.key === c.key ? -s.dir : 1 }))}>{c.group === 'meta' ? t(c.label) : c.label}{sort.key === c.key ? (sort.dir > 0 ? ' ▲' : ' ▼') : ''}</button></th>)}</tr></thead>
      <tbody>{rows.map(d => { const cls = designClass(d); return <tr key={d.id} className={d.id === selected ? 'selected' : ''} onClick={() => onSelect(d.id)} title={d.error || ''}>
        <td><span className={`opt-badge c-${cls}`}>{t(CLASS_LABEL[cls])}</span></td>{usesQuick(study) && <td>{d.id === run?.fitted?.winner ? <b>{t('Winner')} · </b> : null}{solvedText(solvedBy(run, d.id))}</td>}{cols.map(c => <td key={c.key} className={c.group}>{show(d, c)}</td>)}</tr>; })}</tbody></table></div>
  </div>;
}

/** The Study tab of the Browser (workspaceTabs.js `host`), beside the model's own: the element to draw in. Only the page on screen publishes it. */
function useStudyTab(active) {
  const [host, setHost] = useState(null);
  useEffect(() => { if (!active) return undefined; publishWorkspaceTab('optimise', { label: t('Study'), icon: 'Study', host: setHost }); return () => publishWorkspaceTab('optimise', null); }, [active]);
  return host;
}

function OptimizeStudy({ sourcePath, openPath, modelSource, onChange, setProblems, setNotice, onApplyDesign: applyToOpen }) {
  const onApplyDesign = sourcePath === openPath ? applyToOpen : null;   // a design can only be written into the model that is open
  const kept = sessionOf(sourcePath);   // what this page showed before it was mounted again (Show in 3D, a layout change): OPT-015
  const [info, setInfo] = useState(null), [study, setStudy] = useState(null), [run, setRun] = useState(null), [runs, setRuns] = useState([]);
  const [loadError, setLoadError] = useState(''), [attempt, setAttempt] = useState(0);
  const [view, setView] = useState(kept.view || 'table'), [section, setSection] = useState('variables'), [selected, setSelected] = useState(kept.selected ?? null), [busy, setBusy] = useState(false);
  const [weights, setWeights] = useState(kept.weights || {}), [saved, setSaved] = useState('saved'), [dismissed, setDismissed] = useState(kept.dismissed || {});
  const loaded = useRef(false), saveTimer = useRef(null), poll = useRef(null), studyRoot = useRef(null), runRef = useRef(null);
  const active = useActive(), height = usePanelSize('mt-optimise-strip', { initial: 330, min: 180, max: 900 });
  useEffect(() => { if (active) document.documentElement.style.setProperty('--opt-strip', `${height.size}px`); }, [active, height.size]);   // the Browser stands beside the strip, down to its foot
  const host = useStudyTab(active);   // the setup is drawn there
  const openSection = id => { setSection(id); if (id) showWorkspaceTab('optimise'); };   // asked for from the ribbon or the workflow: the tab comes forward with it
  const pollGen = useRef(0);   // bumped on unmount, model change or a new follow: a tick still awaiting its fetch then stops instead of re-arming
  const q = encodeURIComponent(sourcePath);
  runRef.current = run;
  const activeRef = useRef(active); activeRef.current = active;
  useEffect(() => { keepSession(sourcePath, { view, selected, weights, dismissed, run: run?.id }); }, [sourcePath, view, selected, weights, dismissed, run?.id]);

  const [studyNote, setStudyNote] = useState('');
  // A saved study (Studies > Open in Optimise): its own run when that is still kept, else the copy the study holds.
  const showStudy = async (pending, list, alive = () => true) => {
    const wanted = pending.run, title = pending.title || wanted;
    if (list.some(row => row.id === wanted)) {
      const snap = await api(`/api/optimization/run?id=${wanted}&path=${q}`);
      if (alive()) { setRun(snap); setStudyNote(t('Showing run {wanted} of the study "{title}".', { wanted, title })); }
    } else if (pending.snapshot?.designs) {
      setRun(pending.snapshot); setStudyNote(t('Showing run {wanted} as saved in the study "{title}": the run itself is no longer kept with the project.', { wanted, title }));
    } else setStudyNote(t('The run {wanted} of the study "{title}" is no longer kept, and the study holds no copy of it.', { wanted, title }));
  };
  const refreshRuns = () => api('/api/optimization/runs?path=' + q).then(r => { setRuns(r.runs); return r.runs; });
  useEffect(() => {   // a study opened while this screen already shows its model
    const onPending = event => {
      if (event.detail?.path !== sourcePath) return;
      const pending = takePendingStudy(sourcePath);
      if (pending) refreshRuns().then(list => showStudy(pending, list)).catch(e => setLoadError(e.message));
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
        setInfo(p); setRuns(r.runs); setStudy(s.study ? { ...defaultStudy(p, sourcePath), ...s.study } : defaultStudy(p, sourcePath)); setSaved(s.study ? 'saved' : 'unsaved');
        const pending = takePendingStudy(sourcePath);   // a study opened from Studies shows its own run
        if (pending) { await showStudy(pending, r.runs, () => alive); loaded.current = true; return; }
        setStudyNote('');
        const chosen = r.runs.find(row => row.id === kept.run) || r.runs.find(row => row.purpose !== 'robust');   // the run shown before a remount, else the latest
        if (chosen) { const snap = await api(`/api/optimization/run?id=${chosen.id}&path=${q}`); if (alive) { setRun(snap); if (snap.count > 0 && activeRef.current) window.dispatchEvent(new CustomEvent('mt-ribbon-select', { detail: { tab: 'opt_results' } }));   // there are results: the ribbon opens on them, not on Ask to set up
          if (snap.state === 'running' || snap.state === 'pending') follow(snap.id); } }   // a run still going when this screen opens keeps updating
        loaded.current = true;
      } catch (e) { if (alive) setLoadError(e.message); }   // say so on screen: a silent failure looked like an endless load
    })();
    return () => { alive = false; pollGen.current += 1; clearTimeout(poll.current); };
  }, [sourcePath, attempt]);

  const problems = study ? studyProblems(study, info) : [];
  const firstSave = useRef(true);
  useEffect(() => {   // keep the study on the server so it survives a reload; the bar says whether it is kept (OPT-025)
    if (!study || !loaded.current) return undefined;
    if (firstSave.current) { firstSave.current = false; if (saved === 'saved') return undefined; }   // just loaded as saved: nothing to keep
    setSaved('unsaved');
    if (studyProblems(study, info).length) return undefined;
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => { setSaved('saving'); api('/api/optimization/study', { method: 'POST', body: JSON.stringify({ path: sourcePath, study }) }).then(() => setSaved('saved')).catch(e => setSaved('error:' + e.message)); }, 600);
    return () => clearTimeout(saveTimer.current);
  }, [study]);   // eslint-disable-line react-hooks/exhaustive-deps

  const follow = useCallback(id => {
    clearTimeout(poll.current);
    const gen = ++pollGen.current;
    const tick = async () => {
      try {
        const known = runRef.current?.id === id ? (runRef.current.designs || []).length : 0;   // only the new designs are sent (OPT-022)
        const snap = await api(`/api/optimization/run?id=${id}&path=${q}&since=${known}`);
        if (gen !== pollGen.current) return;   // stopped while this fetch was out
        setRun(prev => mergeRun(prev, snap));
        if (snap.state === 'pending' || snap.state === 'running') poll.current = setTimeout(tick, 700);
        else {
          refreshRuns().catch(() => {});
          if (snap.state === 'failed') setProblems?.([snap.message]);
          else setNotice?.(snap.state === 'cancelled' ? t('Optimisation stopped: {count} designs kept.', { count: snap.count }) : t('Optimisation finished: {count} designs.{value}', { count: snap.count, value: snap.message ? ' ' + snap.message : '' }));
        }
      } catch (e) { if (gen === pollGen.current) setProblems?.([e.message]); }
    };
    tick();
  }, [sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps

  const running = run && (run.state === 'pending' || run.state === 'running');
  const [asking, setAsking] = useState(null);   // what is said and asked before a run with stresses: thin walls, a long time
  useEffect(() => setAsking(null), [study, sourcePath]);
  const start = async (fitted = null, agreed = false) => {
    setBusy(true);
    try {
      const wanted = { ...study, model: sourcePath, ...(fitted ? { fitted: { ...FITTED_USUAL, ...(study.fitted || {}), ...fitted } } : {}) };
      if (!agreed && usesQuick(study)) {
        const { found } = await api('/api/optimization/outlook', { method: 'POST', body: JSON.stringify({ study: wanted }) });
        if (beforeRun(found).ask) { setAsking(found); return; }
      }
      setAsking(null);
      const { id } = await api('/api/optimization/start', { method: 'POST', body: JSON.stringify({ study: wanted, long: agreed }) });
      clearPreview(); setSelected(null); setRun(null); setView(v => (v === 'workflow' ? 'history' : v)); follow(id); refreshRuns().catch(() => {});
    } catch (e) { setProblems?.([e.message]); } finally { setBusy(false); }
  };
  const runStudyNow = () => { if (running) return; if (problems.length) setProblems?.(problems); else start(); };
  const checkFitted = async (long = false) => {   // the best designs of a run that ended, solved again with Fitted
    const usual = { ...FITTED_USUAL, ...(run.study.fitted || {}), ...(study.fitted || {}) };
    setBusy(true);
    try { const { id } = await api('/api/optimization/fitted', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, count: usual.count, most: usual.most, long }) }); follow(id); }
    catch (e) { if (!long && /Confirm it first/.test(e.message)) { if (window.confirm(`${e.message}\n\n${t('Run it anyway?')}`)) checkFitted(true); } else setProblems?.([e.message]); } finally { setBusy(false); }
  };
  const cancel = () => api('/api/optimization/cancel', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath }) }).then(() => setRun(r => (r ? { ...r, stopping: true } : r))).catch(e => setProblems?.([e.message]));
  const resume = async (extra, force = false) => {
    try {
      const { id } = await api('/api/optimization/resume', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, extra, force }) });
      setDismissed(d => ({ ...d, [run.id]: true })); follow(id);
    } catch (e) {
      const changed = /model changed/i.test(e.message);
      if (!force && changed) { if (window.confirm(`${e.message}\n\n${t('Continue anyway?')}`)) resume(extra, true); }
      else setProblems?.([e.message]);
    }
  };
  const removeRun = async () => {
    if (!window.confirm(t('Delete run {id} and its {count} designs? This cannot be undone.', { id: run.id, count: run.count }))) return;
    try {
      await api('/api/optimization/delete', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath }) });
      clearPreview(); setSelected(null);
      const list = await refreshRuns(), next = list.find(row => row.purpose !== 'robust');
      setRun(next ? await api(`/api/optimization/run?id=${next.id}&path=${q}`) : null);
      setNotice?.(t('Run {id} deleted.', { id: run.id }));
    } catch (e) { setProblems?.([e.message]); }
  };

  // The design written into the model, true for as long as the model's code is as Apply left it: an undo or another edit ends it, a redo brings it back
  const [applied, setApplied] = useState(kept.applied || null);
  useEffect(() => { if (applied && applied.code === null && modelSource !== applied.before) setApplied({ ...applied, code: modelSource }); }, [applied, modelSource]);
  useEffect(() => { keepSession(sourcePath, { applied }); }, [applied, sourcePath]);
  const isApplied = design => Boolean(design && applied && applied.run === run?.id && applied.id === design.id && modelSource === (applied.code ?? applied.before));

  const applyDesign = async design => {
    if (run?.stale && !window.confirm(t('The model changed since this run measured design {id}. Its values still apply, but the numbers shown may no longer match. Apply anyway?', { id: design.id }))) return;   // OPT-014
    clearPreview();   // OPT-018: an applied design is the model now; the preview over it would hide the change
    const values = designAssignments(run?.study || study, design, info), configuration = configurationOf(run?.study || study, design);
    try {
      const before = modelSource;
      await onApplyDesign(values, configuration);
      setApplied({ run: run?.id, id: design.id, before, code: null });
      setNotice?.(t('Design {id} applied to the model as an unsaved change. Check the 3D view, then Save, or undo.', { id: design.id }));
    } catch (e) { setProblems?.([e.message]); }
  };

  // Preview a design in 3D (built once, when it is clicked, never while a run explores), and compare it with the start. Apply is still the only thing that
  // changes the model. The 3D view draws what mt-design-preview carries; null puts the model back.
  const [preview, setPreview] = useState(kept.preview || { state: 'off' }), [compare, setCompare] = useState(Boolean(kept.compare)), previewGen = useRef(0);
  useEffect(() => { keepSession(sourcePath, { preview: preview.state === 'building' ? { state: 'off' } : preview, compare }); }, [preview, compare, sourcePath]);
  const clearPreview = useCallback(() => { previewGen.current += 1; setPreview({ state: 'off' }); sendPreview(null); }, []);
  const showPreview = useCallback(async (design, withCompare) => {
    const variables = (run?.study || study)?.variables || [];
    const values = Object.fromEntries(variables.filter(v => v.target && v.kind !== 'choice' && Number.isFinite(design.inputs?.[v.name])).map(v => [v.target, v.kind === 'int' ? Math.round(design.inputs[v.name]) : design.inputs[v.name]]));
    const gen = ++previewGen.current;
    setPreview({ state: 'building', id: design.id });
    try {
      const reply = await api('/api/optimization/preview', { method: 'POST', body: JSON.stringify({ path: sourcePath, values, compare: withCompare, configuration: configurationOf(run?.study || study, design) }) });
      if (gen !== previewGen.current) return;   // another design was clicked meanwhile
      sendPreview({ path: sourcePath, label: `Design ${design.id}`, meshes: reply.meshes, baseline: withCompare ? reply.baseline : null, difference: withCompare ? reply.difference : null, moved: withCompare ? reply.moved : null });
      setPreview({ state: 'shown', id: design.id, difference: withCompare ? reply.difference : null, moved: withCompare ? reply.moved || [] : [] });
    } catch (e) { if (gen === previewGen.current) setPreview({ state: 'error', id: design.id, message: e.message }); }
  }, [run, study, sourcePath]);
  useEffect(() => () => { setTimeout(() => { if (!document.querySelector('.opt-root .opt-bar')) sendPreview(null); }, 0); }, []);   // leaving Optimise puts the model back (a remount of this page does not)
  const here = sourcePath === openPath;   // the model of this study is the one the 3D view shows; a design is never drawn over another model
  const lastShown = useRef(kept.preview?.state === 'shown' ? kept.preview.id : null);
  useEffect(() => {   // clicking a design (a row, a chart point, Select best) shows it: one build, kept by the server, and only when no run is going
    const design = (run?.designs || []).find(d => d.id === selected);
    if (!here || !design || design.status !== 'ok' || running || lastShown.current === selected) return;
    lastShown.current = selected;
    showPreview(design, compare);
  }, [selected, running]);   // eslint-disable-line react-hooks/exhaustive-deps

  const selectBest = () => {
    const { design: best, by } = run ? bestOf(run, weights) : { design: null, by: '' };
    if (best) { setSelected(best.id); setNotice?.(by === 'quick' ? t('Design {id} is the best by Quick only. It is not checked with Fitted.', { id: best.id }) : by === 'fitted' ? t('Design {id} is the winner: the best of those checked with Fitted.', { id: best.id }) : t('Design {id} is the best feasible design so far.', { id: best.id })); }
    else if (by === 'none') setNotice?.(fittedSaid(run.fitted).join(' ')); else setNotice?.(t('No feasible design yet. Run the study first.'));
  };
  const openHere = () => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: sourcePath, view: 'optimize' } }));
  const makeReport = () => api('/api/optimization/report', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, weights }) })
    .then(r => setNotice?.(t('Report document written: {path}. Open it from the Library (Documents).', { path: r.path }))).catch(e => setProblems?.([e.message]));
  const exportRun = kind => {
    if (!run?.designs?.length) { setNotice?.(t('Nothing to export yet. Run the study first.')); return; }
    const stem = exportName(sourcePath, run.study, run.id);
    if (kind === 'csv') { saveText('﻿' + designsCsv(run.study, run.designs, run.fitted), stem + '.csv', 'text/csv;charset=utf-8'); setNotice?.(t('Saved {stem}.csv: {designs} designs.', { stem, designs: run.designs.length })); }
    else if (kind === 'document') makeReport();
    else { saveText(runReport({ run, info, modelName: sourcePath.split('/').pop() }), stem + '-report.html', 'text/html;charset=utf-8'); setNotice?.(t('Saved {stem}-report.html. Open it in a browser and print it to get a PDF.', { stem })); }
  };

  const ready = Boolean(study && info);
  useEffect(() => {   // a sweep in Review > What if turns into a study here (OPT-045): the parameter becomes a variable over the sweep's range
    if (!ready) return undefined;
    const onSweep = () => {
      const d = takePendingSweep(sourcePath);
      if (!d) return;
      const p = info.parameters.find(x => x.id === d.parameter || x.label === d.parameter);
      if (!p) { setProblems?.([t('{parameter} is not a parameter a study can vary.', { parameter: d.parameter })]); return; }
      const low = Math.min(Number(d.from), Number(d.to)), high = Math.max(Number(d.from), Number(d.to));
      setStudy(s => ({ ...s, variables: [...s.variables.filter(v => v.target !== p.id), { name: p.label.replace(/[^A-Za-z0-9_]/g, '_'), target: p.id, low, high, kind: p.kind, baseline: p.default }],
        doe: d.steps ? { ...s.doe, samples: Math.max(Number(d.steps), Number(s.doe.samples) || 0) } : s.doe }));   // at least as many designs as the sweep had steps
      openSection('variables');
      setNotice?.(t('{label} from {low} to {high} is now a variable of this study.', { label: p.label, low: formatNumber(low), high: formatNumber(high) }));
    };
    onSweep();   // the sweep that brought this page up
    window.addEventListener('mt-optimise-sweep-ready', onSweep);
    return () => window.removeEventListener('mt-optimise-sweep-ready', onSweep);
  }, [ready, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {   // the Optimise ribbon (Study, Run, Results) sends its commands here
    const onCommand = event => {
      const command = event.detail?.command || '';
      if (!study || !studyRoot.current?.isConnected || studyRoot.current.offsetParent === null) return;   // the window may keep more than one Optimise page; only the one on screen answers the ribbon (a hidden copy started a second run)
      if (command.startsWith('view:')) setView(command.slice(5));
      else if (command.startsWith('section:')) openSection(command.slice(8));
      else if (command === 'run') {
        if (running) { setProblems?.([t('A run is already in progress on {value} ({count} of {budget} designs). Stop it or wait for it to finish.', { value: sourcePath.split('/').pop(), count: run.count, budget: run.budget })]); return; }   // say so instead of ignoring the click
        runStudyNow();
      }
      else if (command === 'cancel') { if (running) cancel(); }
      else if (command.startsWith('export:')) exportRun(command.slice(7));
      else if (command === 'best') selectBest();
      else if (command === 'apply') {
        const design = (run?.designs || []).find(d => d.id === selected);
        if (!design || design.status !== 'ok') setNotice?.(t('Select a design first: click a row in the design table or a point in a chart, or use Select best.'));
        else if (!onApplyDesign) setNotice?.(sourcePath !== openPath ? t('This study is bound to {value}, which is not the open model. Open it to apply a design.', { value: sourcePath.split('/').pop() }) : t('Finish the current edit first.'));
        else applyDesign(design);
      }
    };
    window.addEventListener('mt-opt-command', onCommand);
    return () => window.removeEventListener('mt-opt-command', onCommand);
  });

  if (!study && loadError) {
    const oldServer = /unknown endpoint/i.test(loadError);
    return <div className="opt-root opt-strip"><div className="opt-empty" role="alert">
      <p><strong>{t('The optimisation setup could not be loaded.')}</strong></p>
      <p>{oldServer ? t('This Studio server does not have the optimisation API. It is most likely an older server that was started before this feature was added. Stop it and start Studio again, then retry.') : loadError}</p>
      {oldServer && <p className="opt-hint">{t('Server answered:')} {loadError}</p>}
      <button className="button" onClick={() => setAttempt(n => n + 1)}>{t('Retry')}</button></div></div>;
  }
  if (!study) return <div className="opt-root opt-strip folded"><p className="opt-empty">{t('Loading optimisation setup…')}</p></div>;
  const designs = run?.designs || [], runStudy = run?.study || study, hasDesigns = designs.length > 0;
  const chosen = designs.find(d => d.id === selected);
  const chart = { study: runStudy, designs, selected, onSelect: setSelected };
  const stoppedEarly = run && !running && (run.lost || run.state === 'stopped' || (run.state === 'cancelled' && run.count < run.budget)) && !dismissed[run.id];
  const savedText = saved === 'saved' ? t('Saved') : saved === 'saving' ? t('Saving…') : saved.startsWith('error:') ? t('Not saved: {value}', { value: saved.slice(6) }) : problems.length ? t('Not saved: fix the problems below') : t('Not saved yet');
  const shown3d = preview.id === chosen?.id ? preview.state : 'off';
  const values = chosen ? [...runStudy.variables.map(v => `${v.name} = ${shownInput(v, chosen)}`), ...runStudy.objectives.map(o => `${o.response} = ${formatNumber(chosen.outputs?.[o.response])}`)].join(' · ') : '';
  const applyWhy = !here ? t('Open this study\'s model to apply a design') : !chosen ? t('Choose a design first: a row of the table, a point of a chart, or Select best') : chosen.status !== 'ok' ? t('This design could not be built') : !onApplyDesign ? t('Finish the current edit first') : t('Write these values into the model as an unsaved change');
  const folded = !hasDesigns && view !== 'workflow' && !asking;   // nothing to show yet: only the bar with Run, so the model keeps the room
  return <div className={`opt-root opt-strip${folded ? ' folded' : ''}`} ref={studyRoot} role="region" aria-label={t('Optimisation results')}>
    {!folded && <PanelHandle across panel={height} direction={-1} label={t('Height of the results')} />}
    <header className="opt-bar">
      <input className="opt-title" aria-label={t('Study name')} value={study.name} onChange={e => setStudy(s => ({ ...s, name: e.target.value }))} disabled={running} />
      <span className={`opt-saved${saved === 'saved' ? '' : ' unsaved'}`} role="status" title={t('The study is kept with the project as you edit it')}>{savedText}</span>
      <button type="button" className="opt-target" onClick={onChange} disabled={running} title={running ? t('A run is going: stop it or let it finish before changing the model') : t('Choose a different model for this study')}><Box size={14} aria-hidden="true" /><span>{t('Model')}: <strong>{sourcePath.split('/').pop()}</strong></span><Repeat size={13} aria-hidden="true" /><span className="opt-target-change">{t('Change')}</span></button>
      <label className="opt-view-pick"><span>{t('Show')}</span><select aria-label={t('Result view')} value={view} onChange={e => setView(e.target.value)}>{VIEWS.map(([id, label]) => <option key={id} value={id}>{t(label)}</option>)}</select></label>
      <RunBar run={run} running={running} busy={busy} problems={problems} onRun={runStudyNow} onStop={cancel} />
    </header>
    {run && <div className="opt-progress" role="progressbar" aria-label={t('Designs built')} aria-valuemin="0" aria-valuemax={run.budget} aria-valuenow={run.count}><div style={{ width: `${Math.min(100, run.count / Math.max(1, run.budget) * 100)}%` }} /></div>}
    {hasDesigns && <div className="opt-chosen" role="group" aria-label={t('Chosen design')}>
      {chosen ? <>
        <strong>{t('Design {id}', { id: chosen.id })}</strong><span className={`opt-badge c-${designClass(chosen)}`}>{t(CLASS_LABEL[designClass(chosen)])}</span>
        {solvedBy(run, chosen.id) && <span className="opt-badge">{chosen.id === run.fitted?.winner ? `${t('Winner')} · ` : ''}{solvedText(solvedBy(run, chosen.id))}</span>}
        <span className="opt-chosen-values" title={values}>{values}</span>
        {chosen.status === 'ok' && here && <span className="opt-chosen-state" role="status">
          {running ? t('Previews wait until the run ends') : shown3d === 'building' ? t('Building it to show it…') : shown3d === 'shown' ? <b>{t('Shown in 3D, not applied')}</b> : shown3d === 'error' ? <span className="err" title={preview.message}>{t('Could not be shown in 3D')}</span> : isApplied(chosen) ? <b>{t('Applied to the model')}</b> : t('Not shown in 3D')}</span>}
        {chosen.status === 'ok' && here && !running && <>
          <label className="opt-inline"><input type="checkbox" checked={compare} onChange={e => { setCompare(e.target.checked); if (preview.state === 'shown' || preview.state === 'building') showPreview(chosen, e.target.checked); }} />{t('Compare with the start')}</label>
          {shown3d === 'shown' || shown3d === 'building'
            ? <button type="button" className="button" onClick={() => { lastShown.current = chosen.id; clearPreview(); }}>{t('Stop preview')}</button>
            : <button type="button" className="button" onClick={() => { lastShown.current = chosen.id; showPreview(chosen, compare); }}>{t('Preview in 3D')}</button>}</>}
      </> : <><span className="opt-chosen-values">{t('No design chosen. Click a row of the table or a point of a chart to see it in 3D.')}</span>
        <button type="button" className="button" onClick={selectBest}>{t('Select best')}</button></>}
      <button type="button" className="button primary" disabled={!onApplyDesign || chosen?.status !== 'ok'} title={applyWhy} onClick={() => applyDesign(chosen)}>{t('Apply to model')}</button>
    </div>}
    <div className={`opt-strip-body${hasDesigns ? ' with-side' : ''}`}>
      <main className="opt-main">
        {!here && <p className="opt-study-note" role="status"><span>{t('This study runs on {model}, but the 3D view shows {other}.', { model: sourcePath.split('/').pop(), other: openPath ? openPath.split('/').pop() : t('no model') })}</span> <button type="button" className="button" onClick={openHere}>{t('Open {name}', { name: sourcePath.split('/').pop() })}</button></p>}
        {problems.length > 0 && <ul className="opt-problems" role="alert">{problems.map(p => <li key={p}>{p}</li>)}</ul>}
        {asking && !running && <BeforeRun found={asking} onRun={() => start(asking.missing ? { mode: 'off' } : null, true)} onEvery={() => start({ mode: 'every' }, true)} onQuick={() => start({ mode: 'off' }, true)} onCancel={() => setAsking(null)} />}
        {stoppedEarly && <StoppedBanner key={run.id} run={run} onContinue={extra => resume(extra)} onDelete={removeRun} onKeep={() => setDismissed(d => ({ ...d, [run.id]: true }))} />}
        {run?.stale && !running && <p className="opt-banner warn" role="status">{t('The model changed since this run measured its designs: the numbers may no longer match it. Run again (designs that are the same are not built twice).')}</p>}
        {studyNote && <p className="opt-study-note" role="status">{studyNote} <button type="button" className="button" onClick={() => setStudyNote('')}>{t('Dismiss')}</button></p>}
        {!hasDesigns && <p className="opt-empty">{t('No results yet. Set the study up in the Study tab of the Browser, then press Run.')} <InfoTip about={t('a run')}>{t('The DOE samples the design space; then the optimiser, if one is chosen, searches for better designs. Each design rebuilds the model\'s solids and measures them.')}</InfoTip></p>}
        {view === 'workflow' && <Flow study={study} run={run} sourcePath={sourcePath} setSection={openSection} />}
        {hasDesigns && view === 'workflow' && <Summary study={runStudy} run={run} designs={designs} onSelect={d => { setSelected(d); setView('table'); }} />}
        {hasDesigns && view === 'table' && <DesignTable study={runStudy} run={run} designs={designs} selected={selected} onSelect={setSelected} onExport={exportRun}
          saveStudy={<SaveStudyButton workspace="optimise" path={sourcePath} run={run?.id} className="button" disabled={running} />} />}
        {hasDesigns && view === 'table' && !running && <CompareRuns sourcePath={sourcePath} run={run} runs={runs} />}
        {hasDesigns && view === 'scatter' && <Scatter {...chart} />}
        {hasDesigns && view === 'matrix' && <ScatterMatrix {...chart} />}
        {hasDesigns && view === 'parallel' && <Parallel {...chart} />}
        {hasDesigns && view === 'pareto3d' && <Pareto3D {...chart} />}
        {hasDesigns && view === 'groups' && <Clusters {...chart} />}
        {hasDesigns && view === 'som' && <SomMap {...chart} />}
        {hasDesigns && view === 'history' && <History {...chart} />}
        {hasDesigns && view === 'correlation' && <Correlation study={runStudy} designs={designs} />}
        {hasDesigns && view === 'sensitivity' && <Sensitivity key={run.id} study={runStudy} designs={designs} run={run} sourcePath={sourcePath} />}
        {hasDesigns && view === 'surface' && <Surface key={run.id} run={run} sourcePath={sourcePath} setProblems={setProblems} setNotice={setNotice} locked={running}
          onVerified={(snap, id) => { setRun(snap); setSelected(id); }}
          onApplyDesign={onApplyDesign ? inputs => onApplyDesign(designAssignments(run.study, { inputs }, info), configurationOf(run.study, { inputs })) : null} />}
      </main>
      {hasDesigns && <aside className="opt-side" aria-label={t('Choosing a design')}>
        {chosen && <section className="opt-chosen-more" aria-label={t('More about the chosen design')}>
          {chosen.reused && <p className="opt-hint">{t('Taken from an earlier run.')}</p>}
          {chosen.error && <p className="err">{chosen.error}</p>}
          {shown3d === 'error' && <p className="err">{preview.message}</p>}
          {chosen.status === 'ok' && <Margins study={runStudy} design={chosen} />}
          {chosen.status === 'ok' && !running && <HowSure sourcePath={sourcePath} run={run} design={chosen} setProblems={setProblems} />}
          {compare && shown3d === 'shown' && <table className="opt-compare" aria-label={t('Design {id} against the start', { id: chosen.id })}>
            <thead><tr><th>{t('Parameter')}</th><th>{t('Start')}</th><th>{t('Design {id}', { id: chosen.id })}</th></tr></thead>
            <tbody>{runStudy.variables.map(v => <tr key={v.name}><td>{v.name}</td><td>{v.kind === 'choice' ? '–' : formatNumber(v.baseline)}</td><td>{shownInput(v, chosen)}</td></tr>)}</tbody>
            <tfoot><tr><td colSpan={3}>{preview.difference?.exact
              ? <>In 3D: <span className="opt-removed">{t('red is removed')}</span>{preview.difference.removed_volume ? ` (${formatVolume(preview.difference.removed_volume, 'cm', 0)})` : ''}, <span className="opt-added">{t('green is added')}</span>{preview.difference.added_volume ? ` (${formatVolume(preview.difference.added_volume, 'cm', 0)})` : ''}{t('; the start is faint.')}</>
              : <>{t('The start is shown faint; the removed and added material could not be coloured (')}{preview.difference?.why || t('no exact difference')}).</>}
              {preview.moved?.length > 0 && <> {t('Parts moved, shown by arrows:')} {preview.moved.slice(0, 4).map(m => `${m.label || m.part || m.id} ${formatNumber(m.distance * 1000)} mm`).join('; ')}{preview.moved.length > 4 ? '…' : ''}.</>}
              {preview.difference?.not_compared > 0 && <> {t('Bodies not compared (made by a pattern or a library class):')} {preview.difference.not_compared}.</>}</td></tr></tfoot>
          </table>}
        </section>}
        {usesQuick(runStudy) && run?.purpose !== 'robust' && runStudy.purpose !== 'robust' && <section className="opt-decision" aria-label={t('Checked with Fitted')}>
          <h3>{t('Checked with Fitted')}</h3>
          <FittedTable found={run.fitted} names={runStudy.responses.filter(name => name.startsWith('chk_structure_solid__'))} selected={selected} onSelect={setSelected} />
          {!running && (!run.fitted || run.fitted.state === 'stopped' || run.fitted.state === 'failed') && <>{!run.fitted && <p className="opt-hint">{t('No design of this run is checked: the numbers are by Quick only.')}</p>}
            <button type="button" className="button" disabled={busy} onClick={() => checkFitted()}>{t('Check the best designs with Fitted')}</button></>}</section>}
        <DecisionPanel run={run} study={runStudy} designs={designs} weights={weights} setWeights={setWeights} selected={selected} onSelect={setSelected} info={info} galleryOpen={here} />
      </aside>}
    </div>
    {host && createPortal(<Setup study={study} setStudy={setStudy} info={info} designs={designs} section={section} setSection={setSection} locked={running} sourcePath={sourcePath} setProblems={setProblems} />, host)}
  </div>;
}

function Summary({ study, run, designs, onSelect }) {
  const front = designs.filter(d => designClass(d) === 'front');
  const infeasible = designs.filter(d => d.status === 'ok' && !d.feasible).length, failed = designs.filter(d => d.status !== 'ok').length;
  const { design: found, by } = bestOf(run), best = by ? found : study.objectives.length === 1 && front.length ? front[0] : null;
  return <section className="opt-summary" aria-label={t('Result summary')}>
    <div className="opt-stat"><b>{designs.length}</b><span>{t('designs')}</span></div>
    <div className="opt-stat"><b>{front.length}</b><span>{t('on the Pareto front')}</span></div>
    <div className="opt-stat"><b>{infeasible}</b><span>{t('break a constraint')}</span></div>
    <div className="opt-stat"><b>{failed}</b><span>{t('failed to build')}</span></div>
    {best && <button className="button" onClick={() => onSelect(best.id)}>{by === 'fitted' ? t('Winner, checked with Fitted: {id}', { id: best.id }) : by === 'quick' ? t('Best by Quick only: {id}', { id: best.id }) : t('Best design: {id}', { id: best.id })} · {study.objectives[0].response} = {formatNumber(((by === 'fitted' && run.fitted.rows.find(row => row.design === best.id)?.fitted) || best.outputs)[study.objectives[0].response])}</button>}
    {by === 'none' && <span className="opt-hint">{fittedSaid(run.fitted).join(' ')}</span>}
  </section>;
}

/* The start page (no model chosen yet): the open model first, your studies to continue, small examples to try, and every other model
   behind a search, three recent ones, and a folded list by project. Nothing is loaded, started or followed until one is chosen. */
/** Where a study starts: the open model, a study to continue, an example, another model. `inTab`: drawn in the Browser's Study tab, a narrow column. */
function Chooser({ openPath, current, onPick, onCancel, inTab = false }) {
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
    <Box size={13} aria-hidden="true" /><span>{model.name}</span>{model.part && <em className="opt-tag">{t('part')}</em>}<small>{t(model.parameters.length === 1 ? '{n} parameter' : '{n} parameters', { n: model.parameters.length })}</small><b>{t('Choose')}</b></button></li>;
  return <div className={inTab ? 'opt-setup opt-start-tab' : 'opt-root'}><div className="opt-chooser opt-start" role="region" aria-label={t('Choose a model to optimise')}>
    {current && onCancel && inTab && <button type="button" className="button" onClick={onCancel}>{t('Keep {name}', { name: fileName(current) })}</button>}
    {!inTab && <h2>{t('Optimise')}</h2>}
    <p className="opt-hint">{t('A study varies a model\'s parameters to meet your goals.')}</p>
    {openPath && <div className="opt-hero">
      <Box size={22} aria-hidden="true" />
      <div className="opt-hero-text"><b>{fileName(openPath)}</b>
        <small>{openModel ? t(openModel.parameters.length === 1 ? 'Open now · {n} parameter to vary' : 'Open now · {n} parameters to vary', { n: openModel.parameters.length }) : data ? t('Open now · it has no parameters to vary yet: add one in its parameters section') : t('Open now')}</small>
        {openModel && <span className="opt-chips">{openModel.parameters.slice(0, 3).map(name => <i key={name}>{name}</i>)}{openModel.parameters.length > 3 && <i>+{openModel.parameters.length - 3}</i>}</span>}</div>
      <button type="button" className="button primary" disabled={Boolean(data) && !openModel} onClick={() => onPick(openPath)}>{t('Start a study')}</button>
    </div>}
    <div className="opt-cards">
      <section className="opt-card" aria-label={t('Continue a study')}><h3><Play size={14} aria-hidden="true" />{t('Continue a study')}</h3>
        {!data ? <p className="opt-hint">{t('Loading…')}</p> : data.studies.length ? <ul>{data.studies.slice(0, 4).map(study => <li key={study.model}>
          <button type="button" className="opt-card-row" onClick={() => onPick(study.model)} title={study.model}><span>{fileName(study.model).replace(/\.mt$/, '')}</span><small>{studyNote(study)}</small><b>{t('Open')}</b></button></li>)}</ul>
          : <p className="opt-hint">{t('No studies yet: start one above, or try an example.')}</p>}</section>
      <section className="opt-card" aria-label={t('Try an example')}><h3><FlaskConical size={14} aria-hidden="true" />{t('Try an example')}</h3>
        {data && <ul>{data.examples.map(example => <li key={example.id}><button type="button" className="opt-card-row" disabled={Boolean(trying)} onClick={() => tryExample(example)} title={example.model}>
          <span>{t(example.title)}</span><b>{trying === example.id ? t('Opening…') : t('Try')}</b></button></li>)}</ul>}</section>
    </div>
    <h3 className="opt-section">{t('Or choose another model')}</h3>
    <div className="opt-search-row">
      <label className="opt-search"><Search size={14} aria-hidden="true" /><input type="search" aria-label={t('Search models')} placeholder={t('Search models and parts with parameters…')} value={query} onChange={e => setQuery(e.target.value)} /></label>
      <button type="button" className="button" title={t('Open an .mt file from your computer (as File > Open)')} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:open-file' } }))}><FolderOpen size={14} aria-hidden="true" />{t('Open a file…')}</button>
    </div>
    {error && <p className="opt-hint" role="alert">{error}</p>}
    {!searching && !all && <ul className="opt-pick-list">{recent.map(row)}</ul>}
    {!searching && !all && models.length > recent.length && <button type="button" className="opt-show-all" onClick={() => setAll(true)}><ChevronDown size={13} aria-hidden="true" />{t('Show all models ({models} models, {parts} parts, by project)', { models: models.filter(model => !model.part).length, parts: models.filter(model => model.part).length })}</button>}
    {(searching || all) && <div className="opt-groups">
      {data && !groups.length && <p className="opt-hint">{t('No model with parameters matches “{query}”.', { query })}</p>}
      {groups.map(group => { const unfolded = searching || open[group.project];
        return <section key={group.project}>
          <button type="button" className="opt-group-head" aria-expanded={unfolded} onClick={() => flip(group.project)}>{unfolded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<span>{group.project}</span>
            <small>{t(group.models.length === 1 ? '{n} model' : '{n} models', { n: group.models.length })}{group.parts.length ? ` · ${t(group.parts.length === 1 ? '{n} part' : '{n} parts', { n: group.parts.length })}` : ''}</small></button>
          {unfolded && <ul className="opt-pick-list opt-indent">{group.models.map(row)}
            {group.parts.length > 0 && <li><button type="button" className="opt-group-head opt-parts-head" aria-expanded={searching || Boolean(open[`${group.project}/parts`])} onClick={() => flip(`${group.project}/parts`)}>
              {searching || open[`${group.project}/parts`] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<span>{t('Parts of {project}', { project: group.project })}</span><small>{t('optimise one part on its own')}</small></button>
              {(searching || open[`${group.project}/parts`]) && <ul className="opt-pick-list opt-indent">{group.parts.map(row)}</ul>}</li>}
          </ul>}
        </section>; })}
      {!searching && <button type="button" className="opt-show-all" onClick={() => setAll(false)}><ChevronRight size={13} aria-hidden="true" />{t('Show fewer')}</button>}
    </div>}
    {current && onCancel && !inTab && <button type="button" className="button" onClick={onCancel}>{t('Keep {name}', { name: fileName(current) })}</button>}
  </div></div>;
}

/** An open model with no study started: the 3D view keeps the whole middle, and the choices stand in the Study tab, as in every workspace with a tab. */
function StartTab(props) {
  const host = useStudyTab(useActive());
  return host && createPortal(<Chooser {...props} inTab />, host);
}

/** The Optimise screen. It never attaches to whatever model is open: the user chooses the model, and only then is its study loaded. */
export default function OptimizeWorkspace({ sourcePath, modelSource, setProblems, setNotice, onApplyDesign }) {
  useLanguage();   // drawn again in the language chosen
  const [target, setTarget] = useState(optimiseTarget), [choosing, setChoosing] = useState(false);
  useEffect(() => subscribeOptimiseTarget(setTarget), []);
  useEffect(() => {   // with no model chosen, the ribbon's Run says why it did nothing
    if (target) return undefined;
    const onCommand = e => {
      const c = e.detail?.command || '';
      if (c !== 'cancel') showWorkspaceTab('optimise');   // where the choice is made
      if (c === 'run') setProblems?.([t('Choose a model first. In the Optimise screen pick the model or part this study runs on, then press Run again.')]);
      else if (c !== 'cancel') setNotice?.(t('Choose a model first: nothing is loaded until you do.'));
    };
    window.addEventListener('mt-opt-command', onCommand);
    return () => window.removeEventListener('mt-opt-command', onCommand);
  }, [target, setProblems, setNotice]);
  const Start = sourcePath ? StartTab : Chooser;   // with no model open there is no Browser to stand in: the page itself
  if (!target || choosing) return <Start openPath={sourcePath} current={target} onPick={p => { setOptimiseTarget(p); setChoosing(false); if (p !== sourcePath) window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: p, view: 'optimize' } })); }} onCancel={target ? () => setChoosing(false) : null} />;
  return <OptimizeStudy key={target} sourcePath={target} openPath={sourcePath} modelSource={modelSource} onChange={() => { setChoosing(true); showWorkspaceTab('optimise'); }} setProblems={setProblems} setNotice={setNotice} onApplyDesign={onApplyDesign} />;
}

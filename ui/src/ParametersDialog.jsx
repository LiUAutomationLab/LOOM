import { sweepRange, sweepValues, unitOf } from './sweepValues.js';
import SweepChart from './SweepChart.jsx';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Box, ChartLine, Check, Crosshair, Download, Gauge, Hand, Layers, ListChecks, MapPin, Move3d, Play, Plus, Route, Search, SlidersHorizontal, Star, Table2, Undo2, Workflow, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { driveExpression, driveInfo } from './moduleCommands.js';
import { useSettings } from './useSettings.js';
import { useDisplayUnits } from './documentSettings.js';
import { BuildAt, FitCheck, ParameterTable, ReadTable } from './ParameterTable.jsx';
import { anyTolerance, typedValue } from './parameterRows.js';
import { withUnit } from './moduleCommands.js';
import { favouritesFirst, readConfigurations, readFavourites, sweepRowText, toggleFavourite, writeConfigurations } from './configurations.js';
import { PARAMETER_FILTERS, checkRules, filterParameters, parametersCsv, parametersJson, configurationChangeRows, configurationDiff, drivenBy, extraColumns, parameterGraph, readRules, tableColumns, tableCsv, tableSource, variedFirst, writeRules } from './p6/configTools.js';
import { Changes, ConfigurationsTab, RulesTab, TableTab } from './p6/ConfigurationTabs.jsx';
import './p6/p6.css';
import './p6/parametersWindow.css';
import AssemblyTab, { ASSEMBLY_TABS } from './AssemblyTabs.jsx';

// The pages of the window, in the groups its side list shows, each with its icon and the one line under its title.
const PAGES = [   // id, name, group, icon, the line under the title, what the info icon says
  ['parameters', 'Parameters', 'Values', SlidersHorizontal, '', 'The sizes this model is built from. Change one and everything that reads it follows.'],
  ['graph', 'Graph', 'Values', Workflow, 'Point at one to see what it changes.', 'Which parameter drives what.'],
  ['sweep', 'Sweep', 'Values', ChartLine, '', 'Builds the model at several values of one parameter and shows what holds. The model is not changed.'],
  ['configurations', 'Configurations', 'Variants', Layers, '', 'Saved sets of this model’s values, such as Small and Large. Switch between them or compare them.'],
  ['table', 'Table', 'Variants', Table2, '', 'Every configuration in one table. An empty cell keeps the model’s own value.'],
  ['rules', 'Rules', 'Variants', ListChecks, '', 'What must be true in every configuration. One that breaks a rule is not applied.'],
  ['drive', 'Drive joints', 'Motion', Gauge, 'Drag a slider to move a joint.', 'The model rebuilds when you let go, and Undo returns it.'],
  ...ASSEMBLY_TABS.map(([id, label]) => [id, label, 'Motion', { positions: MapPin, reach: Crosshair, study: Activity, trace: Route, contact: Box, drag: Hand }[id] || Move3d, '']),
];

const TYPES = ['Length', 'Real', 'Integer', 'Angle', 'Ratio'];

// Parameters of the open model: edit defaults, add or delete, sweep one across a range and keep named sets.
// Every change is a command on the MT draft (parameter.edit / add / delete / set); the sweep only reads.
export default function ParametersDialog({ path, parameters, tools, onClose, initialTab = 'parameters' }) {
  const settings = useSettings(), display = useDisplayUnits();
  const [tab, setTab] = useState(initialTab);
  const [busy, setBusy] = useState(false), [error, setError] = useState('');   // said in this window: a notice would be behind it
  const [previewing, setPreviewing] = useState(null), frame = useRef(null);
  const [seeThrough, setSeeThrough] = useState(false);
  useEffect(() => { frame.current?.focus(); }, [previewing]);   // so Esc works before anything is clicked
  useEffect(() => { setError(''); }, [tab]);
  useEffect(() => { frame.current?.querySelector('.pw-nav .active')?.scrollIntoView?.({ block: 'nearest', inline: 'center' }); }, [tab, seeThrough]);   // the list is one scrolling row when narrow
  const [adding, setAdding] = useState({ name: '', type: 'Length', default: '' });
  const [sweep, setSweep] = useState(() => ({ parameter: parameters[0]?.name || '', ...sweepRange(parameters[0]?.default), steps: '5' })), [sweepResult, setSweepResult] = useState(null);
  const [driving, setDriving] = useState({});
  // Drag parts and Pick in view need the 3D view under the dialog: it docks to the side and lets clicks through
  const [lit, setLit] = useState(null);
  // The configuration table and its rules are kept in the MT file (configuration.save); rows an older LOOM kept in this browser are shown until
  // the next change writes them into the file.
  const legacy = useMemo(() => ({ rows: readConfigurations(path), rules: readRules(path) }), [path]);
  const table = useMemo(() => tableSource(tools.document, legacy.rows, legacy.rules), [tools.document, legacy]);
  const configs = table.rows, rules = table.rules;
  const [added, setAdded] = useState([]);
  const [favourites, setFavourites] = useState(() => readFavourites(path)), [onlyFavourites, setOnlyFavourites] = useState(false);   // starred parameters (SC050)
  const graph = useMemo(() => parameterGraph(parameters), [parameters]);
  const columns = useMemo(() => variedFirst(configs, tableColumns(configs, parameters)), [configs, parameters]);
  const extra = useMemo(() => extraColumns(configs, added), [configs, added]);
  const broken = config => checkRules(rules, config, parameters).filter(row => !row.ok);
  const save = (next, options) => tools.run('configuration.save', { rows: next.rows || configs, rules: next.rules || rules }, options);
  const forgetLegacy = () => { if (!table.inFile) { writeConfigurations(path, []); writeRules(path, []); } };
  const setConfigs = rows => guarded(async () => { await save({ rows }); forgetLegacy(); });
  const setRules = next => guarded(async () => { await save({ rules: next }); forgetLegacy(); });
  // A table still in this browser goes into the file first: the server applies what the file holds.
  const inFile = async () => { if (table.inFile) return undefined; const result = await save({}); forgetLegacy(); return result?.source; };
  // Apply after the configuration rules: a configuration that breaks one is refused with the rule, as a configuration table's rules do. Applying sets
  // the parameter values, suppresses or builds the configured features and sets the materials and appearances, in one step (configuration.apply).
  const apply = config => {
    const failing = broken(config);
    if (failing.length) { setError(`${config.name} breaks the rule ${failing[0].rule}${failing[0].error ? ` (${failing[0].error})` : ''}`); return; }
    if (configurationDiff(config, parameters, tools.modules).length) guarded(async () => { const from = await inFile(); await tools.run('configuration.apply', { name: config.name }, from ? { from } : undefined); });
  };
  // Preview: the configuration is built in the draft as one step; Keep makes it the model's, Back takes it out again.
  const preview = config => {
    const changes = configurationChangeRows(config, parameters, tools.modules);
    if (!changes.length) return;
    guarded(async () => { const from = await inFile(); const result = await tools.preview('configuration.apply', { name: config.name }, { group: 'config-preview', ...(from ? { from } : {}) }); if (result?.previewError) setError(result.previewError); else setPreviewing({ name: config.name, changes }); });
  };
  // The part at its smallest, middle or largest size (DM-100): looked at, never kept.
  const showAt = size => guarded(async () => { const result = await tools.preview('parameter.build_at', { size }, { group: 'config-preview' }); if (result?.previewError) setError(result.previewError);
    else setPreviewing({ name: `the part at its ${size} size`, lookOnly: true, left: result?.left || [], changes: (result?.moved || []).map(name => ({ kind: 'parameter', name, from: parameters.find(row => row.name === name)?.default || '', to: result.parameters.find(row => row.name === name)?.default || '' })) }); });
  const keep = () => guarded(async () => { await tools.run('configuration.apply', { name: previewing.name }, { group: 'config-preview', final: true }); setPreviewing(null); });
  const back = () => guarded(async () => { await tools.revert('config-preview'); setPreviewing(null); });
  const close = async () => { if (busy) return; if (previewing) await back(); onClose(); };   // closing never leaves a preview in the draft
  const [listFilter, setListFilter] = useState({ kind: 'all', text: '' });
  const shownParameters = useMemo(() => filterParameters(parameters, listFilter.kind, listFilter.text, tools.modules), [parameters, listFilter, tools.modules]);
  const listed = useMemo(() => favouritesFirst(shownParameters, favourites, onlyFavourites), [shownParameters, favourites, onlyFavourites]);   // starred first (SC050)
  const download = (text, type, suffix) => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type }));
    link.download = `${path.split('/').pop().replace(/\.mt$/, '')}_${suffix}`;
    link.click();
  };
  const saveCsv = () => download(tableCsv(configs, columns, extra), 'text/csv', 'configurations.csv');
  const drivers = useMemo(() => parameters.map(row => driveInfo(row, tools.modules, settings['tools.driveStep'])).filter(Boolean), [parameters, tools.modules]);
  const guarded = async work => { setBusy(true); setError(''); try { await work(); } catch (failure) { setError(failure.message || String(failure)); } finally { setBusy(false); } };
  const current = useMemo(() => parameters.find(row => row.name === sweep.parameter), [parameters, sweep.parameter]);
  const motion = drivers.length > 0 || PAGES.some(([id, , group]) => id === tab && group === 'Motion');
  const pages = PAGES.filter(([, , group]) => group !== 'Motion' || motion);
  const page = PAGES.find(([id]) => id === tab) || PAGES[0];
  const counts = { parameters: parameters.length, configurations: configs.length, rules: rules.length };
  const step = event => {   // the arrow keys move along the side list
    const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    if (!by) return;
    event.preventDefault();
    const next = pages[(pages.findIndex(([id]) => id === tab) + by + pages.length) % pages.length][0];
    setTab(next);
    event.currentTarget.querySelector(`[data-page="${next}"]`)?.focus();
  };
  // A preview is to be looked at: the window steps aside to a small panel until it is kept or taken back.
  if (previewing) return <div className="modal-backdrop see-through">
    <div ref={frame} tabIndex={-1} className="modal parameters-dialog pw-mini" role="dialog" aria-labelledby="parameters-title" onKeyDown={event => { if (event.key === 'Escape' && !busy) back(); }}>
      <div className="modal-heading"><h2 id="parameters-title">Preview <small>{previewing.name}</small></h2>
        <button type="button" className="icon-button" title="Take the preview back and close" aria-label="Close" disabled={busy} onClick={close}><X size={16} /></button></div>
      <div className="modal-body">
        {error && <p className="pw-alert" role="alert"><span>{error}</span></p>}
        <p className="pw-note" role="status">The 3D view shows {previewing.name}. {previewing.lookOnly ? `Back returns it.${previewing.left.length ? ` Not moved: ${previewing.left.join(', ')}.` : ''}` : 'Nothing is kept yet.'}</p>
        <Changes rows={previewing.changes} />
        <div className="pw-bar"><span className="pw-space" /><button type="button" className="button" disabled={busy} onClick={back}><Undo2 size={13} />Back</button>{!previewing.lookOnly && <button type="button" className="button primary" disabled={busy} onClick={keep}><Check size={13} />Keep</button>}</div>
      </div>
    </div>
  </div>;
  return <div className={`modal-backdrop${seeThrough ? ' see-through' : ''}`} onMouseDown={event => { if (event.target === event.currentTarget) close(); }}>
    <div ref={frame} tabIndex={-1} className="modal parameters-dialog" role="dialog" aria-modal="true" aria-labelledby="parameters-title" onKeyDown={event => { if (event.key === 'Escape') close(); }}>
      <div className="modal-heading"><h2 id="parameters-title">Parameters <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close" onClick={close}><X size={16} /></button></div>
      <div className="pw-body">
      <div className="pw-nav" role="tablist" aria-label="Pages" aria-orientation="vertical" onKeyDown={step}>{[...new Set(pages.map(([, , group]) => group))].map(group => <div key={group} role="presentation"><h4>{group}</h4>
        {pages.filter(([, , of]) => of === group).map(([id, label, , Icon]) => <button key={id} data-page={id} type="button" role="tab" tabIndex={tab === id ? 0 : -1} aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}><Icon size={15} strokeWidth={1.7} /><span>{label}</span>{counts[id] > 0 && <b>{counts[id]}</b>}</button>)}</div>)}</div>
      <div className="modal-body" role="tabpanel" aria-labelledby="parameters-page">
        <header className="pw-title"><h3 id="parameters-page">{page[1]}</h3>{page[5] && <InfoTip about={page[1]}>{page[5]}</InfoTip>}{page[4] && <p>{page[4]}</p>}</header>
        {error && <p className="pw-alert" role="alert"><span>{error}</span><button type="button" className="icon-button" aria-label="Dismiss" onClick={() => setError('')}><X size={13} /></button></p>}
        {tab === 'graph' && <ParameterGraph graph={graph} lit={lit} setLit={setLit} />}
        {tab === 'configurations' && <ConfigurationsTab {...{ configs, parameters, tools, busy, previewing, guarded, setConfigs, setError, broken, preview, apply }} onTable={() => setTab('table')} />}
        {tab === 'table' && <TableTab {...{ configs, columns, extra, rules, parameters, tools, busy, guarded, previewing, setConfigs, setAdded, broken, preview, apply, saveCsv }} />}
        {tab === 'rules' && <RulesTab {...{ configs, rules, parameters, busy, setRules }} />}
        {page[2] === 'Variants' && <StorageNote inFile={table.inFile} count={configs.length + rules.length} />}
        {tab === 'parameters' && <>
          <div className="pw-bar" role="group" aria-label="Show parameters">
            <label className="pw-search"><Search size={14} /><input aria-label="Find a parameter" placeholder="Find by name or value" value={listFilter.text} onChange={event => setListFilter({ ...listFilter, text: event.target.value })} /></label>
            <select aria-label="Show parameters" value={listFilter.kind} onChange={event => setListFilter({ ...listFilter, kind: event.target.value })}>{Object.entries(PARAMETER_FILTERS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}</select>
            <button type="button" className="pw-chip" aria-pressed={onlyFavourites} title="Favourites only: the parameters you starred" onClick={() => setOnlyFavourites(!onlyFavourites)}><Star size={12} />Favourites</button>
            <span className="pw-space" />
            {anyTolerance(parameters) && <BuildAt busy={busy} onPick={showAt} />}
            <FitCheck tools={tools} display={display} />
            <ReadTable tools={tools} busy={busy} guarded={guarded} />
            <button type="button" className="button" title="Save the listed parameters as a CSV file" disabled={!listed.length} onClick={() => download(parametersCsv(listed), 'text/csv', 'parameters.csv')}><Download size={14} />CSV</button>
            <button type="button" className="button" title="Save the listed parameters as a JSON file" disabled={!listed.length} onClick={() => download(parametersJson(listed), 'application/json', 'parameters.json')}><Download size={14} />JSON</button>
          </div>
          <section className="pw-card pw-list">
            {listed.length ? <ParameterTable rows={listed} favourites={favourites} onStar={name => setFavourites(toggleFavourite(path, name))} display={display} busy={busy} tools={tools} guarded={guarded} /> : <p className="pw-none">{parameters.length ? 'No parameter matches. Clear the search or choose All.' : tools.path && tools.modulesFor !== tools.path ? 'Reading the parameters…' : 'This model has no parameters yet. Add the first one below.'}</p>}
          </section>
          <section className="pw-card"><h4 className="pw-card-title">Add a parameter <InfoTip about="adding a parameter">Quicker: type <code>width = 40 mm</code> in any field while editing a feature, and the parameter is made and used in one step.</InfoTip></h4><form className="pw-bar" onSubmit={event => { event.preventDefault(); if (adding.name.trim() && adding.default.trim()) guarded(async () => { await tools.run('parameter.add', { name: adding.name.trim(), type: adding.type, default: withUnit(typedValue(adding.default, adding.type, display.units), adding.type, display.units) }); setAdding({ ...adding, name: '', default: '' }); }); }}>
            <input className="pw-grow pw-code" aria-label="New parameter name" placeholder="name, such as width" value={adding.name} onChange={event => setAdding({ ...adding, name: event.target.value })} />
            <select aria-label="New parameter type" value={adding.type} onChange={event => setAdding({ ...adding, type: event.target.value })}>{TYPES.map(type => <option key={type}>{type}</option>)}</select>
            <input className="pw-grow pw-code" aria-label="New parameter expression" placeholder="value, such as 40 mm" value={adding.default} onChange={event => setAdding({ ...adding, default: event.target.value })} />
            <button className="button primary" disabled={busy || !adding.name.trim() || !adding.default.trim()}><Plus size={14} />Add</button>
          </form></section>
        </>}
        {tab === 'sweep' && (parameters.some(row => row.default) ? <>
          <section className="pw-card">          <form className="sweep-form" onSubmit={event => { event.preventDefault(); const made = sweepValues(sweep.from, sweep.to, sweep.steps, unitOf(current?.default)); if (made.error) { setSweepResult({ error: made.error }); return; } guarded(async () => setSweepResult(await tools.sweep({ parameter: sweep.parameter, values: made.values }))); }}>
            <label>Parameter<select aria-label="Sweep parameter" value={sweep.parameter} onChange={event => { setSweep({ ...sweep, parameter: event.target.value, ...sweepRange(parameters.find(row => row.name === event.target.value)?.default) }); setSweepResult(null); }}>{parameters.filter(row => row.default).map(row => <option key={row.name}>{row.name}</option>)}</select></label>
            <label>From<input aria-label="Sweep from" type="text" inputMode="decimal" value={sweep.from} placeholder={String(current?.default ?? '')} onChange={event => setSweep({ ...sweep, from: event.target.value })} /></label>
            <label>To<input aria-label="Sweep to" type="text" inputMode="decimal" value={sweep.to} placeholder={String(current?.default ?? '')} onChange={event => setSweep({ ...sweep, to: event.target.value })} /></label>
            <label>Steps<input aria-label="Sweep steps" type="number" min="2" max="41" value={sweep.steps} onChange={event => setSweep({ ...sweep, steps: event.target.value })} /></label>
            <button className="button primary" disabled={busy || sweep.from === '' || sweep.to === '' || !sweep.parameter}><Play size={14} />{busy ? 'Running…' : 'Run sweep'}</button>
          </form>{current?.default && <p className="pw-note">{current.name} is {current.default} now.</p>}</section>
          {sweepResult?.error && <p role="alert" className="three-group-error">{sweepResult.error}</p>}
          {sweepResult && !sweepResult.error && <section className="pw-card"><p role="status" className={`pw-pill ${sweepResult.failed ? 'bad' : 'ok'}`}>{sweepResult.failed ? `${sweepResult.failed} of ${sweepResult.rows.length} values do not build` : `All ${sweepResult.rows.length} values build`}</p>
            <SweepChart rows={sweepResult.rows} parameter={sweepResult.parameter} />
            <table className="parameter-table sweep-table"><thead><tr><th>{sweepResult.parameter}</th><th>Result</th><th>Detail</th></tr></thead><tbody>
              {sweepResult.rows.map(row => { const text = sweepRowText(row, { units: display.units, decimals: display.decimals }); return <tr key={row.value} className={row.ok ? '' : 'sweep-fail'}><td><code>{row.value}</code></td><td>{row.ok ? <Check size={13} /> : <X size={13} />} {text.status}</td><td>{text.detail}</td></tr>; })}
            </tbody></table></section>}
        </> : <section className="pw-empty"><h4>Nothing to sweep yet</h4><p>Add a parameter with a value first.</p></section>)}
        {tab === 'drive' && <>
          {!drivers.length && <p className="dialog-hint">No joint reads a parameter yet. <InfoTip about="driving joints">Bind a joint or a mate to a parameter, and it appears here.</InfoTip></p>}
          <div className="drive-list">{drivers.map(driver => { const shown = driving[driver.name] ?? driver.value; return <label className="drive-row" key={driver.name}>
            <span><code>{driver.name}</code><small>{driver.joints.join(', ')}</small></span>
            <input type="range" aria-label={`Drive ${driver.name}`} min={driver.min} max={driver.max} step={driver.step} value={shown} disabled={busy}
              onChange={event => setDriving(previous => ({ ...previous, [driver.name]: Number(event.target.value) }))}
              onPointerUp={() => driving[driver.name] !== undefined && guarded(async () => { await tools.run('parameter.edit', { name: driver.name, default: driveExpression(driving[driver.name], driver.unit) }); setDriving(previous => { const { [driver.name]: _, ...rest } = previous; return rest; }); })}
              onKeyUp={() => driving[driver.name] !== undefined && guarded(async () => { await tools.run('parameter.edit', { name: driver.name, default: driveExpression(driving[driver.name], driver.unit) }); setDriving(previous => { const { [driver.name]: _, ...rest } = previous; return rest; }); })} />
            <output>{driveExpression(shown, driver.unit)}</output></label>; })}</div>
          {drivers.length > 0 && <DriveSequence drivers={drivers} tools={tools} guarded={guarded} busy={busy} />}
          {drivers.length > 0 && <JointLimits drivers={drivers} tools={tools} guarded={guarded} busy={busy} />}
        </>}
        {ASSEMBLY_TABS.some(([id]) => id === tab) && <AssemblyTab tab={tab} tools={tools} parameters={parameters} busy={busy} guarded={guarded} onNeedsView={setSeeThrough} />}
      </div>
      </div>
    </div>
  </div>;
}

// Where the table is kept: in the file (it travels with it), or still in this browser from an older LOOM.
function StorageNote({ inFile, count }) {
  if (inFile) return null;   // the Save button and the dirty dot say what is not saved yet
  return count ? <p className="pw-note pw-foot">These were kept in this browser only. The next change writes them into the MT file.</p> : null;
}

function JointLimits({ drivers, tools, guarded, busy }) {
  const [name, setName] = useState(drivers[0].name), [result, setResult] = useState(null), [rest, setRest] = useState('');
  const joint = drivers.find(row => row.name === name) || drivers[0], restName = 'Rest position for ' + joint.name;
  useEffect(() => {
    let live = true;
    setRest('');
    tools.run('position.list', {}).then(data => {
      if (live) setRest(data.positions?.find(p => p.name === restName)?.values[joint.name] || '');
    }).catch(() => {});
    return () => { live = false; };
  }, [tools, joint.name, restName]);
  function find(event) {
    event.preventDefault();
    const f = new FormData(event.currentTarget);
    guarded(async () => setResult(await tools.run('joint.find_limits', { parameter: joint.name, step: Number(f.get('step')), travel: Number(f.get('travel')),
      refine: Number(f.get('refine')), budget: Number(f.get('budget')), contacts: f.has('contacts') })));
  }
  return <details><summary>Joint limits and rest position</summary>
    <label>Joint parameter<select aria-label="Joint parameter for limits" value={joint.name} onChange={e => { setName(e.target.value); setResult(null); }}>
      {drivers.map(row => <option key={row.name}>{row.name}</option>)}</select></label>
    <p>Rest position: {rest || 'Unset'}</p>
    <button type="button" className="button" disabled={busy} onClick={() => guarded(async () => {
      const saved = await tools.run('position.capture', { name: restName, parameters: [joint.name] });
      setRest(saved.values?.[joint.name] || driveExpression(joint.value, joint.unit));
    })}>Set current value as rest</button>
    <button type="button" className="button" disabled={busy || !rest} onClick={() => guarded(() => tools.run('position.revert', { name: restName }))}>Return to rest</button>
    <form key={joint.name} className="sweep-form" onSubmit={find}>
      <label>Step ({joint.unit})<input name="step" type="number" min="0.000001" step="any" required defaultValue="10" /></label>
      <label>Travel each way ({joint.unit})<input name="travel" type="number" min="0.000001" step="any" required defaultValue={joint.unit === 'deg' ? 360 : 500} /></label>
      <label>Refinement steps<input name="refine" type="number" min="0" max="32" required defaultValue="8" /></label>
      <label>Build budget<input name="budget" type="number" min="1" max="400" required defaultValue="200" /></label>
      <label><input name="contacts" type="checkbox" defaultChecked />Stop on part overlap</label>
      <button className="button" disabled={busy}>Find limits</button>
    </form>{result && <div role="status">
      {['low','high'].map(side => <p key={side}>{side === 'low' ? 'Lower' : 'Upper'}: {result[side].text || `No limit found through ${driveExpression(result[side].reached, result.unit)}`}</p>)}
      {result.builds} builds{result.budgetHit && ' (budget reached)'}
    </div>}</details>;
}

function DriveSequence({ drivers, tools, guarded, busy }) {
  const [result, setResult] = useState(null);
  function run(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    guarded(async () => {
      const values = {};
      for (const driver of drivers) {
        const text = fields.get('values-' + driver.name)?.trim();
        if (!text) continue;
        const numbers = text.split(/[\s,]+/).map(Number);
        if (!numbers.every(Number.isFinite)) throw new Error(`Enter numbers for ${driver.name}.`);
        values[driver.name] = numbers;
      }
      setResult(await tools.run('motion.drive', { values, budget: Number(fields.get('frames')), workSeconds: Number(fields.get('work')),
        intersectionLimit: Number(fields.get('intersections')), stopAt: fields.get('stop') }));
    });
  }
  return <details><summary>Drive a sequence</summary><form className="sweep-form" onSubmit={run}>
    <p className="dialog-hint">One value per frame. <InfoTip about="the sequence">For each joint you want to drive. The work and intersection limits are checked between frames. Zero leaves a limit open.</InfoTip></p>
    {drivers.map(driver => <label key={driver.name}>{driver.name} ({driver.unit})<input name={'values-' + driver.name} aria-label={`Sequence for ${driver.name}`} placeholder="Values separated by commas" /></label>)}
    <label>Frame budget<input name="frames" required type="number" min="1" max="400" defaultValue="40" /></label>
    <label>Work budget (s)<input name="work" required type="number" step="any" min="0" defaultValue="0" /></label>
    <label>Intersection budget<input name="intersections" required type="number" min="0" defaultValue="0" /></label>
    <label>Stop at<select name="stop"><option value="failure">Build failure</option><option value="overlap">First overlap</option><option value="none">End of sequence</option></select></label>
    <button className="button primary" disabled={busy}>Run sequence</button>
  </form>{result && <div role="status">{result.frames.length} frames evaluated, {result.built} built. {result.stoppedAt ? `Stopped at ${result.stoppedAt}.` : 'Sequence complete.'}</div>}</details>;
}

// Manage > Parameters > Parameter graph: parameters (left, by how many others they read), the modules they drive (right). Point at or click a
// node: everything it drives lights up.
function ParameterGraph({ graph, lit, setLit }) {
  if (!graph.nodes.length) return <section className="pw-empty"><h4>Nothing to draw yet</h4><p>Add a parameter first.</p></section>;
  const levels = Math.max(...graph.nodes.map(node => node.level)) + 1, columnWidth = 290, rowHeight = 30, boxWidth = 200;
  const rows = {}, place = {};
  for (const node of graph.nodes) { const row = rows[node.level] = (rows[node.level] || 0) + 1; place[node.id] = { x: 12 + node.level * columnWidth, y: 34 + (row - 1) * rowHeight }; }
  const height = 46 + Math.max(...Object.values(rows)) * rowHeight, width = 24 + (levels - 1) * columnWidth + boxWidth;
  const driven = lit ? drivenBy(graph, lit) : null;
  const on = id => !driven || id === lit || driven.has(id);
  return <>
    <div className="p6-graph"><svg width={width} height={height} role="img" aria-label="Parameter graph">
      <text className="p6-graph-head" x={12} y={18}>Parameters</text>{graph.nodes.some(node => node.kind === 'module') && <text className="p6-graph-head" x={12 + (levels - 1) * columnWidth} y={18}>Features that read them</text>}
      {graph.edges.map(edge => { const a = place[edge.from], b = place[edge.to], shown = driven && on(edge.from) && on(edge.to);
        return <path key={edge.from + edge.to} className={shown ? 'p6-lit' : driven ? 'p6-dim' : ''} d={`M${a.x + boxWidth} ${a.y + 11} C${a.x + boxWidth + 30} ${a.y + 11} ${b.x - 30} ${b.y + 11} ${b.x} ${b.y + 11}`} />; })}
      {graph.nodes.map(node => { const at = place[node.id];
        return <g key={node.id} className={`p6-node-${node.kind}${lit === node.id ? ' p6-lit' : ''}${on(node.id) ? '' : ' p6-dim'}`} onMouseEnter={() => setLit(node.id)} onMouseLeave={() => setLit(null)} onClick={() => setLit(lit === node.id ? null : node.id)}>
          <rect x={at.x} y={at.y} width={boxWidth} height={22} rx={4} /><text x={at.x + 6} y={at.y + 15}>{(node.label + (node.value ? ` = ${node.value}` : '')).slice(0, 34)}</text>
          <title>{node.kind === 'parameter' ? `${node.label} = ${node.value}` : `module ${node.label}`}</title></g>; })}
    </svg></div>
  </>;
}

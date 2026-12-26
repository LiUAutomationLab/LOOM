import SweepPage from './SweepPage.jsx';
import VariantGallery from './VariantGallery.jsx';
import ConfigurationInputs from './p6/ConfigurationInputs.jsx';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Activity, Box, ChartLine, LayoutGrid, Check, Crosshair, Download, Gauge, Hand, Layers, ListChecks, MapPin, Move3d, Play, Plus, Route, Search, SlidersHorizontal, Star, Table2, ToggleLeft, Undo2, Workflow, X } from 'lucide-react';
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
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

// The pages of the window, in the groups its side list shows, each with its icon and the one line under its title.
const PAGES = [   // id, name, group, icon, the line under the title, what the info icon says
  ['parameters', 'Parameters', 'Values', SlidersHorizontal, '', 'The sizes this model is built from. Change one and everything that reads it follows.'],
  ['graph', 'Graph', 'Values', Workflow, 'Point at one to see what it changes.', 'Which parameter drives what.'],
  ['sweep', 'Sweep', 'Values', ChartLine, '', 'Builds the model at several values of one parameter and shows what holds. The model is not changed.'],
  ['configurations', 'Configurations', 'Variants', Layers, '', 'Saved sets of this model’s values, such as Small and Large. Switch between them or compare them.'],
  ['gallery', 'Gallery', 'Variants', LayoutGrid, 'Pick two to compare them in 3D.', 'The variants side by side as pictures with their figures: one value of a parameter each, or each saved configuration.'],
  ['inputs', 'Inputs', 'Variants', ToggleLeft, '', 'Independent choices, such as a size list and a lid check. Their combinations become configurations in the table.'],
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
  useEffect(() => { reveal(frame.current?.querySelector('.pw-nav .active'), { block: 'nearest', inline: 'center' }); }, [tab, seeThrough]);   // the list is one scrolling row when narrow
  const [adding, setAdding] = useState({ name: '', type: 'Length', default: '' });
  const [galleryComparing, setGalleryComparing] = useState(false);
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
  // A point of the sweep chart, looked at in the 3D view (EXP-025): never kept, Back returns the model.
  const previewValue = (name, value) => guarded(async () => {
    const result = await tools.preview('parameter.set', { values: { [name]: value } }, { group: 'config-preview' });
    if (result?.previewError) setError(result.previewError);
    else setPreviewing({ name: `${name} = ${value}`, lookOnly: true, left: [], changes: [{ kind: 'parameter', name, from: parameters.find(row => row.name === name)?.default || '', to: value }] });
  });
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
      <div className="modal-heading"><h2 id="parameters-title">{t('Preview')} <small>{previewing.name}</small></h2>
        <button type="button" className="icon-button" title={t('Take the preview back and close')} aria-label={t('Close')} disabled={busy} onClick={close}><X size={16} /></button></div>
      <div className="modal-body">
        {error && <p className="pw-alert" role="alert"><span>{error}</span></p>}
        <p className="pw-note" role="status">{t('The 3D view shows')} {previewing.name}. {previewing.lookOnly ? `Back returns it.${previewing.left.length ? ` Not moved: ${previewing.left.join(', ')}.` : ''}` : t('Nothing is kept yet.')}</p>
        <Changes rows={previewing.changes} />
        <div className="pw-bar"><span className="pw-space" /><button type="button" className="button" disabled={busy} onClick={back}><Undo2 size={13} />{t('Back')}</button>{!previewing.lookOnly && <button type="button" className="button primary" disabled={busy} onClick={keep}><Check size={13} />{t('Keep')}</button>}</div>
      </div>
    </div>
  </div>;
  const aside = seeThrough || tab === 'drive';   // Drive joints moves the model: the window docks aside so the 3D view shows (EXP-020)
  return <div className={`modal-backdrop${aside ? ' see-through' : ''}${galleryComparing ? ' pw-comparing' : ''}`} onMouseDown={event => { if (event.target === event.currentTarget) close(); }}>
    <div ref={frame} tabIndex={-1} className="modal parameters-dialog" role="dialog" aria-modal="true" aria-labelledby="parameters-title" onKeyDown={event => { if (event.key === 'Escape') close(); }}>
      <div className="modal-heading"><h2 id="parameters-title">{t('Parameters')} <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={close}><X size={16} /></button></div>
      <div className="pw-body">
      <div className="pw-nav" role="tablist" aria-label={t('Pages')} aria-orientation="vertical" onKeyDown={step}>{[...new Set(pages.map(([, , group]) => group))].map(group => <div key={group} role="presentation"><h4>{group}</h4>
        {pages.filter(([, , of]) => of === group).map(([id, label, , Icon]) => <button key={id} data-page={id} type="button" role="tab" tabIndex={tab === id ? 0 : -1} aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}><Icon size={15} strokeWidth={1.7} /><span>{label}</span>{counts[id] > 0 && <b>{counts[id]}</b>}</button>)}</div>)}</div>
      <div className="modal-body" role="tabpanel" aria-labelledby="parameters-page">
        <header className="pw-title"><h3 id="parameters-page">{page[1]}</h3>{page[5] && <InfoTip about={page[1]}>{page[5]}</InfoTip>}{page[4] && <p>{page[4]}</p>}</header>
        {error && <p className="pw-alert" role="alert"><span>{error}</span><button type="button" className="icon-button" aria-label={t('Dismiss')} onClick={() => setError('')}><X size={13} /></button></p>}
        {tab === 'graph' && <ParameterGraph graph={graph} lit={lit} setLit={setLit} />}
        {tab === 'configurations' && <ConfigurationsTab {...{ configs, parameters, tools, busy, previewing, guarded, setConfigs, setError, broken, preview, apply }} onTable={() => setTab('table')} />}
        {tab === 'table' && <TableTab {...{ configs, columns, extra, rules, parameters, tools, busy, guarded, previewing, setConfigs, setAdded, broken, preview, apply, saveCsv }} />}
        {tab === 'rules' && <RulesTab {...{ configs, rules, parameters, busy, setRules }} />}
        {tab === 'inputs' && <ConfigurationInputs saved={tools.document?.configuration_inputs || []} {...{ configs, parameters, tools, busy, guarded, setError }} />}
        {page[2] === 'Variants' && <StorageNote inFile={table.inFile} count={configs.length + rules.length} />}
        {tab === 'parameters' && <>
          <div className="pw-bar" role="group" aria-label={t('Show parameters')}>
            <label className="pw-search"><Search size={14} /><input aria-label={t('Find a parameter')} placeholder={t('Find by name or value')} value={listFilter.text} onChange={event => setListFilter({ ...listFilter, text: event.target.value })} /></label>
            <select aria-label={t('Show parameters')} value={listFilter.kind} onChange={event => setListFilter({ ...listFilter, kind: event.target.value })}>{Object.entries(PARAMETER_FILTERS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}</select>
            <button type="button" className="pw-chip" aria-pressed={onlyFavourites} title={t('Favourites only: the parameters you starred')} onClick={() => setOnlyFavourites(!onlyFavourites)}><Star size={12} />{t('Favourites')}</button>
            <span className="pw-space" />
            {anyTolerance(parameters) && <BuildAt busy={busy} onPick={showAt} />}
            <FitCheck tools={tools} display={display} />
            <ReadTable tools={tools} busy={busy} guarded={guarded} />
            <button type="button" className="button" title={t('Save the listed parameters as a CSV file')} disabled={!listed.length} onClick={() => download(parametersCsv(listed), 'text/csv', 'parameters.csv')}><Download size={14} />CSV</button>
            <button type="button" className="button" title={t('Save the listed parameters as a JSON file')} disabled={!listed.length} onClick={() => download(parametersJson(listed), 'application/json', 'parameters.json')}><Download size={14} />JSON</button>
          </div>
          <section className="pw-card pw-list">
            {listed.length ? <ParameterTable rows={listed} favourites={favourites} onStar={name => setFavourites(toggleFavourite(path, name))} display={display} busy={busy} tools={tools} guarded={guarded} /> : <p className="pw-none">{parameters.length ? t('No parameter matches. Clear the search or choose All.') : tools.path && tools.modulesFor !== tools.path ? t('Reading the parameters…') : t('This model has no parameters yet. Add the first one below.')}</p>}
          </section>
          <section className="pw-card"><h4 className="pw-card-title">{t('Add a parameter')} <InfoTip about={t('adding a parameter')}>{t('Quicker: type')} <code>{t('width = 40 mm')}</code> {t('in any field while editing a feature, and the parameter is made and used in one step.')}</InfoTip></h4><form className="pw-bar" onSubmit={event => { event.preventDefault(); if (adding.name.trim() && adding.default.trim()) guarded(async () => { await tools.run('parameter.add', { name: adding.name.trim(), type: adding.type, default: withUnit(typedValue(adding.default, adding.type, display.units), adding.type, display.units) }); setAdding({ ...adding, name: '', default: '' }); }); }}>
            <input className="pw-grow pw-code" aria-label={t('New parameter name')} placeholder={t('name, such as width')} value={adding.name} onChange={event => setAdding({ ...adding, name: event.target.value })} />
            <select aria-label={t('New parameter type')} value={adding.type} onChange={event => setAdding({ ...adding, type: event.target.value })}>{TYPES.map(type => <option key={type}>{type}</option>)}</select>
            <input className="pw-grow pw-code" aria-label={t('New parameter expression')} placeholder={t('value, such as 40 mm')} value={adding.default} onChange={event => setAdding({ ...adding, default: event.target.value })} />
            <button className="button primary" disabled={busy || !adding.name.trim() || !adding.default.trim()}><Plus size={14} />{t('Add')}</button>
          </form></section>
        </>}
        {tab === 'sweep' && <SweepPage path={path} parameters={parameters} tools={tools} display={display} rules={rules} configs={configs} onError={setError} onPreview={previewValue} />}
        {tab === 'gallery' && <VariantGallery embedded parameters={parameters} configs={configs} configsInFile={table.inFile} rules={rules} tools={tools} onError={setError} onComparing={setGalleryComparing} onClose={() => setTab('parameters')} />}
        {tab === 'drive' && <>
          {!drivers.length && <p className="dialog-hint">{t('No joint reads a parameter yet.')} <InfoTip about={t('driving joints')}>{t('Bind a joint or a mate to a parameter, and it appears here.')}</InfoTip></p>}
          <div className="drive-list">{drivers.map(driver => { const shown = driving[driver.name] ?? driver.value; return <label className="drive-row" key={driver.name}>
            <span><code>{driver.name}</code><small>{driver.joints.join(', ')}</small></span>
            <input type="range" aria-label={t('Drive {name}', { name: driver.name })} min={driver.min} max={driver.max} step={driver.step} value={shown} disabled={busy}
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
  return count ? <p className="pw-note pw-foot">{t('These were kept in this browser only. The next change writes them into the MT file.')}</p> : null;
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
  return <details><summary>{t('Joint limits and rest position')}</summary>
    <label>{t('Joint parameter')}<select aria-label={t('Joint parameter for limits')} value={joint.name} onChange={e => { setName(e.target.value); setResult(null); }}>
      {drivers.map(row => <option key={row.name}>{row.name}</option>)}</select></label>
    <p>{t('Rest position:')} {rest || t('Unset')}</p>
    <button type="button" className="button" disabled={busy} onClick={() => guarded(async () => {
      const saved = await tools.run('position.capture', { name: restName, parameters: [joint.name] });
      setRest(saved.values?.[joint.name] || driveExpression(joint.value, joint.unit));
    })}>{t('Set current value as rest')}</button>
    <button type="button" className="button" disabled={busy || !rest} onClick={() => guarded(() => tools.run('position.revert', { name: restName }))}>{t('Return to rest')}</button>
    <form key={joint.name} className="sweep-form" onSubmit={find}>
      <label>{t('Step (')}{joint.unit})<input name="step" type="number" min="0.000001" step="any" required defaultValue="10" /></label>
      <label>{t('Travel each way (')}{joint.unit})<input name="travel" type="number" min="0.000001" step="any" required defaultValue={joint.unit === 'deg' ? 360 : 500} /></label>
      <label>{t('Refinement steps')}<input name="refine" type="number" min="0" max="32" required defaultValue="8" /></label>
      <label>{t('Build budget')}<input name="budget" type="number" min="1" max="400" required defaultValue="200" /></label>
      <label><input name="contacts" type="checkbox" defaultChecked />{t('Stop on part overlap')}</label>
      <button className="button" disabled={busy}>{t('Find limits')}</button>
    </form>{result && <div role="status">
      {['low','high'].map(side => <p key={side}>{side === 'low' ? t('Lower') : t('Upper')}: {result[side].text || t('No limit found through {value}', { value: driveExpression(result[side].reached, result.unit) })}</p>)}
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
  return <details><summary>{t('Drive a sequence')}</summary><form className="sweep-form" onSubmit={run}>
    <p className="dialog-hint">{t('One value per frame.')} <InfoTip about={t('the sequence')}>{t('For each joint you want to drive. The work and intersection limits are checked between frames. Zero leaves a limit open.')}</InfoTip></p>
    {drivers.map(driver => <label key={driver.name}>{driver.name} ({driver.unit})<input name={'values-' + driver.name} aria-label={t('Sequence for {name}', { name: driver.name })} placeholder={t('Values separated by commas')} /></label>)}
    <label>{t('Frame budget')}<input name="frames" required type="number" min="1" max="400" defaultValue="40" /></label>
    <label>{t('Work budget (s)')}<input name="work" required type="number" step="any" min="0" defaultValue="0" /></label>
    <label>{t('Intersection budget')}<input name="intersections" required type="number" min="0" defaultValue="0" /></label>
    <label>{t('Stop at')}<select name="stop"><option value="failure">{t('Build failure')}</option><option value="overlap">{t('First overlap')}</option><option value="none">{t('End of sequence')}</option></select></label>
    <button className="button primary" disabled={busy}>{t('Run sequence')}</button>
  </form>{result && <div role="status">{result.frames.length} {t('frames evaluated,')} {result.built} {t('built.')} {result.stoppedAt ? t('Stopped at {stoppedAt}.', { stoppedAt: result.stoppedAt }) : t('Sequence complete.')}</div>}</details>;
}

// Manage > Parameters > Parameter graph: parameters (left, by how many others they read), the modules they drive (right). Point at or click a
// node: everything it drives lights up.
function ParameterGraph({ graph, lit, setLit }) {
  if (!graph.nodes.length) return <section className="pw-empty"><h4>{t('Nothing to draw yet')}</h4><p>{t('Add a parameter first.')}</p></section>;
  const levels = Math.max(...graph.nodes.map(node => node.level)) + 1, columnWidth = 290, rowHeight = 30, boxWidth = 200;
  const rows = {}, place = {};
  for (const node of graph.nodes) { const row = rows[node.level] = (rows[node.level] || 0) + 1; place[node.id] = { x: 12 + node.level * columnWidth, y: 34 + (row - 1) * rowHeight }; }
  const height = 46 + Math.max(...Object.values(rows)) * rowHeight, width = 24 + (levels - 1) * columnWidth + boxWidth;
  const driven = lit ? drivenBy(graph, lit) : null;
  const on = id => !driven || id === lit || driven.has(id);
  return <>
    <div className="p6-graph"><svg width={width} height={height} role="img" aria-label={t('Parameter graph')}>
      <text className="p6-graph-head" x={12} y={18}>{t('Parameters')}</text>{graph.nodes.some(node => node.kind === 'module') && <text className="p6-graph-head" x={12 + (levels - 1) * columnWidth} y={18}>{t('Features that read them')}</text>}
      {graph.edges.map(edge => { const a = place[edge.from], b = place[edge.to], shown = driven && on(edge.from) && on(edge.to);
        return <path key={edge.from + edge.to} className={shown ? 'p6-lit' : driven ? 'p6-dim' : ''} d={`M${a.x + boxWidth} ${a.y + 11} C${a.x + boxWidth + 30} ${a.y + 11} ${b.x - 30} ${b.y + 11} ${b.x} ${b.y + 11}`} />; })}
      {graph.nodes.map(node => { const at = place[node.id];
        return <g key={node.id} className={`p6-node-${node.kind}${lit === node.id ? ' p6-lit' : ''}${on(node.id) ? '' : ' p6-dim'}`} onMouseEnter={() => setLit(node.id)} onMouseLeave={() => setLit(null)} onClick={() => setLit(lit === node.id ? null : node.id)}>
          <rect x={at.x} y={at.y} width={boxWidth} height={22} rx={4} /><text x={at.x + 6} y={at.y + 15}>{(node.label + (node.value ? ` = ${node.value}` : '')).slice(0, 34)}</text>
          <title>{node.kind === 'parameter' ? `${node.label} = ${node.value}` : t('module {label}', { label: node.label })}</title></g>; })}
    </svg></div>
  </>;
}

import { compareRows, configurationRows, sweepRange, sweepValues, unitOf } from './sweepValues.js';
import SweepChart from './SweepChart.jsx';
import React, { useEffect, useMemo, useState } from 'react';
import { Check, Download, Eye, Play, Plus, Star, Trash2, Undo2, X } from 'lucide-react';
import { driveExpression, driveInfo } from './moduleCommands.js';
import { useSettings } from './useSettings.js';
import { useDisplayUnits } from './documentSettings.js';
import { favouritesFirst, readConfigurations, readFavourites, snapshotValues, sweepRowText, toggleFavourite, writeConfigurations } from './configurations.js';
import { EXTRA_KINDS, PARAMETER_FILTERS, checkRules, filterParameters, parametersCsv, parametersJson, columnLabel, columnModules, configurationDiff, drivenBy, extraCell, extraColumns, parameterGraph, readRules, ruleText, setCell, setExtraCell, tableColumns, tableCsv, tableSource, withRow, writeRules } from './p6/configTools.js';
import './p6/p6.css';
import AssemblyTab, { ASSEMBLY_TABS } from './AssemblyTabs.jsx';

const TYPES = ['Length', 'Real', 'Integer', 'Angle', 'Ratio'];

// Parameters of the open model: edit defaults, add or delete, sweep one across a range and keep named sets.
// Every change is a command on the MT draft (parameter.edit / add / delete / set); the sweep only reads.
export default function ParametersDialog({ path, parameters, tools, onClose, onError, initialTab = 'parameters' }) {
  const settings = useSettings(), display = useDisplayUnits();
  const [tab, setTab] = useState(initialTab);
  const [drafts, setDrafts] = useState({}), [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState({ name: '', type: 'Length', default: '' });
  const [sweep, setSweep] = useState(() => ({ parameter: parameters[0]?.name || '', ...sweepRange(parameters[0]?.default), steps: '5' })), [sweepResult, setSweepResult] = useState(null);
  const [configName, setConfigName] = useState('');
  const [driving, setDriving] = useState({});
  const [seeThrough, setSeeThrough] = useState(false);   // Drag parts and Pick in view need the 3D view under the dialog: it docks to the side and lets clicks through
  const [ruleDraft, setRuleDraft] = useState(''), [previewing, setPreviewing] = useState(null), [lit, setLit] = useState(null);
  // The configuration table and its rules are kept in the MT file (configuration.save); rows an older MT Studio kept in this browser are shown until
  // the next change writes them into the file.
  const legacy = useMemo(() => ({ rows: readConfigurations(path), rules: readRules(path) }), [path]);
  const table = useMemo(() => tableSource(tools.document, legacy.rows, legacy.rules), [tools.document, legacy]);
  const configs = table.rows, rules = table.rules;
  const [added, setAdded] = useState([]), [column, setColumn] = useState({ kind: 'features', module: '' });
  const [favourites, setFavourites] = useState(() => readFavourites(path)), [onlyFavourites, setOnlyFavourites] = useState(false);   // starred parameters (SC050)
  const graph = useMemo(() => parameterGraph(parameters), [parameters]);
  const columns = useMemo(() => tableColumns(configs, parameters), [configs, parameters]);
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
    if (failing.length) { onError(`${config.name} breaks the rule ${failing[0].rule}${failing[0].error ? ` (${failing[0].error})` : ''}`); return; }
    if (configurationDiff(config, parameters, tools.modules).length) guarded(async () => { const from = await inFile(); await tools.run('configuration.apply', { name: config.name }, from ? { from } : undefined); });
  };
  // Preview: the configuration is built in the draft as one step; Keep makes it the model's, Back takes it out again.
  const preview = config => {
    if (!configurationDiff(config, parameters, tools.modules).length) return;
    guarded(async () => { const from = await inFile(); const result = await tools.preview('configuration.apply', { name: config.name }, { group: 'config-preview', ...(from ? { from } : {}) }); if (result?.previewError) onError(result.previewError); else setPreviewing({ name: config.name }); });
  };
  const keep = () => guarded(async () => { await tools.run('configuration.apply', { name: previewing.name }, { group: 'config-preview', final: true }); setPreviewing(null); });
  const back = () => guarded(async () => { await tools.revert('config-preview'); setPreviewing(null); });
  const [listFilter, setListFilter] = useState({ kind: 'all', text: '' });
  const shownParameters = useMemo(() => filterParameters(parameters, listFilter.kind, listFilter.text, tools.modules), [parameters, listFilter, tools.modules]);
  const listed = useMemo(() => favouritesFirst(shownParameters, favourites, onlyFavourites), [shownParameters, favourites, onlyFavourites]);   // starred first (SC050)
  const download = (text, type, suffix) => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([text], { type }));
    link.download = `${path.split('/').pop().replace(/\.mt$/, '')}_${suffix}`;
    link.click();
  };
  const saveCsv = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([tableCsv(configs, columns, extra)], { type: 'text/csv' }));
    link.download = `${path.split('/').pop().replace(/\.mt$/, '')}_configurations.csv`;
    link.click();
  };
  const drivers = useMemo(() => parameters.map(row => driveInfo(row, tools.modules, settings['tools.driveStep'])).filter(Boolean), [parameters, tools.modules]);
  useEffect(() => { setDrafts({}); }, [parameters]);
  const guarded = async work => { setBusy(true); try { await work(); } catch (failure) { onError(failure.message || String(failure)); } finally { setBusy(false); } };
  const commit = (name, value) => { if (value !== undefined && value.trim() && value.trim() !== String(parameters.find(row => row.name === name)?.default ?? '').trim()) guarded(() => tools.run('parameter.edit', { name, default: value.trim() })); };
  const current = useMemo(() => parameters.find(row => row.name === sweep.parameter), [parameters, sweep.parameter]);
  return <div className={`modal-backdrop${seeThrough ? ' see-through' : ''}`} onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}>
    <div className="modal parameters-dialog" role="dialog" aria-modal="true" aria-labelledby="parameters-title" onKeyDown={event => { if (event.key === 'Escape' && !busy) onClose(); }}>
      <div className="modal-heading"><h2 id="parameters-title">Parameters <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close" onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{[['parameters', 'Parameters'], ['graph', 'Graph'], ['sweep', 'Sweep'], ['configurations', 'Configurations'], ['table', 'Table'], ['rules', 'Rules'], ...(drivers.length || tab === 'drive' ? [['drive', 'Drive joints']] : []), ...(drivers.length || ASSEMBLY_TABS.some(([id]) => id === tab) ? ASSEMBLY_TABS : [])].map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body">
        {previewing && <div className="p6-preview" role="status"><Eye size={14} /><span>Previewing <b>{previewing.name}</b> in the 3D view.</span>
          <button type="button" className="button primary" disabled={busy} onClick={keep}><Check size={13} />Keep</button><button type="button" className="button" disabled={busy} onClick={back}><Undo2 size={13} />Back</button></div>}
        {tab === 'graph' && <ParameterGraph graph={graph} lit={lit} setLit={setLit} />}
        {tab === 'table' && <>
          <p className="dialog-hint">One row per configuration, one column per parameter, and a column for each feature to suppress, material or appearance you add below. Type a value to configure it; leave a cell empty and that configuration keeps the model's value. Preview builds a row in the 3D view without making it current.</p>
          <StorageNote inFile={table.inFile} count={configs.length} />
          {configs.length ? <div className="p6-table-wrap"><table className="parameter-table p6-table"><thead><tr><th>Configuration</th>{columns.map(name => <th key={name}><code>{name}</code></th>)}{extra.map(item => <th key={item.kind + item.module}>{columnLabel(item)}</th>)}<th>Rules</th><th /></tr></thead><tbody>
            {configs.map(config => { const failing = broken(config); return <tr key={config.name}><td>{config.name}</td>
              {columns.map(name => <td key={name} className={config.values[name] === undefined ? 'p6-unset' : ''}><input aria-label={`${config.name} ${name}`} defaultValue={config.values[name] ?? ''} placeholder={parameters.find(row => row.name === name)?.default || ''} spellCheck={false}
                onBlur={event => { if ((config.values[name] ?? '') !== event.target.value.trim()) setConfigs(setCell(configs, config.name, name, event.target.value)); }} /></td>)}
              {extra.map(item => <td key={item.kind + item.module} className={extraCell(config, item) === '' ? 'p6-unset' : ''}><ExtraCell config={config} column={item} materials={tools.document?.materials}
                onChange={text => { if (extraCell(config, item) !== text.trim()) setConfigs(setExtraCell(configs, config.name, item, text)); }} /></td>)}
              <td className={failing.length ? 'p6-rule-fail' : 'p6-rule-ok'} title={failing.map(row => row.rule).join('; ')}>{rules.length ? (failing.length ? `${failing.length} broken` : 'ok') : '-'}</td>
              <td className="row-actions"><button type="button" className="button" disabled={busy || Boolean(previewing)} onClick={() => preview(config)}>Preview</button><button type="button" className="button" disabled={busy} onClick={() => apply(config)}>Apply</button></td></tr>; })}
          </tbody></table></div> : <p className="dialog-hint">No configurations yet: add a row from the current values.</p>}
          <form className="parameter-add" onSubmit={event => { event.preventDefault(); setConfigs(withRow(configs, configName, snapshotValues(parameters))); setConfigName(''); }}>
            <input aria-label="New configuration row" placeholder="New row from the current values..." value={configName} maxLength={40} onChange={event => setConfigName(event.target.value)} />
            <button className="button primary" disabled={busy || !configName.trim()}><Plus size={14} />Add row</button>
            <button type="button" className="button" disabled={!configs.length} onClick={saveCsv}><Download size={14} />CSV</button>
          </form>
          <form className="parameter-add" onSubmit={event => { event.preventDefault(); if (column.module) setAdded(previous => [...previous, { ...column }]); }}>
            <select aria-label="Column kind" value={column.kind} onChange={event => setColumn({ kind: event.target.value, module: '' })}>{Object.entries(EXTRA_KINDS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}</select>
            <select aria-label="Column module" value={column.module} onChange={event => setColumn({ ...column, module: event.target.value })}><option value="">{column.kind === 'features' ? 'feature…' : column.kind === 'materials' ? 'Assign material module…' : 'appearance module…'}</option>
              {columnModules(column.kind, tools.modules).map(name => <option key={name}>{name}</option>)}</select>
            <button className="button" disabled={!column.module}><Plus size={14} />Add column</button>
          </form>
        </>}
        {tab === 'rules' && <>
          <p className="dialog-hint">A configuration rule must hold for every configuration, for example <code>length &gt;= 2 * width</code>, <code>height &lt; 100 mm and wall &gt; 1.5 mm</code>, or a condition and what must then hold: <code>if width &gt; 50 mm then wall &gt;= 2 mm</code>. A configuration that breaks an enabled rule is not applied; untick a rule to keep it without checking it.</p>
          <StorageNote inFile={table.inFile} count={rules.length} />
          {rules.length ? <table className="parameter-table"><thead><tr><th>On</th><th>Rule</th>{configs.map(config => <th key={config.name}>{config.name}</th>)}<th /></tr></thead><tbody>{rules.map((rule, index) => <tr key={ruleText(rule) + index}>
            <td><input type="checkbox" aria-label={`Check rule ${ruleText(rule)}`} checked={rule.enabled !== false} disabled={busy} onChange={event => setRules(rules.map((other, at) => (at === index ? { ...other, enabled: event.target.checked } : other)))} /></td>
            <td><code>{ruleText(rule)}</code></td>
            {configs.map(config => { const [verdict] = checkRules([ruleText(rule)], config, parameters); return <td key={config.name} className={rule.enabled === false ? 'p6-unset' : verdict.ok ? 'p6-rule-ok' : 'p6-rule-fail'} title={verdict.error || ''}>{rule.enabled === false ? 'off' : verdict.ok ? 'holds' : verdict.error ? 'error' : 'broken'}</td>; })}
            <td><button type="button" className="icon-button" title={`Delete ${ruleText(rule)}`} aria-label={`Delete rule ${ruleText(rule)}`} disabled={busy} onClick={() => setRules(rules.filter((_, at) => at !== index))}><Trash2 size={13} /></button></td></tr>)}</tbody></table>
            : <p className="dialog-hint">No rules yet.</p>}
          <form className="parameter-add" onSubmit={event => { event.preventDefault(); const [verdict] = checkRules([ruleDraft], { values: {} }, parameters); if (verdict.error) { onError(verdict.error); return; } setRules([...rules.filter(other => ruleText(other) !== ruleDraft.trim()), { rule: ruleDraft.trim(), enabled: true }]); setRuleDraft(''); }}>
            <input aria-label="New configuration rule" placeholder="length >= 2 * width" value={ruleDraft} onChange={event => setRuleDraft(event.target.value)} spellCheck={false} />
            <button className="button primary" disabled={!ruleDraft.trim()}><Plus size={14} />Add rule</button>
          </form>
        </>}
        {tab === 'parameters' && <>
          <div className="parameter-add" role="group" aria-label="Show parameters">
            <select aria-label="Show parameters" value={listFilter.kind} onChange={event => setListFilter({ ...listFilter, kind: event.target.value })}>{Object.entries(PARAMETER_FILTERS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}</select>
            <input aria-label="Find a parameter" placeholder="Find by name or expression…" value={listFilter.text} onChange={event => setListFilter({ ...listFilter, text: event.target.value })} />
            <button type="button" className="button" disabled={!shownParameters.length} onClick={() => download(parametersCsv(shownParameters), 'text/csv', 'parameters.csv')}><Download size={14} />CSV</button>
            <button type="button" className="button" disabled={!shownParameters.length} onClick={() => download(parametersJson(shownParameters), 'application/json', 'parameters.json')}><Download size={14} />JSON</button>
          </div>
          <label className="dialog-hint"><input type="checkbox" checked={onlyFavourites} onChange={event => setOnlyFavourites(event.target.checked)} /> Favourites only</label>
          <table className="parameter-table"><thead><tr><th aria-label="Favourite" /><th>Name</th><th>Type</th><th>Expression</th><th>Used by</th><th /></tr></thead><tbody>
            {listed.map(row => <tr key={row.name}><td><button type="button" className={`icon-button${favourites.includes(row.name) ? ' active' : ''}`} aria-pressed={favourites.includes(row.name)}
                title={favourites.includes(row.name) ? `Unstar ${row.name}` : `Star ${row.name}: favourites are listed first`} aria-label={`Favourite ${row.name}`}
                onClick={() => setFavourites(toggleFavourite(path, row.name))}><Star size={13} fill={favourites.includes(row.name) ? 'currentColor' : 'none'} /></button></td><td><code>{row.name}</code></td><td>{row.type}</td>
              <td><input aria-label={`${row.name} expression`} value={drafts[row.name] ?? row.default ?? ''} disabled={busy || !row.default} spellCheck={false}
                onChange={event => setDrafts(previous => ({ ...previous, [row.name]: event.target.value }))}
                onBlur={event => commit(row.name, event.target.value)} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }} /></td>
              <td className="used-by">{row.users.length ? row.users.join(', ') : <em>unused</em>}</td>
              <td><button type="button" className="icon-button" title={row.users.length ? `Used by ${row.users.join(', ')}` : `Delete ${row.name}`} aria-label={`Delete ${row.name}`} disabled={busy || row.users.length > 0}
                onClick={() => guarded(() => tools.run('parameter.delete', { name: row.name }))}><Trash2 size={13} /></button></td></tr>)}
          </tbody></table>
          <form className="parameter-add" onSubmit={event => { event.preventDefault(); if (adding.name.trim() && adding.default.trim()) guarded(async () => { await tools.run('parameter.add', { name: adding.name.trim(), type: adding.type, default: adding.default.trim() }); setAdding({ ...adding, name: '', default: '' }); }); }}>
            <input aria-label="New parameter name" placeholder="name" value={adding.name} onChange={event => setAdding({ ...adding, name: event.target.value })} />
            <select aria-label="New parameter type" value={adding.type} onChange={event => setAdding({ ...adding, type: event.target.value })}>{TYPES.map(type => <option key={type}>{type}</option>)}</select>
            <input aria-label="New parameter expression" placeholder="expression, e.g. 40 mm" value={adding.default} onChange={event => setAdding({ ...adding, default: event.target.value })} />
            <button className="button primary" disabled={busy || !adding.name.trim() || !adding.default.trim()}><Plus size={14} />Add</button>
          </form>
          <p className="dialog-hint">Tip: type <code>width = 40 mm</code> in any Edit Feature field to create the parameter and bind it in one step. Star a parameter to keep it at the top. The unit is part of the expression (40 mm, 1.5 in, 30 deg).</p>
        </>}
        {tab === 'sweep' && <>
          <p className="dialog-hint">Rebuilds the model at each value and reports what holds. The model itself is not changed.</p>
          <form className="sweep-form" onSubmit={event => { event.preventDefault(); const made = sweepValues(sweep.from, sweep.to, sweep.steps, unitOf(current?.default)); if (made.error) { setSweepResult({ error: made.error }); return; } guarded(async () => setSweepResult(await tools.sweep({ parameter: sweep.parameter, values: made.values }))); }}>
            <label>Parameter<select aria-label="Sweep parameter" value={sweep.parameter} onChange={event => { setSweep({ ...sweep, parameter: event.target.value, ...sweepRange(parameters.find(row => row.name === event.target.value)?.default) }); setSweepResult(null); }}>{parameters.filter(row => row.default).map(row => <option key={row.name}>{row.name}</option>)}</select></label>
            <label>From<input aria-label="Sweep from" type="text" inputMode="decimal" value={sweep.from} placeholder={String(current?.default ?? '')} onChange={event => setSweep({ ...sweep, from: event.target.value })} /></label>
            <label>To<input aria-label="Sweep to" type="text" inputMode="decimal" value={sweep.to} placeholder={String(current?.default ?? '')} onChange={event => setSweep({ ...sweep, to: event.target.value })} /></label>
            <label>Steps<input aria-label="Sweep steps" type="number" min="2" max="41" value={sweep.steps} onChange={event => setSweep({ ...sweep, steps: event.target.value })} /></label>
            <button className="button primary" disabled={busy || sweep.from === '' || sweep.to === '' || !sweep.parameter}><Play size={14} />{busy ? 'Running…' : 'Run sweep'}</button>
          </form>
          {sweepResult?.error && <p role="alert" className="three-group-error">{sweepResult.error}</p>}
          {sweepResult && !sweepResult.error && <><p role="status" className={sweepResult.failed ? 'three-group-error' : 'dialog-hint'}>{sweepResult.failed ? `${sweepResult.failed} of ${sweepResult.rows.length} values do not build` : `All ${sweepResult.rows.length} values build`}</p>
            <SweepChart rows={sweepResult.rows} parameter={sweepResult.parameter} />
            <table className="parameter-table sweep-table"><thead><tr><th>{sweepResult.parameter}</th><th>Result</th><th>Detail</th></tr></thead><tbody>
              {sweepResult.rows.map(row => { const text = sweepRowText(row, { units: display.units, decimals: display.decimals }); return <tr key={row.value} className={row.ok ? '' : 'sweep-fail'}><td><code>{row.value}</code></td><td>{row.ok ? <Check size={13} /> : <X size={13} />} {text.status}</td><td>{text.detail}</td></tr>; })}
            </tbody></table></>}
        </>}
        {tab === 'drive' && <>
          <p className="dialog-hint">Drag a slider to move a joint: the parameter its mate reads changes, and the model rebuilds when you let go. Undo returns it.</p>
          {!drivers.length && <p className="dialog-hint">This model has no joint to drive yet. A joint can be driven when a mate reads a parameter: add one, and it appears here.</p>}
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
        {tab === 'configurations' && <>
          <p className="dialog-hint">A configuration is a saved set of what varies in this model: parameter values, and (in the Table tab) the features it suppresses, its materials and its appearances. Applying one changes the MT draft in a single step, so Undo reverts it.</p>
          <StorageNote inFile={table.inFile} count={configs.length} />
          <form className="parameter-add" onSubmit={event => { event.preventDefault(); setConfigs(withRow(configs, configName, snapshotValues(parameters))); setConfigName(''); }}>
            <input aria-label="Configuration name" placeholder="Save the current values as…" value={configName} maxLength={40} onChange={event => setConfigName(event.target.value)} />
            <button className="button primary" disabled={busy || !configName.trim()}>Save</button>
          </form>
          {configs.length ? <table className="parameter-table"><thead><tr><th>Name</th><th>Changes now</th><th /></tr></thead><tbody>{configs.map(config => { const changes = configurationDiff(config, parameters, tools.modules); const count = changes.length; return <tr key={config.name}>
            <td>{config.name}</td><td className="used-by">{count ? changes.join(', ') : <em>same as current</em>}</td>
            <td className="row-actions"><button type="button" className="button" disabled={busy || !count || Boolean(previewing)} onClick={() => preview(config)}>Preview</button><button type="button" className="button" disabled={busy || !count} onClick={() => apply(config)}>Apply</button>
              <button type="button" className="icon-button" title={`Delete ${config.name}`} aria-label={`Delete configuration ${config.name}`} disabled={busy} onClick={() => setConfigs(configs.filter(other => other.name !== config.name))}><Trash2 size={13} /></button></td></tr>; })}</tbody></table>
            : <p className="dialog-hint">No saved configurations yet.</p>}
          {configs.length > 0 && <CompareConfigurations configs={configs} tools={tools} busy={busy} guarded={guarded} />}
        </>}
      </div>
    </div>
  </div>;
}

// Explore > Compare: the saved configurations built side by side (inspect.sweep with `sets`), the figures that differ marked, so you can
// choose between them without applying each in turn. Nothing in the model changes.
function CompareConfigurations({ configs, tools, busy, guarded }) {
  const [skipped, setSkipped] = useState([]), [result, setResult] = useState(null);   // every configuration is in, a new one too, unless unticked
  const chosen = configs.filter(config => !skipped.includes(config.name));
  const run = () => guarded(async () => setResult(await tools.sweep({ sets: chosen.map(config => ({ name: config.name, configuration: config.name, values: config.values || {} })) })));
  const rows = result?.sets ? compareRows(result.sets) : [];
  const shown = result?.sets || [];
  const sets = configurationRows(shown.map(set => configs.find(config => config.name === set.name) || {}));   // only what sets them apart: values, suppressed features, materials, colours
  return <section className="compare-configs" aria-label="Compare configurations">
    <h3>Compare side by side</h3>
    <div className="compare-pick">{configs.map(config => <label key={config.name}><input type="checkbox" checked={!skipped.includes(config.name)} onChange={event => { setSkipped(event.target.checked ? skipped.filter(name => name !== config.name) : [...skipped, config.name]); setResult(null); }} /> {config.name}</label>)}
      <button type="button" className="button" disabled={busy || chosen.length < 2 || chosen.length > 12} onClick={run}><Play size={13} />{busy ? 'Building…' : `Build and compare ${chosen.length}`}</button></div>
    {shown.length > 0 && <table className="parameter-table compare-table"><thead><tr><th /> {shown.map(set => <th key={set.name}>{set.name}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.id} className={row.differs ? 'differs' : ''}><td>{row.label}</td>{row.cells.map((cell, index) => <td key={index}>{cell === '' ? '—' : cell}</td>)}</tr>)}
      {sets.rows.map(row => <tr key={row.key} className="differs"><td><code>{row.label}</code></td>{row.cells.map((cell, index) => <td key={index}>{cell || '—'}</td>)}</tr>)}
      {sets.same > 0 && <tr><td colSpan={shown.length + 1} className="dialog-hint">{sets.same} other settings are the same in all of them.</td></tr>}
      {shown.some(set => !set.ok) && <tr className="sweep-fail"><td>Builds</td>{shown.map(set => <td key={set.name} title={set.error || ''}>{set.ok ? <Check size={13} /> : <X size={13} />}</td>)}</tr>}
    </tbody></table>}
  </section>;
}

// Where the table is kept: in the file (it travels with it), or still in this browser from an older MT Studio.
function StorageNote({ inFile, count }) {
  if (inFile) return <p className="dialog-hint">Kept in the MT file: saving the model saves them, and they travel with it.</p>;
  return count ? <p className="dialog-hint">These were kept in this browser only. The next change writes them into the MT file.</p> : null;
}

// One cell of a feature, material or appearance column.
function ExtraCell({ config, column, materials = [], onChange }) {
  const value = extraCell(config, column), label = `${config.name} ${columnLabel(column)}`;
  if (column.kind === 'features') return <select aria-label={label} value={value} onChange={event => onChange(event.target.value)}><option value="">-</option><option value="suppressed">suppressed</option><option value="built">built</option></select>;
  const list = column.kind === 'materials' ? `p13-materials-${column.module}` : undefined;
  return <><input aria-label={label} defaultValue={value} list={list} placeholder={column.kind === 'materials' ? 'material' : '#rrggbb'} spellCheck={false} onBlur={event => onChange(event.target.value)} />
    {list && <datalist id={list}>{materials.map(name => <option key={name} value={name} />)}</datalist>}</>;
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
    <p className="dialog-hint">Enter one value per frame for each joint you want to drive. Work and intersection limits are checked between frames. Zero leaves either limit open.</p>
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
  if (!graph.nodes.length) return <p className="dialog-hint">This model has no parameters yet.</p>;
  const levels = Math.max(...graph.nodes.map(node => node.level)) + 1, columnWidth = 190, rowHeight = 30, boxWidth = 150;
  const rows = {}, place = {};
  for (const node of graph.nodes) { const row = rows[node.level] = (rows[node.level] || 0) + 1; place[node.id] = { x: 12 + node.level * columnWidth, y: 12 + (row - 1) * rowHeight }; }
  const height = 24 + Math.max(...Object.values(rows)) * rowHeight, width = 24 + levels * columnWidth;
  const driven = lit ? drivenBy(graph, lit) : null;
  const on = id => !driven || id === lit || driven.has(id);
  return <>
    <p className="dialog-hint">Which parameter drives what: an arrow from a parameter to another whose expression uses it, and to every module that reads it. Point at a parameter to see all it changes.</p>
    <div className="p6-graph"><svg width={width} height={height} role="img" aria-label="Parameter graph">
      {graph.edges.map(edge => { const a = place[edge.from], b = place[edge.to], shown = driven && on(edge.from) && on(edge.to);
        return <path key={edge.from + edge.to} className={shown ? 'p6-lit' : driven ? 'p6-dim' : ''} d={`M${a.x + boxWidth} ${a.y + 11} C${a.x + boxWidth + 30} ${a.y + 11} ${b.x - 30} ${b.y + 11} ${b.x} ${b.y + 11}`} />; })}
      {graph.nodes.map(node => { const at = place[node.id];
        return <g key={node.id} className={`p6-node-${node.kind}${lit === node.id ? ' p6-lit' : ''}${on(node.id) ? '' : ' p6-dim'}`} onMouseEnter={() => setLit(node.id)} onMouseLeave={() => setLit(null)} onClick={() => setLit(lit === node.id ? null : node.id)}>
          <rect x={at.x} y={at.y} width={boxWidth} height={22} rx={4} /><text x={at.x + 6} y={at.y + 15}>{(node.label + (node.value ? ` = ${node.value}` : '')).slice(0, 24)}</text>
          <title>{node.kind === 'parameter' ? `${node.label} = ${node.value}` : `module ${node.label}`}</title></g>; })}
    </svg></div>
  </>;
}

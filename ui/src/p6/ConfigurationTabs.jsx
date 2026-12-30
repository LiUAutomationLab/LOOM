// The Parameters window's Variants pages: Configurations (save, switch, compare), Table (edit every cell) and Rules (what must always hold).
// They only show and ask: every change goes through `setConfigs` and `setRules` of ParametersDialog.jsx, which write the MT file's table.
import React, { useEffect, useState } from 'react';
import { ArrowRight, Check, CircleCheck, Columns2, Download, Eye, Pencil, Play, Plus, RefreshCw, Table2, Trash2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { snapshotValues } from '../configurations.js';
import { briefBroken, compareRows, configurationRows, resultCsv, withBriefMeasures } from '../sweepValues.js';
import { useBriefLimits } from '../briefLimits.js';
import { useDisplayUnits } from '../documentSettings.js';
import SweepFitted, { checkRows } from '../SweepFitted.jsx';
import SweepMeasurePicker from '../SweepMeasurePicker.jsx';
import { EXTRA_KINDS, checkRules, columnLabel, columnModules, configurationChangeRows, extraCell, mateModules, mateValues, renamedRows, ruleText, sameAsEarlier, setCell, setExtraCell, updatedRow, withRow } from './configTools.js';
import { t } from '../i18n/index.js';

const SHOWN = 5;   // changes named on a row before "and 6 more"

export function Changes({ rows }) {
  const [all, setAll] = useState(false), shown = all ? rows : rows.slice(0, SHOWN);
  return <div className="pw-changes">{shown.map(row => <span key={row.kind + row.name} className="pw-change"><code>{row.name}</code><del>{row.from || 'none'}</del><ArrowRight size={11} aria-label="to" /><ins>{row.to}</ins></span>)}
    {rows.length > SHOWN && <button type="button" className="pw-link" onClick={() => setAll(!all)}>{all ? t('Show fewer') : `and ${rows.length - SHOWN} more`}</button>}</div>;
}

// A name field and its button. A name that is taken says so before it replaces that configuration's values.
function SaveRow({ configs, parameters, busy, setConfigs, label, button }) {
  const [name, setName] = useState(''), clean = name.trim(), taken = configs.some(row => row.name === clean);
  const values = snapshotValues(parameters), count = Object.keys(values).length;
  return <form className="pw-bar" onSubmit={event => { event.preventDefault(); if (!clean) return; setConfigs(taken ? updatedRow(configs, clean, values) : withRow(configs, clean, values)); setName(''); }}>
    <input className="pw-grow" aria-label={label} placeholder={t('Name it, such as Small')} value={name} maxLength={40} onChange={event => setName(event.target.value)} />
    <button className="button primary" disabled={busy || !clean}>{taken ? <RefreshCw size={14} /> : <Plus size={14} />}{taken ? t('Update {clean}', { clean: clean }) : button}</button>
    <small>{taken ? t('{clean} exists: its values are replaced by the model\'s.', { clean: clean }) : `Keeps the ${count === 1 ? 'value' : `${count} values`} the model has now.`}</small>
  </form>;
}

export function ConfigurationsTab({ configs, parameters, tools, busy, previewing, guarded, setConfigs, setError, broken, preview, apply, onTable }) {
  const [renaming, setRenaming] = useState(null);
  const rename = () => { const made = renamedRows(configs, renaming.from, renaming.to); if (made.error) { setError(made.error); return; } if (renaming.to.trim() !== renaming.from) setConfigs(made.rows); setRenaming(null); };
  return <>
    <section className="pw-card"><SaveRow configs={configs} parameters={parameters} busy={busy} setConfigs={setConfigs} label={t('Configuration name')} button="Save current values" /></section>
    {configs.length ? <section className="pw-card pw-list" aria-label={t('Saved configurations')}>{configs.map(config => {
      const rows = configurationChangeRows(config, parameters, tools.modules), twin = sameAsEarlier(configs, config.name), failing = broken(config);
      return <article key={config.name} className={`pw-config${rows.length ? '' : ' pw-now'}`} aria-label={config.name}>
        <div className="pw-config-head">
          {renaming?.from === config.name ? <form className="pw-rename" onSubmit={event => { event.preventDefault(); rename(); }}><input autoFocus aria-label={t('New name for {name}', { name: config.name })} value={renaming.to} maxLength={40}
              onChange={event => setRenaming({ ...renaming, to: event.target.value })} onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); setRenaming(null); } }} /><button className="button" disabled={busy}>{t('Rename')}</button></form>
            : <><h4>{config.name}</h4><button type="button" className="icon-button pw-quiet" title={t('Rename {name}', { name: config.name })} aria-label={t('Rename {name}', { name: config.name })} disabled={busy} onClick={() => setRenaming({ from: config.name, to: config.name })}><Pencil size={12} /></button></>}
          {!rows.length && !twin && <span className="pw-pill ok"><CircleCheck size={12} />{t('In use')}</span>}
          {failing.length > 0 && <span className="pw-pill bad" title={failing.map(row => row.rule).join('; ')}>{t('Breaks')} {failing.length === 1 ? t('a rule') : t('{length} rules', { length: failing.length })}</span>}
          <span className="pw-space" />
          {rows.length > 0 && <><button type="button" className="button" title={t('See it in the 3D view first; nothing is kept until you say so')} disabled={busy || Boolean(previewing)} onClick={() => preview(config)}><Eye size={13} />{t('Preview')}</button>
            <button type="button" className="button pw-soft" title={failing.length ? t('Not applied while it breaks: {rule}', { rule: failing[0].rule }) : t('Give the model these values. Undo takes it back')} disabled={busy || Boolean(previewing)} onClick={() => apply(config)}>{t('Apply')}</button></>}
          <button type="button" className="icon-button" title={t('Edit its values in the Table')} aria-label={t('Edit the values of {name}', { name: config.name })} onClick={onTable}><Table2 size={14} /></button>
          {rows.length > 0 && <button type="button" className="icon-button" title={t('Set {name} to the values the model has now', { name: config.name })} aria-label={t('Update {name} to the model\'s values', { name: config.name })} disabled={busy} onClick={() => setConfigs(updatedRow(configs, config.name, snapshotValues(parameters)))}><RefreshCw size={14} /></button>}
          <button type="button" className="icon-button" title={t('Delete {name}. Undo brings it back', { name: config.name })} aria-label={t('Delete configuration {name}', { name: config.name })} disabled={busy} onClick={() => setConfigs(configs.filter(other => other.name !== config.name))}><Trash2 size={14} /></button>
        </div>
        {twin ? <p className="pw-note warn">{t('Holds the same values as')} {twin}. <button type="button" className="pw-link" onClick={onTable}>{t('Change its values')}</button> {t('to make it a variant of its own.')}</p>
          : rows.length ? <Changes rows={rows} /> : <p className="pw-note">{t('The model has these values now.')}</p>}
      </article>; })}</section>
      : <section className="pw-empty"><h4>{t('No configurations yet')}</h4><p>{t('Set the parameters to one size and save it here.')} <InfoTip about="configurations">{t('Then change them and save the next. You can switch between the sizes in one step.')}</InfoTip></p></section>}
    {configs.length > 1 && <Compare configs={configs} tools={tools} busy={busy} guarded={guarded} />}
  </>;
}

// Review > Compare: the saved configurations built side by side (inspect.sweep with `sets`), the figures that differ marked, so you can
// choose between them without applying each in turn. Nothing in the model changes. Figures in the document's units, like the gallery and
// the sweep (EXP-022); any measure can be added (EXP-050); "Compare in 3D" opens the gallery on the chosen ones (EXP-057).
function Compare({ configs, tools, busy, guarded }) {
  const display = useDisplayUnits();
  const [skipped, setSkipped] = useState([]), [result, setResult] = useState(null);   // every configuration is in, a new one too, unless unticked
  const [extra, setExtra] = useState([]);
  const brief = useBriefLimits(tools), asked = withBriefMeasures(extra, brief.limits);   // the Brief's measures are taken too: each column says what it misses (EXP-052)
  const chosen = configs.filter(config => !skipped.includes(config.name)), different = chosen.filter(config => !sameAsEarlier(chosen, config.name)).length;
  const run = () => guarded(async () => setResult(await tools.sweep({ sets: chosen.map(config => ({ name: config.name, configuration: config.name, values: config.values || {} })), ...(asked.length ? { measures: asked.map(item => item.id) } : {}) })));
  const shown = (result?.sets || []).filter(set => configs.some(config => config.name === set.name)), rows = shown.length ? compareRows(shown, display, asked) : [];
  const csv = () => { const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([resultCsv(shown, 'configuration', display, asked)], { type: 'text/csv' })); link.download = 'configurations_compared.csv'; link.click(); };
  const in3d = () => window.dispatchEvent(new CustomEvent('mt-open-gallery', { detail: { source: 'configs', names: chosen.map(config => config.name) } }));
  const sets = configurationRows(shown.map(set => configs.find(config => config.name === set.name) || {}));   // only what sets them apart: values, suppressed features, materials, colours
  const why = chosen.length < 2 ? 'Choose at least two.' : chosen.length > 12 ? 'Choose at most 12.' : different < 2 ? 'These hold the same values, so there is nothing to compare yet.' : 'Builds each one and lists what differs. The model is not changed.';
  return <section className="pw-card" aria-label={t('Compare configurations')}>
    <h4 className="pw-card-title">{t('Compare side by side')}</h4>
    <div className="pw-bar">{configs.map(config => <button type="button" key={config.name} className="pw-chip" aria-pressed={!skipped.includes(config.name)} onClick={() => { setSkipped(skipped.includes(config.name) ? skipped.filter(name => name !== config.name) : [...skipped, config.name]); setResult(null); }}><Check size={12} />{config.name}</button>)}
      <span className="pw-space" /><button type="button" className="button" disabled={busy || chosen.length < 2 || chosen.length > 12 || different < 2} onClick={run}><Play size={13} />{busy ? t('Working…') : t('Build and compare {length}', { length: chosen.length })}</button>
      <small>{why}</small></div>
    <div className="gallery-tools"><SweepMeasurePicker tools={tools} value={extra} onChange={setExtra} disabled={busy} />
      {shown.length > 0 && <button type="button" className="button" title={t('Save the figures as a CSV file')} onClick={csv}><Download size={14} />CSV</button>}
      <button type="button" className="button" title={t('Build them as pictures and compare two in the 3D view')} disabled={busy || chosen.length < 2} onClick={in3d}><Columns2 size={14} />{t('Compare in 3D')}</button></div>
    {shown.length > 0 && <div className="pw-scroll"><table className="parameter-table pw-compare"><thead><tr><th />{shown.map(set => <th key={set.name}>{set.name}</th>)}</tr></thead><tbody>
      {rows.map(row => <tr key={row.id} className={row.differs ? 'differs' : ''}><td>{row.label}</td>{row.cells.map((cell, index) => <td key={index}>{cell === '' ? '—' : cell}</td>)}</tr>)}
      {sets.rows.map(row => <tr key={row.key} className="differs"><td><code>{row.label}</code></td>{row.cells.map((cell, index) => <td key={index}>{cell || '—'}</td>)}</tr>)}
      {sets.same > 0 && <tr><td colSpan={shown.length + 1} className="pw-note">{t('{same} other settings are the same in all of them.', { same: sets.same })}</td></tr>}
      {brief.limits.length > 0 && <tr className={shown.some(set => briefBroken(set, brief.limits).length) ? 'differs' : ''}><td title={brief.limits.map(limit => `${limit.id} ${limit.title}: ${limit.op} ${limit.limit}${limit.op === 'between' ? `–${limit.limit_high}` : ''} ${limit.unit}`).join('\n')}>{t('Brief ({length})', { length: brief.limits.length })}</td>{shown.map(set => { const misses = briefBroken(set, brief.limits); return <td key={set.name} title={misses.map(item => `${item.id} ${item.title}`).join('\n')}>{!set.ok ? '—' : misses.length ? <span className="pw-pill bad">misses {misses.map(item => item.id).join(', ')}</span> : <span className="pw-pill ok">meets</span>}</td>; })}</tr>}
      {shown.some(set => !set.ok) && <tr className="sweep-fail"><td>{t('Builds')}</td>{shown.map(set => <td key={set.name} title={set.error || ''}>{set.ok ? <Check size={13} /> : <X size={13} />}</td>)}</tr>}
    </tbody></table></div>}
    {shown.length > 0 && !busy && <SweepFitted tools={tools} rows={checkRows(shown.map(set => ({ ...set, variant: { configuration: set.name, values: configs.find(config => config.name === set.name)?.values || {} } })))} names={shown.map(set => set.name)}
      limits={brief.limits} measures={asked.map(item => item.id)} />}
  </section>;
}

export function TableTab({ configs, columns, extra, rules, parameters, tools, busy, guarded, previewing, setConfigs, setAdded, broken, preview, apply, saveCsv }) {
  const [column, setColumn] = useState({ kind: 'features', module: '' });
  const model = name => String(parameters.find(row => row.name === name)?.default ?? '').trim();
  const mating = mateModules(tools.modules), [classes, setClasses] = useState({}), wanted = [...new Set(mating.map(row => row.class))].join(' ');
  useEffect(() => {      // the inputs of the mates' classes, asked for when a mate value is wanted
    if (column.kind !== 'mate' || !wanted) return;
    Promise.all(wanted.split(' ').map(name => tools.describe(name).then(found => [name, found?.parameters || []], () => [name, []]))).then(rows => setClasses(Object.fromEntries(rows)));
  }, [column.kind, wanted]);   // eslint-disable-line react-hooks/exhaustive-deps
  const modules = column.kind === 'mate' ? mateValues(tools.modules, classes).map(value => `${value.module}.${value.field}`) : columnModules(column.kind, tools.modules);
  const addColumn = () => { if (column.kind !== 'mate') { setAdded(previous => [...previous, { ...column }]); return; } const [module, field] = column.module.split('.'); guarded(() => tools.run('size.parameter', { module, field })); };
  return <>
    {configs.length > 0 && <div className="pw-bar"><span className="pw-key differs" />{t('Differs from the model now')}<span className="pw-key empty" />{t('Empty: the model’s value')}<span className="pw-space" />
      <button type="button" className="button" title={t('Save this table as a CSV file')} onClick={saveCsv}><Download size={14} />CSV</button></div>}
    {configs.length > 0 && <section className="pw-card pw-list"><div className="pw-scroll"><table className="parameter-table pw-table"><thead><tr><th>{t('Configuration')}</th>{columns.map(name => <th key={name}><code>{name}</code><small>{model(name)}</small></th>)}{extra.map(item => <th key={item.kind + item.module}><span>{EXTRA_KINDS[item.kind]}</span><small>{item.module}</small></th>)}{rules.length > 0 && <th>{t('Rules')}</th>}<th><span className="pw-sr">{t('Actions')}</span></th></tr></thead><tbody>
      {configs.map(config => { const failing = broken(config), now = !configurationChangeRows(config, parameters, tools.modules).length; return <tr key={config.name}><th scope="row">{config.name}{now && <CircleCheck size={12} aria-label={t('in use')} />}</th>
        {columns.map(name => { const value = config.values?.[name]; return <td key={name} className={value === undefined ? 'p6-unset' : value.trim() !== model(name) ? 'pw-differs' : ''}><input key={value ?? ''} aria-label={`${config.name} ${name}`} title={value !== undefined && value.trim() !== model(name) ? t('The model has {value}', { value: model(name) }) : undefined} defaultValue={value ?? ''} placeholder={model(name)} spellCheck={false}
          onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }} onBlur={event => { if ((value ?? '') !== event.target.value.trim()) setConfigs(setCell(configs, config.name, name, event.target.value)); }} /></td>; })}
        {extra.map(item => <td key={item.kind + item.module} className={extraCell(config, item) === '' ? 'p6-unset' : ''}><ExtraCell config={config} column={item} materials={tools.document?.materials}
          onChange={text => { if (extraCell(config, item) !== text.trim()) setConfigs(setExtraCell(configs, config.name, item, text)); }} /></td>)}
        {rules.length > 0 && <td title={failing.map(row => row.rule).join('; ')}><span className={`pw-pill ${failing.length ? 'bad' : 'ok'}`}>{failing.length ? t('{length} broken', { length: failing.length }) : 'holds'}</span></td>}
        <td className="row-actions"><button type="button" className="icon-button" title={t('Preview {name} in the 3D view', { name: config.name })} aria-label={t('Preview {name}', { name: config.name })} disabled={busy || now || Boolean(previewing)} onClick={() => preview(config)}><Eye size={14} /></button><button type="button" className="button pw-soft" disabled={busy || now || Boolean(previewing)} onClick={() => apply(config)}>{t('Apply')}</button></td></tr>; })}
    </tbody></table></div></section>}
    <section className="pw-card"><h4 className="pw-card-title">{t('Add a row')}</h4><SaveRow configs={configs} parameters={parameters} busy={busy} setConfigs={setConfigs} label={t('New configuration row')} button="Add row" /></section>
    {configs.length > 0 && <section className="pw-card"><h4 className="pw-card-title">{t('Add a column')}</h4><form className="pw-bar" onSubmit={event => { event.preventDefault(); if (column.module) { addColumn(); setColumn({ ...column, module: '' }); } }}>
      <select aria-label={t('Column kind')} value={column.kind} onChange={event => setColumn({ kind: event.target.value, module: '' })}>{Object.entries(EXTRA_KINDS).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}{mating.length > 0 && <option value="mate">{t('Mate value')}</option>}</select>
      <select className="pw-grow" aria-label={t('Column module')} value={column.module} disabled={!modules.length} onChange={event => setColumn({ ...column, module: event.target.value })}><option value="">{modules.length ? t('Choose a step…') : t('This model has no such step')}</option>
        {modules.map(name => <option key={name}>{name}</option>)}</select>
      <button className="button" disabled={!column.module}><Plus size={14} />{t('Add column')}</button>
      <small><InfoTip about={t('the column')}>{column.kind === 'mate' ? t('The value becomes a parameter of this file, so each configuration can have its own.') : column.kind === 'features' ? t('Lets a configuration leave a feature out.') : column.kind === 'materials' ? t('Gives each configuration its own material, for a step that assigns one.') : t('Gives each configuration its own colour, for a step that sets one.')}</InfoTip></small>
    </form></section>}
  </>;
}

// One cell of a feature, material or appearance column.
function ExtraCell({ config, column, materials = [], onChange }) {
  const value = extraCell(config, column), label = `${config.name} ${columnLabel(column)}`;
  if (column.kind === 'features') return <select aria-label={label} value={value} onChange={event => onChange(event.target.value)}><option value="">{t('as the model')}</option><option value="suppressed">suppressed</option><option value="built">built</option></select>;
  const list = column.kind === 'materials' ? `p13-materials-${column.module}` : undefined;
  return <><input key={value} aria-label={label} defaultValue={value} list={list} placeholder={column.kind === 'materials' ? 'material' : '#rrggbb'} spellCheck={false} onBlur={event => onChange(event.target.value)} />
    {list && <datalist id={list}>{materials.map(name => <option key={name} value={name} />)}</datalist>}</>;
}

// Examples made from this model's own lengths, so a click gives a rule that can be read and changed.
function ruleExamples(parameters) {
  const lengths = parameters.filter(row => row.type === 'Length' && row.default).slice(0, 2).map(row => row.name);
  return lengths.length < 2 ? [] : [`${lengths[0]} > 1 mm`, `${lengths[1]} >= 2 * ${lengths[0]}`, `if ${lengths[1]} > 50 mm then ${lengths[0]} >= 2 mm`];
}

export function RulesTab({ configs, rules, parameters, busy, setRules }) {
  const [draft, setDraft] = useState(''), [error, setError] = useState('');
  const add = event => {
    event.preventDefault();
    const text = draft.trim(), [verdict] = checkRules([text], { values: {} }, parameters);
    if (verdict.error) { setError(verdict.error); return; }
    setRules([...rules.filter(other => ruleText(other) !== text), { rule: text, enabled: true }]); setDraft(''); setError('');
  };
  const verdict = (rule, config) => {
    const [found] = checkRules([ruleText(rule)], config, parameters);
    return <span key={config.name} className={`pw-pill ${rule.enabled === false ? '' : found.ok ? 'ok' : 'bad'}`} title={found.error || ''}>{config.name}: {rule.enabled === false ? t('not checked') : found.ok ? 'holds' : found.error ? t('cannot be read') : 'broken'}</span>;
  };
  return <>
    <section className="pw-card"><form className="pw-bar" onSubmit={add}>
      <input className="pw-grow pw-code" aria-label={t('New configuration rule')} aria-invalid={Boolean(error)} placeholder="length >= 2 * width" value={draft} onChange={event => { setDraft(event.target.value); setError(''); }} spellCheck={false} />
      <button className="button primary" disabled={busy || !draft.trim()}><Plus size={14} />{t('Add rule')}</button>
      {error && <small className="pw-error" role="alert">{error}</small>}
      {ruleExamples(parameters).length > 0 && <div className="pw-examples"><span>{t('Try')}</span>{ruleExamples(parameters).map(text => <button type="button" key={text} className="pw-chip pw-code" onClick={() => { setDraft(text); setError(''); }}>{text}</button>)}</div>}
    </form></section>
    {rules.length ? <section className="pw-card pw-list" aria-label={t('Rules')}>{rules.map((rule, index) => <article key={ruleText(rule) + index} className={`pw-config${rule.enabled === false ? ' pw-off' : ''}`}>
      <div className="pw-config-head"><input type="checkbox" title={rule.enabled === false ? t('Kept, not checked') : t('Checked before a configuration is applied')} aria-label={t('Check rule {value}', { value: ruleText(rule) })} checked={rule.enabled !== false} disabled={busy} onChange={event => setRules(rules.map((other, at) => (at === index ? { ...other, enabled: event.target.checked } : other)))} />
        <code>{ruleText(rule)}</code><span className="pw-space" />
        <button type="button" className="icon-button" title={t('Delete this rule. Undo brings it back')} aria-label={t('Delete rule {value}', { value: ruleText(rule) })} disabled={busy} onClick={() => setRules(rules.filter((_, at) => at !== index))}><Trash2 size={14} /></button></div>
      <div className="pw-changes">{verdict(rule, { name: 'Model now', values: {} })}{configs.map(config => verdict(rule, config))}</div>
    </article>)}</section>
      : <section className="pw-empty"><h4>{t('No rules yet')}</h4><p>{t('A rule every configuration must keep.')} <InfoTip about="rules">{t('A configuration that breaks a rule is not applied.')}</InfoTip></p></section>}
  </>;
}

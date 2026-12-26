import React, { useEffect, useState } from 'react';
import { Combine, Plus, ToggleLeft, Trash2 } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { cellLines, combinationNames, newInput, readCellLines } from './configInputs.js';
import { t } from '../i18n/index.js';

// Parameters window > Variants > Inputs (audit EXP-058): independent choices whose combinations are the configurations, as Onshape's
// configuration inputs. A list ("Size": S, M, L) or a check ("Lid": off, on); each option sets parameters, one "name = value" a line.
// "Make the combinations" saves the inputs and writes every combination into the table (configuration.combine); rows made by hand stay.
export default function ConfigurationInputs({ saved = [], configs = [], parameters = [], tools, busy, guarded, setError }) {
  const [inputs, setInputs] = useState(saved);
  const steps = (tools.modules || []).map(row => row.name).filter(Boolean);   // the step names a line may suppress, build or give a material
  const [touched, setTouched] = useState(false);
  const savedKey = JSON.stringify(saved);   // a fresh [] each render must not reset the page
  useEffect(() => { if (!touched) setInputs(saved); }, [savedKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  const change = next => { setInputs(next); setTouched(true); };
  const setInput = (at, patch) => change(inputs.map((row, index) => (index === at ? { ...row, ...patch } : row)));
  const setOption = (at, which, patch) => setInput(at, { options: inputs[at].options.map((option, index) => (index === which ? { ...option, ...patch } : option)) });
  const problems = inputs.flatMap(input => input.options.flatMap(option => readCellLines(option.text ?? cellLines(option), parameters, steps).problems.map(text => `${input.name} = ${option.name}: ${text}`)));
  const names = combinationNames(inputs), made = configs.filter(row => row.choice).length, own = configs.length - made;
  const clean = () => inputs.map(input => ({ name: input.name, kind: input.kind, options: input.options.map(({ text, ...option }) => (text === undefined ? option : (({ values, features, materials, appearances }) => ({ name: option.name, values, features, materials, appearances }))(readCellLines(text, parameters, steps)))) }));
  const combine = () => guarded(async () => {
    try { await tools.run('configuration.combine', { inputs: clean() }); setTouched(false); } catch (error) { setError(error.message || String(error)); }
  });
  return <>
    <section className="pw-card"><div className="pw-bar">
      <button type="button" className="button" disabled={busy || inputs.length >= 6} onClick={() => change([...inputs, newInput(inputs, 'list')])}><Plus size={14} />{t('List')}</button>
      <button type="button" className="button" disabled={busy || inputs.length >= 6} onClick={() => change([...inputs, newInput(inputs, 'check')])}><ToggleLeft size={14} />{t('Check')}</button>
      <span className="pw-grow" />
      <button type="button" className="button primary" disabled={busy || !inputs.length || problems.length > 0 || names.length > 64 || (!touched && made === names.length && names.length > 0)}
        title={names.length > 64 ? t('{length} combinations: a model keeps at most 64', { length: names.length }) : t('Save the inputs and write every combination into the configuration table')} onClick={combine}><Combine size={14} />{t('Make')} {names.length || ''} combination{names.length === 1 ? '' : 's'}</button>
    </div>
    {names.length > 0 && <p className="dialog-hint">{names.slice(0, 12).join(', ')}{names.length > 12 ? ` and ${names.length - 12} more` : ''}.{own > 0 ? ` ${own} configuration${own === 1 ? '' : 's'} made by hand stay${own === 1 ? 's' : ''}.` : ''}</p>}
    {problems.length > 0 && <p className="pw-error" role="alert">{problems[0]}{problems.length > 1 ? ` (and ${problems.length - 1} more)` : ''}</p>}
    </section>
    {inputs.length ? <section className="pw-card pw-list" aria-label={t('Inputs')}>{inputs.map((input, at) => <article key={at} className="pw-config">
      <div className="pw-config-head">
        <input className="pw-grow" aria-label={t('Input name')} value={input.name} disabled={busy} maxLength={40} onChange={event => setInput(at, { name: event.target.value })} />
        <small>{input.kind === 'check' ? t('check: off or on') : t('list of {length}', { length: input.options.length })}</small>
        <button type="button" className="icon-button" title={t('Delete this input. The configurations it made stay until the next Make')} aria-label={t('Delete input {name}', { name: input.name })} disabled={busy} onClick={() => change(inputs.filter((_, index) => index !== at))}><Trash2 size={14} /></button>
      </div>
      <div className="pw-input-options">{input.options.map((option, which) => <label key={which} className="pw-input-option">
        <span><input aria-label={t('Option name of {name}', { name: input.name })} value={option.name} disabled={busy || input.kind === 'check'} maxLength={40} onChange={event => setOption(at, which, { name: event.target.value })} />
          {input.kind === 'list' && input.options.length > 2 && <button type="button" className="icon-button" aria-label={t('Delete option {name}', { name: option.name })} disabled={busy} onClick={() => setInput(at, { options: input.options.filter((_, index) => index !== which) })}><Trash2 size={12} /></button>}</span>
        <textarea className="pw-code" rows={3} spellCheck={false} disabled={busy} placeholder={input.kind === 'check' && which === 0 ? t('nothing (the model as it is)') : `${parameters[0]?.name || 'width'} = ${parameters[0]?.default || '40 mm'}`}
          aria-label={t('Parameters set by {name} = {name2}', { name: input.name, name2: option.name })} value={option.text ?? cellLines(option)} onChange={event => setOption(at, which, { text: event.target.value })} />

      </label>)}
        {input.kind === 'list' && input.options.length < 12 && <button type="button" className="button" disabled={busy} onClick={() => setInput(at, { options: [...input.options, { name: String.fromCharCode(65 + input.options.length), values: {} }] })}><Plus size={14} />{t('Option')}</button>}
      </div>
    </article>)}</section>
      : <section className="pw-empty"><h4>{t('No inputs yet')}</h4><p>{t('Independent choices, such as a size list and a lid check, whose combinations become configurations.')} <InfoTip about="inputs">{t('Each option sets cells, one a line:')} <code>{t('width = 40 mm')}</code>, <code>{t('suppress lid')}</code>, <code>{t('build lid')}</code>, <code>{t('material body = Steel')}</code> or <code>{t('colour body = #c03030')}</code>. Make the combinations writes one configuration per combination into the table; configurations made by hand stay.</InfoTip></p></section>}
  </>;
}

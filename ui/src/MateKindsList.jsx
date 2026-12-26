import React from 'react';
import { MATE_KINDS, readKinds } from './mateKinds.js';
import { t } from './i18n/index.js';

// Mate set > Mate types: one row per mate with its type, not a raw JSON list box (Audit AS-024, 2026-12-08). The value stays the MT list
// (["coincident","distance"]); an expression that is not a written list (a parameter, a let) is shown as text to edit as before.
export default function MateKindsList({ value, onChange }) {
  const kinds = readKinds(value);
  if (!kinds) return <input aria-label={t('Mate types (an expression)')} value={value || ''} onChange={event => onChange(event.target.value)} />;
  const write = next => onChange(JSON.stringify(next));
  return <div className="mate-kinds">
    {kinds.map((kind, index) => <div className="row-actions" key={index}>
      <label>{t('Mate')} {index + 1}<select aria-label={`Mate ${index + 1} type`} value={kind} onChange={event => write(kinds.map((item, at) => at === index ? event.target.value : item))}>
        {(MATE_KINDS.includes(kind) ? MATE_KINDS : [kind, ...MATE_KINDS]).map(option => <option key={option} value={option}>{option}</option>)}</select></label>
      <button type="button" className="button" aria-label={`Remove mate ${index + 1}`} onClick={() => write(kinds.filter((_, at) => at !== index))}>{t('Remove')}</button>
    </div>)}
    <select aria-label={t('Add a mate')} value="" onChange={event => event.target.value && write([...kinds, event.target.value])}>
      <option value="">{t('Add a mate…')}</option>
      {MATE_KINDS.map(kind => <option key={kind} value={kind}>{kind}</option>)}
    </select>
  </div>;
}

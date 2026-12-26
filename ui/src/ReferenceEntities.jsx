import React from 'react';
import { REFERENCE_KINDS, referenceRows, referenceEntities } from './insertGuesses.js';
import { valueWords } from './featureGuide.js';
import { t } from './i18n/index.js';

// Reference sketch (TG-177): for each body clicked into References, what it brings into the sketch, chosen from a list, and whether it is profile
// (to extrude) or fixed construction (to dimension against). The entities row is written from these; statements typed there by hand stay.
export default function ReferenceEntities({ values, setValues, setActive }) {
  const rows = referenceRows(values.entities, values.references);
  const change = (index, patch) => setValues(previous => {
    const next = referenceRows(previous.entities, previous.references).map(row => (row.index === index ? { ...row, ...patch } : row));
    return { ...previous, entities: referenceEntities(previous.entities, next) };
  });
  return <div className="mf-reference-entities" role="group" aria-label={t('what each body brings in')}>
    {!rows.length && <p className="step-hint">{t('No bodies yet:')} <button type="button" className="module-word" onClick={() => setActive('references')}>{t('click bodies')}</button> {t('in the 3D view or the Browser to bring their edges in.')}</p>}
    {rows.map(row => <div key={row.index} className="mf-reference-row">
      <span>{valueWords(row.body)}</span>
      <select aria-label={t('what {body} brings in', { body: row.body })} value={row.kind} onChange={event => change(row.index, { kind: event.target.value })}>
        <option value="">{t('nothing yet')}</option>
        {REFERENCE_KINDS.map(([kind, words]) => <option key={kind} value={kind}>{words}</option>)}
      </select>
      <label><input type="checkbox" checked={row.profile} disabled={!row.kind} onChange={event => change(row.index, { profile: event.target.checked })} /> {t('as profile')}</label>
    </div>)}
  </div>;
}

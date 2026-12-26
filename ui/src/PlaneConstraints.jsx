import React from 'react';
import { PLANE_CONSTRAINTS, constraintNote, readConstraints, writeConstraints } from './planeConstraints.js';
import { t } from './i18n/index.js';

// One constraint choice per pick of Plane from picks (Round 3 PF-037, planeConstraints.js).
export default function PlaneConstraints({ picks, value, onChange }) {
  if (!picks) return <small className="step-hint">{t('Pick 1 to 3 faces, edges or corners first: each gets a constraint here.')}</small>;
  const words = readConstraints(value, picks), note = constraintNote(words);
  return <div className="plane-constraints" role="group" aria-label={t('Constraint per pick')}>
    {words.map((word, index) => <label key={index} className="plane-constraint">
      <span>{t('Pick')} {index + 1}</span>
      <select aria-label={`Pick ${index + 1} constraint`} value={word}
        onChange={event => { const next = [...words]; next[index] = event.target.value; onChange(writeConstraints(next)); }}>
        {PLANE_CONSTRAINTS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>)}
    {note && <small className="step-hint">{note}</small>}
  </div>;
}

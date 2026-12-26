import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { t } from './i18n/index.js';

// More to measure in a sweep, a gallery or a compare than volume, mass and size (audit EXP-050): any number an evaluator gives without
// arguments of its own (inspect.measures: stability, cost, wall thickness, tip margin ...). Each one picked is measured on every variant, so
// it costs time: at most three. `value` is the list of picked { id, label, unit }.
let known = null;   // the list is the same for every model: asked for once per visit
export default function SweepMeasurePicker({ tools, value = [], onChange, disabled = false }) {
  const [list, setList] = useState(known || []);
  useEffect(() => {
    if (known || !tools?.sweepMeasures) return;
    let live = true;
    tools.sweepMeasures().then(found => { known = found?.measures || []; if (live) setList(known); }).catch(() => {});
    return () => { live = false; };
  }, [tools]);
  const groups = [...new Set(list.map(item => item.evaluator))];
  const label = id => list.find(item => item.id === id)?.label || id;
  return <span className="sweep-measures" role="group" aria-label={t('Also measure')}>
    {value.map(item => <span key={item.id} className="pw-chip" title={list.find(row => row.id === item.id)?.description || ''}>{item.label}{item.unit ? ` (${item.unit})` : ''}
      <button type="button" className="icon-button" aria-label={t('Stop measuring {label}', { label: item.label })} disabled={disabled} onClick={() => onChange(value.filter(other => other.id !== item.id))}><X size={11} /></button></span>)}
    {value.length < 3 && list.length > 0 && <select aria-label={t('Also measure')} value="" disabled={disabled} onChange={event => { const found = list.find(item => item.id === event.target.value); if (found) onChange([...value, { id: found.id, label: found.label, unit: found.unit }]); }}>
      <option value="">{t('+ Also measure…')}</option>
      {groups.map(group => <optgroup key={group} label={label(list.find(item => item.evaluator === group).id).split(':')[0]}>
        {list.filter(item => item.evaluator === group).map(item => <option key={item.id} value={item.id} title={item.description}>{item.label}{item.unit ? ` (${item.unit})` : ''}</option>)}</optgroup>)}
    </select>}
  </span>;
}

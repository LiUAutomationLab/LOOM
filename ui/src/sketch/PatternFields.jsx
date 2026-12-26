// Audit SK-032 (2026-12-08): the Linear pattern box's fields (sketchPatternFields.js) and its direction arrows in the view.
import React from 'react';
import { patternArrow, patternFields, patternText } from './sketchPatternFields.js';
import { t } from '../i18n/index.js';

const ROWS = [['count', 'Copies', ''], ['spacing', 'Spacing', 'mm'], ['angle', 'Angle', '°']];

// Fields for direction 1 and 2 above the pattern text. A text they cannot show (to p3, vary ...) leaves them out, with a word why.
export function PatternFields({ text, onText }) {
  const fields = patternFields(text);
  if (!fields) return <small className="sk-pattern-note">{t('Typed form (to, vary ...): edit the text below.')}</small>;
  const set = (key, value) => { const number = Number(value); if (value === '' || !Number.isFinite(number)) return; onText(patternText({ ...fields, [key]: key.startsWith('count') ? Math.max(1, Math.round(number)) : number })); };
  const row = suffix => ROWS.map(([key, label, unit]) => <label key={key + suffix} className="sk-pattern-field"><span>{label}</span>
    <input type="number" aria-label={`${label}${suffix ? ' (direction 2)' : ''}`} value={fields[key + suffix]} min={key === 'count' ? (suffix ? 1 : 2) : undefined} step={key === 'count' ? 1 : 'any'}
      onChange={event => set(key + suffix, event.target.value)} />{unit && <small>{unit}</small>}</label>);
  return <div className="sk-pattern-fields" role="group" aria-label={t('Linear pattern')}>
    <div className="sk-pattern-dir"><b>{t('Direction 1')}</b>{row('')}</div>
    <div className="sk-pattern-dir"><b>{t('Direction 2')}</b>{row('2')}</div>
  </div>;
}

// The two directions as arrows from the middle of what is copied (`centre`, sketch units); `rule` is patternRule's (du, dv, du2, dv2 in metres).
export function PatternArrows({ centre, rule, toScreen }) {
  if (!rule || !centre) return null;
  const turn = rule.reversed ? -1 : 1;
  const arrows = [patternArrow(centre, turn * rule.du, turn * rule.dv, toScreen), (rule.count2 || 1) >= 2 ? patternArrow(centre, turn * (rule.du2 || 0), turn * (rule.dv2 || 0), toScreen) : null].filter(Boolean);
  return <g className="sk-pattern-arrows" pointerEvents="none">{arrows.map((arrow, index) => <path key={index}
    d={`M${arrow.from[0]} ${arrow.from[1]}L${arrow.to[0]} ${arrow.to[1]}M${arrow.head[0][0]} ${arrow.head[0][1]}L${arrow.to[0]} ${arrow.to[1]}L${arrow.head[1][0]} ${arrow.head[1][1]}`} />)}</g>;
}

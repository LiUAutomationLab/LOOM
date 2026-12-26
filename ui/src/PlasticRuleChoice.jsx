import React, { useEffect, useState } from 'react';
import { api } from './model.js';
import { plasticRuleOptions } from './insertGuesses.js';
import { t } from './i18n/index.js';

// The rule row of Assign plastic rule (TG-135, TG-145): a list of the plastic rules there are (Plastic > Rules), each with its wall band and least
// draft, so a rule is chosen, not typed by name. Until the list comes (or if it cannot be read) the row is a box to type the name in, as before.
export default function PlasticRuleChoice({ value, onChange, onFocus }) {
  const [options, setOptions] = useState(null);
  useEffect(() => {
    let gone = false;
    api('/api/p6/rules?pack=plastic_rules').then(result => { if (!gone) setOptions(plasticRuleOptions(result?.rules || [])); }).catch(() => { if (!gone) setOptions([]); });
    return () => { gone = true; };
  }, []);
  const current = String(value ?? '');
  if (!options?.length) return <input aria-label={t('rule expression')} value={current} spellCheck={false} placeholder="default" onFocus={onFocus} onChange={event => onChange(event.target.value)} />;
  const known = options.some(option => option.value === current);
  return <select aria-label={t('rule expression')} value={current} onFocus={onFocus} onChange={event => onChange(event.target.value)}>
    <option value="">{t('default (the rule every part has unless given one)')}</option>
    {current && !known && <option value={current}>{current}</option>}
    {options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
  </select>;
}

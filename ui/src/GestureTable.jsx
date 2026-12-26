import React from 'react';
import InfoTip from './InfoTip.jsx';
import { ACTIONS, ACTION_LABELS, BUTTONS, MODIFIERS, cleanOverrides, effectiveMap, gestureKey, gestureLabel, presetAction } from './mouseMapping.js';
import { t } from './i18n/index.js';

// The mouse gestures of the 3D view as a table: a row per modifier, a column per button. The preset's own action is the one shown plain; one the person
// changed is marked, and a single click on "Restore" puts the preset's back.
// `lit`: the gesture just tried on the pad below the table (GesturePad), whose cell lights up.
export default function GestureTable({ preset, overrides, onChange, lit = null }) {
  const map = effectiveMap(preset, overrides);
  const set = (key, action) => onChange(cleanOverrides(preset, { ...overrides, [key]: action }));
  const changed = Object.keys(cleanOverrides(preset, overrides)).length;
  return <div className="gesture-table" role="group" aria-label={t('Mouse gestures')}>
    <table>
      <thead><tr><th scope="col">{t('Hold')}</th>{BUTTONS.map(button => <th key={button} scope="col">{button[0].toUpperCase() + button.slice(1)} button</th>)}</tr></thead>
      <tbody>{MODIFIERS.map(modifier => <tr key={modifier || 'none'}>
        <th scope="row">{modifier ? modifier[0].toUpperCase() + modifier.slice(1) : t('Nothing')}</th>
        {BUTTONS.map(button => { const key = gestureKey(button, modifier), own = map[key] !== presetAction(preset, key);
          return <td key={key} className={[own ? 'changed' : '', lit === key ? 'lit' : ''].filter(Boolean).join(' ')}>
            <select aria-label={t('{value} drag', { value: gestureLabel(key) })} value={map[key]} onChange={event => set(key, event.target.value)}>
              {ACTIONS.map(action => <option key={action} value={action}>{ACTION_LABELS[action]}</option>)}</select></td>; })}
      </tr>)}</tbody>
    </table>
    <p className="gesture-note">{t('Drag with the button while holding the key.')} <InfoTip about={t('the table')}>{t('“Nothing” leaves the button to the app: left selects, right opens the menu. The wheel zooms. Command counts as Ctrl. The sketch follows the same table for the middle and right buttons (a flat drawing has nothing to orbit, so orbit pans it there; the MT preset keeps the middle button as pan in a sketch), and for Alt + left where it is set.')}</InfoTip>
      {changed > 0 && <> {changed} {t('changed from the preset.')} <button type="button" className="link-button" onClick={() => onChange({})}>{t('Restore the preset')}</button></>}</p>
  </div>;
}

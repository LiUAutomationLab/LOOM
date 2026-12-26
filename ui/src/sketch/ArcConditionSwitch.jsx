import React from 'react';
import { ARC_CONDITIONS, conditionEnds, pickCondition, promptPair } from './sketchArcCondition.js';
import { t } from '../i18n/index.js';

// The value box's header row for a distance that ends on the centre of a circle or arc (audit SK-010): Centre, Min (its near side) or Max (its
// far side), one row for each such end. `onPick(update)` gets a function of the box (row, shownLength) => row.
export function ArcConditionSwitch({ model, prompt, onPick }) {
  const pair = promptPair(model, prompt);
  const ends = pair ? conditionEnds(model, pair.a, pair.b, pair.arcs) : [];
  if (!ends.length) return null;
  return <>{ends.map(end => <div key={end.point} className="sk-kind" role="radiogroup" aria-label={t('Measure to circle {edge}', { edge: end.edge })} title={t('Where the distance meets {edge}: Shift on a circle while dimensioning picks its near or far side', { edge: end.edge })}>
    {ends.length > 1 && <small>{end.edge}</small>}
    {ARC_CONDITIONS.map(([id, label, title]) => <button key={id} type="button" role="radio" aria-checked={end.condition === id} className={end.condition === id ? 'on' : ''} title={title}
      onMouseDown={event => event.preventDefault()} onClick={() => onPick((row, shown) => pickCondition(model, row, end.point, id, shown))}>{label}</button>)}
  </div>)}</>;
}

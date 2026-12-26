import React from 'react';
import { currentKind, kindTabs, kindsIn, mateTypes } from './mateKindTabs.js';
import { t } from './i18n/index.js';

// A small picture for each type of mate: the part in the accent colour, the part it goes onto in grey (GAP-078).
const GREY = { fill: 'currentColor', opacity: .35 }, PART = { fill: 'var(--sc-accent, #3bb28f)' }, LINE = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.3 }, AXIS = { ...LINE, strokeDasharray: '3 2', opacity: .8 };
const PICTURES = {
  mate: <><rect x="3" y="11" width="14" height="6" {...GREY} /><rect x="6" y="3" width="8" height="8" {...PART} /></>,
  coincident: <><rect x="3" y="11" width="14" height="5" {...GREY} /><rect x="6" y="6" width="8" height="5" {...PART} /></>,
  concentric: <><circle cx="10" cy="10" r="7" {...LINE} /><circle cx="10" cy="10" r="3.5" {...PART} /></>,
  distance: <><rect x="3" y="13" width="14" height="4" {...GREY} /><rect x="3" y="3" width="14" height="4" {...PART} /><path d="M10 7.5v5M8.5 9l1.5-1.5L11.5 9M8.5 11l1.5 1.5 1.5-1.5" {...LINE} /></>,
  angle: <><path d="M3 16h14" {...LINE} /><path d="M3 16L14 5" stroke="var(--sc-accent, #3bb28f)" strokeWidth="2" /><path d="M10 16a7 7 0 0 0-2-5" {...LINE} /></>,
  parallel: <><path d="M4 16L11 4" {...LINE} strokeWidth="2" /><path d="M9 16L16 4" stroke="var(--sc-accent, #3bb28f)" strokeWidth="2" /></>,
  perpendicular: <><path d="M3 16h14" {...LINE} strokeWidth="2" /><path d="M10 16V4" stroke="var(--sc-accent, #3bb28f)" strokeWidth="2" /><path d="M10 12.5h3.5V16" {...LINE} /></>,
  tangent: <><path d="M3 16h14" {...LINE} strokeWidth="2" /><circle cx="10" cy="10" r="5" {...PART} /></>,
  rigid: <><rect x="3" y="11" width="14" height="6" {...GREY} /><rect x="6" y="3" width="8" height="8" {...PART} /><path d="M8 11h4M10 9v4" stroke="#fff" strokeWidth="1.4" /></>,
  turn: <><path d="M10 2v16" {...AXIS} /><ellipse cx="10" cy="10" rx="7" ry="3" {...LINE} /><path d="M14 11l3-1-1 3z" {...PART} /></>,
  slide: <><path d="M2 14h16" {...LINE} /><rect x="6" y="7" width="8" height="6" {...PART} /><path d="M4 5h12M5.5 3.5L4 5l1.5 1.5M14.5 3.5L16 5l-1.5 1.5" {...LINE} /></>,
  cylindrical: <><path d="M10 2v16" {...AXIS} /><rect x="7" y="6" width="6" height="8" {...PART} /><path d="M16 5v10M14.5 6.5L16 5l1.5 1.5M14.5 13.5L16 15l1.5-1.5" {...LINE} /></>,
  ball: <><path d="M3 11a7 7 0 0 0 14 0" {...LINE} strokeWidth="2" /><circle cx="10" cy="9" r="4.5" {...PART} /></>,
  planar: <><path d="M2 15l4-6h12l-4 6z" {...GREY} /><rect x="8" y="6" width="5" height="5" {...PART} /></>,
  slot: <><rect x="2" y="7" width="16" height="6" rx="3" {...LINE} /><circle cx="7" cy="10" r="2.4" {...PART} /></>,
  path: <><path d="M3 15C6 3 13 17 17 5" {...LINE} /><circle cx="10" cy="10" r="2.5" {...PART} /></>,
  many: <><rect x="3" y="13" width="14" height="4" {...GREY} /><rect x="4" y="6" width="5" height="7" {...PART} /><rect x="11" y="6" width="5" height="7" {...PART} /></>,
  centre: <><rect x="3" y="4" width="3" height="12" {...GREY} /><rect x="14" y="4" width="3" height="12" {...GREY} /><rect x="8" y="6" width="4" height="8" {...PART} /></>,
};

// The Kind row of the Mate panel as Standard / Advanced / Mechanical tabs over the kinds of the open tab (Audit AS-001 round 3). onKind(class,
// values, bindings): the panel changes to that kind, keeping the picks; `bindings` are the inputs the kind writes (kind "symmetric").
export default function MateKindTabs({ kinds: given, cls, values, onKind }) {
  const kinds = React.useMemo(() => mateTypes(given), [given]);
  const now = currentKind(kinds, cls, values), tabs = kindTabs(kinds);
  const [tab, setTab] = React.useState(now?.tab || tabs[0]);
  const shown = kindsIn(kinds, tab);
  const choose = kind => kind && kind !== now && onKind(kind.class, values, kind.bindings || null);
  return <div className="mate-kind-tabs">
    <div className="mate-kind-tab-row" role="tablist" aria-label={t('Mate kinds')}>
      {tabs.map(name => <button key={name} type="button" role="tab" aria-selected={tab === name} className={tab === name ? 'active' : ''} onClick={() => setTab(name)}>{name}</button>)}
    </div>
    <div className="mate-types" role="radiogroup" aria-label={t('Type of mate')}>
      {shown.map(kind => <button key={kind.name} type="button" role="radio" aria-checked={kind === now} className={kind === now ? 'active' : ''} title={kind.tip} onClick={() => choose(kind)}>
        <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">{PICTURES[kind.picture] || PICTURES.mate}</svg><span>{kind.name}</span></button>)}
    </div>
  </div>;
}

import React from 'react';
import { currentKind, kindTabs, kindsIn } from './mateKindTabs.js';

// The Kind row of the Mate panel as Standard / Advanced / Mechanical tabs over the kinds of the open tab (Audit AS-001 round 3). onKind(class,
// values, bindings): the panel changes to that kind, keeping the picks; `bindings` are the inputs the kind writes (kind "symmetric").
export default function MateKindTabs({ kinds, cls, values, onKind }) {
  const now = currentKind(kinds, cls, values), tabs = kindTabs(kinds);
  const [tab, setTab] = React.useState(now?.tab || tabs[0]);
  const shown = kindsIn(kinds, tab);
  const choose = kind => kind && kind !== now && onKind(kind.class, values, kind.bindings || null);
  return <div className="mate-kind-tabs">
    <div className="mate-kind-tab-row" role="tablist" aria-label="Mate kinds">
      {tabs.map(name => <button key={name} type="button" role="tab" aria-selected={tab === name} className={tab === name ? 'active' : ''} onClick={() => setTab(name)}>{name}</button>)}
    </div>
    <select aria-label="Kind" value={shown.includes(now) ? shown.indexOf(now) : ''} onChange={event => choose(shown[Number(event.target.value)])}>
      {!shown.includes(now) && <option value="" disabled>{now ? `${now.label} (${now.tab})` : 'Choose a kind'}</option>}
      {shown.map((kind, index) => <option key={`${kind.class}:${kind.label}`} value={index}>{kind.label}</option>)}
    </select>
  </div>;
}

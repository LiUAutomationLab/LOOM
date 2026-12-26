import React, { useEffect, useRef, useState } from 'react';
import { Link2, Spline, X, Square, LocateFixed, Pencil } from 'lucide-react';
import { makersOf, makerOfFace, setMadeBy, useMadeBy } from './faceMakers.js';
import { ENTITY_MODES, describeEntities, nextMode, toggleFilters, modeTitle } from './entityPick.js';
import { ICONS } from './SceneMenu.jsx';
import { useActive } from './Slots.jsx';
import { quickMateInsert, quickMateKinds, quickMatePair } from './quickMates.js';
import { t } from './i18n/index.js';

// The 3D view's pick mode and the bar for picked faces, edges and corners. The mode (Bodies, Faces, Edges, All) says what a click in the 3D view takes; the scene reads it from
// `readEntityMode` and hears changes as `mt-entity-mode`. Picked entities arrive as `mt-entities-picked` ({ entities: [{ kind, facts }] }); the buttons send `mt-entity-command`
// ({ action: 'tangent' | 'loop' | 'clear' }) back to the scene, which owns the picks.
const STORE = 'mt.entityMode';
// A new user starts in All: a click takes the face, edge or corner under the pointer, as in SolidWorks (Bodies, the old start, made a click on a face
// select the whole body). A mode chosen before is kept. Audit PF-016 (2026-12-08)
export const DEFAULT_ENTITY_MODE = 'all';
export function readEntityMode() {
  try { const mode = window.localStorage.getItem(STORE); return ENTITY_MODES.some(([id]) => id === mode) ? mode : DEFAULT_ENTITY_MODE; } catch { return DEFAULT_ENTITY_MODE; }
}

// `quickFor(target)` gives the mini toolbar for the last pick ({ target, items }, sceneContext.pickBarItems) and `onQuick(item, target)` runs one of its
// commands as the right-click menu would: Sketch, Extrude, Normal To, Fillet, Hide ... one click from the pick (Audit PF-017, 2026-12-08).
const QUICK_TITLES = { 'create-sketch': 'Sketch on this face', extrude: 'Extrude this face (press pull)', 'normal-to': 'Look straight at this face', hide: 'Hide the body', 'edit-feature': 'Edit the feature that made it' };
export default function EntityTools({ quickFor, onQuick }) {
  const [mode, setMode] = useState(readEntityMode), [entities, setEntities] = useState([]);
  const madeBy = useMadeBy(), onScreen = useActive(), front = useRef(onScreen);      // a pick in another tab is not this model's: its bar stood here too, with buttons for a face that is not in this view
  front.current = onScreen;
  useEffect(() => {
    if (!onScreen) return undefined;   // the step that made the face picked last: the Browser and the history strip mark it (faceMakers.js)
    const face = [...entities].reverse().find(row => row.kind === 'face' && row.meshId);
    if (!face) { setMadeBy(null); return undefined; }
    let gone = false;
    makersOf(face.meshId).then(() => { if (!gone) setMadeBy(makerOfFace(face.meshId, face.face)); });
    return () => { gone = true; };
  }, [entities, onScreen]);
  useEffect(() => () => setMadeBy(null), []);
  useEffect(() => {
    const picked = event => { if (front.current) setEntities(event.detail?.entities || []); };
    window.addEventListener('mt-entities-picked', picked);
    return () => window.removeEventListener('mt-entities-picked', picked);
  }, []);
  const lastMode = useRef(null), now = useRef(mode);
  const choose = id => {
    if (id !== 'body') lastMode.current = id;
    now.current = id; setMode(id);
    try { window.localStorage.setItem(STORE, id); } catch { /* the mode still applies this visit */ }
    window.dispatchEvent(new CustomEvent('mt-entity-mode', { detail: { mode: id } }));
  };
  useEffect(() => {   // the pick mode keys (shortcuts.js): Shift + B, F, E, V, A, F5 steps, F7 filters off and on
    const key = event => {
      const action = event.detail?.action;
      if (action === 'step') choose(nextMode(now.current));
      else if (action === 'toggle') { const next = toggleFilters(now.current, lastMode.current); lastMode.current = next.last; choose(next.mode); }
      else if (ENTITY_MODES.some(([id]) => id === action)) choose(action);
    };
    window.addEventListener('mt-entity-mode-key', key);
    return () => window.removeEventListener('mt-entity-mode-key', key);
  }, []);
  const command = action => window.dispatchEvent(new CustomEvent('mt-entity-command', { detail: { action } }));
  const summary = describeEntities(entities), last = entities[entities.length - 1];
  const quick = last?.target && quickFor ? quickFor(last.target) : null;
  // Quick mates (audit AS-001): a face or edge picked on each of two parts offers the mates that fit them, the likely one first; Flip and Lock rotation
  // go with the one clicked, which opens the Mate panel filled in
  const [mateFlip, setMateFlip] = useState(false), [mateLock, setMateLock] = useState(false);
  const pair = quickMatePair(entities), mates = pair ? quickMateKinds(...pair) : [];
  const insertMate = id => { const made = quickMateInsert(pair[0], pair[1], id, { flip: mateFlip, lock: mateLock }); window.dispatchEvent(new CustomEvent('mt-insert-module', { detail: made })); };
  return <>
    <div className="entity-modes" role="radiogroup" aria-label={t('What a click picks')}>
      {ENTITY_MODES.map(([id, label]) => <button key={id} type="button" role="radio" aria-checked={mode === id} className={mode === id ? 'on' : ''}
        title={modeTitle(id, { body: 'Click selects a body', face: 'Click picks a face', edge: 'Click picks an edge', vertex: 'Click picks a corner', all: 'Click picks a corner, edge or face, whichever is under the pointer' }[id]) + (id === 'body' ? '. F5 steps through the modes, F7 switches the filters off and on' : '')} onClick={() => choose(id)}>{label}</button>)}
    </div>
    {summary && <div className="selection-bar entity-bar" role="toolbar" aria-label={t('Picked faces and edges')}>
      <span className="sb-text" title={`${summary.title}: ${summary.text}`}><strong>{summary.title}</strong><span>{summary.text}</span></span>
      {quick?.items?.length > 0 && <span className="sb-quick" role="group" aria-label={t('Commands for this pick')}>{quick.items.map(item => {
        const Icon = ICONS[item.icon];
        return <button key={item.id} type="button" className="sb-icon" aria-label={item.label} title={`${QUICK_TITLES[item.id] || item.label}${item.key ? ` (${item.key})` : ''}`} onClick={() => onQuick?.(item, quick.target)}>{Icon ? <Icon size={15} /> : item.label}</button>;
      })}</span>}
      {madeBy && last?.kind === 'face' && <span className="sb-made-by" title={`This face was made by ${madeBy.module}${madeBy.step.path !== `make_output.${madeBy.module}` ? ` (${madeBy.step.path.split('.').slice(2).join('.')})` : ''}${madeBy.step.entity ? `, from ${madeBy.step.entity} of ${String(madeBy.step.sketch || '').split('.').pop()}` : ''}`}><i />{t('Made by')} <b>{madeBy.module}</b>{madeBy.step.entity ? ` · ${madeBy.step.entity}` : ''}</span>}
      {madeBy && last?.kind === 'face' && <button type="button" title={t('Select {module} in the Browser', { module: madeBy.module })} onClick={() => window.dispatchEvent(new CustomEvent('mt-scene-select', { detail: { modules: [madeBy.module] } }))}><LocateFixed size={14} />{t('Go to step')}</button>}
      {madeBy && last?.kind === 'face' && <button type="button" title={t('Edit {module} (a double-click on the face shows its sizes on the model)', { module: madeBy.module })} onClick={() => window.dispatchEvent(new CustomEvent('mt-edit-module', { detail: { name: madeBy.module } }))}><Pencil size={14} />{t('Edit')}</button>}
      {last?.kind === 'face' && <button type="button" title={t('Add the faces that run smoothly on from this one')} onClick={() => command('tangent')}><Link2 size={14} />{t('Tangent faces')}</button>}
      {last?.kind === 'face' && <button type="button" title={t('Pick the edges round this face')} onClick={() => command('loop')}><Square size={14} />{t('Loop')}</button>}
      {last?.kind === 'edge' && <button type="button" title={t('Extend the pick along the edges that run smoothly on from it')} onClick={() => command('tangent')}><Spline size={14} />{t('Tangent chain')}</button>}
      <button type="button" className="sb-clear" title={t('Clear the picks (Esc)')} aria-label={t('Clear picks')} onClick={() => command('clear')}><X size={14} /></button>
    </div>}
    {mates.length > 0 && <div className="selection-bar entity-bar quick-mates" role="toolbar" aria-label={t('Quick mates')}>
      <span className="sb-text"><strong>{t('Mate')}</strong><span>{t('{value} onto {value2}', { value: String(pair[0].solid).split('.')[0], value2: String(pair[1].solid).split('.')[0] })}</span></span>
      {mates.map((mate, index) => <button key={mate.id} type="button" className={index === 0 ? 'likely' : undefined} title={`${mate.tip}${index === 0 ? ' (likely)' : ''}`} onClick={() => insertMate(mate.id)}>{index === 0 ? <b>{mate.label}</b> : mate.label}</button>)}
      <label title={t('Turn the part round: faces against each other become flush, a pin goes in from the other end')}><input type="checkbox" checked={mateFlip} onChange={event => setMateFlip(event.target.checked)} />{t('Flip')}</label>
      {mates.some(mate => mate.id === 'concentric') && <label title={t('Concentric as a rigid joint: the part cannot turn about the axis')}><input type="checkbox" checked={mateLock} onChange={event => setMateLock(event.target.checked)} />{t('Lock rotation')}</label>}
    </div>}
  </>;
}

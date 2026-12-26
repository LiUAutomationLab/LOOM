import React, { useEffect, useRef, useState } from 'react';
import { ArrowUpFromLine, Circle, CircleDot, Command, CornerDownRight, CornerUpRight, Maximize, Merge, PencilLine, Radius, Ruler, Scissors, Slash, Square, SquareDashed, Target } from 'lucide-react';
import { barItems, gesturesOn, sliceAt, slicePosition } from './shortcutBar.js';
import { getValues } from './settings.js';
import { useSetting } from './useSettings.js';
import { runAction } from './actions.js';
import './shortcutBar.css';
import { t } from './i18n/index.js';

// The S bar and the mouse-gesture ring: one ring of commands around the pointer (shortcutBar.js). Audit X-007, PF-039 (2026-12-08).
//   - the S bar key (Shift+S; S with the SolidWorks keys) opens it where the pointer is: click a command, or Esc;
//   - a right-button drag in the 3D view or a sketch opens it at the press, and letting go toward a command runs it (only when the mouse
//     mapping leaves the right button free; a right-click without a drag still opens the menu).
// The part ring runs a key-map command; the sketch ring a sketch command (actions.js sends sketch:<command> to the editor).
const ICONS = { ArrowUpFromLine, Circle, CircleDot, CornerDownRight, CornerUpRight, Maximize, Merge, PencilLine, Radius, Ruler, Scissors, Slash, Square, SquareDashed, Target };
const RADIUS = 84, DRAG_START = 18;
const viewOf = target => target?.closest?.('.sketch-editor') ? 'sketch' : target?.closest?.('.three-viewport') ? 'part' : null;
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

function run(id) {
  if (id.startsWith('insert:')) fire('mt-insert-module', { class: id.slice(7) });
  else if (id.startsWith('pickmode:')) fire('mt-entity-mode-key', { action: id.slice(9) });
  else if (id === 'rename-module' || id === 'delete-module') fire('mt-module-key', { action: id.split('-')[0] });
  else runAction(id);
}

export default function ShortcutBar({ commands }) {
  const saved = useSetting('shortcuts.bar');
  const [ring, setRing] = useState(null);      // { mode, x, y, gesture, hot }
  const ringNow = useRef(null); ringNow.current = ring;
  const pointer = useRef({ x: window.innerWidth / 2, y: window.innerHeight / 2 });
  const press = useRef(null), swallow = useRef(false);
  const items = ring ? barItems(ring.mode, saved, commands) : [];
  const itemsNow = useRef(items); itemsNow.current = items;

  useEffect(() => {
    const open = event => {
      const mode = event.detail?.mode === 'sketch' || document.querySelector('.sketch-editor') ? 'sketch' : 'part';
      const x = Number.isFinite(event.detail?.x) ? event.detail.x : pointer.current.x, y = Number.isFinite(event.detail?.y) ? event.detail.y : pointer.current.y;
      setRing(now => now && !now.gesture ? null : { mode, x, y, gesture: false, hot: -1 });   // the key again closes it
    };
    const move = event => {
      pointer.current = { x: event.clientX, y: event.clientY };
      const held = press.current;
      if (!held) return;
      const dx = event.clientX - held.x, dy = event.clientY - held.y;
      if (!held.open && Math.hypot(dx, dy) >= DRAG_START) { held.open = true; setRing({ mode: held.mode, x: held.x, y: held.y, gesture: true, hot: -1 }); }
      if (held.open) setRing(now => now && { ...now, hot: sliceAt(dx, dy, itemsNow.current.length) });
    };
    const down = event => {
      if (event.button !== 2) { if (ringNow.current && !event.target.closest?.('.shortcut-ring')) setRing(null); return; }
      const mode = viewOf(event.target);
      if (!mode || !gesturesOn(getValues())) return;
      press.current = { x: event.clientX, y: event.clientY, mode, open: false, target: event.target, menu: false };
    };
    const up = event => {
      const held = press.current;
      if (event.button !== 2 || !held) return;
      press.current = null;
      if (held.open) {
        const now = ringNow.current, chosen = now && itemsNow.current[now.hot];
        setRing(null); swallow.current = true;
        if (chosen) run(chosen.id);
      } else if (held.menu) {      // the menu was held back while the button was down (macOS and Linux send it on the press): open it now
        held.target.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: event.clientX, clientY: event.clientY, button: 2 }));
      }
    };
    const context = event => {
      if (swallow.current) { swallow.current = false; event.preventDefault(); event.stopImmediatePropagation(); return; }   // the drag was a gesture, not a right-click
      if (press.current && !press.current.menu) { press.current.menu = true; event.preventDefault(); event.stopImmediatePropagation(); }
    };
    const key = event => { if (event.key === 'Escape' && ringNow.current) { setRing(null); event.preventDefault(); event.stopImmediatePropagation(); } };
    window.addEventListener('mt-shortcut-bar', open);
    window.addEventListener('pointermove', move, true); window.addEventListener('pointerdown', down, true); window.addEventListener('pointerup', up, true);
    window.addEventListener('contextmenu', context, true); window.addEventListener('keydown', key, true);
    return () => {
      window.removeEventListener('mt-shortcut-bar', open);
      window.removeEventListener('pointermove', move, true); window.removeEventListener('pointerdown', down, true); window.removeEventListener('pointerup', up, true);
      window.removeEventListener('contextmenu', context, true); window.removeEventListener('keydown', key, true);
    };
  }, []);

  if (!ring) return null;
  const x = Math.max(RADIUS + 60, Math.min(ring.x, window.innerWidth - RADIUS - 60)), y = Math.max(RADIUS + 30, Math.min(ring.y, window.innerHeight - RADIUS - 30));
  return <div className={`shortcut-ring${ring.gesture ? ' gesture' : ''}`} role="menu" aria-label={ring.mode === 'sketch' ? t('S bar: sketch') : t('S bar: part')} style={{ left: x, top: y }}>
    <span className="shortcut-ring-hub" aria-hidden="true" />
    {!items.length && <span className="shortcut-ring-empty">{t('No commands in this S bar: add them on the Shortcuts page.')}</span>}
    {items.map((item, index) => {
      const at = slicePosition(index, items.length, RADIUS), Icon = ICONS[item.icon] || Command;
      return <button key={item.id} type="button" role="menuitem" className={index === ring.hot ? 'hot' : ''} style={{ transform: `translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px) translate(-50%, -50%)` }}
        title={item.label} onClick={() => { setRing(null); run(item.id); }}><Icon size={15} aria-hidden="true" /><span>{item.label}</span></button>;
    })}
  </div>;
}

import { LAYOUT_EVENT } from './layouts.js';
import React, { useEffect, useLayoutEffect, useState } from 'react';
import { createPortal } from 'react-dom';

// Where a feature dialog (Insert, Edit, the sketch plane chooser) sits: in the slot at the top left of the 3D view the user is working in,
// so the fields and the model are in one glance and the right-hand column stays for Inspect. The slot of a hidden tab or a model that is
// not on screen is skipped. With no slot (a pop-out window, a view without a 3D pane) the panel floats at the right edge as before.
export function findFeatureSlot() {
  return [...document.querySelectorAll('.feature-slot')].find(slot => slot.offsetParent !== null) || null;
}

// A docked panel is dragged by its title bar: the slot moves, so a panel can be put beside the model or the Browser. Double-click the bar to put it back.
const SLOT_KEY = 'mt-feature-slot';
// The slot keeps to the room left under it, so OK and Cancel stay on screen wherever the panel is put.
function placeSlot(slot, offset) {
  slot.style.translate = offset ? `${offset.x}px ${offset.y}px` : '';
  slot.style.maxHeight = ''; slot.style.removeProperty('--slot-room');
  const area = slot.parentElement?.getBoundingClientRect?.(), own = slot.getBoundingClientRect?.();
  if (!offset || !area || !own || !area.height) return;
  const room = `${Math.max(200, Math.round(area.bottom - own.top - 12))}px`;
  slot.style.maxHeight = room; slot.style.setProperty('--slot-room', room);
}
function useSlotDrag(slot) {
  useEffect(() => {
    if (!slot) return undefined;
    const restore = () => { try { const saved = JSON.parse(localStorage.getItem(SLOT_KEY) || 'null'); placeSlot(slot, saved && Number.isFinite(saved.x) && Number.isFinite(saved.y) ? saved : null); } catch { /* not remembered */ } };
    restore();
    window.addEventListener(LAYOUT_EVENT, restore);   // a layout was applied: the spot it saved
    const area = slot.parentElement;
    const down = event => {
      const bar = event.target.closest?.('.modal-heading');
      if (!bar || event.button !== 0 || event.target.closest('button, input, select, textarea, a')) return;
      const now = (slot.style.translate || '0px 0px').split(' ').map(parseFloat), from = { x: event.clientX, y: event.clientY, dx: now[0] || 0, dy: now[1] || 0 };
      const rect = slot.getBoundingClientRect(), box = area.getBoundingClientRect();
      const move = e => {
        const dx = Math.min(Math.max(from.dx + e.clientX - from.x, from.dx - (rect.left - box.left)), from.dx + (box.right - rect.left) - 60);
        const dy = Math.min(Math.max(from.dy + e.clientY - from.y, from.dy - (rect.top - box.top)), from.dy + (box.bottom - rect.top) - 40);
        placeSlot(slot, { x: dx, y: dy });
      };
      const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); try { const [x, y] = (slot.style.translate || '0px 0px').split(' ').map(parseFloat); localStorage.setItem(SLOT_KEY, JSON.stringify({ x, y })); } catch { /* not remembered */ } };
      window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); event.preventDefault();
    };
    const reset = event => { if (event.target.closest?.('.modal-heading')) { placeSlot(slot, null); try { localStorage.removeItem(SLOT_KEY); } catch { /* not remembered */ } } };
    slot.addEventListener('pointerdown', down); slot.addEventListener('dblclick', reset);
    return () => { slot.removeEventListener('pointerdown', down); slot.removeEventListener('dblclick', reset); window.removeEventListener(LAYOUT_EVENT, restore); };
  }, [slot]);
}

export default function DockedPanel({ children }) {
  const [slot, setSlot] = useState(findFeatureSlot);
  useLayoutEffect(() => { setSlot(findFeatureSlot()); }, []);
  useSlotDrag(slot);
  return slot ? createPortal(children, slot) : <div className="modal-backdrop module-dock">{children}</div>;
}

// A panel that floats over the 3D view (the playback cards, Robotics, the analysis panels, editing in context): it can be moved by
// its header and folded down to the header, so it never has to cover what the person is looking at. Where it was put and whether it
// is folded are kept for the session, per panel; a double-click on the header puts it back where it opens.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { t } from './i18n/index.js';
import './floatingPanel.css';
import { placeWithin } from './floatingPlace.js';

const KEY = 'mt-float:';
const read = (id, what) => { try { return JSON.parse(window.sessionStorage.getItem(`${KEY}${id}:${what}`)); } catch { return null; } };
const keep = (id, what, value) => { try { if (value == null) window.sessionStorage.removeItem(`${KEY}${id}:${what}`); else window.sessionStorage.setItem(`${KEY}${id}:${what}`, JSON.stringify(value)); } catch { /* not kept */ } };
export function useFloatingPanel(id) {
  const ref = useRef(null);
  const [at, setAt] = useState(() => read(id, 'at'));        // { x, y } of its top left corner, or null where its own CSS puts it
  const [folded, setFolded] = useState(() => read(id, 'folded') === true);
  useEffect(() => { keep(id, 'at', at); }, [id, at]);
  useEffect(() => { keep(id, 'folded', folded || null); }, [id, folded]);
  useEffect(() => {   // a smaller window keeps the header in reach
    if (!at) return undefined;
    const fit = () => { const width = ref.current?.getBoundingClientRect().width || 300; setAt(old => { if (!old) return old; const next = placeWithin(old, width); return next.x === old.x && next.y === old.y ? old : next; }); };
    fit();
    window.addEventListener('resize', fit);
    return () => window.removeEventListener('resize', fit);
  }, [at]);

  const onPointerDown = useCallback(event => {
    if (event.button !== 0 || event.target.closest('button, input, select, textarea, a, label, [role="button"], [contenteditable="true"]')) return;
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    const grip = event.currentTarget, dx = event.clientX - box.left, dy = event.clientY - box.top;
    grip.setPointerCapture?.(event.pointerId);
    event.preventDefault();
    const move = e => setAt(placeWithin({ x: e.clientX - dx, y: e.clientY - dy }, box.width));
    const up = e => { grip.removeEventListener('pointermove', move); grip.removeEventListener('pointerup', up); grip.removeEventListener('pointercancel', up); grip.releasePointerCapture?.(e.pointerId); };
    grip.addEventListener('pointermove', move);
    grip.addEventListener('pointerup', up);
    grip.addEventListener('pointercancel', up);
  }, []);
  const onDoubleClick = useCallback(event => { if (!event.target.closest('button, input, select, textarea, a, label')) setAt(null); }, []);
  const onKeyDown = useCallback(event => {   // with the header focused: Alt + an arrow moves the panel, Alt + Home puts it back
    if (!event.altKey || event.target !== event.currentTarget) return;
    const step = event.shiftKey ? 64 : 16, box = ref.current?.getBoundingClientRect();
    if (!box) return;
    const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key];
    if (event.key === 'Home') { event.preventDefault(); setAt(null); return; }
    if (!by) return;
    event.preventDefault();
    setAt(placeWithin({ x: box.left + by[0], y: box.top + by[1] }, box.width));
  }, []);

  const style = at ? { left: at.x, top: at.y, right: 'auto', bottom: 'auto', transform: 'none', maxHeight: `calc(100vh - ${at.y}px - 8px)` } : undefined;
  const label = folded ? t('Unfold the panel') : t('Fold the panel down to its title');
  return {
    ref,
    style,
    folded,
    className: `float-panel${folded ? ' is-folded' : ''}${at ? ' is-moved' : ''}`,
    grip: { onPointerDown, onDoubleClick, onKeyDown, tabIndex: 0, 'data-float-grip': '', title: t('Drag to move the panel; double-click puts it back. Alt and the arrow keys move it too.') },
    foldButton: <button type="button" className="float-fold" onClick={() => setFolded(value => !value)} title={label} aria-label={label} aria-expanded={!folded}>{folded ? <ChevronDown size={14} /> : <ChevronUp size={14} />}</button>,
    putBack: () => setAt(null),
  };
}

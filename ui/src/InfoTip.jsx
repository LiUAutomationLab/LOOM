import React, { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { Info } from 'lucide-react';
import { placeTip } from './infoTipPlace.js';
import './infoTip.css';
import { t } from './i18n/index.js';

// The one info icon of the app: a long explanation waits behind it, so a panel shows labels, values and what to do next, and nothing else.
// A click, Enter or Space opens it; Escape, a click elsewhere or the icon again closes it. `about` names it for a screen reader.
// The text opens in the browser's top layer (the popover attribute) but stays a child of the icon in the page: a narrow panel cannot cut it
// off, no dialog can cover it, and a menu or dialog that closes on a click outside itself still counts it as inside.
//
//   <h3>Scores <InfoTip about="Scores">Each task is graded by the harness.</InfoTip></h3>
//
// Never put it inside a button, and keep warnings, errors and the next thing to do on the screen instead.
const openTips = new Set();   // what is open now, newest last: {wrap, close}
const watched = new WeakSet();

// Listens at the window, before any dialog: the Escape that closes a tip must not also close the dialog it is in. The main window is watched
// as soon as this file loads, so the sketch and the viewer, which listen at the window too, come after it. A popped-out panel has its own.
function watch(win) {
  if (!win || watched.has(win)) return;
  watched.add(win);
  win.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    const tip = [...openTips].reverse().find(row => row.wrap.ownerDocument.defaultView === win);
    if (!tip) return;
    event.preventDefault(); event.stopImmediatePropagation();
    tip.close(true);
  }, true);
  win.addEventListener('pointerdown', event => { for (const tip of [...openTips]) if (!tip.wrap.contains(event.target)) tip.close(false); }, true);
}
if (typeof window !== 'undefined') watch(window);

export default function InfoTip({ about, children, hover, size = 13, className = '' }) {
  const [open, setOpen] = useState(false);
  const wrap = useRef(null), button = useRef(null), pop = useRef(null), id = useId();
  const close = useCallback(focus => { setOpen(false); if (focus) button.current?.focus(); }, []);
  useLayoutEffect(() => {
    const box = pop.current;
    if (!open || !box) return undefined;
    const win = box.ownerDocument.defaultView;
    try { box.showPopover?.(); } catch { /* shown already, or a browser without popovers: it is fixed to the window all the same */ }
    const place = () => {
      const at = button.current.getBoundingClientRect();
      const spot = placeTip(at, { width: box.offsetWidth, height: box.offsetHeight }, { width: win.innerWidth, height: win.innerHeight });
      box.style.left = `${spot.left}px`; box.style.top = `${spot.top}px`;
    };
    place();
    win.addEventListener('resize', place); win.addEventListener('scroll', place, true);
    return () => { win.removeEventListener('resize', place); win.removeEventListener('scroll', place, true); };
  }, [open]);
  useEffect(() => {
    if (!open) return undefined;
    watch(wrap.current.ownerDocument.defaultView);
    const tip = { wrap: wrap.current, close };
    openTips.add(tip);
    return () => openTips.delete(tip);
  }, [open, close]);
  if (!children) return null;
  // The row, label or summary around the icon must not act on a click or an Enter that was meant for the icon.
  const keepClick = event => { event.stopPropagation(); if (!event.target.closest('a, button')) event.preventDefault(); };
  const keepKey = event => { if (event.key === 'Enter' || event.key === ' ') event.stopPropagation(); };
  return <span className={`info-tip ${className}`} ref={wrap} onClick={keepClick} onKeyDown={keepKey}>
    <button type="button" ref={button} className="info-tip-button" aria-label={about ? t('About {about}', { about: about }) : t('More about this')} aria-expanded={open} aria-controls={open ? id : undefined}
      title={hover} onClick={() => setOpen(value => !value)}><Info size={size} aria-hidden="true" /></button>
    {open && <span ref={pop} id={id} popover="manual" role="note" className="info-tip-pop">{children}</span>}
  </span>;
}

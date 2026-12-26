import React, { useRef, useState } from 'react';
import { t } from './i18n/index.js';

const KEY = 'mt-split-ratio', MIN = 0.22, MAX = 0.78;
const clamp = value => Math.min(MAX, Math.max(MIN, value));

// Two panes side by side with a draggable divider that also answers to the arrow keys. The share given to the left
// pane is remembered. On a narrow window the panes stack and the divider goes away (styles.css).
export default function SplitView({ left, right, leftLabel = 'Left pane', rightLabel = 'Right pane', storageKey = KEY, initial = 0.42 }) {   // each kind of split (Code and 3D, Optimise and 3D) keeps its own share
  const [ratio, setRatio] = useState(() => { try { const saved = Number(localStorage.getItem(storageKey)); return saved >= MIN && saved <= MAX ? saved : initial; } catch { return initial; } });
  const host = useRef(null);
  const keep = value => { const next = clamp(value); setRatio(next); try { localStorage.setItem(storageKey, String(next)); } catch { /* the share just is not remembered */ } };
  const drag = event => {
    const box = host.current.getBoundingClientRect();
    const handle = event.currentTarget;   // React clears currentTarget when this handler ends: the pointer-up handler then threw and the divider kept following
    handle.setPointerCapture(event.pointerId);
    const move = moveEvent => keep((moveEvent.clientX - box.left) / box.width);
    const stop = () => { for (const name of ['pointerup', 'pointercancel']) handle.removeEventListener(name, stop); handle.removeEventListener('pointermove', move); };
    handle.addEventListener('pointermove', move); for (const name of ['pointerup', 'pointercancel']) handle.addEventListener(name, stop);
    event.preventDefault();
  };
  const key = event => {
    if (event.key === 'ArrowLeft') keep(ratio - 0.02);
    else if (event.key === 'ArrowRight') keep(ratio + 0.02);
    else if (event.key === 'Home') keep(initial);
    else return;
    event.preventDefault();
  };
  return <div className="split-view" ref={host} style={{ gridTemplateColumns: `minmax(0, ${ratio}fr) 1px minmax(0, ${1 - ratio}fr)` }}>
    <div className="split-pane" role="region" aria-label={leftLabel}>{left}</div>
    <div className="split-divider" role="separator" aria-orientation="vertical" aria-label={t('Resize the panes')} aria-valuemin={Math.round(MIN * 100)} aria-valuemax={Math.round(MAX * 100)}
      aria-valuenow={Math.round(ratio * 100)} tabIndex={0} onPointerDown={drag} onKeyDown={key} onDoubleClick={() => keep(initial)} title={t('Drag to resize. Double-click to reset')} />
    <div className="split-pane" role="region" aria-label={rightLabel}>{right}</div>
  </div>;
}

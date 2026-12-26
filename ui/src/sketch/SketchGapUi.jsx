// The small pieces of the sketch editor that belong to the SolidWorks gap round (docs/sketching/SOLIDWORKS_HELP_PAGES_2026-11-21.md): the orbs of a
// pattern (click one to skip that instance) and the magnifier. The logic is in sketchGaps.js; SketchEditor.jsx only places these.
import React, { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react';
import { holdLoupe, loupeHoldAfter, loupeView } from './sketchGaps.js';
import { t } from '../i18n/index.js';

// One orb per instance beyond the original, in screen pixels. A click on an orb toggles it (skipped orbs are hollow with a cross).
export function PatternOrbs({ orbs, toScreen, onToggle }) {
  if (!orbs?.length) return null;
  return <g className="sk-orbs" aria-label={t('Pattern instances: click one to skip it')}>{orbs.map(orb => {
    const [x, y] = toScreen(orb.at), label = `${orb.skipped ? 'Skipped' : 'Instance'} ${orb.key}`;
    return <g key={orb.key} className={`sk-orb${orb.skipped ? ' skipped' : ''}`} role="button" aria-label={label} aria-pressed={orb.skipped} data-orb={orb.key}
      onPointerDown={event => { event.stopPropagation(); event.preventDefault(); onToggle(orb.key); }} onPointerUp={event => event.stopPropagation()}>
      <circle cx={x} cy={y} r={9} />{orb.skipped && <path d={`M${x - 4} ${y - 4}L${x + 4} ${y + 4}M${x - 4} ${y + 4}L${x + 4} ${y - 4}`} />}
      <title>{label}{t(': click to')} {orb.skipped ? t('bring it back') : t('skip it')}</title></g>;
  })}</g>;
}

// The magnifier: a round loupe beside the pointer that shows the sketch around it larger. It is a snapshot of the drawing's own markup, taken
// again whenever the pointer moves, so it follows every tool without drawing the sketch a second time in React.
// Picking inside it: a pointer that rests for a moment (or Ctrl held) keeps the loupe where it is, so the pointer can go into it; a click inside it is then a click on the sketch point it
// shows there (it also holds while the pointer is over it and while a press is down). The editor reads `control.current` ({ view, pressed, release }) to turn the pointer's place in the loupe into that point.
const REST_MS = 220;      // how long the pointer rests before the loupe holds still
export function SketchLoupe({ host, store, size, zoom, control }) {
  const cursor = useSyncExternalStore(store.subscribe, store.get, store.get);
  const body = useRef(null), over = useRef(false), ctrl = useRef(false), last = useRef(null), rest = useRef(null), auto = useRef(null), shape = useRef({ size, zoom });
  const [held, setHeld] = useState(null);
  last.current = cursor; shape.current = { size, zoom };
  useEffect(() => {      // Ctrl holds the loupe where it is, so the pointer can go into it; letting go (with the pointer outside it) sets it free again
    const down = event => { if (event.key === 'Control' && !ctrl.current) { ctrl.current = true; auto.current = null; if (last.current) setHeld(now => now || { x: last.current.x, y: last.current.y }); } };
    const up = event => { if (event.key === 'Control') { ctrl.current = false; if (!over.current && !control?.current?.pressed) setHeld(null); } };
    window.addEventListener('keydown', down); window.addEventListener('keyup', up);
    return () => { window.removeEventListener('keydown', down); window.removeEventListener('keyup', up); };
  }, [control]);
  useEffect(() => {      // No key needed: a pointer that rests for a moment holds the loupe where it is, so the pointer can go into it and click; moving away lets it go
    let pointer = null;
    const move = event => {
      const box = host.current?.getBoundingClientRect();
      if (!box) return;
      pointer = [event.clientX - box.left, event.clientY - box.top];
      clearTimeout(rest.current);
      if (auto.current) {
        const next = loupeHoldAfter(auto.current, pointer);
        auto.current = next.hold;
        if (next.release) { auto.current = null; if (!ctrl.current && !control?.current?.pressed) setHeld(null); }
        return;
      }
      if (ctrl.current || event.buttons || !last.current) return;
      rest.current = setTimeout(() => {
        const at = last.current, { size: area, zoom: z } = shape.current;
        if (!at || ctrl.current || !pointer) return;
        auto.current = holdLoupe(loupeView([at.x, at.y], area, { radius: 70, zoom: z }), pointer);
        setHeld({ x: at.x, y: at.y });
      }, REST_MS);
    };
    window.addEventListener('pointermove', move, true);
    return () => { window.removeEventListener('pointermove', move, true); clearTimeout(rest.current); };
  }, [host, control]);
  const shown = held || cursor, view = shown ? loupeView([shown.x, shown.y], size, { radius: 70, zoom }) : null;
  if (control) control.current = { view, held: Boolean(held), pressed: control.current?.pressed || false, release: () => { control.current.pressed = false; if (!over.current) setHeld(null); } };
  useLayoutEffect(() => {
    const source = host.current?.querySelector('svg.sk-canvas:not(.sk-loupe-svg)');
    if (body.current && source && view) body.current.innerHTML = source.innerHTML;
  });
  if (!view) return null;
  const [cx, cy] = view.centre, r = view.radius;
  return <div className={`sk-loupe${held ? ' held' : ''}`} role="img" aria-label={t('Magnifier, {zoom} times', { zoom: zoom })} style={{ left: cx - r, top: cy - r, width: 2 * r, height: 2 * r }}
    onPointerEnter={() => { over.current = true; }}
    onPointerLeave={() => { over.current = false; auto.current = null; if (!control?.current?.pressed && !ctrl.current) setHeld(null); }}>
    <svg className="sk-canvas sk-loupe-svg" width={2 * r} height={2 * r} viewBox={view.viewBox.join(' ')} aria-hidden="true"><g ref={body} /></svg>
    <span className="sk-loupe-cross" />
    <span className="sk-loupe-zoom">{zoom}x</span>
  </div>;
}

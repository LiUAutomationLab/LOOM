import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowUpRight, PenLine, X } from 'lucide-react';
import { samplesOf, shapeOf } from './markShapes.js';
import { askView } from './chat/viewRecord.js';
import { t } from './i18n/index.js';

// A sheet over the 3D view while the person marks a place for the Chat: a click is a spot, a drawn loop a circle, a drag a line, or an arrow with that button.
// onMark({ shape, screen, centre, rim, inside }): the samples of markShapes.js, each as the place on the model under it (markSampler.js).
export default function MarkOverlay({ path, onMark, onClose }) {
  const [rect, setRect] = useState(() => askView(path)?.rect || null), [stroke, setStroke] = useState(null), [arrow, setArrow] = useState(false), [missed, setMissed] = useState(false);
  const points = useRef(null);
  useEffect(() => {
    const place = () => setRect(askView(path)?.rect || null), key = event => { if (event.key === 'Escape') { event.stopPropagation(); onClose(); } };
    const timer = window.setInterval(place, 400);      // the docks beside the view can move
    window.addEventListener('resize', place); window.addEventListener('keydown', key, true);
    return () => { window.clearInterval(timer); window.removeEventListener('resize', place); window.removeEventListener('keydown', key, true); };
  }, [path, onClose]);
  useEffect(() => { if (!rect) onClose(); }, [rect, onClose]);
  if (!rect) return null;
  const at = event => [event.clientX, event.clientY], shown = stroke?.map(([x, y]) => `${x - rect.left},${y - rect.top}`).join(' ');
  const down = event => { if (event.button) return; event.currentTarget.setPointerCapture?.(event.pointerId); points.current = [at(event)]; setMissed(false); setStroke(points.current); };
  const move = event => { if (!points.current) return; points.current = [...points.current, at(event)]; setStroke(points.current); };
  const up = () => {
    const drawn = points.current; points.current = null; setStroke(null);
    if (!drawn) return;
    const screen = samplesOf(drawn, { arrow }), hits = askView(path, { points: [screen.centre, ...screen.rim, ...screen.inside] })?.hits || [];
    const mark = { shape: screen.shape, screen, centre: hits[0], rim: hits.slice(1, 1 + screen.rim.length), inside: hits.slice(1 + screen.rim.length) };
    if (![mark.centre, ...mark.inside].some(Boolean)) { setMissed(true); return; }
    onMark(mark);
  };
  const hint = missed ? t('That is beside the model: mark a place on it') : arrow ? t('Drag an arrow to the place you mean') : t('Click a spot, draw a circle round it, or drag a line');
  return createPortal(<div className="mark-overlay" style={{ left: rect.left, top: rect.top, width: rect.width, height: rect.height }} data-testid="mark-overlay"
    onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={() => { points.current = null; setStroke(null); }} onContextMenu={event => event.preventDefault()}>
    {stroke && <svg width={rect.width} height={rect.height} aria-hidden="true">
      <defs><marker id="mark-head" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="var(--mark-colour)" /></marker></defs>
      {arrow && stroke.length > 1 && shapeOf(stroke, { arrow }) === 'arrow'
        ? <line x1={stroke[0][0] - rect.left} y1={stroke[0][1] - rect.top} x2={stroke.at(-1)[0] - rect.left} y2={stroke.at(-1)[1] - rect.top} markerEnd="url(#mark-head)" /> : <polyline points={shown} />}</svg>}
    <div className="mark-bar" role="toolbar" aria-label={t('Mark a place for the Chat')} onPointerDown={event => event.stopPropagation()}>
      <button type="button" className={arrow ? '' : 'on'} aria-pressed={!arrow} onClick={() => setArrow(false)}><PenLine size={14} aria-hidden="true" />{t('Mark')}</button>
      <button type="button" className={arrow ? 'on' : ''} aria-pressed={arrow} onClick={() => setArrow(true)}><ArrowUpRight size={14} aria-hidden="true" />{t('Arrow')}</button>
      <span role="status">{hint}</span>
      <button type="button" aria-label={t('Stop marking')} title={t('Stop marking (Esc)')} onClick={onClose}><X size={14} /></button></div></div>, document.body);
}

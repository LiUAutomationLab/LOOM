// The handles of Move and Rotate (audit SK-049): drag one, or click it to type the amounts. What it does is sketchMoveHandles.js.
import React, { useState } from 'react';
import { angleShown, lengthValue } from '../format.js';
import { applyMove, askMove, dragged, mapOf, moveCentre } from './sketchMoveHandles.js';
import { selectedPoints } from './sketchTools.js';
import { t } from '../i18n/index.js';

const ARM = 46, RING = 64;
export function SketchMoveHandles({ model, selection, samples, toScreen, toWorld, host, scale, display, parameters, onResult }) {
  const [drag, setDrag] = useState(null);      // { handle, from, amount, moved }
  if (!selectedPoints(model, selection).size) return null;
  const centre = moveCentre(model, selection), outlines = [...selection].filter(key => key.startsWith('e:')).map(key => samples[key.slice(2)]).filter(Boolean);
  const onMove = amount => onResult(current => applyMove(current, selection, centre, amount)), onAsk = (handle, at) => onResult(askMove(selection, centre, parameters, handle), at);
  const world = event => { const box = host.current.getBoundingClientRect(); return toWorld(event.clientX - box.left, event.clientY - box.top); };
  const amount = drag?.amount || {}, middle = mapOf(centre, amount)(...centre), [x, y] = toScreen(middle), map = mapOf(centre, amount);
  const on = handle => ({
    onPointerDown: event => { if (event.button) return; event.stopPropagation(); event.currentTarget.setPointerCapture(event.pointerId); setDrag({ handle, from: world(event), amount: {}, at: [event.clientX, event.clientY] }); },
    onPointerMove: event => { if (!drag) return; event.stopPropagation(); const moved = drag.moved || Math.hypot(event.clientX - drag.at[0], event.clientY - drag.at[1]) > 3; setDrag({ ...drag, moved, amount: moved ? dragged(handle, centre, drag.from, world(event), scale, event.shiftKey) : {} }); },
    onPointerUp: event => { if (!drag) return; event.stopPropagation(); setDrag(null); if (drag.moved) onMove(drag.amount); else onAsk(handle, { x: x + RING, y }); },
    onPointerCancel: () => setDrag(null), onClick: event => event.stopPropagation(), onContextMenu: event => event.stopPropagation() });
  const arrow = (dx, dy) => `M${x + dx * 12} ${y + dy * 12}L${x + dx * ARM} ${y + dy * ARM}M${x + dx * (ARM - 8) + dy * 5} ${y + dy * (ARM - 8) + dx * 5}L${x + dx * ARM} ${y + dy * ARM}L${x + dx * (ARM - 8) - dy * 5} ${y + dy * (ARM - 8) - dx * 5}`;
  const handles = [['u', 'Move across', <path d={arrow(1, 0)} />], ['v', 'Move up', <path d={arrow(0, -1)} />], ['turn', 'Turn', <circle cx={x} cy={y} r={RING} />], ['uv', 'Move', <rect x={x - 7} y={y - 7} width={14} height={14} />]];
  const label = amount.turn !== undefined ? angleShown(amount.turn, display) : amount.du !== undefined ? [amount.du, amount.dv].map(value => lengthValue(value, display)).join(', ') : '';
  return <g className="sk-move-handles">
    {drag?.moved && outlines.map((run, index) => <polyline key={index} className="sk-move-ghost" points={run.map(p => toScreen(map(...p)).join(',')).join(' ')} />)}
    {handles.map(([id, title, shape]) => <g key={id} className={`sk-move-handle ${id}${drag?.handle === id ? ' on' : ''}`} role="button" aria-label={title} {...on(id)}><title>{t('{title}: drag, or click to type', { title: title })}</title>{React.cloneElement(shape, { className: 'sk-move-hit' })}{shape}</g>)}
    {drag?.moved && label && <text x={x + RING + 8} y={y - RING + 4}>{label}</text>}
  </g>;
}

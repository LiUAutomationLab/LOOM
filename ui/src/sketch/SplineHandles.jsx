// The tangent handles of the sketch's splines, each with its angle and length beside it (DM-020). A double-click on the words changes them.
import React from 'react';
import { handleMarks } from './sketchHandles.js';
import { t } from '../i18n/index.js';

export default function SplineHandles({ model, parameters, toScreen, scale, onEdit }) {
  return handleMarks(model, parameters, 34 / scale).map(mark => {
    const a = toScreen(mark.from), b = toScreen(mark.to), left = b[0] < a[0];
    return <g key={`handle:${mark.point}`} className="sk-handle">
      <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} pointerEvents="none" /><circle cx={b[0]} cy={b[1]} r={3.5} pointerEvents="none" />
      <text x={b[0] + (left ? -8 : 8)} y={b[1] - 6} textAnchor={left ? 'end' : 'start'} onPointerDown={event => event.stopPropagation()} onDoubleClick={event => { event.stopPropagation(); onEdit(mark.point); }}><title>{t('Double-click to change it')}</title>{mark.text}</text>
    </g>;
  });
}

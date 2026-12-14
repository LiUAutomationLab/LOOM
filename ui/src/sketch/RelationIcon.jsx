// Audit SK-013 (2026-12-08): the relation icons of sketchRelationIcons.js, drawn. `RelationShape` goes inside an <svg> (the marks on the
// drawing); `RelationIcon` is its own small <svg> for buttons, menus and lists. Both draw with the current colour.
import React from 'react';
import { RELATION_ICONS, RELATION_LABELS } from './sketchRelationIcons.js';

export function RelationShape({ name, x = 0, y = 0, size = 12 }) {
  const icon = RELATION_ICONS[name]; if (!icon) return null;
  const scale = size / 16;
  return <g className="sk-rel-icon" transform={`translate(${x} ${y}) scale(${scale})`} pointerEvents="none">
    {icon.d && <path d={icon.d} fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" />}
    {icon.dash && <path d={icon.dash} fill="none" stroke="currentColor" strokeWidth={1.5} strokeDasharray="2.2 1.8" strokeLinecap="round" />}
    {(icon.dots || []).map(([cx, cy, r], index) => <circle key={index} cx={cx} cy={cy} r={r} fill="currentColor" stroke="none" />)}
  </g>;
}

export function RelationIcon({ name, size = 16, className = '' }) {
  if (!RELATION_ICONS[name]) return null;
  return <svg className={`sk-rel-svg ${className}`.trim()} width={size} height={size} viewBox="0 0 16 16" role="img" aria-label={RELATION_LABELS[name] || name} focusable="false"><RelationShape name={name} size={16} /></svg>;
}

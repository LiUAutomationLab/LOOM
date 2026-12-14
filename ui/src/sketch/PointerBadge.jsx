// Audit SK-029 / SK-063 (2026-12-08): the pointer badge of sketchPointerBadge.js, drawn inside the editor's <svg>. Icon only; its words open
// when the pointer has rested on the same snap for BADGE_DWELL_MS (a new snap closes them again), or at once when Ctrl is held.
import React, { useEffect, useState } from 'react';
import { BADGE_DWELL_MS, badgeWidth } from './sketchPointerBadge.js';

export function PointerBadge({ badge, x, y }) {
  const kind = badge?.kind || null;
  const [open, setOpen] = useState(null);      // the kind whose words are showing
  useEffect(() => {
    if (!kind) return undefined;
    const timer = setTimeout(() => setOpen(kind), BADGE_DWELL_MS);
    return () => clearTimeout(timer);
  }, [kind]);
  if (!badge) return null;
  const words = badge.now || open === kind, width = badgeWidth(badge, words), icon = badge.icon;
  return <g className={`sk-pointer${badge.kind === 'noauto' ? ' noauto' : ''}`} transform={`translate(${x} ${y})`} pointerEvents="none" data-kind={badge.kind}>
    <rect width={width} height={20} rx={4} />
    <g className="sk-pointer-icon" transform="translate(3 2) scale(1)">
      {icon.d && <path d={icon.d} fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" />}
      {icon.dash && <path d={icon.dash} fill="none" stroke="currentColor" strokeWidth={1.5} strokeDasharray="2.2 1.8" strokeLinecap="round" />}
      {(icon.dots || []).map(([cx, cy, r], index) => <circle key={index} cx={cx} cy={cy} r={r} fill="currentColor" stroke="none" />)}
    </g>
    {words && <text x={22} y={14}>{badge.text}{badge.hint && <tspan className="sk-pointer-hint"> · {badge.hint}</tspan>}</text>}
    <title>{badge.hint ? `${badge.text} (${badge.hint})` : badge.text}</title>
  </g>;
}

// Audit SK-029 and SK-063 (2026-12-08): the badge beside the pointer while drawing. It was a monospace glyph and a word ('■ coincident');
// SolidWorks shows a small yellow inference icon, the same icon the relation then gets. Here the badge is the relation's own icon (the icons
// of sketchRelationIcons.js), or a snap icon for the snaps that make no relation (quadrant, angle, length, body, aligned); its words come
// only when the pointer rests on the same snap for a moment (BADGE_DWELL_MS). While a shape is drawn the words also say that Ctrl makes the
// click without the relation, which worked but was written nowhere (SK-063); with Ctrl held the badge says the click makes no relation.
// Pure data, so the node tests read it; PointerBadge.jsx draws it.
import { POINTER_LABELS } from './sketchInput.js';
import { RELATION_ICONS } from './sketchRelationIcons.js';

export const BADGE_DWELL_MS = 550;

// What the pointer is on (sketchInput.pointerKind) -> the relation icon the click would add.
export const POINTER_RELATION = { parallel: 'parallel', perpendicular: 'perpendicular', tangent: 'tangent', point: 'coincident', centre: 'concentric',
  midpoint: 'midpoint', intersection: 'intersection', edge: 'online', horizontal: 'horizontal', vertical: 'vertical' };

// Snaps that only place the point (no relation is made): drawn icons of their own, in the 16 x 16 box of the relation icons.
export const SNAP_ICONS = {
  quadrant: { d: 'M8 2L14 8L8 14L2 8Z', dots: [[8, 2, 1.6]] },
  angle: { d: 'M2.5 13.5H13.5M2.5 13.5L11 4M7.5 13.5A5 5 0 0 0 6.2 9.8' },
  length: { d: 'M2 8H14M2 5V11M14 5V11M5 8V10M8 8V10.5M11 8V10' },
  body: { d: 'M3 5.5L8 3L13 5.5V11L8 13.5L3 11ZM3 5.5L8 8L13 5.5M8 8V13.5' },
  aligned: { dash: 'M8 1.5V14.5M1.5 8H14.5', dots: [[8, 8, 2]] },
  noauto: { d: 'M13.5 8A5.5 5.5 0 1 1 2.5 8A5.5 5.5 0 1 1 13.5 8ZM4.2 11.8L11.8 4.2' },
};

// The icon data for a kind: { d, dash, dots } (a relation icon or a snap icon), or null.
export const badgeIcon = kind => RELATION_ICONS[POINTER_RELATION[kind]] || SNAP_ICONS[kind] || null;

// The badge for what the pointer is on. `kind`: pointerKind's answer (or null); `noAuto`: Ctrl is held; `drawing`: a shape is being drawn
// (a tool that places points, not Select). Returns { kind, icon, text, hint, now } or null for no badge. `now`: the words show at once
// (Ctrl held: the person needs to see that the click will make no relation).
export function pointerBadge(kind, { noAuto = false, drawing = true } = {}) {
  if (noAuto && drawing) return { kind: 'noauto', icon: SNAP_ICONS.noauto, text: 'no relation', hint: 'Ctrl held', now: true };
  if (!kind || !POINTER_LABELS[kind]) return null;
  const icon = badgeIcon(kind);
  if (!icon) return null;
  return { kind, icon, text: POINTER_LABELS[kind], hint: drawing && POINTER_RELATION[kind] ? 'Ctrl: no relation' : null, now: false };
}

// The badge's size in px: the icon alone, or with its words (the label and, after a dot, the hint) once it has rested.
export function badgeWidth(badge, open) {
  if (!badge) return 0;
  if (!open) return 22;
  const words = badge.text.length + (badge.hint ? badge.hint.length + 3 : 0);
  return 26 + words * 6.2;
}

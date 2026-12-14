// Audit SK-066 (2026-12-08): the line-to-arc switch of the Line tool (S2: press A, or move away from the last point and back onto it) had no
// cue. SolidWorks shows an arc cursor at the end point once the switch is ready. This says when to show one, and which way the switch goes.
import { edgesOf, pointAt } from './sketchModel.js';
import { tangentAtEnd } from './sketchInput.js';

// The line or arc that ends at `startName` and that a tangent arc could leave along, or null (the same test the switch itself makes).
export function tangentSource(model, startName) {
  if (!startName) return null;
  const pointOf = name => { const p = pointAt(model, name); return p ? [p.u, p.v] : null; };
  return [...edgesOf(model)].reverse().find(edge => (edge.t === 'line' || edge.t === 'arc') && (edge.a === startName || edge.b === startName) && tangentAtEnd(edge, startName, pointOf)) || null;
}

// The cue at the chain's last point: null, or { to: 'arc' | 'line', near }. `away`: the pointer has gone far enough from the point that coming
// back onto it switches; `gap`: px from the pointer to the point; `canArc`: a line or arc ends there (tangentSource). `near` is true when one
// more small step onto the point switches (the cue is drawn stronger).
export function lineArcCue({ tool, draft, away, gap, canArc }) {
  if (tool !== 'line' || !draft?.start?.name) return null;
  const to = draft.arcMode ? 'line' : 'arc';
  if (to === 'arc' && !canArc) return null;
  if (!away && !draft.arcMode) return null;
  return { to, near: Number.isFinite(gap) && gap < 24 };
}

// The glyph's path, in px about the point (x, y): a quarter arc with an arrow head for 'arc', a short straight arrow for 'line'.
export function lineArcGlyph(to, x, y) {
  const ox = x + 10, oy = y - 10;
  return to === 'arc'
    ? `M${ox} ${oy + 8}A8 8 0 0 1 ${ox + 8} ${oy}M${ox + 5} ${oy - 3}L${ox + 8} ${oy}L${ox + 5} ${oy + 3}`
    : `M${ox} ${oy + 6}L${ox + 10} ${oy - 4}M${ox + 5} ${oy - 4}H${ox + 10}V${oy + 1}`;
}

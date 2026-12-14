// Insert component placement: a bare number typed in an offset was refused ("Integer cannot bind to Length input dx"), while every other
// value box adds the document unit (hands-on HP-07, 2026-12-08). The offsets take the document's length unit and the rotation its angle
// unit, through the same addUnits the sketch value box uses, so "200", "200 + w" and "-5" all read as lengths.
import { addUnits } from './expressionHints.js';

export function placementWithUnits(placement, { units = 'mm', angles = 'deg' } = {}) {
  const out = {};
  for (const [key, value] of Object.entries(placement || {})) {
    const text = String(value ?? '').trim();
    if (text) out[key] = addUnits(text, key === 'angle' ? angles : units);
  }
  return out;
}

// Keys while a form is placed (design tools audit SM-022, round 3, 2026-12-09), as SolidWorks' forming tools: while the At row is taking clicks on
// the sheet and no text box has the keyboard, Tab turns the tool over (Stamp's flip) and the left and right arrow keys turn it by 90 deg (each
// form's rotation; Shift turns by 15 deg). The preview follows, as it does for a typed value. ModuleForm calls placementKey on each keydown.

// The sheet-metal forms placed at points that have a rotation; the ones in FLIP can also be turned over.
const TURN = new Set(['Stamp', 'FormingTool', 'FormingToolCatalogue', 'Louver', 'Lance', 'Bridge', 'CrossBreak', 'FormingDie']);
const FLIP = new Set(['Stamp']);
const short = cls => String(cls || '').split('.').pop();

/** Whether a panel's class turns with the arrow keys while placing. */
export const turnsWhilePlacing = cls => /(^|\.)SheetMetal\./.test(String(cls || '')) && TURN.has(short(cls));

// An angle row's text in degrees, or null when it is not a plain angle (an expression is left alone).
function degrees(text) {
  const raw = String(text ?? '').trim();
  if (!raw) return 0;
  const match = /^([-+]?\d+(?:\.\d+)?)\s*(deg|°)?$/i.exec(raw) || /^([-+]?\d+(?:\.\d+)?)\s*rad$/i.exec(raw);
  if (!match) return null;
  return /rad$/i.test(raw) ? Number(match[1]) * 180 / Math.PI : Number(match[1]);
}

/** The value change a key makes while placing ({ field, value }), or null for a key that is not one of these, or a panel or row it does not apply to.
 *  `active` is the row taking input, `typing` whether a text box has the keyboard. */
export function placementKey(cls, active, key, { shift = false, typing = false, values = {} } = {}) {
  if (typing || active !== 'at' || !turnsWhilePlacing(cls)) return null;
  if (key === 'Tab' && !shift && FLIP.has(short(cls))) return { field: 'flip', value: String(values.flip ?? '').trim() === 'true' ? 'false' : 'true' };
  if (key !== 'ArrowLeft' && key !== 'ArrowRight') return null;
  const now = degrees(values.rotation);
  if (now === null) return null;
  const step = (shift ? 15 : 90) * (key === 'ArrowLeft' ? 1 : -1);      // left turns anticlockwise seen from above, as the angle runs
  let next = Number(((now + step) % 360).toFixed(6));
  if (next <= -360 || next >= 360) next = 0;
  return { field: 'rotation', value: `${next} deg` };
}

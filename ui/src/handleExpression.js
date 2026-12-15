// An equation typed into the 3D handle's value pill (audit PF-034, 2026-12-08): SolidWorks' handle callout takes "40/2", "2*12.5 mm" or a
// parameter (inputs.width/2), as the feature panel's own boxes do. The pill used to take a number and a unit only.
// The text goes to the panel's field as typed, so the file keeps the equation; the handle moves to what it works out to when it can be
// worked out here (arithmetic, constants, the document's parameters), and stays where it is when it names something only the build knows.
// The arithmetic is the panel's (expressionHints.js / mtValues.js). Pure.
import { addUnits, lookupFor } from './expressionHints.js';
import { evaluateExpression } from './mtValues.js';
import { typedSize } from './typedSizes.js';

const UNIT_M = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
const LITERAL = /^\s*[×]?\s*-?\d+(\.\d+)?([eE][-+]?\d+)?\s*(mm|cm|m|in|ft|deg|rad|°|×)?\s*$/;

// `unit`: the handle's ('deg', 'count', 'scale', or undefined for a length); `units`: the document's length unit.
// Returns null for a plain number (the pill reads those itself), else { text, value } with value in metres, degrees, a count or a ratio,
// or null when the text names something not known here; { error } when it cannot be a value at all.
export function handleExpression(text, unit, units = 'mm', parameters = []) {
  const typed = typedSize(String(text ?? '').trim());
  if (!typed || LITERAL.test(typed)) return null;
  if (!/[-+*/()]|[A-Za-z_]/.test(typed.replace(/\d\s*(mm|cm|m|in|ft|deg|rad)\b/g, ''))) return null;
  const names = /[A-Za-z_]/.test(typed.replace(/\d\s*(mm|cm|m|in|ft|deg|rad)\b/g, ''));
  const prepared = unit === 'deg' ? addUnits(typed, 'deg') : unit === 'count' || unit === 'scale' ? typed : addUnits(typed, units);
  try {
    const quantity = evaluateExpression(prepared, lookupFor(parameters));
    let value = null;
    if (unit === 'deg') value = quantity.dimension === 'angle' ? quantity.value * 180 / Math.PI : quantity.dimension === 'scalar' ? quantity.value : null;
    else if (unit === 'count') value = quantity.dimension === 'scalar' ? Math.round(quantity.value) : null;
    else if (unit === 'scale') value = quantity.dimension === 'scalar' ? quantity.value : null;
    else value = quantity.dimension === 'length' ? quantity.value : quantity.dimension === 'scalar' ? quantity.value * (UNIT_M[units] || 1) : null;
    if (value === null || !Number.isFinite(value)) return { error: 'not this kind of value' };
    return { text: typed, value };
  } catch {
    return names ? { text: typed, value: null } : { error: 'not a value' };      // a parameter or module value: the panel's build works it out
  }
}

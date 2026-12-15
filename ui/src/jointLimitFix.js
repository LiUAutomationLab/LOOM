// A joint value typed past its stop: offer to set it at the stop (Audit AS-018, 2026-12-08). The kernel keeps a value outside a joint's limits
// an error that names the limit (geometry_assembly._within: "The joint angle 120 deg is outside its limits 0 to 100 deg"), so a motion study
// still finds where a mechanism stops; Drive joints and Drag already stay within the stops. What was missing is the way back from a typed
// value: the Problems list offers "Set flap.angle to its stop (100 deg)", which writes the stop where the value was typed: in the joint's own
// input, or in the parameter the input reads (`flap.angle = inputs.flapAngle;` sets flapAngle's default). A value worked out from another
// (a coupled follower) has no one place to write, so it gets no fix.

import { flipSign } from './offsetHint.js';

// The words of each limit check (geometry_assembly.py, geometry_mechanism.py) and the input it checks.
const CHECKED = { 'joint angle': 'angle', 'joint offset': 'offset', 'ball joint tilt': 'tilt', 'ball joint spin': 'spin', 'planar offset x': 'offsetX',
  'planar offset y': 'offsetY', 'planar joint angle': 'angle', 'pin angle': 'angle', 'slot offset': 'offset', 'screw angle': 'angle' };
const LIMIT = /The ([a-z ]+?) (-?[\d.]+(?:e[-+]?\d+)?) (deg|mm) is outside its limits (-?[\d.]+(?:e[-+]?\d+)?) to (-?[\d.]+(?:e[-+]?\d+)?) (?:deg|mm)/;
const NUMBER = /^\s*-?[\d.]+(?:e[-+]?\d+)?\s*[a-z]*\s*$/i;
const escape = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// The limit a message names: { what, input, value, unit, stop } with stop the nearer limit, or null.
export function readLimit(message) {
  const found = LIMIT.exec(String(message || ''));
  if (!found || !CHECKED[found[1]]) return null;
  const value = Number(found[2]), low = Number(found[4]), high = Number(found[5]);
  return { what: found[1], input: CHECKED[found[1]], value, unit: found[3], stop: value > high ? high : low };
}

// The word of a mate sentence (`fix a on b by -3 mm as m1;`) that gives an input.
const SAID = { offset: 'by', angle: 'turn' };
const NEXT = '(?:turn|by|from|to|along|flipped|near|as)';

// Where an input of `module` is typed: { rhs, from }, or null. In a line of its own, or in the sentence the mate is.
function typedInput(module, input, text) {
  const sentence = SAID[input] && new RegExp(`(?:^|[;{])\\s*(?:fix|hinge|slide|mate)\\s[^;]*\\sas\\s+${escape(module)}\\s*;`, 'm').exec(text);
  const said = sentence && new RegExp(`\\s${SAID[input]}\\s+([^;]+?)(?=\\s+${NEXT}\\s)`).exec(sentence[0]);
  if (said) return { rhs: said[1], from: sentence.index + said.index + said[0].length - said[1].length };
  const line = new RegExp(`(^|[;{\\s])${escape(module)}\\.${input}\\s*=\\s*([^;]+);`, 'm').exec(text);
  return line && { rhs: line[2], from: line.index + line[0].length - 1 - line[2].length };
}

// A minus offset that puts a part into the one it sits on (DM-125, 2026-12-14): the kernel warns of the overlap, and Flip gives it the other sign.
export function offsetFlipFix(message, module, text) {
  const line = /overlaps its parent[\s\S]*the offset is negative/.test(String(message || '')) && module && text && typedInput(module, 'offset', text);
  if (!line) return null;
  const typed = flipSign(line.rhs.trim());
  return { id: 'offset-flip', label: `Flip ${module}.offset (${typed})`, edits: [{ from: line.from, to: line.from + line.rhs.length, insert: typed }] };
}

// The fix for a build error of `module` that names a limit: { id, label, edits: [{ from, to, insert }] }, or null.
export function limitFix(message, module, text) {
  const limit = readLimit(message);
  if (!limit || !module || !text) return null;
  const stop = `${limit.stop} ${limit.unit}`;
  const line = typedInput(module, limit.input, text);
  if (!line) return null;
  const { rhs, from } = line;
  if (NUMBER.test(rhs)) return { id: 'joint-stop', label: `Set ${module}.${limit.input} to its stop (${stop})`, edits: [{ from, to: from + rhs.length, insert: stop }] };
  const name = /^\s*(?:inputs\.)?([A-Za-z_]\w*)\s*$/.exec(rhs)?.[1];
  const declared = name && new RegExp(`\\bparameter\\s+\\w+(?:<[^>]*>)?\\s+${escape(name)}\\b[^;]*?\\bdefault\\s+([^;]+);`).exec(text);
  if (!declared) return null;
  const value = declared[1], at = declared.index + declared[0].length - 1 - value.length;
  return { id: 'joint-stop', label: `Set ${name} to the stop of ${module} (${stop})`, edits: [{ from: at, to: at + value.length, insert: stop }] };
}

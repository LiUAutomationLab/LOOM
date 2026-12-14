// A joint value typed past its stop: offer to set it at the stop (Audit AS-018, 2026-12-08). The kernel keeps a value outside a joint's limits
// an error that names the limit (geometry_assembly._within: "The joint angle 120 deg is outside its limits 0 to 100 deg"), so a motion study
// still finds where a mechanism stops; Drive joints and Drag already stay within the stops. What was missing is the way back from a typed
// value: the Problems list offers "Set flap.angle to its stop (100 deg)", which writes the stop where the value was typed: in the joint's own
// input, or in the parameter the input reads (`flap.angle = inputs.flapAngle;` sets flapAngle's default). A value worked out from another
// (a coupled follower) has no one place to write, so it gets no fix.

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

// The fix for a build error of `module` that names a limit: { id, label, edits: [{ from, to, insert }] }, or null.
export function limitFix(message, module, text) {
  const limit = readLimit(message);
  if (!limit || !module || !text) return null;
  const stop = `${limit.stop} ${limit.unit}`;
  const line = new RegExp(`(^|[;{\\s])${escape(module)}\\.${limit.input}\\s*=\\s*([^;]+);`, 'm').exec(text);
  if (!line) return null;
  const rhs = line[2], from = line.index + line[0].length - 1 - rhs.length;
  if (NUMBER.test(rhs)) return { id: 'joint-stop', label: `Set ${module}.${limit.input} to its stop (${stop})`, edits: [{ from, to: from + rhs.length, insert: stop }] };
  const name = /^\s*(?:inputs\.)?([A-Za-z_]\w*)\s*$/.exec(rhs)?.[1];
  const declared = name && new RegExp(`\\bparameter\\s+\\w+(?:<[^>]*>)?\\s+${escape(name)}\\b[^;]*?\\bdefault\\s+([^;]+);`).exec(text);
  if (!declared) return null;
  const value = declared[1], at = declared.index + declared[0].length - 1 - value.length;
  return { id: 'joint-stop', label: `Set ${name} to the stop of ${module} (${stop})`, edits: [{ from: at, to: at + value.length, insert: stop }] };
}

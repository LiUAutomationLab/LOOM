// What a ribbon button can tell you before you click it: whether the model already has what the command needs, and the
// MT it will write. Pure functions, so the rules are tested without a browser.
import { prefillBindings } from './commandMap.js';
import { t } from './i18n/index.js';

// Types we are sure about. A required input of any other type (a list, a number) never dims a button: a wrong "dim" would
// say something false, a missing one only costs a click.
import { SATISFIED_BY } from './featureGuide.js';
const WHAT = { Solid: 'a solid', Sheet: 'a sheet', Point: 'a point', Line: 'a line', Plane: 'a plane', Curve: 'a curve', Profile: 'a profile', ClosedProfile: 'a closed profile' };
const HOW = { Solid: 'make one first (Box, Extrude, ...)', Sheet: 'make a Base flange first', Profile: 'finish a sketch first', ClosedProfile: 'finish a sketch first', Curve: 'draw a line or polyline first' };
// Hands-on HS-07 (2026-12-08): what an input really needs is not only its type. Every sheet-metal feature (Hem, Jog, Gusset, ...) takes its body as a
// Solid named `sheet`, and "make one first (Box, Extrude, ...)" sent the user to the wrong tools. The need is named from the input, the type still
// decides what fills it.
const NEED_BY_NAME = { 'Solid:sheet': 'Sheet' };
const needOf = input => NEED_BY_NAME[`${input.type}:${input.name}`] || input.type;

// The required inputs of `entry` that nothing in the model (or the built-in origin) can fill, as need names (a type, or 'Sheet' for a
// sheet-metal feature's `sheet`), without repeats.
export function missingInputs(entry, suggestions = []) {
  const missing = [];
  for (const input of entry?.inputs || []) {
    const accepted = SATISFIED_BY[input.type], need = needOf(input);
    if (!input.required || !accepted || missing.includes(need)) continue;
    if (!suggestions.some(item => accepted.includes(item.type))) missing.push(need);
  }
  return missing;
}

// "Needs a solid: make one first (Box, Extrude, ...)", or '' when nothing is missing.
export function needsReason(missing = []) {
  if (!missing.length) return '';
  const first = missing[0];
  return `Needs ${missing.map(type => WHAT[type] || type).join(' and ')}${HOW[first] ? `: ${HOW[first]}` : ''}`;
}

const shortName = cls => String(cls || '').split('.').pop();
const lowerFirst = text => (text ? text[0].toLowerCase() + text.slice(1) : text);

// What an `Origin.*` choice becomes in the MT: the module the server reuses or adds (see resolve_origin in studio_commands.py).
const ORIGIN_WRITES = {
  O: ['origin.point', 'the point at 0, 0, 0 (added as origin if the model has none)'],
  X: ['x_axis.line', 'a 1 m line from the origin along X (added as x_axis if missing)'],
  Y: ['y_axis.line', 'a 1 m line from the origin along Y (added as y_axis if missing)'],
  Z: ['z_axis.line', 'a 1 m line from the origin along Z (added as z_axis if missing)'],
  XY: ['plane_xy.plane', 'the XY plane (added as plane_xy if missing)'],
  XZ: ['plane_xz.plane', 'the XZ plane (added as plane_xz if missing)'],
  YZ: ['plane_yz.plane', 'the YZ plane (added as plane_yz if missing)'],
};

// The MT an Insert of this class writes, as the form would pre-fill it: the module line and one line per filled input.
// An `Origin.XY` choice is shown as the reference it becomes, with a comment saying what stands behind it.
const PICK_TOKEN = /Pick\(\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*,\s*(-?[\d.eE+-]+)\s*\)/g;
const millimetres = metres => String(Number((Number(metres) * 1000).toFixed(4)));

export function writesPreview(cls, bindings = {}, name = '') {
  const label = name || lowerFirst(shortName(cls)), notes = [];
  let picks = 0;   // a `Pick(x, y, z)` becomes a point module: pick, pick_2, ... (or an existing point at the same place)
  const lines = Object.entries(bindings).filter(([, text]) => String(text ?? '').trim()).map(([port, text]) => {
    const origin = /^\s*Origin\.(O|X|Y|Z|XY|XZ|YZ)\s*$/i.exec(String(text));
    const known = origin && ORIGIN_WRITES[origin[1].toUpperCase()];
    if (known) { const note = `// Origin.${origin[1].toUpperCase()}: ${known[1]}`; if (!notes.includes(note)) notes.push(note); return `${label}.${port} = ${known[0]};`; }
    const shown = String(text).trim().replace(PICK_TOKEN, (token, x, y, z) => {
      picks += 1;
      const point = picks === 1 ? 'pick' : `pick_${picks}`;
      notes.push(`// ${point}: a point picked at ${millimetres(x)}, ${millimetres(y)}, ${millimetres(z)} mm`);
      return `${point}.point`;
    });
    return `${label}.${port} = ${shown};`;
  });
  return [`module ${cls} ${label};`, ...lines, ...notes].join(String.fromCharCode(10));
}

// The tooltip of a ribbon button: what it is, what it still needs, and the MT it will write.
export function commandTitle(command, suggestions = []) {
  const head = `${t(command.label)}${command.key ? ` (${command.key.toUpperCase()})` : ''}: ${t(command.tip) || command.entry?.summary || ''}`;   // shown in the interface language (i18n)
  if (!command.entry || !command.class) return head;
  const missing = missingInputs(command.entry, suggestions);
  const lines = [head];
  if (missing.length) lines.push(needsReason(missing));
  lines.push(`${t('Writes:')}\n${writesPreview(command.class, prefillBindings(command.entry, suggestions))}`);
  return lines.join('\n');
}

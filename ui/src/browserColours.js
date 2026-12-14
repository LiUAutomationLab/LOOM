import { kindOf } from './classPresentation.js';
// Colour in the Browser tree (Preferences > Browser > Browser colours). Colour only marks something that means something:
// - sections: each group's header icon has its own hue;
// - kinds: a feature's icon is coloured by what it does (sketch, add, cut, modify, pattern, material, reference, layout), and the
//   origin's axes and planes use the 3D view's own red, green and blue;
// - model: a body shows its material colour, and a feature that failed or warned gets a mark (only then: a feature with no
//   known problem stays plain, nothing is guessed).
// 'combined' (the default) is all three, 'off' is the plain tree.

export const COLOUR_MODES = ['combined', 'kind', 'model', 'sections', 'off'];

export function colourFlags(mode) {
  const value = COLOUR_MODES.includes(mode) ? mode : 'combined';
  return { sections: value === 'combined' || value === 'sections', kinds: value === 'combined' || value === 'kind',
    model: value === 'combined' || value === 'model' };
}

// The 3D view's origin colours (originRig.js), so X, Y and Z read the same in the tree and in the scene.
export const AXIS_COLOURS = { X: '#e5604f', Y: '#43b36f', Z: '#3d86dc' };
export const PLANE_COLOURS = { XY: '#3d86dc', XZ: '#43b36f', YZ: '#e5604f' };   // a plane takes the colour of its normal axis

// A standard view takes the colour of the axis it looks along, the same as the plane it faces: Top and Bottom blue (Z), Front and Back green (Y), Left and Right red (X).
export const VIEW_COLOURS = { top: PLANE_COLOURS.XY, bottom: PLANE_COLOURS.XY, front: PLANE_COLOURS.XZ, back: PLANE_COLOURS.XZ, left: PLANE_COLOURS.YZ, right: PLANE_COLOURS.YZ, iso: '#8a93a3' };

// The kind colours, as CSS variables with these values as the fallback, so a theme can give its own set (theme-warm.css does).
// Used only as `color`, never for arithmetic, so a var() works everywhere they go.
const HUES = { sketch: '#3d86dc', add: '#2fb38f', cut: '#e07a3f', modify: '#d9a441', pattern: '#9b7bff', material: '#e06c9f', reference: '#d9a441', layout: '#38b6c6', output: '#8b95a7' };
const themed = name => `var(--kind-${name}, ${HUES[name]})`;

// The Browser's section icons take the same colours: Parameters purple, Named Views blue, Origin orange, Reference gold, Bodies green, Features pink.
export const SECTION_COLOURS = { doc: themed('output'), parameters: themed('pattern'), views: themed('sketch'), origin: themed('cut'), reference: themed('reference'),
  bodies: themed('add'), features: themed('material') };

// reference is the Reference section's gold; layout is the data that places things (grids, lists, moved points); output: the ribbon's report and export buttons
export const KIND_COLOURS = { ...Object.fromEntries(Object.keys(HUES).map(name => [name, themed(name)])), other: '' };

// What a module does, from its class: classPresentation.js decides it (one place for every way a class shows in the Browser).

// The colour of a Ribbon command: the kind of the class it inserts; a sketch tool (action sketch:...) is a sketch.
export function commandColour(command) {
  if (command?.class) return KIND_COLOURS[featureKind(command.class)] || '';
  const action = command?.action || '';
  if (/^(manage:(material|appearance|validate-materials|export-library)|materials:)/.test(action)) return KIND_COLOURS.material;   // the Materials panel of Manage
  if (/^sketch/.test(action)) return KIND_COLOURS.sketch;
  return /^(export|make|rules|inspect):|^parameters(:|$)/.test(action) ? KIND_COLOURS.output : '';   // what reads or reports on the model without changing it (exports, checks, measurements, mass): one quiet colour
}

export const featureKind = (className, buildsOn = null) => kindOf(className, buildsOn);

// Problems the evaluation reported, matched to the modules of this file:
// - "…<this file>:<line>: <message>" (a call that failed, e.g. "Fillet failed: size 5.0 is too large…"): the module(s)
//   named on that source line failed;
// - "<module>: <message>" (the preview's notes about one module): a warning on that module.
// Anything else, or a line in another file, marks nothing. Returns Map(name -> { level: 'failed' | 'warning', message }).
// How far each built sketch's rules pin its drawing, by module name ('under', 'fully', 'over'), from the build trace: the kernel puts it on
// the sketch's plane output (sketch.build). The tree marks an under-defined sketch (-) and an over-defined one (+), as SolidWorks does.
export function sketchStatesOf(wireframe) {
  const found = new Map();
  for (const entry of wireframe?.program_trace || []) {
    const name = String(entry?.instance_path || '').split('.').pop(), state = entry?.outputs?.plane?.defined;
    if (name && ['under', 'fully', 'over'].includes(state)) found.set(name, state);
  }
  return found;
}
export const DEFINED_MARKS = { under: ['(-)', 'Under-defined: some of the drawing can still move'], over: ['(+)', 'Over-defined: a rule repeats what the others fix'] };

export function moduleProblems(modules = [], warnings = [], sourcePath = '', source = '') {
  const names = new Set(modules.map(row => row.name)), problems = new Map(), lines = (source || '').split('\n');
  const mark = (name, level, message) => {
    const known = problems.get(name);
    if (!known || (known.level === 'warning' && level === 'failed')) problems.set(name, { level, message });
  };
  for (const text of warnings || []) {
    if (typeof text !== 'string') continue;
    const at = sourcePath ? text.indexOf(`${sourcePath}:`) : -1;
    if (at >= 0) {
      const match = /^:(\d+):\s*(.*)$/s.exec(text.slice(at + sourcePath.length));
      if (match) {
        const line = lines[Number(match[1]) - 1] || '';
        const named = new Set([...line.matchAll(/\bmodule\s+[\w.<>, ]+?\s+(\w+)\s*;/g)].map(hit => hit[1]));
        for (const hit of line.matchAll(/\b(\w+)\.\w+\s*=/g)) named.add(hit[1]);
        for (const name of named) if (names.has(name)) mark(name, 'failed', match[2].trim());
      }
      continue;
    }
    const lead = /^(\w+):\s+(.+)$/s.exec(text);
    if (lead && names.has(lead[1])) mark(lead[1], 'warning', lead[2].trim());
  }
  return problems;
}

// The colour the 3D view gives a solid without one of its own (sceneGeometry.js DEFAULT_SOLID_COLOR).
export const DEFAULT_BODY_COLOUR = '#60a99c';

// The modules a failure stops: every module that reads a failed module's output, directly or through another such module
// (its bindings name it, as in tray.solid = rounded.solid). Only wiring inside this file is seen. Returns
// Map(name -> the failed module it waits on); a failed module itself is not listed.
export function blockedModules(modules = [], problems = new Map()) {
  const names = new Set(modules.filter(row => !row.suppressed).map(row => row.name)), readers = new Map();
  for (const row of modules) {
    if (row.suppressed) continue;
    for (const expression of Object.values(row.bindings || {})) {
      for (const hit of String(expression).matchAll(/\b([A-Za-z_]\w*)\s*\./g)) {
        if (!names.has(hit[1]) || hit[1] === row.name) continue;
        if (!readers.has(hit[1])) readers.set(hit[1], new Set());
        readers.get(hit[1]).add(row.name);
      }
    }
  }
  const blocked = new Map();
  for (const [name, problem] of problems) {
    if (problem.level !== 'failed') continue;
    const queue = [name];
    while (queue.length) {
      for (const next of readers.get(queue.shift()) || []) {
        if (blocked.has(next) || problems.get(next)?.level === 'failed') continue;
        blocked.set(next, name);
        queue.push(next);
      }
    }
  }
  return blocked;
}

// Everything a failure left unbuilt. With the evaluator's module states (built / failed per module; the evaluation stops at
// the first failure, so a module it does not list was not run), every unlisted module is not built, whether or not it
// reads the failed one. Without them, only the wiring is followed (blockedModules). Also adds a failed module the states
// name to `problems` when no warning line pointed at it. Returns Map(name -> { root, reason: 'depends' | 'stopped' }).
// stoppedAt names what stopped it when no module failed (a check, "line 20"). blockedBy (the reply's module_blocked_by) is
// the evaluator's own word on which failed module each unbuilt one reads: the build goes on past a failure to the modules
// that do not read it, so a module it names was not run because of that one.
export function unbuiltModules(modules = [], problems = new Map(), states = null, stoppedAt = '', blockedBy = null) {
  const failed = states && typeof states === 'object' ? Object.keys(states).find(name => states[name] === 'failed') : undefined;
  if (failed && problems.get(failed)?.level !== 'failed') problems.set(failed, { level: 'failed', message: 'the evaluation stopped here' });
  const wired = blockedModules(modules, problems), result = new Map();
  if (states && typeof states === 'object') {
    const root = failed || [...problems].find(([, problem]) => problem.level === 'failed')?.[0] || stoppedAt;
    if (root) {
      for (const row of modules) {
        if (row.suppressed || row.name in states || problems.get(row.name)?.level === 'failed') continue;
        if (blockedBy?.[row.name]) { result.set(row.name, { root: blockedBy[row.name], reason: 'depends' }); continue; }
        result.set(row.name, wired.has(row.name) ? { root: wired.get(row.name), reason: 'depends' } : { root, reason: 'stopped' });
      }
      return result;
    }
  }
  for (const [name, root] of wired) result.set(name, { root, reason: 'depends' });
  return result;
}

// "line 20" when a warning says this file's evaluation stopped on that line, else ''.
export function stoppedLine(warnings = [], sourcePath = '') {
  for (const text of warnings || []) {
    const at = typeof text === 'string' && sourcePath ? text.indexOf(`${sourcePath}:`) : -1;
    const match = at >= 0 ? /^:(\d+):/.exec(text.slice(at + sourcePath.length)) : null;
    if (match) return `line ${match[1]}`;
  }
  return '';
}

// A body group's colours, from its meshes (first three distinct, each as the 3D view draws it), and its material when the
// whole group shares one. A group of points or lines only has no colours.
export function groupColours(meshes = []) {
  const colours = [], materials = new Set();
  for (const mesh of meshes) {
    const colour = /^#[0-9a-f]{6}$/i.test(mesh?.color || '') ? mesh.color.toLowerCase() : DEFAULT_BODY_COLOUR;
    if (!colours.includes(colour) && colours.length < 3) colours.push(colour);
    if (mesh?.material) materials.add(mesh.material);
  }
  return { colours, material: materials.size === 1 ? [...materials][0] : '' };
}

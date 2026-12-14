// Audit SK-035 (2026-12-08): Change Sketch Plane (SolidWorks' Edit Sketch Plane) from a sketch's right-click menu in the Browser. The plane
// was only the Sketch module's `plane` binding, changed in its form. The menu lists the planes the sketch can move to: the origin planes and
// every plane feature of the file, leaving out the one it is on and any plane made from this sketch (that would read itself).
import { ORIGIN_CHOICES } from './moduleCommands.js';

// [{ text, label, current }]: `text` is what the binding becomes (Origin.XY, front.plane ...). `modules` are the file's module rows ({ name, class, bindings }).
export function sketchPlaneChoices(modules = [], sketch) {
  if (!sketch) return [];
  const current = String(sketch.bindings?.plane ?? '').trim(), reads = row => Object.values(row.bindings || {}).some(text => String(text).split(/[^\w.]+/).some(word => word.startsWith(`${sketch.name}.`)));
  const origin = ORIGIN_CHOICES.filter(row => row.type === 'Plane').map(row => ({ text: row.text, label: `${row.text.slice(7)} ${row.note.replace(/^.*\((.*)\)$/, '($1)')}` }));
  const own = modules.filter(row => /^Geometry\.Planes\./.test(row.class || '') && row.name !== sketch.name && !row.suppressed && !reads(row)).map(row => ({ text: `${row.name}.plane`, label: row.name }));
  return [...origin, ...own].map(row => ({ ...row, current: row.text === current }));
}

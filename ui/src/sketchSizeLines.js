// Where every size of a sketch stands on the model (audit DM-102, DM-105): one line for each size its card has (instant3d.js sketchPillRows), so a click on a value
// changes that size. A dimension stands where dimensionMarks puts it; a size written in a statement (`rectangle r a 60mm 30mm`, `circle c m 6mm`, `fillet f p 3mm`)
// is read from the points and curves the solver gives. Places are (u, v) on the sketch's plane.
import { sketchPillRows } from './instant3d.js';
import { dimensionMarks } from './sketchProfiles.js';
import { dimensionLabel, listItems, stringsIn } from './sketch/sketchModel.js';
import { numberedBindings } from './sketch/sketchSizes.js';
import { dressed } from './toleranceText.js';

const sub = (a, b) => [a[0] - b[0], a[1] - b[1]], dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const along = (p, way, t) => [p[0] + way[0] * t, p[1] + way[1] * t];
const unit = v => { const n = Math.hypot(...v); return n > 1e-12 ? [v[0] / n, v[1] / n] : null; };

// { from, to, sign, flat } of the size `what` ('width', 'radius', ...) of the shape `name`; null when the solver gives nothing to measure it on.
function shapePlace(head, name, what, words, points, samples) {
  const run = part => samples[part ? `${name}.${part}` : name], middle = row => row?.[Math.floor(row.length / 2)];
  if (what === 'round' || what === 'chamfer') { const at = middle(run('f1') || run('c1')); return at && { from: at, to: at, sign: what === 'round' ? 'R ' : '' }; }
  if (head === 'rectangle') {
    const [one, left, right] = what === 'width' ? [run('s1'), run('s4'), run('s2')] : [run('s2'), run('s1'), run('s3')], way = one && unit(sub(one.at(-1), one[0]));
    if (!way || !left || !right) return null;
    return { from: along(one[0], way, dot(sub(left[0], one[0]), way)), to: along(one[0], way, dot(sub(right[0], one[0]), way)), sign: '', flat: true };
  }
  if (head === 'circle') {
    const ring = run(''), centre = points[words[2]] || (ring && [(ring[0][0] + ring[Math.floor(ring.length / 2)][0]) / 2, (ring[0][1] + ring[Math.floor(ring.length / 2)][1]) / 2]);
    if (!ring || !centre) return null;
    const rim = ring[Math.floor(ring.length / 8)];
    return what === 'diameter' ? { from: [2 * centre[0] - rim[0], 2 * centre[1] - rim[1]], to: rim, sign: '⌀' } : { from: centre, to: rim, sign: 'R ' };
  }
  if (head === 'slot' && points[`${name}.a1`] && points[`${name}.b1`]) return { from: points[`${name}.a1`], to: points[`${name}.b1`], sign: '', flat: true };
  if (head === 'polygon' && run('r')) return { from: run('r')[0], to: run('r').at(-1), sign: 'R ' };
  const at = middle(run('') || Object.entries(samples).find(([key]) => key.startsWith(`${name}.`))?.[1]);
  return at ? { from: at, to: at, sign: what === 'radius' ? 'R ' : '' } : null;
}

/** [{ key (its pill), from, to (u, v), label, flat (a length that stands off what it measures) }] of a solved sketch. */
export function sketchSizeLines(module, solved, parameters = [], display) {
  const b = numberedBindings(module.bindings, parameters), points = solved?.points || {}, samples = solved?.samples || {};
  const marks = new Map(dimensionMarks(stringsIn(b.entities), listItems(b.dimensions), points, parameters, display, listItems(b.angles)).map(mark => [mark.item, mark]));
  const out = [];
  for (const row of sketchPillRows(module)) {
    const mark = marks.get(row.item);
    if (mark) { out.push({ key: row.key, from: mark.ends?.[0] || mark.at, to: mark.ends?.[1] || mark.at, label: dressed(mark.text, mark.note), flat: Boolean(mark.ends) }); continue; }
    const words = row.label.split(' ');      // `rectangle r width`
    if (words[0] === 'dim' || words.length !== 3) continue;
    const place = shapePlace(words[0], words[1], words[2], row.words || [], points, samples);
    if (!place) continue;
    out.push({ key: row.key, from: place.from, to: place.to, flat: place.flat === true, label: `${place.sign}${dimensionLabel(row.text, parameters, display)}` });
  }
  return out;
}

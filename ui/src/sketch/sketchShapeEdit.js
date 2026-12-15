// What a right-click on a shape changes as a whole: the words of a text (sketchText.js), the number of sides of a polygon (audit SK-016).
import { appendItems, edgesOf, evalCount, isConstruction, pointAt, readSketch, removeSelected, writeItem } from './sketchModel.js';
import { withPrefix } from '../expressionHints.js';
import { sizeBody, sizeName } from './sizeName.js';
import { editText, textOf } from './sketchText.js';
import { editEquation, equationOf } from './sketchEquation.js';

const wordsOf = item => String(item?.text || '').trim().split(/\s+/);
const isPolygon = item => item?.t === 'raw' && wordsOf(item)[0] === 'polygon';
const sidesAt = words => (words[2] === 'edge' ? 5 : 3);      // polygon G edge P Q N, polygon G C N R

// The polygon an edge belongs to: one statement ({ item }), or lines drawn round a construction circle ({ ring, corners, lines }: each corner on it); null when none.
export function polygonOf(model, name) {
  const edge = edgesOf(model).find(row => row.name === name), item = model.items.find(row => isPolygon(row) && (wordsOf(row)[1] === edge?.made || String(name).startsWith(`${wordsOf(row)[1]}.`)));
  if (item) return { item };
  const on = new Map();
  for (const row of model.items) if (row.t === 'online' || row.t === 'oncurve') on.set(row.a, [...(on.get(row.a) || []), row.b]);
  const lines = edgesOf(model).filter(row => row.t === 'line' && !row.made && !isConstruction(model, row.name));
  const rings = edgesOf(model).filter(row => row.t === 'circle' && isConstruction(model, row.name) && (row.name === name || on.get(edge?.a)?.includes(row.name)));
  for (const ring of rings) {
    const sides = lines.filter(line => [line.a, line.b].every(end => on.get(end)?.includes(ring.name)));
    if (sides.length < 3 || edge?.t === 'line' && !sides.includes(edge)) continue;
    const run = [sides[0]];
    while (run.length < sides.length) { const next = sides.find(line => line.a === run.at(-1).b && !run.includes(line)); if (!next) break; run.push(next); }
    const first = new Set(run.map(line => line.name)), alike = model.items.some(row => row.t === 'equal' && row.refs?.every(ref => first.has(ref)));
    if (run.length === sides.length && run.at(-1).b === run[0].a && alike) return { ring, lines: run, corners: run.map(line => line.a) };
  }
  return null;
}

// How many sides, as it is typed: 6, or the parameter or size the count follows.
export function sidesOf(model, found) {
  if (!found.item) return String(found.lines.length);
  const word = wordsOf(found.item)[sidesAt(wordsOf(found.item))];
  return /^%\d+$/.test(word) ? sizeName(model.counts?.[Number(word.slice(1))]) || sizeBody(model.counts?.[Number(word.slice(1))]) : word;
}

// The polygon with another number of sides. Its centre, its size and its first corner stay. { model } or { error }.
export function setSides(model, name, text, parameters = []) {
  const found = polygonOf(model, name), typed = withPrefix(String(text ?? '').trim(), parameters), count = evalCount(typed, parameters);
  if (!found) return { error: 'That polygon is not in the sketch any more.' };
  if (!(count >= 3 && count <= 64)) return { error: 'A polygon has 3 to 64 sides: type a whole number, or a parameter that holds one.' };
  const plain = /^\d+$/.test(typed);
  let m = model, word = typed;
  if (!plain) {
    const at = (m.counts || []).findIndex(row => sizeBody(row) === typed || sizeName(row) === typed);
    if (at < 0) m = { ...m, counts: [...(m.counts || []), typed] };
    word = `%${at < 0 ? m.counts.length - 1 : at}`;
  }
  if (found.item) {
    const words = wordsOf(found.item), now = words.map((old, at) => (at === sidesAt(words) ? word : old)).join(' ');
    return { model: { ...m, items: m.items.map(row => (row === found.item ? readSketch([now]).items[0] : row)) } };
  }
  return plain ? resided(m, found, count) : asStatement(m, found, word);
}

// Drawn as lines: sides are taken away or added at the end of the run, so the first ones keep their names and what is said of them.
function resided(model, { ring, lines, corners }, count) {
  const old = lines.length;
  if (count === old) return { model };
  const centre = pointAt(model, ring.c), first = pointAt(model, corners[0]), second = pointAt(model, corners[1]);
  const from = Math.atan2(first.v - centre.v, first.u - centre.u), r = Math.hypot(first.u - centre.u, first.v - centre.v);
  const turn = Math.sign((first.u - centre.u) * (second.v - centre.v) - (first.v - centre.v) * (second.u - centre.u)) || 1;
  const spot = i => [centre.u + r * Math.cos(from + turn * 2 * Math.PI * i / count), centre.v + r * Math.sin(from + turn * 2 * Math.PI * i / count)];
  const kept = Math.min(old, count), gone = lines.slice(kept - 1).map(line => `e:${line.name}`), lost = corners.slice(kept).map(corner => `p:${corner}`);
  let m = removeSelected(model, new Set([...gone, ...lost]));
  m = { ...m, items: m.items.map(row => { const at = row.t === 'point' ? corners.indexOf(row.name) : -1; return at < 0 ? row : { ...row, u: spot(at)[0], v: spot(at)[1] }; }) };
  const taken = new Set(m.items.flatMap(row => [row.name, row.t === 'raw' ? wordsOf(row)[1] : null]).filter(Boolean)), fresh = letter => { let n = 1; while (taken.has(`${letter}${n}`)) n += 1; taken.add(`${letter}${n}`); return `${letter}${n}`; };
  const ends = corners.slice(0, kept), rows = [];
  for (let i = 0; i < kept; i += 1) if (!m.items.some(row => row.t === 'point' && row.name === ends[i])) rows.push(...cornerRows(ends[i], spot(i), ring.name));      // its last line took it away
  for (let i = kept; i < count; i += 1) { ends.push(fresh('p')); rows.push(...cornerRows(ends[i], spot(i), ring.name)); }
  const sides = lines.slice(0, kept - 1).map(line => line.name);
  const add = [];
  for (let i = kept - 1; i < count; i += 1) { const line = i === kept - 1 && !m.items.some(row => row.name === lines[i].name) ? lines[i].name : fresh('l'); taken.add(line); add.push(`line ${line} ${ends[i]} ${ends[(i + 1) % count]}`); sides.push(line); }
  const equal = new Set(m.items.filter(row => row.t === 'equal').flatMap(row => row.refs));
  const held = sides.slice(1).filter(line => !equal.has(line) || add.some(text => text.split(' ')[1] === line)).map(line => `equal ${sides[0]} ${line}`);
  return { model: appendItems(m, readSketch([...rows, ...add, ...held]).items) };
}
const cornerRows = (name, [u, v], ring) => [`point ${name} ${u} ${v}`, `online ${name} ${ring}`];

// A count that follows a parameter needs the polygon as one statement. What was said of its lines and corners goes; its size stays.
function asStatement(model, { ring, lines, corners }, word) {
  const centre = pointAt(model, ring.c), first = pointAt(model, corners[0]), own = new Set([ring.name, ...lines.map(line => line.name), ...corners]);
  const size = model.items.find(row => row.t === 'dim' && row.edge === ring.name && (row.kind === 'radius' || row.kind === 'diameter'));
  const said = model.items.some(row => row !== size && !own.has(row.name) && row.t !== 'online' && row.t !== 'oncurve' && row.t !== 'equal' && row.t !== 'construction' && writeItem(row).split(/\s+/).slice(1).some(ref => own.has(ref)));
  if (said) return { error: 'Sizes or relations hold the sides of this polygon. Take them out first, or type a plain number of sides.' };
  const radius = size ? `${size.value}${size.kind === 'diameter' ? '*0.5' : ''}` : `${Number((Math.hypot(first.u - centre.u, first.v - centre.v) * 1000).toFixed(6))}mm`;
  const name = `G${1 + model.items.filter(row => isPolygon(row)).length}`, turn = Number((Math.atan2(first.v - centre.v, first.u - centre.u) * 180 / Math.PI).toFixed(6));
  const put = appendItems(model, readSketch([`polygon ${name} ${ring.c} ${word} ${radius} inscribed ${turn}`]).items);      // first in, so its size is still used when the circle goes
  return { model: removeSelected(put, new Set([`e:${ring.name}`, ...lines.map(line => `e:${line.name}`), ...corners.map(corner => `p:${corner}`)])) };
}

// The menu's word for it, or null; and the box.
export const shapeEdit = (model, name) => (textOf(model, name) ? 'Edit text' : equationOf(model, name) ? 'Edit equation' : polygonOf(model, name) ? 'Change the sides' : null);
export function editShape(model, name, parameters = []) {
  if (textOf(model, name)) return editText(model, name, parameters);
  if (equationOf(model, name)) return editEquation(model, name);
  const found = polygonOf(model, name);
  if (!found) return { error: 'That shape is not in the sketch any more.' };
  return { title: 'Polygon', ask: [{ key: 'sides', label: 'Sides', value: sidesOf(model, found) }], finish(current, answers) { const out = setSides(current, name, answers.sides, parameters); return out.error ? out : out.model; } };
}

// A move or a step given as three lengths (Move's dx, dy, dz; a pattern's step; Place's shift) read as a Direction and a Distance (tool guide audit
// batch F, TG-108, 109, 219, 225, 231, 2026-12-09). The Direction is +X ... -Z, or along an edge clicked in the 3D view; the Distance is one length,
// and an arrow in the view drags it. The file still holds the three lengths: choosing a direction or a distance writes them. Pure.
import { lengthMetres, lengthText } from './moduleCommands.js';

const AXES = [['+x', [1, 0, 0]], ['-x', [-1, 0, 0]], ['+y', [0, 1, 0]], ['-y', [0, -1, 0]], ['+z', [0, 0, 1]], ['-z', [0, 0, -1]]];
const AXIS_LABEL = { '+x': '+X', '-x': '−X', '+y': '+Y', '-y': '−Y', '+z': '+Z', '-z': '−Z' };
const near = (a, b) => a.every((value, index) => Math.abs(value - b[index]) < 1e-9);

// What the three fields say: { metres: [x, y, z] or null (one is an expression), distance (metres), unit (the way, or null for zero), key }.
// key: an axis ('+x' ...), 'vector' (another way, from an edge clicked or typed numbers), 'none' (all zero) or 'custom' (an expression).
export function readTriple(fields, values = {}, defaults = {}, units = 'mm') {
  const metres = fields.map(name => {
    const text = String(values[name] ?? '').trim();
    return lengthMetres(text === '' ? String(defaults[name] ?? '0 m') : text, [], units);
  });
  if (metres.some(value => value === null || !Number.isFinite(value))) return { metres: null, distance: null, unit: null, key: 'custom' };
  const distance = Math.hypot(...metres);
  if (!(distance > 1e-12)) return { metres, distance: 0, unit: null, key: 'none' };
  const unit = metres.map(value => value / distance);
  return { metres, distance, unit, key: AXES.find(([, axis]) => near(axis, unit))?.[0] || 'vector' };
}

// The choices of the Direction list for the current reading: the six axes, the way set now when it is none of them, an edge to click, Custom.
export function tripleChoices(reading) {
  const choices = AXES.map(([key]) => ({ key, label: AXIS_LABEL[key] }));
  if (reading?.key === 'vector') choices.push({ key: 'vector', label: `Along ${reading.unit.map(value => Number(value.toFixed(3))).join(', ')}` });
  choices.push({ key: 'edge', label: 'Along an edge (click it)…' }, { key: 'custom', label: 'Custom (three lengths)' });
  return choices;
}
// The key the list shows: 'none' (nothing set yet) reads as +X, the way a distance typed then goes.
export const shownKey = reading => (reading.key === 'none' ? '+x' : reading.key);

// The three field texts for a way (unit vector) and a distance in metres, in the document's unit.
export function tripleValues(fields, unit, distance, { units = 'mm', decimals = 2 } = {}) {
  const size = Math.hypot(...(unit || []));
  if (!(size > 0) || !Number.isFinite(distance)) return {};
  return Object.fromEntries(fields.map((name, index) => [name, lengthText(Math.abs(unit[index] / size * distance) < 1e-12 ? 0 : unit[index] / size * distance, units, decimals)]));
}
export const axisUnit = key => AXES.find(([name]) => name === key)?.[1] || null;
// A choice from the list: an axis keeps the distance and turns the way; 'edge' and 'custom' change nothing here (the panel asks for the click, or
// shows the three lengths).
export function chooseDirection(fields, reading, key, display) {
  const unit = axisUnit(key);
  return unit ? tripleValues(fields, unit, reading.distance || 0, display) : {};
}
// A distance typed or dragged (metres, never below zero) along the way set now (+X when none is).
export const setDistance = (fields, reading, metres, display) => tripleValues(fields, reading.unit || [1, 0, 0], Math.max(0, metres), display);
// A straight edge clicked (its tangent, model axes): the way along it, the distance kept.
export const alongEdge = (fields, reading, tangent, display) => tripleValues(fields, tangent, reading.distance || 0, display);
// The arrow clicked (not dragged): the other way.
export const reversed = (fields, reading, display) => (reading.unit ? tripleValues(fields, reading.unit.map(value => -value), reading.distance, display) : {});

// The body the arrow starts on: `solid`, or the first of `solids` ("[a.solid, b.solid]" -> "a").
export function arrowBody(values = {}) {
  const text = String(values.solid ?? '').trim() || String(values.solids ?? '').replace(/^\s*\[/, '').split(',')[0].trim();
  return /^([A-Za-z_]\w*)\./.exec(text)?.[1] || null;
}

// Directions given as three plain numbers (Pipes > Tee's header and branch, TG-037, 2026-12-09): only the way counts, so there is no Distance and
// no arrow to drag. The list is the same (+X ... -Z, the way set now, a click, Custom); the click is on an edge (the way along it) or a face (the
// way out of it: a pipe's end face for the header, its side for a branch going out of it). The fields are written as a unit vector.
const roundWay = value => (Math.abs(value) < 1e-9 ? 0 : Number(value.toFixed(6)));
export function readWay(fields, values = {}, defaults = {}) {
  const parts = fields.map(name => { const text = String(values[name] ?? '').trim(); return Number(text === '' ? defaults[name] ?? 0 : text); });
  if (parts.some(value => !Number.isFinite(value))) return { metres: null, distance: null, unit: null, key: 'custom' };
  const size = Math.hypot(...parts);
  if (!(size > 1e-12)) return { metres: parts, distance: 0, unit: null, key: 'none' };
  const unit = parts.map(value => value / size);
  return { metres: parts, distance: size, unit, key: AXES.find(([, axis]) => near(axis, unit))?.[0] || 'vector' };
}
export function wayValues(fields, unit) {
  const size = Math.hypot(...(unit || []));
  if (!(size > 0)) return {};
  return Object.fromEntries(fields.map((name, index) => [name, String(roundWay(unit[index] / size))]));
}
// The choices for a way only: as tripleChoices, with the click on an edge or a face.
export const wayChoices = reading => tripleChoices(reading).map(choice => (choice.key === 'edge' ? { key: 'edge', label: 'Along an edge or out of a face (click it)…' } : choice.key === 'custom' ? { key: 'custom', label: 'Custom (three numbers)' } : choice));

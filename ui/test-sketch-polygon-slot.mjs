import assert from 'node:assert/strict';
import { addPolygon, addSlot, emptySketch, isConstruction, polygonCorners, readSketch, slotOutline, writeSketch } from './src/sketch/sketchModel.js';

// Polygon and Slot tools (hand build item 24): plain shapes the editor can dimension, written so they read back the same
const hex = addPolygon(emptySketch(), [0, 0], [0.01, 0], 6);
const kinds = t => hex.items.filter(item => item.t === t);
assert.equal(kinds('line').length, 6, 'six sides');
assert.equal(kinds('point').length, 7, 'six corners and the centre');
assert.equal(kinds('online').length, 6, 'every corner on the construction circle');
assert.equal(kinds('equal').length, 5, 'all sides equal');
const ring = kinds('circle')[0];
assert.ok(isConstruction(hex, ring.name) && Math.abs(ring.r - 0.01) < 1e-12);
assert.deepEqual(writeSketch(readSketch(writeSketch(hex))), writeSketch(hex));
const corners = polygonCorners([0, 0], [0.01, 0], 6);
assert.ok(Math.abs(corners[1][1] - corners[2][1]) < 1e-12, 'a hexagon with a corner at 0 degrees has level top and bottom sides (across flats is a vertical distance)');
assert.equal(addPolygon(emptySketch(), [0, 0], [0, 0], 6).items.length, 0, 'no size: nothing drawn');
const onOrigin = addPolygon(emptySketch(), [0, 0], [0.01, 0], 4, 'O');
assert.equal(onOrigin.items.find(item => item.t === 'circle').c, 'O', 'a centre click on the origin ties the polygon to it');

const slot = addSlot(emptySketch(), [0, 0], [0.04, 0], 0.005);
assert.equal(slot.items.filter(item => item.t === 'line').length, 3, 'two sides and the construction centre line between the end centres');
assert.equal(slot.items.filter(item => item.t === 'line' && isConstruction(slot, item.name)).length, 1);
assert.equal(slot.items.filter(item => item.t === 'arc').length, 2);
assert.equal(slot.items.filter(item => item.t === 'tangent').length, 4);
assert.equal(slot.items.filter(item => item.t === 'equal').length, 1);
const arc = slot.items.find(item => item.t === 'arc' && slot.items.find(p => p.name === item.c && p.u === 0));
const start = slot.items.find(p => p.name === arc.a), finish = slot.items.find(p => p.name === arc.b);
assert.ok(start.v > 0 && finish.v < 0, 'the end arc at the first centre runs counter-clockwise round the outside, as the slot statement draws it');
assert.deepEqual(writeSketch(readSketch(writeSketch(slot))), writeSketch(slot));
const outline = slotOutline([0, 0], [0.04, 0], 0.005);
assert.ok(outline.every(([u, v]) => u >= -0.005 - 1e-12 && u <= 0.045 + 1e-12 && Math.abs(v) <= 0.005 + 1e-12), 'the preview stays inside the slot');
console.log('sketch polygon and slot: ok');

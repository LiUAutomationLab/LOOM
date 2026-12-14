import assert from 'node:assert/strict';
import { edgeSide, stabilityDrawing, stabilityRows, stabilityVerdict } from './src/inspectReport.js';

const base = {
  supported: true, inside: true, by_mass: true, mass_kg: 47.74, centre_of_mass_m: [0.7846, 0.4456, 0.7466], height_of_centre_m: 0.7466, margin_m: 0.4056, tip_angle_deg: 28.51,
  contact_points: 292, footprint: [[0.04, 0.04], [1.56, 0.04], [1.56, 0.86], [0.04, 0.86]], critical_edge: [[1.56, 0.86], [0.04, 0.86]],
};
assert.equal(edgeSide(base), '+Y side');                                           // the top edge of the footprint, away from its middle
assert.equal(edgeSide({ ...base, critical_edge: [[0.04, 0.86], [0.04, 0.04]] }), '-X side');
assert.equal(edgeSide({ ...base, critical_edge: [[1.56, 0.04], [1.56, 0.86]] }), '+X side');
assert.equal(edgeSide({}), '');
const stands = stabilityVerdict(base, 'mm', 1);
assert.match(stands, /^It stands\./);
assert.match(stands, /about 29° of tilt over the \+Y side/);
assert.match(stands, /746\.6 mm above the ground/);
assert.match(stands, /405\.6 mm inside/);
assert.match(stabilityVerdict({ ...base, inside: false, margin_m: -0.2 }, 'mm', 0), /It falls over: the centre of mass is 200 mm outside the footprint, past the \+Y side\./);
assert.match(stabilityVerdict({ supported: false, reason: 'Touches at a line.' }), /^Touches at a line\.$/);
assert.equal(stabilityVerdict(null), '');
const rows = Object.fromEntries(stabilityRows(base, 'mm', 1));
assert.equal(rows['Mass'], '47.74 kg');
assert.equal(rows['Tips at'], '28.5°');
assert.match(rows['Footprint'], /4 points · 292 touching/);
assert.equal(Object.fromEntries(stabilityRows({ ...base, by_mass: false }))['Mass'], 'no materials assigned');
assert.equal(Object.fromEntries(stabilityRows({ ...base, inside: false }))['Tips at'], 'already tipping');
assert.deepEqual(stabilityRows({ supported: false, mass_kg: 1, by_mass: true, centre_of_mass_m: [0, 0, 1] }).map(r => r[0]), ['Mass', 'Centre of mass']);

// the drawing: everything inside the box, +Y up, centre of mass inside the footprint outline
const d = stabilityDrawing(base, 240, 22);
for (const [x, y] of [...d.polygon, d.centre]) assert.ok(x >= 22 - 0.01 && x <= 218.01 && y >= 22 - 0.01 && y <= 218.01, `${x},${y} outside the box`);
const top = d.polygon[2], bottom = d.polygon[0];
assert.ok(top[1] < bottom[1], '+Y is up on screen: larger y means smaller screen y');
assert.ok(d.centre[0] > bottom[0] && d.centre[0] < d.polygon[1][0] && d.centre[1] < bottom[1] && d.centre[1] > top[1]);
assert.equal(d.critical.length, 2);
assert.equal(stabilityDrawing({}), null);
const outside = stabilityDrawing({ ...base, centre_of_mass_m: [3, 0.4, 1], inside: false });
assert.ok(outside.centre[0] <= 218.01, 'a centre of mass beyond the footprint is still drawn inside the box');
console.log('stability report ok');

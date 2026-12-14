// F-h: the extrude arrow stops on the real faces of the bodies, not only on the model's box.
import assert from 'node:assert/strict';
import test from 'node:test';
import { axisFaceStops, snapAxisDistance } from './src/featureGuide.js';

test('an extrude arrow stops on the real faces of the bodies, not only the model box', () => {
  // a 20 x 20 mm plate, 8 mm thick, standing 30 mm up the z axis: its underside at 30 mm and its top at 38 mm
  const plate = [];
  const quad = z => { for (const [x, y] of [[0, 0], [0.02, 0], [0.02, 0.02], [0, 0], [0.02, 0.02], [0, 0.02]]) plate.push(x, y, z); };
  quad(0.03); quad(0.038);
  const stops = axisFaceStops([plate], [0.01, 0.01, 0], [0, 0, 1]);
  assert.deepEqual(stops.map(stop => Number(stop.toFixed(4))), [0.03, 0.038]);
  const box = { low: [0, 0, 0], high: [0.02, 0.02, 0.1] };   // the box top is at 100 mm: far from both faces
  const origin = [0.01, 0.01, 0], axis = [0, 0, 1];
  assert.equal(snapAxisDistance(origin, axis, 0.0375, box, 0.002, false, stops), 0.038);
  assert.equal(snapAxisDistance(origin, axis, 0.0375, box, 0.002, true, stops), 0.0375, 'Alt frees it');
  assert.equal(snapAxisDistance(origin, axis, 0.05, box, 0.002, false, stops), 0.05, 'nowhere near a face');
  assert.equal(snapAxisDistance(origin, axis, 0.0995, box, 0.002, false, stops), 0.1, 'the box still works');
  assert.equal(snapAxisDistance(origin, axis, 0.0375, null, 0.002, false, stops), 0.038, 'faces work with no box too');
  assert.deepEqual(axisFaceStops([[0, 0, 0.01, 0.01, 0, 0.02]], [0, 0, 0], [0, 0, 1]), [], 'two vertices are an edge, not a face');
});

test('a tilted face is no stop: only faces square to the arrow line up', () => {
  const slope = [0, 0, 0.01, 0.02, 0, 0.02, 0.02, 0.02, 0.03];   // three vertices, three levels
  assert.deepEqual(axisFaceStops([slope], [0, 0, 0], [0, 0, 1]), []);
});

test('the rings of latitude on a ball are no face: only flat triangles stop the arrow (found in a browser on the Bearing)', () => {
  // two triangles of a strip between two rings: corners on two levels each, three vertices share a level but no triangle lies flat
  const strip = [0, 0, 0.01, 0.01, 0, 0.01, 0.005, 0.01, 0.02,   0.01, 0, 0.01, 0.015, 0.01, 0.02, 0.005, 0.01, 0.02,   0.02, 0, 0.01, 0.025, 0.01, 0.02, 0.015, 0.01, 0.02];
  assert.deepEqual(axisFaceStops([strip], [0, 0, 0], [0, 0, 1]), []);
  const flat = [0, 0, 0.01, 0.01, 0, 0.01, 0.005, 0.01, 0.01];
  assert.deepEqual(axisFaceStops([flat], [0, 0, 0], [0, 0, 1]).map(stop => Number(stop.toFixed(4))), [0.01]);
});

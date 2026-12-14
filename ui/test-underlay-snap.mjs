import assert from 'node:assert/strict';
import { outlineCorners, pathSegments, underlaySnap } from './src/sketch/sketchUnderlay.js';

// hand build item 37: clicks snap to the corners and edges of the body seen through the sketch plane
const square = 'M0 0L0.1 0M0.1 0L0.1 0.1M0.1 0.1L0 0.1M0 0.1L0 0';
const ring = Array.from({ length: 48 }, (_, i) => { const a = i / 48 * 2 * Math.PI, b = (i + 1) / 48 * 2 * Math.PI; return `M${0.3 + 0.05 * Math.cos(a)} ${0.05 * Math.sin(a)}L${0.3 + 0.05 * Math.cos(b)} ${0.05 * Math.sin(b)}`; }).join('');
const segments = pathSegments(square, ring);
assert.equal(segments.length, 4 + 48);
const corners = outlineCorners(segments);
assert.equal(corners.length, 4, 'the square has four corners; the faceted circle none');
const toScreen = ([u, v]) => [100 + u * 1000, 500 - v * 1000];        // 1 px per mm
assert.deepEqual(underlaySnap(corners, segments, 195, 395, toScreen), { at: [0.1, 0.1], kind: 'corner' }, 'a corner within 12 px');
const edge = underlaySnap(corners, segments, 150, 497, toScreen);
assert.equal(edge.kind, 'edge'); assert.ok(Math.abs(edge.at[1]) < 1e-12 && Math.abs(edge.at[0] - 0.05) < 1e-12, 'onto the bottom edge');
assert.equal(underlaySnap(corners, segments, 150, 450, toScreen), null, 'nothing near: no snap');
console.log('underlay snap: ok');

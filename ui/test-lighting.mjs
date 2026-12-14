import assert from 'node:assert/strict';
import { DEFAULTS, LIMITS, PRESETS, lightAction, presetSettings, resolveLighting } from './src/lighting.js';

// a preset sets every light setting, so choosing it always gives the same light
for (const name of Object.keys(PRESETS)) {
  const s = presetSettings(name);
  assert.deepEqual(Object.keys(s).sort(), Object.keys(DEFAULTS).sort(), name);
  assert.equal(s['lighting.preset'], name);
}
assert.equal(presetSettings('nonsense'), null);
assert.deepEqual(lightAction({}, 'reset'), presetSettings('studio'));
assert.deepEqual(lightAction({}, 'preset:night'), presetSettings('night'));

// manual adjustments: clamp, wrap, snap, and become "custom"
assert.deepEqual(lightAction({ 'lighting.azimuth': 350 }, 'az:+30'), { 'lighting.preset': 'custom', 'lighting.azimuth': 20 });   // wraps past 360
assert.deepEqual(lightAction({ 'lighting.azimuth': 10 }, 'az:-30'), { 'lighting.preset': 'custom', 'lighting.azimuth': 340 });   // and below 0
assert.equal(lightAction({ 'lighting.azimuth': 37 }, 'az:+0')['lighting.azimuth'], 35, 'azimuth snaps to 5 degrees');
assert.equal(lightAction({ 'lighting.elevation': 80 }, 'el:+30')['lighting.elevation'], LIMITS.elevation[1]);
assert.equal(lightAction({ 'lighting.elevation': 10 }, 'el:-30')['lighting.elevation'], LIMITS.elevation[0]);
assert.equal(lightAction({ 'lighting.key': 2.9 }, 'key:+0.3')['lighting.key'], 3);
assert.equal(lightAction({ 'lighting.key': 0.1 }, 'key:-0.3')['lighting.key'], 0);
assert.equal(lightAction({ 'lighting.ambient': 1.1 }, 'ambient:+0.3')['lighting.ambient'], 1.4);
assert.equal(lightAction({}, 'az:abc'), null);
assert.equal(lightAction({}, 'spin:10'), null);
assert.equal(lightAction({}, 'az'), null);

// what the renderer gets: unit direction, colours from the tint, safe against bad values
const r = resolveLighting({ 'lighting.azimuth': 0, 'lighting.elevation': 45 });
assert.ok(Math.abs(Math.hypot(...r.direction) - 1) < 1e-9);
assert.ok(Math.abs(r.direction[0] - Math.SQRT1_2) < 1e-9 && r.direction[1] === 0);
const top = resolveLighting({ 'lighting.elevation': 85 });
assert.ok(top.direction[2] > 0.99);
const bad = resolveLighting({ 'lighting.key': 99, 'lighting.ambient': -5, 'lighting.tint': 'purple', 'lighting.elevation': 500 });
assert.deepEqual([bad.key, bad.ambient], [3, 0]);
assert.equal(bad.keyColour, 0xffffff);
assert.ok(bad.direction.every(Number.isFinite));
assert.notEqual(resolveLighting({ 'lighting.tint': 'night' }).sky, resolveLighting({ 'lighting.tint': 'warm' }).sky);
console.log('lighting ok');

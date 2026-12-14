// The photo-real render mode's choices (ui/src/renderStudio.js, SC216): sizes, materials to physical looks, the sample jitter. Run: node test-render-studio.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { cameraAngles, cameraPosition, jitterOf, lookSpec, materialCategory, physicalLook, renderSize } from './src/renderStudio.js';

test('the picture size: presets, custom, the view, kept within what the GPU draws', () => {
  assert.deepEqual(renderSize({ size: '3840x2160' }), [3840, 2160]);
  assert.deepEqual(renderSize({ size: 'custom', width: 1000, height: 500 }), [1000, 500]);
  assert.deepEqual(renderSize({ size: 'view' }, [1600, 900]), [1600, 900]);
  assert.deepEqual(renderSize({ size: 'custom', width: 20000, height: 10000 }, undefined, 8192), [8192, 4096]);
});

test('a body is drawn by what it is made of: the library category first, words in the name next', () => {
  assert.equal(materialCategory('Steel A36', { 'Steel A36': 'metal' }), 'metal');
  assert.equal(materialCategory('Aluminium 6061'), 'metal');
  assert.equal(materialCategory('PLA'), 'polymer');
  assert.equal(materialCategory('Oak'), 'natural');
  assert.equal(materialCategory('Float glass'), 'glass');
  assert.equal(materialCategory(''), 'default');
  assert.equal(physicalLook({ category: 'metal' }).metalness, 1);
  assert.ok(physicalLook({ category: 'polymer' }).clearcoat > 0);
  assert.ok(physicalLook({ category: 'default', opacity: 0.4, closed: true }).transmission > 0.5);   // a see-through body is glass
});

test('each sample sits at a different place inside its pixel; the first at the centre', () => {
  assert.deepEqual(jitterOf(0), [0, 0]);
  const seen = new Set(Array.from({ length: 64 }, (_, i) => jitterOf(i).map(value => value.toFixed(4)).join()));
  assert.equal(seen.size, 64);
  assert.ok(Array.from({ length: 64 }, (_, i) => jitterOf(i)).every(([x, y]) => Math.abs(x) <= 0.5 && Math.abs(y) <= 0.5));
});

test('slide looks: X-ray is faint glass with bright edges, Highlight lights the chosen bodies and fades the rest, Flat takes the tone', () => {
  assert.equal(lookSpec('realistic'), null);
  const xray = lookSpec('xray');
  assert.ok(xray.transparent && xray.opacity < 0.3 && xray.edge.opacity > xray.opacity && !xray.castShadow);
  const lit = lookSpec('highlight', 'teal', true), faded = lookSpec('highlight', 'teal', false);
  assert.equal(lit.opacity, 1); assert.ok(lit.emissiveIntensity > 0);
  assert.ok(faded.transparent && faded.opacity < 0.2 && !faded.castShadow);
  assert.equal(lookSpec('flat', 'steel').color, 0x8a99a6);
  assert.equal(lookSpec('flat', 'model').color, null);   // the body's own colour
  assert.equal(lookSpec('flat', 'no such tone').color, lookSpec('flat', 'teal').color);
});

test('typed camera angles go round trip: azimuth from +Z toward +X, elevation toward +Y, distance kept', () => {
  const target = new THREE.Vector3(1, 2, 3);
  for (const [azimuth, elevation] of [[0, 0], [35, 25], [-60, 15], [180, -30], [90, 80]]) {
    const position = cameraPosition(target, 5, azimuth, elevation), back = cameraAngles(position, target);
    assert.ok(Math.abs(back.distance - 5) < 1e-9);
    assert.ok(Math.abs(((back.azimuth - azimuth + 540) % 360) - 180) < 0.11, `azimuth ${azimuth}`);
    assert.ok(Math.abs(back.elevation - elevation) < 0.11, `elevation ${elevation}`);
  }
  const front = cameraPosition(new THREE.Vector3(), 1, 0, 0);
  assert.ok(Math.abs(front.z - 1) < 1e-9 && Math.abs(front.x) < 1e-9);
  assert.ok(cameraPosition(new THREE.Vector3(), 1, 0, 95).y < 1);   // straight up is clamped, so the view never flips
});

test('a finish sets the look whatever the material, and wood, marble and granite materials get their textures', async () => {
  const { FINISH_LOOKS, finishOf, physicalLook, applyPattern } = await import('./src/renderStudio.js');
  assert.equal(finishOf({ finish: 'chrome', material: 'ABS Plastic' }), 'chrome');
  assert.equal(finishOf({ material: 'Oak' }), 'wood');
  assert.equal(finishOf({ material: 'Carrara marble' }), 'marble');
  assert.equal(finishOf({ material: 'Steel' }), '');
  assert.equal(finishOf({ finish: 'nonsense', material: 'Steel' }), '');
  const chrome = physicalLook({ category: 'polymer', finish: 'chrome' });
  assert.equal(chrome.metalness, 1);
  assert.ok(chrome.roughness < 0.1);
  assert.equal(physicalLook({ category: 'metal', finish: 'gloss paint' }).clearcoat, 1);
  assert.equal(physicalLook({ category: 'metal', finish: 'brushed metal' }).anisotropy, 0.8);
  assert.equal(physicalLook({ category: 'natural', finish: 'wood' }).pattern, undefined);       // the pattern is a shader, not a material key
  for (const name of Object.keys(FINISH_LOOKS)) assert.ok(physicalLook({ finish: name }).roughness >= 0, name);
  const material = { userData: {} };
  applyPattern(material, 'wood');
  const shader = { vertexShader: '#include <common>\n#include <begin_vertex>', fragmentShader: '#include <common>\n#include <color_fragment>' };
  material.onBeforeCompile(shader);
  assert.match(shader.vertexShader, /vPatternPos = position/);
  assert.match(shader.fragmentShader, /mtFbm/);
  assert.equal(material.customProgramCacheKey(), 'mt-pattern-wood');
});

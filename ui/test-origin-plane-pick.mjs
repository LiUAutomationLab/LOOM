// Audit SK-044 (2026-12-08): New sketch says "click ... a lit-up plane", and the origin's three tiles must show then. They are shown and lit
// while choosing (originRig.setChoosing), drawn over a body that holds the origin, and a 3D view that mounts after the request still lights them.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { createOriginRig } from './src/originRig.js';

// the rig draws its letters on canvases: a stand-in canvas is enough here (no browser)
const context = new Proxy({}, { get: (target, key) => (key in target ? target[key] : () => {}), set: (target, key, value) => { target[key] = value; return true; } });
globalThis.document ??= { createElement: () => ({ width: 0, height: 0, getContext: () => context }) };

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('choosing a plane shows the three tiles, lit and over the bodies; done, they go back', () => {
  const rig = createOriginRig(THREE);
  rig.setValues({});      // the planes are off in the preferences (the default)
  const tiles = rig.planes;
  assert.ok(tiles.every(fill => fill.parent.visible === false), 'hidden while nothing asks for a plane');
  rig.setChoosing(true);
  for (const fill of tiles) {
    assert.equal(fill.parent.visible, true);
    assert.ok(fill.material.opacity >= 0.2, 'lit');
    assert.equal(fill.material.depthTest, false, 'drawn over a solid at the origin');
  }
  rig.setHover(tiles[0]);
  assert.ok(tiles[0].material.opacity > tiles[1].material.opacity, 'the one under the pointer is lit more');
  rig.setChoosing(false);
  assert.ok(tiles.every(fill => fill.parent.visible === false && fill.material.depthTest === true));
  rig.dispose();
});

test('a 3D view that mounts after the request reads it', () => {
  assert.match(read('./src/LibraryWorkspace.jsx'), /window\.mtPlaneChoosing = choosingPlane;/);
  assert.match(read('./src/ThreeWireframe.jsx'), /if \(window\.mtPlaneChoosing\) onPlaneChoosing\(\{ detail: \{ active: true \} \}\);/);
});

test('SK-044 live check: while a sketch asks for a plane the tiles are drawn bigger and the view wakes', () => {
  const rig = readFileSync(new URL('./src/originRig.js', import.meta.url), 'utf8');
  assert.match(rig, /CHOOSING_SCALE = 4/);
  assert.match(rig, /choosing \? CHOOSING_SCALE : 1/);
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /rig\.setChoosing\(choosingPlane\); wake\(\);/);
  assert.match(view, /rig\.setWant\(event\.detail\?\.type\); wake\(\);/);
});

test('SK-044 live check: while choosing, a click and the hover on a lit tile take the tile before the body behind it', () => {
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  const click = view.indexOf("if (choosingPlane && current.current.sketchable !== false) { const tile = planeAt(event);");
  assert.ok(click > 0 && click < view.indexOf('if (!bodyClick && entityClick(event))'), 'the tile check comes before face/edge and body picks');
  assert.match(view, /if \(choosingPlane\) \{ const tile = planeAt\(event\); setHoverPlane\(tile\); if \(tile\) return; \}/);
});

test('solids hide the origin, except while something asks for an origin item (the user, 2026-12-23)', () => {
  const rig = createOriginRig(THREE);
  rig.setValues({}); rig.setQuiet(true);
  const marker = rig.group.children.find(item => item.userData.pick === 'Origin.O');
  const arms = []; rig.group.traverse(item => { if (item.material && item !== marker) arms.push(item.material); });
  const hidden = () => arms.every(material => material.depthTest === true);
  assert.ok(hidden(), 'the arms, letters and tiles are tested against the solids');
  assert.equal(marker.visible, true);
  rig.setCovered(true);
  assert.equal(marker.visible, false, 'a solid in front of the origin hides the ring');
  for (const ask of [() => rig.setWant('Point'), () => rig.setWant('Line'), () => rig.setWant('Plane'), () => { rig.setWant(null); rig.setChoosing(true); }]) {
    ask();
    assert.equal(marker.visible, true, 'asked for: the ring shows through');
    assert.equal(rig.group.children[0].children[0].material.depthTest, false, 'asked for: the X axis shows through');
  }
  rig.setChoosing(false);
  assert.ok(hidden()); assert.equal(marker.visible, false);
  rig.setSelected('XY');
  assert.equal(rig.planes[0].material.depthTest, false, 'a selected plane shows through');
  assert.equal(rig.planes[1].material.depthTest, true);
  rig.setSelected(null);
  assert.ok(hidden());
  rig.dispose();
});

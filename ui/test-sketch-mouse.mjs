import assert from 'node:assert/strict';
import test from 'node:test';
import { dragZoomView, sketchMouseAction } from './src/sketch/sketchInput.js';

const press = (button, mods = {}) => ({ button, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false, ...mods });

test('the left button, with or without Shift or Ctrl, stays with the tool', () => {
  for (const preset of ['default', 'solidworks', 'maya', 'blender', 'touchpad']) {
    assert.equal(sketchMouseAction(press(0), preset), 'tool', preset);
    assert.equal(sketchMouseAction(press(0, { shiftKey: true }), preset), 'tool', preset);
    assert.equal(sketchMouseAction(press(0, { ctrlKey: true }), preset), 'tool', preset);
  }
});

test('the MT preset keeps the middle and right buttons as pan', () => {
  assert.equal(sketchMouseAction(press(1), 'default'), 'pan');
  assert.equal(sketchMouseAction(press(2), 'default'), 'pan');
});

test('other presets: orbiting the 3D view pans the flat sketch, zoom drags zoom, nothing does nothing', () => {
  assert.equal(sketchMouseAction(press(1), 'solidworks'), 'pan');                         // middle orbits in 3D
  assert.equal(sketchMouseAction(press(1, { ctrlKey: true }), 'solidworks'), 'pan');      // Ctrl + middle pans
  assert.equal(sketchMouseAction(press(1, { shiftKey: true }), 'solidworks'), 'zoom');    // Shift + middle zooms
  assert.equal(sketchMouseAction(press(2), 'solidworks'), 'none');                        // right: the menu
  assert.equal(sketchMouseAction(press(1, { ctrlKey: true }), 'blender'), 'zoom');
  assert.equal(sketchMouseAction(press(1, { ctrlKey: true }), 'inventor'), 'zoom');
  assert.equal(sketchMouseAction(press(2), 'fusion'), 'pan');                             // right orbits in Fusion
});

test('Alt + left is a view gesture only when the preset or the table says so', () => {
  assert.equal(sketchMouseAction(press(0, { altKey: true }), 'default'), 'tool');          // Alt alone turns the snaps off
  assert.equal(sketchMouseAction(press(0, { altKey: true }), 'solidworks'), 'tool');
  assert.equal(sketchMouseAction(press(0, { altKey: true }), 'maya'), 'pan');
  assert.equal(sketchMouseAction(press(2, { altKey: true }), 'maya'), 'zoom');
  assert.equal(sketchMouseAction(press(0, { altKey: true }), 'default', { 'alt+left': 'zoom' }), 'zoom');
});

test('the gesture table changes the sketch too', () => {
  assert.equal(sketchMouseAction(press(2), 'default', { right: 'none' }), 'none');
  assert.equal(sketchMouseAction(press(2), 'default', { right: 'zoom' }), 'zoom');
  assert.equal(sketchMouseAction(press(1), 'default', { middle: 'zoom' }), 'zoom');      // asked for by hand: it zooms
  assert.equal(sketchMouseAction(press(7), 'default'), 'tool');
});

test('a drag zooms about where it began, up in and down out, within limits', () => {
  const row = { x: 200, y: 300, scale: 1000, ox: 50, oy: 60 };
  const up = dragZoomView(row, 200), same = dragZoomView(row, 300), down = dragZoomView(row, 400);
  assert.ok(up.scale > 1000 && down.scale < 1000);
  assert.deepEqual(same, { scale: 1000, ox: 50, oy: 60 });
  // the sketch point under the press stays under the press
  const world = [(row.x - row.ox) / row.scale, (row.y - row.oy) / row.scale];
  assert.ok(Math.abs(row.x - (up.ox + world[0] * up.scale)) < 1e-6 && Math.abs(row.y - (up.oy + world[1] * up.scale)) < 1e-6);
  assert.equal(dragZoomView({ ...row, scale: 60 }, 3000).scale, 50);                    // clamped at the lower limit
  assert.equal(dragZoomView({ ...row, scale: 1.9e6 }, -9999).scale, 2e6);               // and the upper one
});

import assert from 'node:assert/strict';
import test from 'node:test';
import { CONTROLS, GESTURES, PRESETS, cleanOverrides, controlsCode, effectiveMap, gestureOf, presetAction, plainLeftBoxes, validGestures } from './src/mouseMapping.js';

const press = (button, mods = {}) => ({ button, ctrlKey: false, metaKey: false, shiftKey: false, altKey: false, ...mods });

test('F-e: a plain left drag draws a selection box only where the mapping leaves the left button free', () => {
  assert.equal(plainLeftBoxes('default'), false, 'left orbits: the box needs Shift');
  assert.equal(plainLeftBoxes('touchpad'), false);
  for (const id of ['solidworks', 'fusion', 'blender', 'inventor', 'creo', 'nx', 'tinkercad']) assert.equal(plainLeftBoxes(id), true, id);
  assert.equal(plainLeftBoxes('openscad'), false, 'OpenSCAD orbits with the left button');
  assert.equal(plainLeftBoxes('solidworks', { left: 'orbit' }), false, 'a person who maps left to orbit gets the orbit');
  assert.equal(plainLeftBoxes('default', { left: 'none' }), true);
});

test('the four old presets behave as they did', () => {
  // OrbitControls swapped orbit and pan under Shift and Ctrl: the table says the same
  assert.deepEqual(['left', 'middle', 'right'].map(k => presetAction('default', k)), ['orbit', 'zoom', 'pan']);
  assert.equal(presetAction('default', 'shift+left'), 'pan');
  assert.equal(presetAction('default', 'ctrl+right'), 'orbit');
  assert.equal(presetAction('default', 'shift+middle'), 'zoom');
  assert.deepEqual(['left', 'middle', 'right'].map(k => presetAction('fusion', k)), ['none', 'pan', 'orbit']);
  assert.equal(presetAction('fusion', 'shift+middle'), 'orbit');           // Fusion: Shift + middle orbits
  assert.equal(presetAction('blender', 'shift+middle'), 'pan');
  assert.equal(presetAction('blender', 'ctrl+middle'), 'zoom');
  assert.deepEqual(['left', 'middle', 'right'].map(k => presetAction('touchpad', k)), ['orbit', 'pan', 'pan']);
});

test('the CAD presets', () => {
  const want = {
    solidworks: { middle: 'orbit', 'ctrl+middle': 'pan', 'shift+middle': 'zoom', left: 'none', right: 'none' },
    inventor: { middle: 'pan', 'shift+middle': 'orbit', 'ctrl+middle': 'zoom', left: 'none' },
    creo: { middle: 'orbit', 'ctrl+middle': 'zoom', 'shift+middle': 'pan' },
    nx: { middle: 'orbit', 'shift+middle': 'pan', 'ctrl+middle': 'zoom' },
    maya: { 'alt+left': 'orbit', 'alt+middle': 'pan', 'alt+right': 'zoom', left: 'none', middle: 'none', right: 'none' },
    openscad: { left: 'orbit', right: 'pan', middle: 'zoom', 'shift+right': 'zoom' },
    tinkercad: { right: 'orbit', middle: 'pan', 'shift+right': 'pan', left: 'none' },
  };
  for (const [id, gestures] of Object.entries(want)) for (const [key, action] of Object.entries(gestures)) assert.equal(presetAction(id, key), action, `${id} ${key}`);
  assert.ok(PRESETS.length >= 11 && new Set(PRESETS.map(p => p.id)).size === PRESETS.length);
});

test('every preset answers every gesture', () => {
  for (const preset of PRESETS) for (const key of GESTURES) assert.ok(['orbit', 'pan', 'zoom', 'none'].includes(presetAction(preset.id, key)), `${preset.id} ${key}`);
});

test('the person\'s changes sit on the preset, and a change back to the preset is no change', () => {
  const map = effectiveMap('solidworks', { 'alt+left': 'orbit', middle: 'pan', bogus: 'orbit', right: 'fly' });
  assert.equal(map['alt+left'], 'orbit');
  assert.equal(map.middle, 'pan');
  assert.equal(map.right, 'none');                 // 'fly' is not an action; 'bogus' is not a gesture
  assert.deepEqual(cleanOverrides('solidworks', { middle: 'orbit', 'alt+left': 'orbit', right: 'fly' }), { 'alt+left': 'orbit' });
  assert.equal(validGestures({ left: 'orbit' }), true);
  assert.equal(validGestures({ left: 'fly' }), false);
  assert.equal(validGestures([]), false);
});

test('a press becomes a gesture, and the controls get the code that gives the wanted action', () => {
  assert.equal(gestureOf(press(1)), 'middle');
  assert.equal(gestureOf(press(1, { shiftKey: true })), 'shift+middle');
  assert.equal(gestureOf(press(0, { metaKey: true })), 'ctrl+left');
  assert.equal(gestureOf(press(0, { ctrlKey: true, shiftKey: true })), 'ctrl+left');
  assert.equal(gestureOf(press(2, { altKey: true })), 'alt+right');
  assert.equal(gestureOf(press(7)), null);
  // the controls swap rotate and pan when Shift, Ctrl or Command is down, so a wanted orbit is handed over as pan
  assert.equal(controlsCode('orbit', press(1)), CONTROLS.rotate);
  assert.equal(controlsCode('orbit', press(1, { shiftKey: true })), CONTROLS.pan);
  assert.equal(controlsCode('pan', press(1, { ctrlKey: true })), CONTROLS.rotate);
  assert.equal(controlsCode('pan', press(1, { altKey: true })), CONTROLS.pan);       // Alt does not swap
  assert.equal(controlsCode('zoom', press(1, { shiftKey: true })), CONTROLS.dolly);
  assert.equal(controlsCode('none', press(0)), CONTROLS.none);
});

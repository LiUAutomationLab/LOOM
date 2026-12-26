import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DEFAULTS, LIMITS, PRESETS, lightAction, lightValues, presetSettings, resolveLighting, viewDirection } from './src/lighting.js';
import { commandOn, statePicks } from './src/commandState.js';
import { keyLightFor } from './src/renderStudio.js';
import { COMMAND_TABS, WORKSPACES } from './src/commandMap.js';
import { GROUP_ORDER } from './src/ribbonLayout.js';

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

// Audit LGT-003 (2026-12-19): the looks come from where their tips say. Azimuth grows anticlockwise seen from above and the Front view
// looks along +Y, so "front" is -Y and "left" is -X. Studio was at 35 degrees: behind and to the right, though its tip said front left.
const from = name => resolveLighting(presetSettings(name)).direction;
assert.ok(from('studio')[0] < 0 && from('studio')[1] < 0, 'Studio: front left');
assert.ok(from('dramatic')[0] > 0 && from('dramatic')[1] < 0, 'Dramatic: front right');
assert.ok(from('night')[0] < 0 && from('night')[1] < 0, 'Night: front left');
assert.ok(from('daylight')[1] > 0, 'Daylight: behind');
assert.equal(DEFAULTS['lighting.azimuth'], PRESETS.studio.azimuth, 'the default is the Studio look');
// Turn left (-30) is clockwise from above: from the Front view the light moves to the person's left (toward -X)
const front = { 'lighting.azimuth': 270 }, left = lightAction(front, 'az:-30')['lighting.azimuth'];
assert.equal(left, 240);
assert.ok(resolveLighting({ 'lighting.azimuth': left }).direction[0] < 0);
assert.deepEqual(viewDirection([1, 2, 3]), [1, 3, -2]);   // model (Z up) to the view (Y up), as ThreeWireframe places its key light

// LGT-001: the render's key light is the look's. Studio stands where the render's light always stood; another look moves and tints it.
const studio = keyLightFor([0, 0, 0], 1, presetSettings('studio'));
studio.position.forEach((value, i) => assert.ok(Math.abs(value - [-1.6, 3.2, 2.2][i]) < 0.06, `Studio key ${studio.position}`));
assert.ok(Math.abs(studio.intensity - 1.8) < 1e-9 && Math.abs(studio.fill - 1) < 1e-9);
assert.deepEqual(keyLightFor([0, 0, 0], 1, {}).position, studio.position, 'no light given: Studio');
const night = keyLightFor([10, 0, 0], 2, presetSettings('night')), dramatic = keyLightFor([0, 0, 0], 1, presetSettings('dramatic'));
assert.ok(night.intensity < studio.intensity && night.fill < 1 && night.colour !== studio.colour);
assert.ok(dramatic.position[0] > 0 && dramatic.position[2] > 0 && dramatic.intensity > studio.intensity, 'Dramatic: front right, stronger');
assert.ok(Math.abs(Math.hypot(night.position[0] - 10, night.position[1], night.position[2]) - 2 * Math.hypot(1.6, 3.2, 2.2)) < 1e-9);
// LGT-007: what a shot keeps is every light value, filled in from the defaults
assert.deepEqual(Object.keys(lightValues({ 'lighting.key': 2, other: 1 })).sort(), Object.keys(DEFAULTS).sort());
assert.equal(lightValues({ 'lighting.key': 2 })['lighting.key'], 2);

// LGT-004: the ribbon shows which look is on and which toggles are on
assert.equal(commandOn('light:preset:night', { 'lighting.preset': 'night' }), true);
assert.equal(commandOn('light:preset:studio', { 'lighting.preset': 'night' }), false);
assert.equal(commandOn('setting:graphics.ao', { 'graphics.ao': true }), true);
assert.equal(commandOn('setting:graphics.ao', {}), null);
assert.equal(commandOn('light:az:30', {}), null);
assert.equal(commandOn(undefined, {}), null);
const light = COMMAND_TABS.find(tab => tab.id === 'view').panels.find(panel => panel.label === 'Light');
assert.deepEqual(statePicks(light.commands, { 'lighting.preset': 'dramatic' }), { Look: 'Dramatic' });
assert.deepEqual(statePicks(light.commands, { 'lighting.preset': 'custom' }), {});

// The Lighting workspace is gone (2026-12-19): its buttons are Review > View > Light, Occlusion is on View > Display, Render and Ground
// shadow were there already and Presentations is Documents > Presentations. Every light action is still on the ribbon, once.
assert.ok(!WORKSPACES.some(space => space.id === 'lighting'));
assert.ok(!COMMAND_TABS.some(tab => tab.id === 'light_scene'));
assert.ok(WORKSPACES.find(space => space.id === 'review').tabs.includes('view'));
assert.ok(GROUP_ORDER.indexOf('Display') < GROUP_ORDER.indexOf('Light') && GROUP_ORDER.indexOf('Light') < GROUP_ORDER.indexOf('Navigate'));
const actions = COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands.map(command => command.action))).filter(Boolean);
for (const action of ['light:preset:studio', 'light:preset:daylight', 'light:preset:soft', 'light:preset:dramatic', 'light:preset:night', 'light:az:-30', 'light:az:30',
  'light:el:10', 'light:el:-10', 'light:key:0.3', 'light:key:-0.3', 'light:ambient:0.3', 'light:ambient:-0.3', 'preferences:lighting'])
  assert.equal(actions.filter(item => item === action).length, 1, action);
const view = COMMAND_TABS.find(tab => tab.id === 'view');
assert.ok(view.panels.find(panel => panel.label === 'Display').commands.some(command => command.action === 'setting:graphics.ao'));
assert.equal(new Set(light.commands.map(command => command.group || command.label)).size, 4, 'Light shows four buttons: Look, Key light, Fill, Light settings');
assert.ok(COMMAND_TABS.find(tab => tab.id === 'doc_presentations').panels.some(panel => panel.commands.some(command => command.action === 'render:open')));
// a person who left the app in Lighting comes back in Review; a plugin tab for "lighting" loads in Review
assert.match(readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8'), /stored === 'lighting' \? 'review'/);
// LGT-002 and LGT-009: while Render is open the view's own lights are dimmed (renderDim) and its background is a room. A look chosen then
// keeps the dimming and comes back whole when Render closes (the old lights were put back, so the new look came back dim); and a settings
// change no longer calls .set on the room texture (it threw, and stopped the rest of the update).
const wire = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8'), studioMode = readFileSync(new URL('./src/renderStudio.js', import.meta.url), 'utf8');
assert.match(wire, /keyLight\.intensity = lit\.key \* \(keyLight\.userData\.renderDim \?\? 1\)/);
assert.match(wire, /light\.intensity = lit\.ambient \* \(light\.userData\.renderDim \?\? 1\)/);
assert.doesNotMatch(wire, /scene\.background\.set\(/);
assert.match(studioMode, /light\.intensity \/= dim/);
assert.doesNotMatch(studioMode, /saved\.lights\.forEach\(\(\[light, intensity\]\) => \{ light\.intensity = intensity/);
// LGT-008: view_light reaches the window through the agent mirror, which sets the lighting.* settings (null: back to Studio)
assert.match(readFileSync(new URL('./src/agentMirror.js', import.meta.url), 'utf8'), /'light' in view\) onLight\?\.\(view\.light\)/);
assert.match(wire, /onLight:light=>\{for\(const \[id,value\] of Object\.entries\(light\|\|presetSettings\('studio'\)\)\)updateSetting\(id,value\)/);
// LGT-012/013/016: aim at a face, a turntable, HDRI rotation
import { aimAtFace } from './src/lighting.js';
import { turntableCameras, turntableShots } from './src/turntable.js';
{
  const eye = [0, -1, 0];                                  // looking at the front: the eye is at -Y
  const up = aimAtFace([0, 0, 1], eye);                      // a top face seen from the front: the light that mirrors it comes from behind and above
  assert.ok(up['lighting.elevation'] >= 5 && up['lighting.elevation'] <= 85 && up['lighting.preset'] === 'custom');
  const front = aimAtFace([0, -1, 0], eye);                  // a face looking at the eye: the mirror light is the eye itself, in front of the model
  assert.equal(front['lighting.azimuth'], 270);
  assert.equal(aimAtFace([0, -1, 0], [0, 1, 0])['lighting.azimuth'], 90);   // a face seen from its back is turned to the eye first
  assert.equal(aimAtFace([0, 0, 0], eye), null);
  assert.equal(aimAtFace([NaN, 0, 1], eye), null);
}
{
  const camera = { position: [3, 1, 4], target: [0, 1, 0], up: [0, 1, 0], height: 2 };
  const cameras = turntableCameras(camera, 12);
  assert.equal(cameras.length, 12);
  assert.deepEqual(cameras[0].position, camera.position);
  for (const c of cameras) { assert.equal(c.position[1], 1); assert.ok(Math.abs(Math.hypot(c.position[0], c.position[2]) - 5) < 1e-5); }
  const half = turntableCameras(camera, 12)[6].position;      // half a turn: the other side of the model
  assert.ok(Math.abs(half[0] + 3) < 1e-5 && Math.abs(half[2] + 4) < 1e-5);
  const shots = turntableShots({ look: 'realistic', camera }, 24, 1, [{ id: 'turn001' }]);
  assert.equal(new Set(shots.map(shot => shot.id)).size, 24);
  assert.equal(shots[0].name, 'Turntable 01');
}
const panel = readFileSync(new URL('./src/RenderPanel.jsx', import.meta.url), 'utf8');
assert.match(panel, /'hdrRotation'/);
assert.match(panel, /turntableShots/);
assert.match(studioMode, /environmentRotation\.y = scene\.backgroundRotation\.y = THREE\.MathUtils\.degToRad/);
console.log('lighting ok');

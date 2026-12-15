// Display states in named views (AS-146) and the parts a section leaves whole (AS-144).
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { displayNow, displayWords, registerDisplay, showDisplay, tinted, tintItem } from './src/displayStates.js';
import { onViewsChanged, readViews, registerFileViews, renameView, saveView } from './src/namedViews.js';
import { isFastener, isUncut, uncutName, withUncut } from './src/uncutParts.js';
import { filterPreviewOutputs, previewOutputGroups } from './src/previewOutputs.js';
import { createSectionView } from './src/sectionView.js';

const storage = () => { const held = new Map(); return { getItem: key => held.get(key) ?? null, setItem: (key, value) => held.set(key, value) }; };
const pose = { position: [1, 2, 3], target: [0, 0, 0] }, display = { hidden: ['o.b'], ghost: [], colours: { 'o.a': '#c8453b' } };

test('a saved view gives back what was hidden, faded and coloured, in the file and in the browser', () => {
  const store = storage();
  saveView('m', 'Inside', { ...pose, display }, store);
  assert.deepEqual(readViews('m', store)[0].display, display);
  assert.deepEqual(renameView('m', 'Inside', 'Open', store).map(view => [view.name, view.display]), [['Open', display]]);
  const sent = [];
  registerFileViews('f', [{ name: 'Old', ...pose }], { save: row => sent.push(row) });
  saveView('f', 'New', { ...pose, display }, store);
  assert.deepEqual(sent[0].display, display);
  assert.equal('display' in readViews('f', store)[0], false);      // a view from before keeps the parts as they are
  registerFileViews(null);
});

test('the view of a model is asked and told by its path', () => {
  let now = display;
  const off = registerDisplay('m', { get: () => now, set: next => { now = next; } });
  assert.equal(displayNow('m'), display);
  showDisplay('m', undefined);
  assert.equal(now, display);
  showDisplay('m', { hidden: [] });
  assert.deepEqual(now, { hidden: [] });
  off();
  assert.equal(displayNow('m'), undefined);
  assert.equal(displayWords(display), '1 hidden, 1 coloured');
});

test('a colour for the picture only goes on the body and comes off again', () => {
  const colours = tinted({}, ['o.a', 'o.b'], '#3d7fd0');
  assert.deepEqual(tinted(colours, ['o.b'], null), { 'o.a': '#3d7fd0' });
  const mesh = { id: 'a', provenance: { producer_method_instance_id: 'o', output_port: 'a' } };
  const [{ key }] = previewOutputGroups({ meshes: [mesh] });
  const shown = filterPreviewOutputs({ points: new Map(), segments: [], meshes: [{ id: 'a', color: '#111111' }] }, { meshes: [mesh] }, new Set(), new Set(), { [key]: '#3d7fd0' });
  assert.equal(shown.meshes[0].color, '#3d7fd0');
  assert.equal(tintItem(['a']).children[0].run.detail.action, 'view:tint');
});

const chain = (file, name = 'pin') => [{ instance_path: `make_output.${name}.body`, source_path: 'x' }, { instance_path: `make_output.${name}`, source_path: file }, { instance_path: 'make_output', source_path: 'User Library/A/Main.mt' }];
test('fasteners stay whole from the start, and so do the parts of the list', () => {
  const screw = chain('Standard Library/Geometry/14Hardware/IsoScrew.mt', 'screw'), shaft = chain('User Library/A/Shaft.mt', 'shaft');
  assert.equal(isFastener(screw), true);
  assert.equal(isFastener(chain('Standard Library/Geometry/14Hardware/HoleWizard.mt')), false);
  assert.deepEqual([isUncut(screw), isUncut(shaft)], [true, false]);
  const list = withUncut({ fasteners: false, parts: [] }, [uncutName(shaft), '']);
  assert.deepEqual(list, { fasteners: false, parts: ['shaft'] });
  assert.deepEqual([isUncut(screw, list), isUncut(shaft, list)], [false, true]);
});

test('the section clips and caps only the parts it cuts', () => {
  const solid = name => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial()); mesh.userData = { isNativeSolid: true, name, edges: new THREE.LineSegments(new THREE.BufferGeometry(), line) }; return mesh; };
  const line = new THREE.LineBasicMaterial({ color: 0x112233 }), bolt = solid('bolt'), plate = solid('plate');
  let whole = ['bolt'];
  const section = createSectionView({ renderer: {}, meshes: () => [bolt, plate], lineMaterials: [line], box: () => new THREE.Box3(new THREE.Vector3(-0.5, -0.5, -0.5), new THREE.Vector3(0.5, 0.5, 0.5)), uncut: mesh => whole.includes(mesh.userData.name) });
  section.set({ active: true, axis: 'x', position: 0.5 });
  assert.equal(bolt.material.clippingPlanes, null);
  assert.equal(plate.material.clippingPlanes.length, 1);
  assert.deepEqual([bolt.children.length, plate.children.length], [0, 3]);
  assert.notEqual(bolt.userData.edges.material, line);
  assert.equal(bolt.userData.edges.material.color, line.color);
  const gone = new THREE.Vector3(0.4, 0, 0);
  assert.deepEqual([section.keeps(gone, bolt), section.keeps(gone, plate)], [true, false]);
  whole = [];
  section.refresh();
  assert.deepEqual([bolt.material.clippingPlanes.length, bolt.children.length, bolt.userData.edges.material === line], [1, 3, true]);
  whole = ['bolt']; section.refresh();
  assert.equal(bolt.children.length, 0);
  section.set({ active: false });
  assert.deepEqual([bolt.userData.edges.material === line, plate.material.clippingPlanes], [true, null]);
});

import assert from 'node:assert/strict';
import test from 'node:test';

// Welds in the 3D view (2026-12-23): their own colour, and full beads, lines or hidden without a change to the model
const heard = [];
globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.window = { dispatchEvent: event => { heard.push(event); return true; }, addEventListener() {}, removeEventListener() {} };
globalThis.CustomEvent = globalThis.CustomEvent || class { constructor(type, init) { this.type = type; this.detail = init?.detail; } };
const THREE = await import('three');
const { WELD_COLOUR, isWeld, seamSegments, styleWeld, weldColour } = await import('./src/weldView.js');
const { setFaceMakerSource } = await import('./src/faceMakers.js');
const { attachFaceMakers } = await import('./src/faceMakerScene.js');

const BEAD = { properties: { 'Weld size': '3 mm' }, color: '#8d9299', weld_plain: '#8d9299', weld_seam: [[[0, 0, 0], [1, 0, 0], [1, 1, 0]]] };
function body(row) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial()), edges = new THREE.LineSegments();
  mesh.add(edges); mesh.userData = { preview: row, edges, shapeVersion: 1, objectId: 'w' };
  return mesh;
}
const drawn = mesh => mesh.layers.isEnabled(0);

test('a weld has the weld colour unless somebody painted it', () => {
  assert.equal(weldColour(BEAD), WELD_COLOUR);
  assert.equal(weldColour({ ...BEAD, color: '#ff0000' }), undefined);
  assert.equal(weldColour({ properties: {}, color: '#8d9299' }), undefined);
  assert.equal(isWeld({ properties: { 'Weld size': '0.2 mm', 'Weld type': 'surface' } }), false, 'a glue layer is no weld');
});

test('line mode draws the seam and keeps the bead there to pick; full brings the bead back', () => {
  const mesh = body(BEAD);
  assert.deepEqual(seamSegments(BEAD).length, 12, 'two segments of two points');
  styleWeld(mesh, 'line');
  assert.ok(mesh.userData.weldLine && !mesh.material.visible && !mesh.userData.edges.visible && drawn(mesh));
  const line = mesh.userData.weldLine;
  styleWeld(mesh, 'line');
  assert.equal(mesh.userData.weldLine, line, 'the line is not made again');
  mesh.material.visible = true;      // applyStyle sets it first
  styleWeld(mesh, 'full');
  assert.ok(!mesh.userData.weldLine && mesh.material.visible && drawn(mesh));
});

test('hidden takes welds away and nothing else; a weld with no seam stays a bead in line mode', () => {
  const mesh = body(BEAD), plate = body({ properties: {} }), plug = body({ properties: { 'Weld size': '8 mm', 'Weld type': 'plug' } });
  for (const one of [mesh, plate]) styleWeld(one, 'hidden');
  assert.equal(drawn(mesh), false);
  assert.equal(drawn(plate), true);
  styleWeld(mesh, 'full');
  assert.equal(drawn(mesh), true);
  styleWeld(plug, 'line');
  assert.ok(!plug.userData.weldLine && plug.material.visible);
});

test('colour by part gives every weld the weld colour and one line in the legend', () => {
  const source = 'MT A {\n descriptor { role Assembly; }\n steps { module Asm.Pin pin; module Geometry.Weldments.WeldAtContact seam; }\n}';
  setFaceMakerSource('User Library/A/A.mt', source);
  const chain = (name, file) => [{ instance_path: `make_output.${name}`, source_path: file }, { instance_path: 'make_output', source_path: 'User Library/A/A.mt' }];
  const chains = { pin: chain('pin', 'User Library/Asm/Pin.mt'), seam: chain('seam', 'Standard Library/Geometry/13Weldments/WeldAtContact.mt') };
  const bodies = new Map([['pin', body({ properties: {} })], ['seam', body(BEAD)]]);
  for (const [id, mesh] of bodies) mesh.userData.objectId = id;
  attachFaceMakers({ THREE, meshes: () => bodies, wake() {}, getValues: () => ({ 'graphics.featureColours': true }), chainOf: id => chains[id] }).refresh();
  assert.equal(bodies.get('seam').userData.partColour, WELD_COLOUR);
  assert.notEqual(bodies.get('pin').userData.partColour, WELD_COLOUR);
  const rows = heard.filter(event => event.type === 'mt-feature-legend').at(-1).detail.rows;
  assert.deepEqual(rows.map(row => [row.module, row.modules]), [['pin', undefined], ['Welds', ['seam']]]);
});

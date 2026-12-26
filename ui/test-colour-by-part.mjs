import assert from 'node:assert/strict';
import test from 'node:test';

// Colour by feature in an assembly colours by part (2026-12-23: with an assembly open it did nothing useful)
const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
const heard = [], listeners = new Map();
globalThis.window = { dispatchEvent: event => { heard.push(event); return true; }, addEventListener: (type, hear) => listeners.set(type, hear), removeEventListener: type => listeners.delete(type) };
globalThis.CustomEvent = globalThis.CustomEvent || class { constructor(type, init) { this.type = type; this.detail = init?.detail; } };
globalThis.fetch = async () => { throw new Error('nothing is asked of the server to colour by part'); };
const { coloursParts, partColours, partsOfBodies, setFaceMakerSource } = await import('./src/faceMakers.js');
const { attachFaceMakers } = await import('./src/faceMakerScene.js');
const THREE = await import('three');

const ASSEMBLY = 'MT A {\n descriptor { role Assembly; }\n outputs { output Solid left source steps.left.solid; }\n steps { module Asm.Pin left; module Asm.Pin right; module Asm.Block block; }\n}';
const chain = (name, file) => [{ instance_path: `make_output.${name}.body`, source_path: 'Standard Library/Geometry/Solids/Box.mt' },
  { instance_path: `make_output.${name}`, source_path: file }, { instance_path: 'make_output', source_path: 'User Library/A/A.mt' }];
const CHAINS = { left: chain('left', 'User Library/Asm/Pin.mt'), right: chain('right', 'User Library/Asm/Pin.mt'), 'block[0]': chain('block', 'User Library/Asm/Block.mt'), 'block[1]': chain('block', 'User Library/Asm/Block.mt') };

function scene(on = { value: true }) {
  const bodies = new Map(Object.keys(CHAINS).map(id => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial()); mesh.userData.objectId = id; return [id, mesh]; }));
  const view = attachFaceMakers({ THREE, meshes: () => bodies, wake() {}, getValues: () => ({ 'graphics.featureColours': on.value }), chainOf: id => CHAINS[id] });
  return { bodies, view, on, legend: () => heard.filter(event => event.type === 'mt-feature-legend').at(-1)?.detail };
}

test('an assembly, or loose bodies side by side, colours by part; a part by feature', () => {
  assert.equal(coloursParts(['a', 'b'], ASSEMBLY), true);
  assert.equal(coloursParts(['a', 'b', 'c'], 'MT P {\n descriptor { role Part; }\n}'), false);
  assert.equal(coloursParts(['a'], 'MT P {\n steps { module Geometry.Solids.Box box; }\n}'), false);
  assert.equal(coloursParts(['a', 'b', 'c'], 'MT P {\n steps { module Geometry.Solids.Box box; }\n}'), true);
  assert.equal(coloursParts(['posts[0]', 'posts[1]', 'posts[2]', 'plate'], 'MT P {\n steps { module Geometry.Solids.Box box; }\n}'), false, 'a list of members is one part');
  assert.equal(coloursParts(['a', 'b'], 'MT P {\n steps { module Geometry.Assembly.Component c; }\n}'), true);
});

test('the bodies of one part have one colour, each part its own', () => {
  setFaceMakerSource('User Library/A/A.mt', ASSEMBLY);
  const { bodies, view, legend } = scene();
  view.refresh();
  const colour = id => bodies.get(id).userData.partColour;
  assert.equal(colour('block[0]'), colour('block[1]'));
  assert.equal(new Set([colour('left'), colour('right'), colour('block[0]')]).size, 3);
  assert.equal(legend().by, 'part');
  assert.deepEqual(legend().rows.map(row => row.module), ['block', 'left', 'right']);
  assert.equal(legend().rows[1].colour, colour('left'));
});

test('switched off, the parts have their own colours back and the legend goes', () => {
  setFaceMakerSource('User Library/A/A.mt', ASSEMBLY);
  const { bodies, view, on, legend } = scene();
  view.refresh();
  on.value = false;
  view.refresh();
  assert.ok([...bodies.values()].every(mesh => mesh.userData.partColour === undefined));
  assert.equal(legend(), null);
});

test('a hundred parts have a hundred colours', () => {
  const colours = partColours(100);
  assert.equal(new Set(colours).size, 100);
  assert.ok(colours.every(colour => Number.isInteger(colour) && colour >= 0 && colour <= 0xffffff));
});

test('a body without a chain is named after its output', () => {
  assert.deepEqual(partsOfBodies([{ id: 'geometry_mt_outputs.seat', chain: [] }]), { 'geometry_mt_outputs.seat': 'seat' });
});

test('a body drawn in the file itself is named after its output, not after the first cut that shaped it', () => {
  const at = (name, file) => ({ instance_path: `make_output.${name}`, source_path: `Standard Library/Geometry/${file}.mt` });
  const last = { instance_path: 'make_output', source_path: 'User Library/Chair/Chair.mt' };
  assert.deepEqual(partsOfBodies([{ id: 'out.castor1', chain: [at('u201', '08Boolean/BooleanUnion'), at('m205', '07Operations/MoveCopy'), at('castor1', '07Operations/SetProperty'), last] },
    { id: 'out.all', chain: [at('c1', '06Solids/Box'), at('wheel', '16Assembly/Component'), at('all', '07Operations/SetProperty'), last] }]), { 'out.castor1': 'castor1', 'out.all': 'wheel' });
});

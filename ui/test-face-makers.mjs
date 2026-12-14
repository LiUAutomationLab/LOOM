import assert from 'node:assert/strict';
import test from 'node:test';

// faceMakers.js: which step made each face of a body, asked for once per body and per built text (construction geometry part 3).
const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
const heard = [];
globalThis.window = globalThis.window || { dispatchEvent: event => heard.push(event), addEventListener() {}, removeEventListener() {} };
globalThis.CustomEvent = globalThis.CustomEvent || class { constructor(type, init) { this.type = type; this.detail = init?.detail; } };
const reply = body => ({ ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => body, text: async () => JSON.stringify(body), clone() { return this; }, body: null });
const asked = [];
globalThis.fetch = async (path, options) => { asked.push({ path, body: JSON.parse(options.body) }); return reply(BRACKET); };
const BRACKET = { mesh_id: 'body', faces: [0, 1, 2, 2, 1, null],
  steps: [{ module: 'extrude1', path: 'make_output.extrude1', op: 'sketch_extrude', sketch: 'make_output.sketch1', entity: 'l1' },
    { module: 'extrude1', path: 'make_output.extrude1', op: 'sketch_extrude', sketch: 'make_output.sketch1' },
    { module: 'drilled', path: 'make_output.drilled.drill', op: 'cylinder' }] };
const { setFaceMakerSource, makersOf, knownMakers, makerOfFace, facesMadeBy, faceIndexOf, makerText } = await import('./src/faceMakers.js');

test('nothing is asked for before the window says which text the bodies were built from', async () => {
  assert.equal(await makersOf('body'), null);
  assert.equal(asked.length, 0);
});

test('a body is asked for once, with the built text, and answers by face', async () => {
  setFaceMakerSource('User Library/A/A.mt', 'MT A {}');
  const [one, two] = await Promise.all([makersOf('body'), makersOf('body')]);
  assert.equal(asked.length, 1);
  assert.deepEqual(asked[0].body, { source_path: 'User Library/A/A.mt', source: 'MT A {}', mesh_id: 'body' });
  assert.equal(one, two);
  assert.equal(knownMakers('body'), one);
  assert.equal(makerOfFace('body', 0).entity, 'l1');
  assert.equal(makerOfFace('body', 5), null, 'a face no step made');
  assert.deepEqual(facesMadeBy('body', ['drilled']), [2, 3]);
  assert.deepEqual(facesMadeBy('body', ['extrude1']), [0, 1, 4]);
  assert.ok(heard.some(event => event.type === 'mt-face-makers' && event.detail?.meshId === 'body'));
});

test('a new text forgets the answers; the same text keeps them', async () => {
  setFaceMakerSource('User Library/A/A.mt', 'MT A {}');
  assert.ok(knownMakers('body'));
  setFaceMakerSource('User Library/A/A.mt', 'MT A { edited }');
  assert.equal(knownMakers('body'), undefined);
  await makersOf('body');
  assert.equal(asked.length, 2);
  assert.equal(asked[1].body.source, 'MT A { edited }');
});

test('the face of a triangle, and the words for a step', () => {
  assert.equal(faceIndexOf([2, 5, 9], 0), 0);
  assert.equal(faceIndexOf([2, 5, 9], 2), 1);
  assert.equal(faceIndexOf([2, 5, 9], 8), 2);
  assert.equal(faceIndexOf([2, 5, 9], 9), -1);
  assert.equal(faceIndexOf(null, 0), -1);
  assert.deepEqual(makerText(BRACKET.steps[0]), { title: 'extrude1', detail: 'sketch1 › l1 · extruded face' });
  assert.deepEqual(makerText(BRACKET.steps[2]), { title: 'drilled', detail: 'in drill' });
});

// Live check 2026-12-08 (PF-015): every open file keeps its 3D view mounted; only the one on screen may set the source, or the views take
// turns wiping each other's answers (a face drag right after opening became a Press pull, and some 2,000 face-maker requests went out).
test('only the 3D view on screen sets the face-maker source', async () => {
  const { readFileSync } = await import('node:fs');
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  const calls = view.split(/\r?\n/).filter(line => line.includes('setFaceMakerSource(') && !line.includes('import'));
  assert.equal(calls.length, 1);
  assert.match(calls[0], /active!==false&&/);
  assert.match(calls[0], /\[active,/);
});

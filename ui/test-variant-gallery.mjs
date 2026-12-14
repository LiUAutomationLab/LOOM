import assert from 'node:assert/strict';
import { compareLine, differenceNote, galleryCards, pickCard, sharedFrame, variantFigures } from './src/variantGallery.js';

const box = (x, y, z) => ({ vertices: [[0, 0, 0], [x, y, z]], triangles: [[0, 1, 0]] });
const sweep = { parameter: 'thickness', rows: [
  { value: '0.002 m', ok: true, volume: 9.571e-6, size: [0.06, 0.05, 0.04], meshes: [box(0.06, 0.05, 0.04)] },
  { value: '0.004 m', ok: true, volume: 1.866e-5, mass: 0.0504, size: [0.06, 0.05, 0.042], meshes: [box(0.06, 0.05, 0.042)] },
  { value: '0.02 m', ok: false, error: 'flange too thick' }] };
const cards = galleryCards(sweep);
assert.deepEqual(cards.map(card => [card.title, card.ok]), [['thickness = 0.002 m', true], ['thickness = 0.004 m', true], ['thickness = 0.02 m', false]]);
assert.equal(cards[2].error, 'flange too thick');
assert.deepEqual(cards[0].figures.map(item => item.text), ['9.571 cm³', '60 × 50 × 40 mm']);
assert.deepEqual(cards[1].figures.map(item => item.text), ['18.66 cm³', '50.4 g', '60 × 50 × 42 mm']);
assert.deepEqual(variantFigures({ ok: true, mass: 2.5 }).map(item => item.text), ['2.5 kg']);
assert.deepEqual(variantFigures({ ok: false }), []);
assert.deepEqual(galleryCards({ sets: [{ name: 'Thin', ok: true, volume: 1e-6 }, { name: 'Gone', ok: false }] }).map(card => [card.title, card.ok, card.error]), [['Thin', true, ''], ['Gone', false, 'does not build']]);
assert.deepEqual(galleryCards(null), []);

// two at most, a failed one never, a third lets go of the first
let picked = pickCard([], cards[0]);
picked = pickCard(picked, cards[2]);
assert.deepEqual(picked, [cards[0].key]);
picked = pickCard(pickCard(picked, cards[1]), { key: 'x', ok: true });
assert.deepEqual(picked, [cards[1].key, 'x']);
assert.deepEqual(pickCard(picked, cards[1]), ['x']);

assert.deepEqual(compareLine(cards[0], cards[1]), ['Volume 9.571 cm³ → 18.66 cm³', 'Size 60 × 50 × 40 mm → 60 × 50 × 42 mm']);

const frame = sharedFrame(cards);
assert.deepEqual(frame.centre.map(v => Number(v.toFixed(3))), [0.03, 0.025, 0.021]);
assert.ok(Math.abs(frame.radius - Math.hypot(0.06, 0.05, 0.042) / 2) < 1e-9);
assert.equal(sharedFrame([cards[2]]), null);

// each card carries the values that make it, for the exact difference between two
assert.deepEqual(cards[1].variant, { values: { thickness: '0.004 m' } });
assert.deepEqual(galleryCards({ sets: [{ name: 'Thin', ok: true, configuration: 'Thin', values: { t: '1 mm' } }] })[0].variant, { configuration: 'Thin', values: { t: '1 mm' } });
assert.equal(differenceNote(undefined), 'Working out what was added and removed…');
assert.equal(differenceNote({ exact: true, added: {}, removed: {}, not_compared: 0 }), 'red is removed, green is added');
assert.equal(differenceNote({ exact: true, added: {}, not_compared: 2 }), 'green is added (2 bodies without a recorded build not compared)');
assert.equal(differenceNote({ exact: true }), 'no material added or removed');
assert.match(differenceNote({ exact: false, why: 'too many bodies changed' }), /too many bodies/);
console.log('variant gallery: ok');
// Apply: a configuration in the file is applied whole; a swept value or a browser-only configuration sets its values
{
  const { applyRequest } = await import('./src/variantGallery.js');
  const swept = galleryCards(sweep);
  assert.deepEqual(applyRequest(swept[1]), { command: 'parameter.set', params: { values: { thickness: '0.004 m' } } });
  assert.equal(applyRequest(swept[2]), null);   // did not build
  const config = galleryCards({ sets: [{ name: 'Small', ok: true, configuration: 'Small', values: { width: '20 mm' } }] })[0];
  assert.deepEqual(applyRequest(config, true), { command: 'configuration.apply', params: { name: 'Small' } });
  assert.deepEqual(applyRequest(config, false), { command: 'parameter.set', params: { values: { width: '20 mm' } } });
  assert.equal(applyRequest(galleryCards({ sets: [{ name: 'Empty', ok: true, values: {} }] })[0]), null);
  console.log('variant gallery apply: ok');
}
// the last gallery of a model comes back while the model text is the same, not after a change
{
  const { keepGallery, keptGallery } = await import('./src/variantGallery.js');
  keepGallery('User Library/A/A.mt', 'MT A { v1 }', { from: 'sweep', result: { rows: [] } });
  assert.deepEqual(keptGallery('User Library/A/A.mt', 'MT A { v1 }').result, { rows: [] });
  assert.equal(keptGallery('User Library/A/A.mt', 'MT A { v2 }'), null);
  assert.equal(keptGallery('User Library/B/B.mt', 'MT A { v1 }'), null);
  for (let i = 0; i < 10; i += 1) keepGallery(`p${i}`, 's', { result: i });
  assert.equal(keptGallery('User Library/A/A.mt', 'MT A { v1 }'), null);   // only the last eight models are kept
  console.log('variant gallery kept: ok');
}
// each picture centred on its own variant, at the scale all of them share
{
  const { cardFrame } = await import('./src/variantGallery.js');
  const small = { meshes: [box(0.02, 0.02, 0.02)] }, big = { meshes: [box(0.1, 0.1, 0.1)] };
  const shared = sharedFrame([small, big]);
  const frame = cardFrame(small, shared);
  assert.deepEqual(frame.centre.map(v => Number(v.toFixed(3))), [0.01, 0.01, 0.01]);
  assert.equal(frame.radius, shared.radius);
  assert.equal(cardFrame({ meshes: [] }, shared), null);
  console.log('variant gallery frames: ok');
}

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
assert.equal(differenceNote({ exact: true, added: {}, not_compared: 2 }), 'green is added (2 repeated bodies changed but cannot be coloured)');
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

{   // audit 2026-12-18: refused cards, the current value, sorting, one at a time with Stop, save as configuration
  const { buildOneByOne, configurationFrom, sortCards } = await import('./src/variantGallery.js');
  const cards2 = galleryCards({ parameter: 'w', rows: [{ value: '20 mm', ok: true, volume: 2e-6 }, { value: '10 mm', ok: true, volume: 1e-6, warnings: ['b: sizeZ'] }, { value: '200 mm', ok: false, refused: true, error: 'outside [1 mm, 100 mm]' }, { value: '30 mm', pending: true }] }, null, '10 mm');
  assert.deepEqual(cards2.map(card => [card.ok, card.refused, card.pending, Boolean(card.now)]), [[true, false, false, false], [true, false, false, true], [false, true, false, false], [false, false, true, false]]);
  assert.equal(cards2[2].error, 'refused: outside [1 mm, 100 mm]');
  assert.equal(cards2[3].error, '');
  assert.deepEqual(cards2[1].warnings, ['b: sizeZ']);
  assert.deepEqual(sortCards(cards2, 'volume').map(card => card.title), ['w = 10 mm', 'w = 20 mm', 'w = 200 mm', 'w = 30 mm']);
  assert.equal(variantFigures({ ok: true, mass: 0.5, weighed: 1, solids: 3 })[0].text, '500 g (1 of 3 bodies)');

  const asked = [], seen = [];
  const sweepTool = async params => { asked.push(params.values?.[0] ?? params.sets?.[0]?.name); return params.values ? { rows: [{ value: params.values[0], ok: true }] } : { sets: [{ name: params.sets[0].name, ok: true }] }; };
  let stopAfter = 2;
  const got = await buildOneByOne(sweepTool, { parameter: 'w', values: ['1', '2', '3', '4'] }, { onRow: (sofar, done, total) => seen.push(`${done}/${total}:${sofar.rows.filter(row => row.pending).length}`), stopped: () => asked.length >= stopAfter });
  assert.deepEqual(asked, ['1', '2']);
  assert.deepEqual(seen, ['1/4:3', '2/4:2']);
  assert.equal(got.stopped, true);
  assert.deepEqual(got.rows.map(row => row.value), ['1', '2']);
  stopAfter = 99;
  const sets = await buildOneByOne(sweepTool, { sets: [{ name: 'A' }, { name: 'B' }] });
  assert.deepEqual(sets.sets.map(set => set.name), ['A', 'B']);
  assert.equal(sets.stopped, undefined);

  const params = [{ name: 'w', default: '10 mm' }, { name: 'h', default: '5 mm' }];
  const made = configurationFrom(cards2[0], params, [{ name: 'w 20 mm', values: {} }]);
  assert.equal(made.name, 'w 20 mm 2');
  assert.deepEqual(made.rows[1].values, { w: '20 mm', h: '5 mm' });
  assert.equal(configurationFrom(cards2[2], params, []), null);
  console.log('variant gallery audit fixes: ok');
}

// OPT-045: designs handed over by Optimise (mt-open-gallery { source: 'values', variants }) become the gallery's sets.
{
  const { handedDesigns } = await import('./src/variantGallery.js');
  const got = handedDesigns({ source: 'values', variants: [
    { label: 'Design 12', values: { width: '40 mm', count: 3 } },
    { label: 'Design 12', values: { width: '60 mm' } },
    { label: 'Empty', values: {} },
    { values: { 'bad name': '1', width: '80 mm' } },
  ] });
  assert.deepEqual(got.map(row => row.label), ['Design 12', 'Design 12 (2)', 'Design 4']);
  assert.deepEqual(got[0].values, { width: '40 mm', count: '3' });
  assert.deepEqual(got[2].values, { width: '80 mm' });
  assert.deepEqual(handedDesigns({ source: 'configs', names: ['A'] }), []);
  assert.equal(handedDesigns({ source: 'values', variants: Array.from({ length: 20 }, (_, i) => ({ values: { w: `${i} mm` } })) }).length, 12);
  console.log('gallery takes handed designs: ok');
}

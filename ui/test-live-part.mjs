// The parts an agent builds in files of their own, as the open assembly's 3D view and strip hear of them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { ASSEMBLY, canShow, drawnNow, followed, liveProduct, liveProductOf, partTitle, realParts, shownOf, subscribe } from './src/chat/livePart.js';

const parts = [{ name: 'Housing', state: 'done' }, { name: 'Piston', state: 'building' }, { name: 'Wheel', state: 'to build' }];

test('only the assembly it is built for hears of it, until the build is over', () => {
  let heard = 0;
  const off = subscribe(() => { heard += 1; });
  liveProduct('A/Gear.mt', { project: 'A', parts });
  liveProduct('A/Gear.mt', { project: 'A', parts: parts.map(row => ({ ...row })) });   // the same news again
  assert.equal(heard, 1);
  liveProduct('A/Gear.mt', { drawing: [{ name: 'Piston', path: 'p', source: 's' }] });
  assert.equal(liveProductOf('A/Gear.mt').parts.length, 3);
  assert.equal(liveProductOf('A/Other.mt'), null);
  liveProduct('A/Other.mt', null);   // another card ending does not take it away
  assert.ok(liveProductOf('A/Gear.mt'));
  liveProduct('A/Gear.mt', null);
  assert.equal(liveProductOf('A/Gear.mt'), null);
  assert.equal(heard, 3);
  off();
});

test('it shows what the person picked, else what the agent is on', () => {
  const product = { parts, drawing: [{ name: 'Piston' }], part: { name: 'Piston' } };
  assert.equal(shownOf(product, null), 'Piston');
  assert.equal(shownOf(product, 'Housing'), 'Housing');
  assert.equal(shownOf(product, ASSEMBLY), ASSEMBLY);
  assert.equal(shownOf(product, 'Wheel'), 'Piston');      // nothing to see of it yet
  assert.equal(shownOf({ parts, part: null }, null), ASSEMBLY);
  assert.equal(canShow(product, 'Wheel'), false);
  assert.equal(partTitle(product, 'Piston'), 'Drawing Piston, part 2 of 3');
  assert.equal(partTitle(product, 'Housing'), 'Housing, part 1 of 3');
});

test('the outer shape the parts are cut from is not counted as a part', () => {
  const product = { parts: [{ name: 'Form', state: 'done', form: true }, ...parts], drawing: [{ name: 'Piston' }], part: { name: 'Piston' } };
  assert.equal(realParts(product.parts).length, 3);
  assert.equal(partTitle(product, 'Piston'), 'Drawing Piston, part 2 of 3');
  assert.equal(partTitle(product, 'Form'), 'Form, the outer shape the parts are cut from');
});

test('with several agents it stays with one part until that is finished', () => {
  const home = 'A/Arm.mt', rows = (...names) => names.map((name, at) => ({ name, source: name, by: at + 1 }));
  liveProduct(home, { parts, drawing: rows('Piston', 'Wheel') });
  assert.equal(liveProductOf(home).part.name, 'Piston');
  liveProduct(home, { drawing: [{ name: 'Piston', by: 1 }, { name: 'Wheel', by: 2, source: 'new' }] });   // only Wheel changed: Piston's text was not sent again
  assert.deepEqual([liveProductOf(home).part.name, liveProductOf(home).part.source, liveProductOf(home).drawing[1].source], ['Piston', 'Piston', 'new']);
  assert.ok(canShow(liveProductOf(home), 'Wheel'));
  liveProduct(home, { drawing: [{ name: 'Wheel', by: 2 }] });
  assert.equal(liveProductOf(home).part.name, 'Wheel');
  liveProduct(home, { drawing: [] });
  assert.equal(liveProductOf(home).part, null);
  liveProduct(home, null);
  assert.deepEqual([drawnNow([], [{ name: 'Lost' }]), followed(null, [])], [[], null]);
});

test('the steps of each agent are kept apart from the lead and from each other', async () => {
  const { byAgent, timelineOf } = await import('./src/chat/buildTimeline.js');
  const { own, beside } = byAgent([{ i: 0, kind: 'tool', tool: 'product_build', state: 'running' }, { i: 1, kind: 'tool', tool: 'part_sketch', by: 'Wheel', state: 'running' },
    { i: 2, kind: 'note', text: 'Round.', by: 'Piston' }, { i: 1, kind: 'done', state: 'ok' }, { i: 0, kind: 'done', state: 'ok' }]);
  assert.deepEqual([timelineOf(own).map(row => row.tool), [...beside.keys()], timelineOf(beside.get('Wheel'))[0].state], [['product_build'], ['Wheel', 'Piston'], 'ok']);
});

test('the build card tells the strip which row is the outer shape', async () => {
  const { readFileSync } = await import('node:fs');
  assert.match(readFileSync(new URL('./src/chat/LiveBuildCard.jsx', import.meta.url), 'utf8'), /parts\.map\(\(\{[^}]*\bform\b[^}]*\}\)/);
});

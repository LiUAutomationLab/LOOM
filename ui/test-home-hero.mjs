import assert from 'node:assert/strict';
import test from 'node:test';
import { LOOP, STEPS, iso, isoCircle, sceneAt } from './src/homeHero.js';

test('the demo moves through its steps in order and ends fully built', () => {
  assert.equal(sceneAt(0).activeIndex, -1);
  STEPS.forEach((step, index) => assert.equal(sceneAt(step.from + 0.01).activeIndex, index));
  const done = sceneAt(8.4);
  assert.equal(done.extrude, 1); assert.equal(done.hole, 1); assert.equal(done.parameter, 1);
  assert.ok(done.width > 117 && done.height === 12);
});

test('the picture is whole until the end of the loop, then fades and starts again', () => {
  assert.equal(sceneAt(7).fade, 1);
  assert.ok(sceneAt(LOOP - 0.1).fade < 0.2);
  assert.deepEqual(sceneAt(LOOP + 5), sceneAt(5));
});

test('the plate grows only while its own step runs', () => {
  assert.equal(sceneAt(1.0).height, 0);
  const mid = sceneAt(2.65).height;
  assert.ok(mid > 0 && mid < 12);
  assert.equal(sceneAt(6).height, 12);
});

test('projection puts +z above and +x to the right', () => {
  const [x0, y0] = iso(0, 0, 0), [x1, y1] = iso(10, 0, 0), [, y2] = iso(0, 0, 10);
  assert.ok(x1 > x0 && y1 > y0 && y2 < y0);
  assert.equal(isoCircle(0, 0, 0, 0, {}), '');
  assert.match(isoCircle(0, 0, 0, 5), /^M.*Z$/);
});

import { FRAME_SECONDS, TYPING, showcaseLength, showcaseState } from './src/homeHero.js';
const entry = { frames: [{ label: 'frame', code: ['module A.B frame;', 'frame.x = 1;'] }, { label: 'saddle', code: ['module A.C saddle;'] }] };

test('the code of a step is typed out first, and its picture appears only once the typing is done', () => {
  const start = showcaseState(entry, 0.05);
  assert.equal(start.picture, -1);
  assert.ok(start.lines.length >= 1 && start.lines[0].text.length < '// frame'.length + 1);
  const typing = showcaseState(entry, FRAME_SECONDS * (TYPING - 0.05));
  assert.equal(typing.picture, -1);
  const done = showcaseState(entry, FRAME_SECONDS * (TYPING + 0.05));
  assert.equal(done.picture, 0);
  assert.deepEqual(done.lines.map(line => line.text), ['// frame', 'module A.B frame;', 'frame.x = 1;']);
});

test('earlier steps keep their full code while the next one is typed, and the last step holds', () => {
  const second = showcaseState(entry, FRAME_SECONDS + 0.2);
  assert.equal(second.step, 1);
  assert.deepEqual(second.lines.slice(0, 3).map(line => line.text), ['// frame', 'module A.B frame;', 'frame.x = 1;']);
  assert.ok(second.lines.at(-1).typing || second.lines.length >= 4);
  const hold = showcaseState(entry, showcaseLength(entry) - 0.1);
  assert.equal(hold.picture, 1);
  assert.equal(hold.lines.length, 5);
});

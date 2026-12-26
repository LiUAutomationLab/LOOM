// What Finish says about the outline: opened since the sketch was opened, crossing itself, curves on top of each other (sketcher audit, 2026-12-24).
import test from 'node:test';
import assert from 'node:assert/strict';
import { finishQuestion, noLength, outlineOf, outlineTitle, outlineWord, profileReaders } from './src/sketch/outlineCheck.js';

const plate = { edges: ['l1', 'l2', 'l3', 'l4'], hole: false }, hole = { edges: ['hole'], hole: true };
const closed = { solved: true, closed: true, open_paths: 0, loops: [plate, hole], crosses: [], twice: [], inspect: { loose_ends: [] } };
const was = outlineOf(closed);

test('a side deleted: the hole would become the solid, and Finish says so', () => {
  const now = { ...closed, open_paths: 1, loops: [{ ...hole, hole: false }], inspect: { loose_ends: ['p2', 'p1'] } };
  const asked = finishQuestion(now, was, ['base']);
  assert.equal(asked.open, true); assert.equal(asked.title, 'The outline is open');
  assert.deepEqual(asked.lines, ['The outline is open (loose ends p2 and p1), so hole is no longer a hole: base will be made from that shape alone.']);
  assert.equal(finishQuestion(now, was, []), null, 'no feature uses it');
  assert.equal(finishQuestion(now, outlineOf(now), ['base']), null, 'it was like that when it was opened');
  assert.equal(finishQuestion(now, null, ['base']), null);
});
test('the whole outline deleted, only the hole left', () => {
  const asked = finishQuestion({ ...closed, loops: [{ ...hole, hole: false }] }, was, ['base', 'cut']);
  assert.deepEqual(asked.lines, ['The outline round it is gone, so hole is no longer a hole: base and cut will be made from that shape alone.']);
});
test('no closed outline left, or one of two opened', () => {
  assert.match(finishQuestion({ solved: true, closed: false, path_ok: true, open_paths: 1, inspect: { loose_ends: ['a', 'b'] } }, was, ['base']).lines[0], /base is made from it and will fail/);
  const two = outlineOf({ ...closed, loops: [plate, { edges: ['m1', 'm2'], hole: false }] });
  assert.match(finishQuestion({ ...closed, loops: [plate], open_paths: 1 }, two, ['base']).lines[0], /One of the outlines is open: base will be made without it/);
});
test('nothing is asked when the hole is deleted, a path line is added, or areas were chosen', () => {
  assert.equal(finishQuestion({ ...closed, loops: [plate] }, was, ['base']), null);
  assert.equal(finishQuestion({ ...closed, open_paths: 1 }, was, ['base']), null);
  assert.equal(finishQuestion({ ...closed, loops: null }, was, ['base']), null);
  assert.equal(finishQuestion(closed, was, ['base']), null);
});
test('a new crossing or double curve is asked about, one that was there is not', () => {
  const eight = { ...closed, loops: [{ edges: ['s1'], hole: false }], crosses: [{ edges: ['s1'], at: [0, 0] }], twice: [{ edges: ['a', 'b'], at: [0, 0] }] };
  const asked = finishQuestion(eight, null, []);
  assert.equal(asked.open, false);
  assert.match(asked.lines[0], /^s1 crosses itself: no solid/); assert.match(asked.lines[1], /^a and b lie on top/);
  assert.equal(finishQuestion(eight, outlineOf(eight), []), null);
  assert.equal(outlineWord(eight), 'crosses itself'); assert.match(outlineTitle(eight), /^s1 crosses itself/);
  assert.equal(outlineWord(closed), ''); assert.equal(outlineTitle(null), '');
});
test('the features that read the profile, not those in a comment or the path', () => {
  const text = `steps { module S outline; module E base; base.profile = outline.profile; base.plane = outline.plane;
    // old.profile = outline.profile;
    rib.path = outline.path; two.profiles = [outline.profile, other.profile]; far.profile = my.outline.profile; } outputs { output P p source steps.outline.profile; }`;
  assert.deepEqual(profileReaders(text, 'outline'), ['base', 'two']);
  assert.deepEqual(profileReaders(text, undefined), []);
});
test('two clicks on one place make no line', () => {
  assert.equal(noLength({ u: .01, v: 0 }, { u: .01, v: 0 }), true); assert.equal(noLength({ u: .01, v: 0 }, { u: .01, v: 1e-6 }), false);
});

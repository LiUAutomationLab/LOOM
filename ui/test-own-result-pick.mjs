import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

// Live check 2026-12-08 (PF-006): the Hole Wizard's second position was clicked on the hole's own preview, and the click filled
// solid = hole_1.solid, a loop ("Cyclic component dependencies"). A click on the tool's own result keeps the body row as it was.
const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');

test('a click on the tool\'s own preview does not become its body', () => {
  const helper = /export const ownResultOr = \(clicked, own\) => \(clicked && clicked !== own \? clicked : null\);/;
  assert.match(form, helper);
  const ownResultOr = (clicked, own) => (clicked && clicked !== own ? clicked : null);
  assert.equal(ownResultOr('hole_1', 'hole_1'), null);
  assert.equal(ownResultOr('extrude_1', 'hole_1'), 'extrude_1');
  assert.equal(ownResultOr(null, 'hole_1'), null);
  // the one place a click's body fills a body row goes through it
  assert.match(form, /const madeBy = bodyField && event\.detail\.objectId && ownResultOr\(moduleOfObject\?\.\(event\.detail\.objectId\), module\.name\), body = madeBy && referenceFor\(madeBy, [^;]*'Solid', inserting \? bodiesAtOpen\.current : suggestions, moduleOfObject\.output\?\.\(event\.detail\.objectId\)\)/);   // the body row's own type since TG re-check batch C (Blend surface: a Surface)
  // inserting, the tool has no name yet (the server names its preview hole_1): only the bodies there were when the panel opened count
  assert.match(form, /const bodiesAtOpen = useRef\(suggestions\);/);
});

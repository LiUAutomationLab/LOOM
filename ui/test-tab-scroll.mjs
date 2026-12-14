import assert from 'node:assert/strict';
import test from 'node:test';
import { MIN_THUMB, overflowSides, pageStep, revealOffset, scrollForThumb, thumbGeometry } from './src/tabScroll.js';

const strip = (scrollLeft, clientWidth = 400, scrollWidth = 1000) => ({ scrollLeft, clientWidth, scrollWidth });

test('which ends hide tabs', () => {
  assert.deepEqual(overflowSides(strip(0, 400, 400)), { overflow: false, left: false, right: false });
  assert.deepEqual(overflowSides(strip(0)), { overflow: true, left: false, right: true });
  assert.deepEqual(overflowSides(strip(300)), { overflow: true, left: true, right: true });
  assert.deepEqual(overflowSides(strip(600)), { overflow: true, left: true, right: false });   // 600 = 1000 - 400: scrolled to the very end
  assert.equal(overflowSides(strip(0, 400, 400.5)).overflow, false, 'half a pixel of rounding is not overflow');
});

test('the thumb is as long as the share of the tabs in view, and travels the track', () => {
  assert.equal(thumbGeometry(strip(0, 400, 400), 300), null, 'every tab fits: no thumb');
  assert.equal(thumbGeometry(strip(0), 0), null);
  const start = thumbGeometry(strip(0), 300), end = thumbGeometry(strip(600), 300), middle = thumbGeometry(strip(300), 300);
  assert.equal(start.width, 120);   // 400 of 1000 in view, on a 300 px track
  assert.equal(start.left, 0);
  assert.equal(end.left, end.travel);
  assert.equal(end.left + end.width, 300, 'at the end the thumb touches the end of the track');
  assert.equal(middle.left, middle.travel / 2);
});

test('with very many tabs the thumb stays big enough to grab', () => {
  const g = thumbGeometry(strip(0, 400, 40000), 300);
  assert.equal(g.width, MIN_THUMB);
  assert.equal(thumbGeometry(strip(0, 400, 1000), 20).width, 20, 'but never longer than the track');
});

test('dragging the thumb is the inverse of where it is drawn', () => {
  const m = strip(0), track = 300, g = thumbGeometry(m, track);
  assert.equal(scrollForThumb(0, m, track), 0);
  assert.equal(scrollForThumb(g.travel, m, track), 600);
  for (const at of [0, 150, 600]) {
    const back = thumbGeometry({ ...m, scrollLeft: scrollForThumb(thumbGeometry({ ...m, scrollLeft: at }, track).left, m, track) }, track);
    assert.ok(Math.abs(back.left - thumbGeometry({ ...m, scrollLeft: at }, track).left) < 1e-9);
  }
  assert.equal(scrollForThumb(-50, m, track), 0, 'dragged past the start');
  assert.equal(scrollForThumb(9999, m, track), 600, 'dragged past the end');
  assert.equal(scrollForThumb(10, strip(0, 400, 400), track), 0, 'nothing to scroll');
});

test('a tab is brought into view with a little air, and left alone when it already is', () => {
  const at = (tabLeft, tabRight, scrollLeft) => revealOffset({ tabLeft, tabRight, scrollLeft, clientWidth: 400, scrollWidth: 1000 });
  assert.equal(at(100, 250, 0), 0, 'already in view');
  assert.equal(at(420, 600, 0), 210, 'off to the right: its right edge ends 10 px inside');
  assert.equal(at(50, 200, 300), 40, 'off to the left: its left edge starts 10 px inside');
  assert.equal(at(900, 1000, 0), 600, 'never past the end of the strip');
  assert.equal(at(0, 120, 300), 0, 'never before the start');
});

test('an arrow click moves most of a screenful', () => {
  assert.equal(pageStep(400), 280);
  assert.equal(pageStep(40), 80);
});

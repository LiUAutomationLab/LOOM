// The command panel and the preview note keep clear of what is still to pick and of the bars at the top of the view (hands-on batch 6, 2026-12-08): HA-22, HA-23.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { freeSpan, noteSpot, noteTop, panelClearMove } from './src/viewFreeArea.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const view = { left: 0, top: 0, right: 1200, bottom: 800 };
const browser = { left: 10, top: 10, right: 250, bottom: 790 };
const right = { left: 888, top: 164, right: 1188, bottom: 700 };    // the panel docked at the right
const left = { left: 262, top: 164, right: 562, bottom: 700 };      // where it goes at the left, beside the Browser

// Hands-on HA-22 (2026-12-08): Mate, the cup picked under the panel at the right, the box (the next pick) at the left: the panel stays
test('HA-22: the panel never moves onto a part still to pick', () => {
  const cup = { left: 900, top: 300, right: 1100, bottom: 500 }, box = { left: 300, top: 300, right: 500, bottom: 500 };
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: box, picked: false }]), false, 'the box is still to pick: no free side, the panel stays');
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: { left: 300, top: 300, right: 400, bottom: 400 }, picked: true }]), true, 'both picked, the box smaller: it moves off the cup, as HA-16 did');
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: box, picked: true }]), false, 'both picked and as much in the way on either side: it stays');
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: { left: 600, top: 300, right: 800, bottom: 500 }, picked: false }]), true, 'the box in the free middle: it moves');
});

test('HA-22: the panel moves off a part still to pick when the other side is free of them', () => {
  const box = { left: 950, top: 250, right: 1150, bottom: 450 }, cup = { left: 600, top: 300, right: 800, bottom: 500 };
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: box, picked: false }]), true, 'the cup picked in the middle, the box under the panel: it frees the box');
  assert.equal(panelClearMove(right, left, [{ rect: { left: 300, top: 300, right: 500, bottom: 500 }, picked: true }, { rect: box, picked: false }]), true, 'a picked part there counts less than a part still to pick here');
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }]), false, 'nothing under either side: it stays');
  assert.equal(panelClearMove(right, left, [{ rect: { left: 100, top: 100, right: 1150, bottom: 750 }, picked: true }]), false, 'one part across the whole view: no gain');
  assert.equal(panelClearMove(right, left, []), false);
  assert.equal(panelClearMove(null, left, [{ rect: box, picked: false }]), false);
});

test('HA-22: the wiring: every shown part counts, picks are remembered per panel, the same pick events (Mate, Gusset, Weld at faces, fillet)', () => {
  const module = read('./src/viewFreeArea.js');
  assert.match(module, /if \(panelClearMove\(here, there, bodies\)\) slot\.dataset\.side = onLeft \? 'right' : 'left';/);
  assert.match(module, /for \(const \[key, mesh\] of meshes\(\)\) \{ const rect = shown\(mesh\) \? outline\(mesh\) : null; if \(rect\) bodies\.push\(\{ rect, picked: pickedIds\.has\(key\), last: key === id \}\); \}/);
  assert.match(module, /if \(slot\.firstElementChild !== panelNow\) \{ panelNow = slot\.firstElementChild; pickedIds\.clear\(\); \}/, 'a new panel starts with no picks');
  assert.match(module, /\['mt-point-picked', 'mt-face-picked'\]/);
  const view3d = read('./src/ThreeWireframe.jsx');
  assert.match(view3d, /new CustomEvent\('mt-point-picked', \{ detail: \{ kind: found\.kind, point: found\.point, direction: found\.direction, objectId:/, 'face and edge picks name the part');
});

// Hands-on HA-23 (2026-12-08): the Mate note sat at 40px, under the pick-mode bar (46px) and the breadcrumbs (8px): it goes below them
test('HA-23: the note goes below the bars at the top of the view', () => {
  const crumbs = { left: 450, top: 8, right: 750, bottom: 34 }, modes = { left: 500, top: 46, right: 700, bottom: 72 };
  const span = freeSpan(view, [browser], { top: 40, bottom: 62 });
  assert.equal(noteTop(view, [crumbs, modes], span, 40, 22), 72 + 5, 'just below the pick-mode bar');
  assert.equal(noteTop(view, [crumbs], span, 40, 22), 40, 'the breadcrumbs end above it: it stays');
  assert.equal(noteTop(view, [{ left: 1000, top: 10, right: 1190, bottom: 150 }], { from: 260, to: 900 }, 40, 22), 40, 'a bar outside its stretch does not count');
  assert.equal(noteTop(view, [{ left: 400, top: 30, right: 800, bottom: 60 }, { left: 400, top: 62, right: 800, bottom: 90 }], span, 40, 22), 95, 'pushed past one bar, then the next');
  assert.equal(noteTop(view, [{ left: 0, top: 500, right: 1200, bottom: 560 }], span, 40, 22), 40, 'a bar low in the view does not count');
  assert.equal(noteTop(view, [{ left: 0, top: 30, right: 1200, bottom: 700 }], span, 40, 22), 400, 'never lower than the middle of the view');
  const spot = noteSpot(view, [browser, right], { top: 77, bottom: 99 });
  assert.ok(spot.centre - spot.maxWidth / 2 >= 260 && spot.centre + spot.maxWidth / 2 <= 1200, 'fully inside the free stretch');
});

test('HA-23: the wiring: placeNote reads the top bars and sets the top; the note wraps inside its width', () => {
  const module = read('./src/viewFreeArea.js');
  assert.match(module, /':scope > \.model-crumbs, :scope > \.selection-bar, :scope > \.entity-modes, :scope > \.workspace-warnings'/);
  assert.match(module, /const top = noteTop\(view, viewTopBars\(viewport\), /);
  assert.match(module, /note\.style\.top = `\$\{Math\.round\(top\)\}px`;/);
  assert.match(read('./src/styles.css'), /\.preview-tint-note \{ white-space: normal; width: max-content; box-sizing: border-box;/);
  assert.match(read('./src/previewTintScene.js'), /placeNote\(note, container\)/, 'the one note placed this way');
});

// Hands-on HA-24 (2026-12-08): Break corner on one tray: the tray just picked is still being picked, so the panel never moves onto it
test('HA-24: the part picked last still counts as one to pick', () => {
  const tray = { left: 400, top: 200, right: 1000, bottom: 600 };   // under both the right panel and the left one
  assert.equal(panelClearMove(right, left, [{ rect: tray, picked: true, last: true }]), false, 'more corners to pick on it: the panel stays');
  const cup = { left: 900, top: 300, right: 1100, bottom: 500 };
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true, last: true }]), true, 'HA-16 still holds: off the part just picked when the other side is free');
  assert.equal(panelClearMove(right, left, [{ rect: cup, picked: true }, { rect: { left: 300, top: 300, right: 500, bottom: 500 }, picked: true, last: true }]), false, 'Mate after the second pick: not onto the part just picked');
  const source = readFileSync(new URL('./src/viewFreeArea.js', import.meta.url), 'utf8');
  assert.match(source, /last: key === id/);
});

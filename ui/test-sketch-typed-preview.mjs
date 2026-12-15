// Audit SK-012 (2026-12-08): values typed while drawing drive the preview at once; the box stays where typing started; angles read "30 deg" and "30°".
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { angleBox, typedBoxSpot, typedTab, typedTarget, typedValues } from './src/sketch/sketchTypedPreview.js';

const near = (a, b) => Math.abs(a - b) < 1e-9;
const mm = text => Number(String(text).replace(/\s*mm$/, '')) / 1000;      // a stand-in for the editor's length reader
const at = p => ({ at: p });

test('the typed boxes read lengths in metres and angles in degrees, in any of the ways an angle is written', () => {
  assert.deepEqual(typedValues('line', {}, { start: at([0, 0]) }, ['20', '30 deg'], mm), [0.02, 30]);
  assert.deepEqual(typedValues('line', {}, { start: at([0, 0]) }, ['20 mm', '30°'], mm), [0.02, 30]);
  assert.ok(Number.isNaN(typedValues('line', {}, { start: at([0, 0]) }, ['20', ''], mm)[1]));      // an empty box: the pointer still decides it
  assert.deepEqual(typedValues('arc', { arc: 'centre' }, { centre: at([0, 0]), start: at([1, 0]) }, ['90°'], mm), [90]);
  assert.ok(angleBox('axis', {}, null, 1) && !angleBox('rect', {}, { corner: [0, 0] }, 1));
  assert.ok(Number.isNaN(typedValues('circle', {}, { center: at([0, 0]) }, ['oops'], () => { throw new Error('bad'); })[0]));
});

test('a typed length makes the rubber band that long; the pointer only gives the direction', () => {
  const end = typedTarget('line', {}, { start: at([0, 0]) }, [0.02, NaN], [0.3, 0.4]);
  assert.ok(near(Math.hypot(...end), 0.02) && near(end[0] / end[1], 0.75));
  const chained = typedTarget('line', {}, { start: { name: 'p1' } }, [0.01, NaN], [1, 0], name => name === 'p1' ? [0.005, 0] : null);
  assert.ok(near(chained[0], 0.015) && near(chained[1], 0));
});

test('a typed angle locks the direction: with a length it is the whole line, without one the pointer slides along it', () => {
  const locked = typedTarget('line', {}, { start: at([0, 0]) }, [0.02, 90], [0.5, -0.5]);     // pointer down and right, angle says up
  assert.ok(near(locked[0], 0) && near(locked[1], 0.02));
  const sliding = typedTarget('line', {}, { start: at([0, 0]) }, [NaN, 0], [0.03, 0.7]);
  assert.ok(near(sliding[0], 0.03) && near(sliding[1], 0));
});

test('rectangle, circle, arc, polygon and slot previews take the typed size', () => {
  const rect = typedTarget('rect', {}, { corner: [0, 0] }, [0.05, NaN], [-0.01, 0.02]);       // width typed, to the pointer's side; height from the pointer
  assert.ok(near(rect[0], -0.05) && near(rect[1], 0.02));
  const both = typedTarget('rect', {}, { corner: [0, 0] }, [0.05, 0.03], [0.01, -0.01]);
  assert.ok(near(both[0], 0.05) && near(both[1], -0.03));
  const centred = typedTarget('rect', { rect: 'centre' }, { corner: [0, 0] }, [0.04, 0.02], [1, 1]);      // the whole width typed: half each side
  assert.ok(near(centred[0], 0.02) && near(centred[1], 0.01));
  const circle = typedTarget('circle', {}, { center: at([0, 0]) }, [0.01], [0, -2]);
  assert.ok(near(circle[0], 0) && near(circle[1], -0.01));
  const sweep = typedTarget('arc', { arc: 'centre' }, { centre: at([0, 0]), start: at([0.01, 0]) }, [90], [5, 5]);
  assert.ok(near(sweep[0], 0) && near(sweep[1], 0.01));
  assert.equal(typedTarget('arc', { arc: 'centre' }, { centre: at([0, 0]), start: at([0.01, 0]) }, [400], [5, 5]), null);
  const chord = typedTarget('arc', {}, { a: at([0, 0]) }, [0.02], [0, 1]);
  assert.ok(near(chord[1], 0.02));
  const polygon = typedTarget('polygon', {}, { center: at([0, 0]) }, [0.02], [1, 0]);
  assert.ok(near(polygon[0], 0.02));
  const slot = typedTarget('slot', {}, { first: at([0, 0]) }, [0.04], [0, -1]);
  assert.ok(near(slot[1], -0.04));
  assert.equal(typedTarget('circle', {}, { center: at([0, 0]) }, [NaN], [1, 0]), null);       // nothing usable typed: the pointer as before
});

test('X or Y typed alone: the other follows the pointer', () => {
  assert.deepEqual(typedTarget('point', {}, null, [0.01, NaN], [0.5, 0.25]), [0.01, 0.25]);
});

test('the box stays where typing started, and Tab goes round its boxes', () => {
  assert.deepEqual(typedBoxSpot({ x: 50, y: 60 }, { w: 800, h: 600 }), { left: 66, top: 76 });
  const focused = [];
  const boxes = [0, 1].map(i => ({ focus: () => focused.push(i), select() {} }));
  const form = { querySelectorAll: () => boxes };
  boxes.forEach(box => { box.form = form; });
  let prevented = false;
  typedTab({ key: 'Tab', shiftKey: false, currentTarget: boxes[1], preventDefault: () => { prevented = true; } });
  assert.deepEqual(focused, [0]); assert.ok(prevented);
  const editor = readFileSync(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
  assert.match(readFileSync(new URL('./src/sketch/TypedHud.jsx', import.meta.url), 'utf8'), /style=\{typedBoxSpot\(typed\.at \|\| cursor, size\)\}/);      // the box moved out of the editor (audit SK-046)       // pinned to where typing started
  assert.match(editor, /const cursor = typedCursor\(shown\)/);                          // the preview runs to the typed point
  assert.match(readFileSync(new URL('./src/sketch/sketchFinishTyped.js', import.meta.url), 'utf8'), /readLineAngle\(second/);                                          // Enter reads the angle as the preview does (readDegrees, in sketchRelAngle.js since SK-068)      // moved out of the editor (audit SK-046)
});

test('a rectangle placed by typing is held as a clicked one is: the centre one to its centre, a snapped corner to its edge', async () => {
  const { runFinishTyped } = await import('./src/sketch/sketchFinishTyped.js');
  const { ORIGIN, addCentreRectangle, emptySketch, evalDimension } = await import('./src/sketch/sketchModel.js');
  const place = (variants, draft) => {
    let made = null;
    runFinishTyped({ typed: { fields: ['120', '70'] }, tool: 'rect', variants, draft, parameters: [], dimText: text => `${text} mm`, live: { current: { model: emptySketch() } },
      cursorStore: { get: () => ({ world: [0.05, 0.03] }) }, setProblem: text => { throw new Error(text); }, setDraft: () => {}, setTyped: () => {}, commit: model => { made = model; },
      holdCorner: (model, name) => [model, name] });
    return made;
  };
  assert.ok(evalDimension('120 mm', []) > 0);
  const rules = model => model.items.filter(item => !['point', 'line', 'dim'].includes(item.t)).map(item => item.t).sort();
  const typed = place({ rect: 'centre' }, { corner: [0, 0], name: ORIGIN });
  assert.deepEqual(rules(typed), rules(addCentreRectangle(emptySketch(), [0, 0], [0.06, 0.035], ORIGIN)));
  assert.equal(typed.dims.length, 2);
  assert.match(readFileSync(new URL('./src/sketch/sketchFinishTyped.js', import.meta.url), 'utf8'), /holdCorner\(cur, draft\.name, draft\.corner, draft\.onEdges\)/);
});

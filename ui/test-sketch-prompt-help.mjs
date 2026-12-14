// Audit SK-003 (2026-12-08): the dimension value box shows one short line, with what can be typed behind a '?' button.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { promptHelp } from './src/sketch/sketchDimKinds.js';

test('a line dimension reads as one line, with no double stop', () => {
  const help = promptHelp({ a: 'p1', b: 'p2', line: 'L1', kind: 'dx', text: '20 mm' });
  assert.equal(help.line, 'Click another line for the angle between them (or the distance, if parallel).');
  assert.match(help.syntax, /A minus sign puts it on the other side\./);
  for (const text of [help.line, help.syntax]) assert.ok(!/\.\./.test(text), `no '..' in ${text}`);
});

test('every kind of box keeps its context line short and its typing help apart', () => {
  const boxes = [{ pattern: true }, { angleOf: { edge: 'a', from: 'b' } }, { anglePts: { vertex: 'p2', a: 'p1', c: 'p3' } }, { arcAngle: true }, { gapOf: { point: 'p1', line: 'L2' } },
    { betweenOf: { line: 'L1', other: 'L2' } }, { arcLength: true }, { ellipseAxis: true, axis: 'major' }, { a: 'p1', b: 'p2', kind: 'distance' }, { edge: 'C1' }, { index: 3, kind: 'dx' }];
  for (const box of boxes) {
    const help = promptHelp(box);
    assert.ok(help.line.length <= 90, `short line: ${help.line}`);
    assert.ok(help.syntax.length > 0, 'there is typing help behind ?');
    assert.ok(!/\.\./.test(help.line + help.syntax), `no '..': ${help.line} ${help.syntax}`);
  }
  assert.equal(promptHelp({ index: 2, kind: 'dx', a: 'p1', b: 'p2' }).line, '', 'editing a dimension: no next-click teaching');
});

test('the editor shows the line and a ? toggle instead of the paragraph', () => {
  const source = readFileSync(new URL('./src/sketch/DimPromptBox.jsx', import.meta.url), 'utf8');      // the box moved out of the editor (audit SK-046)
  assert.match(source, /promptHelp\(prompt\)/);
  assert.match(source, /className="sk-help-q"/);
  assert.ok(!source.includes("'. A minus sign puts it on the other side.'"), 'the old joined paragraph is gone');
});

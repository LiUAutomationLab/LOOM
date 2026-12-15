// Inspect's drawing settings are edits of the drawing's MT source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { annotationOn, withAnnotation, addView, freeLetter, freeViewName, removeView, setSheetField, sheetField, standardViews, viewsOf } from './src/drawing/drawingSource.js';

const SOURCE = `MT CoverDrawing {
  descriptor { role Document; profile draw; title "A sheet { of } steel; size A0"; }
  // sheet { size A1; }
  sheet { size A3; standard ISO; scale auto; generalTolerance "ISO 2768-m"; }
  views { view V1 front; view V2 top; section A of V1 at x 30 mm; sections none; }
  notes { note "Remove all burrs; break sharp edges."; }
}
`;

test('a setting is read and changed in its own block, never in a string or a comment', () => {
  assert.equal(sheetField(SOURCE, 'size'), 'A3');
  assert.equal(sheetField(SOURCE, 'generalTolerance'), 'ISO 2768-m');
  const next = setSheetField(SOURCE, 'size', 'A2');
  assert.equal(next, SOURCE.replace('sheet { size A3;', 'sheet { size A2;'));
  assert.equal(setSheetField(SOURCE, 'scale', '1:2'), SOURCE.replace('scale auto', 'scale 1:2'));
  assert.equal(setSheetField(SOURCE, 'generalTolerance', 'ISO 2768-f'), SOURCE.replace('2768-m', '2768-f'));
});

test('a setting that is not written yet is added at the end of the block', () => {
  assert.equal(sheetField(setSheetField(SOURCE, 'hidden', 'off'), 'hidden'), 'off');
  assert.match(setSheetField('MT D {\n  sheet {\n    size A3;\n  }\n}', 'hidden', 'off'), /size A3;\n    hidden off;\n  \}/);
  assert.equal(setSheetField('MT D { }', 'size', 'A3'), null);
});

test('views are listed by name, added and removed', () => {
  assert.deepEqual(viewsOf(SOURCE).map(row => [row.id, row.name]), [['V1', 'Front'], ['V2', 'Top'], ['A', 'Section A-A']]);
  assert.equal(freeLetter(SOURCE), 'B'); assert.equal(freeViewName(SOURCE), 'V3');
  const more = addView(SOURCE, 'view V3 iso;');
  assert.deepEqual(viewsOf(more).map(row => row.id), ['V1', 'V2', 'A', 'V3']);
  assert.equal(removeView(more, 'view V3 iso'), SOURCE);
  assert.deepEqual(viewsOf(removeView(SOURCE, 'section A of V1 at x 30 mm')).map(row => row.id), ['V1', 'V2']);
});

test('the standard views replace the views and keep the sections', () => {
  const next = standardViews(SOURCE);
  assert.deepEqual(viewsOf(next).map(row => row.name), ['Front', 'Top', 'Left', 'Isometric', 'Section A-A']);
  assert.match(next, /sections none;/);
});

test('a line goes into the annotations, once, and the block is made when there is none', () => {
  const one = 'drawing D {\n  annotations { dimensions auto; }\n}\n', on = withAnnotation(one, 'inspection on', 'inspection');
  assert.equal(on, 'drawing D {\n  annotations { dimensions auto; inspection on; }\n}\n');
  assert.equal(annotationOn(on, 'inspection'), true);
  const off = withAnnotation(on, 'inspection off', 'inspection');
  assert.equal(off.match(/inspection/g).length, 1);
  assert.equal(annotationOn(off, 'inspection'), false);
  assert.equal(withAnnotation('drawing D {\n}\n', 'datum A at (0, 0, 0)'), 'drawing D {\n  annotations { datum A at (0, 0, 0); }\n}\n');
  assert.match(withAnnotation('drawing D {\r\n  annotations {\r\n    dimensions auto;\r\n  }\r\n}\r\n', 'inspection on'), /auto;\r\n {4}inspection on;\r\n {2}\}/);
});

test('what was put on the sheet by hand is listed and can be taken off again', async () => {
  const { placedLines, withoutAnnotation } = await import('./src/drawing/drawingSource.js');
  const text = 'D {\n  annotations { dimensions auto; dim D1 between (0 mm, 0 mm, 0 mm) and (6 mm, 0 mm, 0 mm) in V1; leader "a; b" at (0 mm, 0 mm, 0 mm) in V1; }\n}';
  assert.deepEqual(placedLines(text).map(row => row.name), ['size D1', 'a; b']);
  const less = withoutAnnotation(text, placedLines(text)[0].line);
  assert.deepEqual(placedLines(less).map(row => row.name), ['a; b']);
  assert.match(less, /dimensions auto; leader/);
});

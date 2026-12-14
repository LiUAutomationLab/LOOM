import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { indexSource, localDiagnostics, unknownNames } from './src/mtSymbols.js';

const SOURCE = `MT Frame {
  descriptor { version "0.1"; usage Instance; }
  methodSignature { value Length width source configuration.width; }
  configuration { parameter Length width domain [0 m,1 m] default 0.5 m; }
  algorithm {
    let List<Length> sizes = [];
    for each piece in [1, 2, 3] { append piece * inputs.width + 2 mm to sizes; }
    let Length half = inputs.width / 2 + widht;   // widht is a typo
    let Real r = cos(90 deg) + sqrt(2);
    if half > lenght { let Length x = half; }
  }
}`;

test('loop variables are indexed as locals', () => {
  assert.ok(indexSource(SOURCE).loops.has('piece'));
});

test('an undeclared name in an algorithm expression is flagged; loop variables, units, calls and namespaces are not', () => {
  const names = unknownNames(indexSource(SOURCE)).map(item => SOURCE.slice(item.from, item.to));
  assert.deepEqual(names, ['widht', 'lenght']);
  const all = localDiagnostics(SOURCE, indexSource(SOURCE), new Map());
  assert.equal(all.length, 2);
  assert.match(all[0].message, /widht is not declared/);
});

test('no file in the model library raises a false alarm', () => {
  const root = new URL('../model_library/', import.meta.url).pathname.replace(/^\/(\w:)/, '$1');
  const flagged = [];
  const walk = dir => { for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const at = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(at);
    else if (at.endsWith('.mt')) { const text = fs.readFileSync(at, 'utf8'); for (const item of unknownNames(indexSource(text))) flagged.push(`${path.relative(root, at)}: ${text.slice(item.from, item.to)}`); }
  } };
  walk(root);
  assert.deepEqual(flagged, []);
});

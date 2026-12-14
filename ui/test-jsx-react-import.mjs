import assert from 'node:assert/strict';
import test from 'node:test';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

// Live check 2026-12-08 (SK-010): ArcConditionSwitch.jsx used JSX without importing React, and the build here uses the classic JSX runtime
// (React.createElement), so the sketch editor stopped with "React is not defined" the first time a circle-to-circle distance was placed.
// The build does not catch it: every .jsx file that writes JSX must import React.
const files = dir => readdirSync(dir).flatMap(name => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? files(path) : /\.jsx$/.test(name) ? [path] : [];
});

test('every .jsx file that writes JSX imports React', () => {
  const missing = files(new URL('./src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')).filter(path => {
    const text = readFileSync(path, 'utf8');
    return /<[A-Za-z>]/.test(text.replace(/\/\/.*$|\/\*[\s\S]*?\*\//gm, '')) && /return\s*\(?\s*<|=>\s*\(?\s*<|<>/.test(text) && !/import\s+(\*\s+as\s+)?React\b/.test(text);
  });
  assert.deepEqual(missing, []);
});

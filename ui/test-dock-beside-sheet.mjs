// The dock (chat, inspect) beside the Documents pages, a refused 3D sketch asked for once (HS-012), and an edge brought in only to be measured.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

test('every page of Documents shows the dock beside it, so the chat does not lie over the sheet', () => {
  const source = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8');
  assert.match(source, /const frame = inner => <main [^\n]*\{inner\}\{assistant\}<\/main>;/);      // the one frame every page is drawn in
  const pages = source.split('\n').filter(line => /^\s*if \(page === '\w+'\) return /.test(line));
  assert.ok(pages.length >= 2);
  for (const line of pages) assert.match(line, /return frame\(/, line.slice(0, 60));
  assert.match(readFileSync('src/styles.css', 'utf8'), /\.workspace\.documents-workspace:has\(> \.inspector\) \{ grid-template-columns: minmax\(0, 1fr\) var\(--dock-width/);
});

test('a refused 3D sketch is asked for again only when it changes', async () => {
  const { solvedSketch3D } = await import('./src/sketch3d/useSketch3DSolve.js'), { solveOnce } = await import('./src/sketch/solveOnce.js');
  const { readSketch3D } = await import('./src/sketch3d/sketch3dModel.js');
  let asked = 0;
  const ask = solveOnce(() => { asked += 1; return Promise.reject(new Error('cannot all be met')); });
  const model = size => readSketch3D(['point a 0mm 0mm 0mm', 'point b 10mm 0mm 0mm', 'line l a b', 'dim distance a b #0'], { dims: [size] });
  for (let i = 0; i < 20; i++) assert.equal(await solvedSketch3D(model('20 mm'), [], {}, ask), null);
  assert.equal(asked, 1);
  await solvedSketch3D(model('30 mm'), [], {}, ask);
  assert.equal(asked, 2);
});

test('an edge the Dimension tool brings in is construction: no open line of the profile (DM-134)', () => {
  const click = readFileSync('src/sketch/SketchEditor.jsx', 'utf8').split('const partClick = ')[1].split('const measureTo = ')[0];
  assert.match(click, /profile: !measure,/);
  assert.match(click, /brought\.reads, !measure\)/);
});

test('the Dimension tool: a line, then a point measures from one to the other; Ctrl places the value of the line', async () => {
  const { build } = await import('esbuild');
  const { outputFiles: [bundle] } = await build({ entryPoints: ['src/sketch/sketchClick.js'], bundle: true, write: false, format: 'esm', platform: 'node', jsx: 'automatic', logLevel: 'error', loader: { '.css': 'empty', '.svg': 'empty' }, external: ['react', 'react-dom'] });
  globalThis.window ??= { addEventListener() {}, location: {} };
  const { runClick } = await import(`data:text/javascript;base64,${Buffer.from(bundle.text.replace(/from "(react[^"]*)"/g, (_, name) => `from "${import.meta.resolve(name)}"`)).toString('base64')}`), { pointAt, readSketch } = await import('./src/sketch/sketchModel.js');
  const model = readSketch(['point a 0mm 0mm', 'point b 0mm 50mm', 'point c 40mm 10mm', 'line l1 a b'], []);
  const click = (noAuto, name = 'c') => {
    const placed = [], at = { x: 0, y: 0, world: [0.04, 0.01], point: { name, ...pointAt(model, name) }, noAuto };
    runClick({ live: { current: { model } }, tool: 'dimension', CONSTRAINT_TOOLS: [], palette: {}, session: {}, meshes: [], variants: {}, draft: { placing: { line: 'l1', a: 'a', b: 'b', kind: 'distance' } }, nearestEdge: () => null, setDraft: row => row && placed.push(row), setProblem() {}, setPrompt() {},
      startPlacing: row => placed.push(row), askDimension: () => placed.push('own length'), dimensionTarget: () => null, placedTarget: () => ({}) }, at);
    return placed;
  };
  assert.deepEqual(click(false), [{ a: 'c', b: 'a', kind: 'dx', toLine: 'l1' }]);
  assert.ok(!click(true).some(row => row.toLine));
  assert.ok(!click(false, 'b').some(row => row.toLine), 'its own end places it');
});

test('a neighbour seen while a part is edited in its place is not asked for its steps', async () => {
  const { builtHere } = await import('./src/faceMakers.js');
  assert.equal(builtHere('context:geometry_mt_outputs.carrier', 'output Solid solid source a.b;'), false);
});

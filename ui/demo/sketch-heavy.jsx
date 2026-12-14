// P3: the sketch editor alone, on a 500-edge sketch, with no server: the solve answers "solved, nothing moved". Used by
// ui/test-sketch-pointer-renders.mjs to count what a pointer move renders and how long React takes over it.
import React, { Profiler } from 'react';
import ReactDOM from 'react-dom/client';
import '../src/styles.css';
import { installSettings } from '../src/applySettings.js';
import SketchEditor from '../src/sketch/SketchEditor.jsx';
import { sketchRenders } from '../src/sketch/pointerStore.jsx';
import { addEdge, addPoint, emptySketch } from '../src/sketch/sketchModel.js';

installSettings();
const realFetch = window.fetch.bind(window);
window.fetch = (path, options) => String(path).startsWith('/api/')
  ? Promise.resolve(new Response(JSON.stringify(String(path).startsWith('/api/sketch/solve') ? { solved: true, failed: [], redundant: [], points: {}, radii: {}, samples: {} } : {}), { headers: { 'Content-Type': 'application/json' } }))
  : realFetch(path, options);

const count = Number(new URLSearchParams(location.search).get('edges') || 500);
let model = emptySketch();
for (let i = 0; i < count; i++) {      // the same sheet of short lines and small circles as ui/test-sketch-heavy.mjs
  const x = (i % 25) * 0.01, y = Math.floor(i / 25) * 0.01;
  let a, b, c;
  [model, a] = addPoint(model, x, y); [model, b] = addPoint(model, x + 0.008, y + 0.003);
  if (i % 5 === 0) { [model, c] = addPoint(model, x + 0.004, y); [model] = addEdge(model, 'circle', { c, r: 0.002 }); } else [model] = addEdge(model, 'line', { a, b });
}
const session = { title: 'Heavy', name: 'sketch1', entities: [], dimensions: [], angles: [], plane: { normal: [0, 0, 1], origin: [0, 0, 0] },
  checkpoint: { model, history: [], future: [], holds: {} } };
const commits = [];
window.__bench = { commits, renders: sketchRenders, reset() { commits.length = 0; sketchRenders.editor = 0; sketchRenders.pointer = 0; } };
ReactDOM.createRoot(document.getElementById('root')).render(
  <div style={{ position: 'relative', width: 1200, height: 800 }}>
    <Profiler id="sketch" onRender={(id, phase, actual) => commits.push(actual)}>
      <SketchEditor session={session} onFinish={() => {}} onCancel={() => {}} />
    </Profiler>
  </div>,
);

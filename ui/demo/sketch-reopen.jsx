// The sketch editor alone on a saved sketch, with no server (the solve answers "solved, nothing moved", so a fillet's own points are not
// known yet, as on the first draw after a file opens). Used by ui/test-sketch-reopen-derived.mjs.
import React from 'react';
import ReactDOM from 'react-dom/client';
import '../src/styles.css';
import { installSettings } from '../src/applySettings.js';
import SketchEditor from '../src/sketch/SketchEditor.jsx';

installSettings();
const realFetch = window.fetch.bind(window);
window.fetch = (path, options) => String(path).startsWith('/api/')
  ? Promise.resolve(new Response(JSON.stringify(String(path).startsWith('/api/sketch/solve') ? { solved: true, failed: [], redundant: [], points: {}, radii: {}, samples: {} } : {}), { headers: { 'Content-Type': 'application/json' } }))
  : realFetch(path, options);

const session = { title: 'Reopened', name: 'sketch1', plane: { normal: [0, 0, 1], origin: [0, 0, 0] }, angles: [], dimensions: ['100 mm', '60 mm', '8 mm', '5 mm'],
  entities: ['point p1 -50mm -30mm', 'point p2 50mm -30mm', 'point p3 50mm 30mm', 'point p4 -50mm 30mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1',
    'fillet f1 l3 l4 #2', 'fillet f2 l2 l3 #2', 'circle c1 f2.c 2.5mm', 'dim diameter c1 #3 at -25.2mm 33.6mm'] };
ReactDOM.createRoot(document.getElementById('root')).render(
  <div style={{ position: 'relative', width: 1200, height: 800 }}><SketchEditor session={session} onFinish={() => {}} onCancel={() => {}} /></div>,
);

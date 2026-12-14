// P8: frame times on a VISIBLE window (real Chrome, headed, GPU on), so requestAnimationFrame runs at the screen's rate and the 3D view
// really draws. Three scenarios:
//   orbit   drag-rotate the 3D view of the Bicycle for about 3 s
//   sketch  move the mouse over a 500-edge sketch (Select tool hovering, then the Line tool with its ghost following the pointer)
//   edit    change the Bicycle's wheelbase and time it until the new geometry is drawn, with the frame stalls on the way
//   all     the three in turn
// Each run records the rAF frame intervals from a loop injected in the page (median, p95, max, frames over 33 ms), the long tasks and
// long animation frames (with the script each one ran), and one extra run per scenario is traced with Chrome's tracing (CPU samples
// included); the trace's long tasks are attributed to source lines through the build's source maps when ui/dist has them
// (build with `npx vite build --sourcemap` to get names instead of minified ones).
//
//   node measure-frames.mjs http://127.0.0.1:3142/ orbit [--runs 3] [--trace-dir <dir>] [--json <file>]
//   node measure-frames.mjs http://127.0.0.1:3142/ sketch --make-sketch <library root>   (writes User Library/SketchHeavy/SketchHeavy.mt)
//
//   node measure-frames.mjs <url> orbit --uncapped   (no vsync and no frame cap: the frame interval is then the work a frame took)
//   node measure-frames.mjs --analyse <trace.json> [--frames N]   (read a saved trace again)
//
// The edit scenario changes the model's draft in the open Studio (the file on disk is not saved; it puts the value back at the end); still,
// run it against a server whose --library-root is a copy, and --make-sketch writes into that copy. Options: --model <library path> (default User Library/Bicycle/Bicycle.mt), --sketch-model <path>,
// --param <name> (default wheelbase), --values 1.03,1.06,1.09 (metres), --dist <ui/dist folder for source maps>.
import { chromium } from 'playwright-core';
import { mkdirSync, readFileSync, writeFileSync, existsSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';

const here = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const option = (name, fallback) => { const at = argv.indexOf(`--${name}`); return at >= 0 ? argv[at + 1] : fallback; };
const url = argv[0] || 'http://127.0.0.1:3142/';
const scenario = argv[1] && !argv[1].startsWith('--') ? argv[1] : 'all';
const runs = Number(option('runs', 3));
const uncapped = argv.includes('--uncapped');   // no vsync, no frame-rate cap: a frame interval is then the time the frame really took
const traceDir = option('trace-dir', join(tmpdir(), 'mt-frame-traces'));   // traces are tens of MB: kept out of the repository
const jsonOut = option('json', '');
const bikePath = option('model', 'User Library/Bicycle/Bicycle.mt');
const sketchPath = option('sketch-model', 'User Library/SketchHeavy/SketchHeavy.mt');
const param = option('param', 'wheelbase');
const values = option('values', '1.03,1.06,1.09').split(',').map(Number);
const distDir = option('dist', join(here, 'dist'));

// ---- the heavy sketch: 500 edges like ui/demo/sketch-heavy.jsx, but closed (a sketch must close), as an MT model ----
const makeSketch = root => {
  const lines = [];
  let p = 0, l = 0, c = 0;
  // a sketch must close: 100 small rectangles (400 lines) and 100 small circles, on a 20 x 10 grid
  for (let i = 0; i < 200; i++) {
    const x = (i % 20) * 12, y = Math.floor(i / 20) * 10;
    if (i % 2) { lines.push(`"point p${++p} ${x + 4}mm ${y + 2}mm"`, `"circle c${++c} p${p} 2.5mm"`); continue; }
    const first = p + 1;
    for (const [dx, dy] of [[0, 0], [9, 0], [9, 5], [0, 5]]) lines.push(`"point p${++p} ${x + dx}mm ${y + dy}mm"`);
    for (let k = 0; k < 4; k++) lines.push(`"line l${++l} p${first + k} p${first + (k + 1) % 4}"`);
  }
  const text = `MT SketchHeavy {
  descriptor { usage Template; }
  naturalLanguage { summary "P8 frame-time bench: one sketch of 100 small rectangles (400 lines) and 100 small circles."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_xy.plane;
    sketch1.entities = [
      ${lines.join(',\n      ')}
    ];
    sketch1.dimensions = [];
  }
}
`;
  const folder = join(root, 'User Library', 'SketchHeavy');
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, 'SketchHeavy.mt'), text);
  console.log(`wrote ${join(folder, 'SketchHeavy.mt')}`);
};
if (option('make-sketch')) { makeSketch(option('make-sketch')); if (!/^https?:/.test(argv[0] || '')) process.exit(0); }

// ---- numbers ----
const pct = (sorted, q) => sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] : 0;
const r1 = value => Math.round(value * 10) / 10;
let vsync = 0;   // the idle frame interval of this screen, measured first; a frame over 1.5 of it missed at least one refresh
function frameStats(stamps) {
  const gaps = stamps.slice(1).map((t, i) => t - stamps[i]);
  const sorted = [...gaps].sort((a, b) => a - b);
  const span = stamps.length > 1 ? stamps.at(-1) - stamps[0] : 0;
  return { frames: gaps.length, fps: span ? r1(gaps.length * 1000 / span) : 0, median: r1(pct(sorted, 0.5)), p95: r1(pct(sorted, 0.95)), max: r1(sorted.at(-1) || 0),
    over33: gaps.filter(g => g > 33.4).length, over50: gaps.filter(g => g > 50).length, missed: vsync ? gaps.filter(g => g > 1.5 * vsync).length : 0 };
};

// ---- the page side: a rAF loop, long tasks, long animation frames, scene-update stamps ----
const pageProbe = () => {
  const fm = window.__fm = { on: false, t: [], lt: [], loaf: [], stats: [], painted: [], mark: 0 };
  fm.draws = 0;   // WebGL draw calls, counted while a run is on
  for (const proto of [window.WebGL2RenderingContext?.prototype, window.WebGLRenderingContext?.prototype].filter(Boolean))
    for (const name of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'drawRangeElements']) {
      const real = proto[name]; if (!real) continue;
      proto[name] = function (...args) { if (fm.on) fm.draws++; return real.apply(this, args); };
    }
  let generation = 0;   // one loop at a time: a loop left from the previous run stops at its next frame
  fm.start = () => { fm.t = []; fm.lt = []; fm.loaf = []; fm.draws = 0; fm.on = true; const mine = ++generation; const loop = ts => { if (!fm.on || mine !== generation) return; fm.t.push(ts); requestAnimationFrame(loop); }; requestAnimationFrame(loop); performance.mark('fm-start'); };
  fm.stop = () => { fm.on = false; generation++; performance.mark('fm-end'); return { t: fm.t, lt: fm.lt, loaf: fm.loaf, draws: fm.draws }; };
  try { new PerformanceObserver(list => { if (fm.on) for (const e of list.getEntries()) fm.lt.push([e.startTime, e.duration]); }).observe({ type: 'longtask' }); } catch { /* not supported */ }
  try {
    new PerformanceObserver(list => { if (fm.on) for (const e of list.getEntries()) fm.loaf.push({ start: e.startTime, duration: e.duration, blocking: e.blockingDuration, render: e.renderStart ? e.startTime + e.duration - e.renderStart : 0,
      scripts: (e.scripts || []).map(s => ({ invoker: s.invoker, fn: s.sourceFunctionName, src: (s.sourceURL || '').split('/').pop(), char: s.sourceCharPosition, duration: Math.round(s.duration), layout: Math.round(s.forcedStyleAndLayoutDuration || 0) })) }); })
      .observe({ type: 'long-animation-frame' });
  } catch { /* not supported */ }
  window.addEventListener('mt-scene-stats', () => { const at = performance.now(); fm.stats.push(at); requestAnimationFrame(() => requestAnimationFrame(ts => fm.painted.push([at, ts]))); }, true);
  window.addEventListener('keydown', event => { if (event.key === 'Enter') fm.mark = performance.now(); }, true);
};

// ---- trace analysis: long tasks on the renderer main thread, self time by event, CPU samples by source line ----
let SourceMapConsumer = null, mapCache = null;
try { const module = await import('source-map-js'); SourceMapConsumer = module.SourceMapConsumer || module.default?.SourceMapConsumer; } catch { /* names stay minified */ }
const loadMaps = () => {
  if (mapCache) return mapCache;
  mapCache = new Map();
  const assets = join(distDir, 'assets');
  if (!SourceMapConsumer || !existsSync(assets)) return mapCache;
  for (const name of readdirSync(assets)) if (name.endsWith('.js.map')) {
    try { mapCache.set(name.slice(0, -4), new SourceMapConsumer(JSON.parse(readFileSync(join(assets, name), 'utf8')))); } catch { /* skip */ }
  }
  return mapCache;
};

const analyseTrace = (file, windowStartMs = 0) => {
  const maps = loadMaps();
  const where = frame => {
    const base = (frame.url || '').split('/').pop();
    const map = maps.get(base);
    if (map && frame.lineNumber >= 0) {
      const o = map.originalPositionFor({ line: frame.lineNumber + 1, column: frame.columnNumber });
      if (o.source) return `${o.source.replace(/^.*?src\//, 'src/').replace(/^.*node_modules\//, '')}:${o.line} ${o.name || frame.functionName || ''}`.trim();
    }
    return `${frame.functionName || '(anonymous)'} ${base}${frame.lineNumber >= 0 ? ':' + (frame.lineNumber + 1) + ':' + frame.columnNumber : ''}`.trim();
  };
  const raw = JSON.parse(readFileSync(file, 'utf8'));
  const events = raw.traceEvents || raw;
  const main = events.find(e => e.name === 'thread_name' && e.args?.name === 'CrRendererMain' && events.some(x => x.pid === e.pid && x.tid === e.tid && x.name === 'RunTask' && x.dur > 1000));
  if (!main) return { longTasks: [], note: 'no renderer main thread found' };
  const onMain = events.filter(e => e.pid === main.pid && e.tid === main.tid && e.ph === 'X' && e.dur !== undefined).sort((a, b) => a.ts - b.ts || b.dur - a.dur);
  const mark = name => events.filter(e => e.name === name && e.pid === main.pid).map(e => e.ts).sort((a, b) => a - b);
  const from = mark('fm-start').at(-1) ?? onMain[0]?.ts ?? 0, to = mark('fm-end').filter(t => t > from)[0] ?? Infinity;
  // long tasks, less the CPU profiler's own start and stop (one V8.InvokeApiInterruptCallbacks of hundreds of ms)
  const profilerOnly = task => onMain.some(e => e.name === 'V8.InvokeApiInterruptCallbacks' && e.ts >= task.ts && e.dur > task.dur * 0.8);
  const tasks = onMain.filter(e => e.name === 'RunTask' && e.dur > 50000 && !profilerOnly(e));
  // CPU samples on the main thread
  const profile = events.find(e => e.name === 'Profile' && e.pid === main.pid && e.tid === main.tid);
  const nodes = new Map(), samples = [];
  if (profile) {
    let t = profile.args.data.startTime;
    for (const chunk of events.filter(e => e.name === 'ProfileChunk' && e.pid === main.pid && e.id === profile.id)) {
      const data = chunk.args.data, cpu = data.cpuProfile || {};
      for (const node of cpu.nodes || []) nodes.set(node.id, node);
      (cpu.samples || []).forEach((id, i) => { t += (data.timeDeltas || [])[i] || 0; samples.push([t, id]); });
    }
  }
  const label = e => e.name === 'FunctionCall' ? `FunctionCall ${where({ functionName: e.args?.data?.functionName, url: e.args?.data?.url, lineNumber: (e.args?.data?.lineNumber ?? 0) - 1, columnNumber: e.args?.data?.columnNumber ?? 0 })}`
    : e.name === 'EventDispatch' ? `EventDispatch ${e.args?.data?.type}` : e.name === 'TimerFire' ? 'TimerFire' : e.name;
  const longTasks = tasks.map(task => {
    const inside = onMain.filter(e => e !== task && e.ts >= task.ts && e.ts + e.dur <= task.ts + task.dur);
    // self time per event: its duration less its direct children's
    const self = new Map(), stack = [];
    for (const e of inside) {
      while (stack.length && stack.at(-1).ts + stack.at(-1).dur <= e.ts) stack.pop();
      if (stack.length) stack.at(-1).childDur = (stack.at(-1).childDur || 0) + e.dur;
      stack.push(e);
    }
    for (const e of inside) { const key = label(e); self.set(key, (self.get(key) || 0) + e.dur - (e.childDur || 0)); }
    // CPU samples in the task, by leaf frame and by the first app frame on the stack
    const leaf = new Map(), app = new Map();
    const inTask = samples.filter(([t]) => t >= task.ts && t <= task.ts + task.dur);
    for (const [, id] of inTask) {
      let node = nodes.get(id);
      const top = node?.callFrame; if (top) { const key = where(top); leaf.set(key, (leaf.get(key) || 0) + 1); }
      while (node && !/\/assets\/index/.test(node.callFrame?.url || '')) node = nodes.get(node.parent);
      // the stack is walked from the leaf up: the first frame in the app bundle names the app code responsible
      if (node) { const key = where(node.callFrame); app.set(key, (app.get(key) || 0) + 1); }
    }
    const top = (map, n, scale = 1) => [...map].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => [k, r1(v * scale)]);
    const sampleMs = inTask.length ? task.dur / 1000 / inTask.length : 0;
    return { at: r1((task.ts - from) / 1000), ms: r1(task.dur / 1000), selfMs: top(self, 6, 0.001), leafMs: top(leaf, 6, sampleMs), appMs: top(app, 6, sampleMs) };
  });
  // where the time goes over the measured run (between the page's fm-start and fm-end marks): main-thread work by kind, and the GPU process
  const within = e => e.ts >= from && e.ts + e.dur <= to;
  const frames = events.filter(e => e.pid === main.pid && e.tid === main.tid && e.name === 'FireAnimationFrame' && within(e)).length;
  const sum = list => r1(list.reduce((s, e) => s + e.dur, 0) / 1000);
  const kinds = { pointer: e => e.name === 'EventDispatch' && /^(pointer|mouse)/.test(e.args?.data?.type || ''), animationFrame: e => e.name === 'FireAnimationFrame',
    style: e => e.name === 'UpdateLayoutTree', layout: e => e.name === 'Layout', prePaint: e => e.name === 'PrePaint', paint: e => e.name === 'Paint', layerize: e => e.name === 'Layerize',
    commit: e => e.name === 'Commit', gc: e => /^(MinorGC|MajorGC|V8\.GC_SCAVENGER|V8\.GC_MARK_COMPACTOR)$/.test(e.name), timers: e => e.name === 'TimerFire', fetchReply: e => e.name === 'XHRReadyStateChange' || e.name === 'ResourceReceivedData' };
  const windowed = onMain.filter(within);
  const busy = { runTasks: sum(windowed.filter(e => e.name === 'RunTask')) };
  for (const [kind, test] of Object.entries(kinds)) busy[kind] = sum(windowed.filter(test));
  const gpuThread = events.find(e => e.name === 'thread_name' && e.args?.name === 'CrGpuMain');
  const gpuMs = gpuThread ? sum(events.filter(e => e.pid === gpuThread.pid && e.tid === gpuThread.tid && e.ph === 'X' && e.name === 'RunTask' && within(e))) : null;
  const span = to === Infinity ? 0 : r1((to - from) / 1000);
  // CPU samples over the run: the app code (first frame in the app bundle, walking up from the leaf) and the leaf itself
  const app = new Map(), leaf = new Map(), inRun = samples.filter(([t]) => t >= from && t <= to);
  const sampleMs = inRun.length > 1 ? (inRun.at(-1)[0] - inRun[0][0]) / 1000 / (inRun.length - 1) : 0;
  for (const [, id] of inRun) {
    let node = nodes.get(id);
    const name = node?.callFrame?.functionName;
    if (!node || name === '(idle)' || name === '(program)') continue;
    const l = where(node.callFrame); leaf.set(l, (leaf.get(l) || 0) + 1);
    // the outermost app frame below the browser's own entry: names the feature (the render loop, a pointer handler, the help figure)
    let outer = null;
    for (; node; node = nodes.get(node.parent)) if (/\/assets\/index/.test(node.callFrame?.url || '')) outer = node;
    const key = outer ? where(outer.callFrame) : '(not app code)'; app.set(key, (app.get(key) || 0) + 1);
  }
  const top = (map, n) => [...map].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => [k, r1(v * sampleMs)]);
  return { longTasks, busy: { spanMs: span, rafCallbacks: frames, mainMs: busy, gpuMainMs: gpuMs, entryMs: top(app, 8), leafMs: top(leaf, 10) } };
};

// node measure-frames.mjs --analyse <trace.json> [--frames N]: read a saved trace again
if (option('analyse')) {
  const result = analyseTrace(option('analyse'));
  printTrace({ stats: { frames: Number(option('frames', 0)) || 0, median: '-', p95: '-', max: '-', over33: '-' }, trace: option('analyse'), ...result });
  process.exit(0);
}

// ---- the browser ----
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: false,
  args: ['--window-size=1600,980', '--window-position=0,0', '--disable-renderer-backgrounding', '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--ignore-gpu-blocklist', ...(uncapped ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])],
});
const results = { url, when: new Date().toISOString(), uncapped, scenarios: {} };
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

const newPage = async () => {
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  await page.addInitScript(pageProbe);
  return page;
};
const openModel = async (page, path) => {
  await page.goto(url);
  await page.getByText(/^projects$/i).first().click();
  await page.waitForTimeout(500);
  await page.getByText(path.split('/').at(-2), { exact: true }).first().click();
  // a project of several files lists each by its path; a one-file project shows the file as "<name> main"
  const byPath = page.locator('button', { hasText: path }).first();
  if (await byPath.isVisible({ timeout: 3000 }).catch(() => false)) await byPath.click();
  else await page.locator('button', { hasText: new RegExp(`^${path.split('/').at(-1).replace(/\.mt$/, '')}\\s*main`) }).first().click();
  const t0 = Date.now();
  await page.waitForFunction(() => (document.querySelector('.status-extra')?.innerText || '').trim().length > 0 && !/Building solids|^Drawing$/m.test(document.body.innerText), null, { timeout: 300000, polling: 250 });   // the build is done and drawn
  await page.waitForTimeout(2000);
  return Date.now() - t0;
};
const gpu = page => page.evaluate(() => { try { const gl = document.createElement('canvas').getContext('webgl2'), info = gl.getExtension('WEBGL_debug_renderer_info'); return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); } catch { return ''; } });
// the frame budget: the screen's refresh when capped; 60 Hz when uncapped (a frame over 25 ms would then miss a 60 Hz refresh)
const settleVsync = async page => { if (!vsync) { const idle = await measure(page, () => pause(1500)); vsync = uncapped ? 1000 / 60 : idle.median; } };

const measure = async (page, act) => {
  await page.evaluate(() => window.__fm.start());
  const started = await page.evaluate(() => performance.now());
  await act();
  const data = await page.evaluate(() => window.__fm.stop());
  const longTasks = data.lt.filter(([s]) => s >= started);
  const frames = frameStats(data.t);
  return { ...frames, drawsPerFrame: frames.frames ? Math.round(data.draws / frames.frames) : 0, longTasks: longTasks.length, longTaskMs: r1(longTasks.reduce((s, [, d]) => s + d, 0)), longestTask: r1(Math.max(0, ...longTasks.map(([, d]) => d))),
    loaf: data.loaf.filter(e => e.blocking > 0).sort((a, b) => b.duration - a.duration).slice(0, 3).map(e => ({ ms: r1(e.duration), blocking: r1(e.blocking), scripts: e.scripts.slice(0, 3) })) };
};
const traced = async (page, name, act) => {
  mkdirSync(traceDir, { recursive: true });
  const path = join(traceDir, `${name}.json`);
  await browser.startTracing(page, { path, screenshots: false, categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'disabled-by-default-devtools.timeline.frame', 'v8.execute', 'disabled-by-default-v8.cpu_profiler', 'blink.user_timing', 'toplevel'] });
  await pause(800);   // starting the CPU profiler stalls the page once; keep that out of the run
  const stats = await measure(page, act);
  await browser.stopTracing();
  return { stats, trace: path, ...analyseTrace(path) };
};
const summary = rows => {
  const keys = ['fps', 'median', 'p95', 'max', 'over33', 'missed', 'longTasks', 'longestTask'];
  return Object.fromEntries(keys.map(k => { const v = rows.map(r => r[k]).sort((a, b) => a - b); return [k, v[Math.floor(v.length / 2)]]; }));
};
const print = (label, rows) => {
  console.log(`\n== ${label}`);
  rows.forEach((r, i) => console.log(`  run ${i + 1}: ${r.frames} frames, ${r.fps} fps, median ${r.median} ms, p95 ${r.p95} ms, max ${r.max} ms, >33 ms: ${r.over33}, missed: ${r.missed}, long tasks ${r.longTasks} (${r.longTaskMs} ms, longest ${r.longestTask}), ${r.drawsPerFrame} draw calls a frame`));
  console.log(`  median of runs: ${JSON.stringify(summary(rows))}`);
};
function printTrace(t) {
  console.log(`  traced run: median ${t.stats.median} ms, p95 ${t.stats.p95}, max ${t.stats.max}, >33: ${t.stats.over33}; trace ${t.trace}`);
  if (t.busy) {
    const n = Math.max(1, t.stats.frames), per = v => r1(v / n * 100) / 100;
    console.log(`    over ${t.busy.spanMs} ms and ${n} frames: main thread busy ${t.busy.mainMs.runTasks} ms (${per(t.busy.mainMs.runTasks)} ms a frame), GPU process ${t.busy.gpuMainMs} ms (${per(t.busy.gpuMainMs || 0)} ms a frame)`);
    console.log(`      main thread a frame (ms): ${Object.entries(t.busy.mainMs).filter(([k]) => k !== 'runTasks').map(([k, v]) => `${k} ${per(v)}`).join(', ')}; ${t.busy.rafCallbacks} rAF callbacks`);
    console.log(`      CPU samples by entry (ms over the run): ${t.busy.entryMs.map(([k, v]) => `${k} ${v}`).join(' | ')}`);
    console.log(`      CPU samples by leaf (ms over the run): ${t.busy.leafMs.map(([k, v]) => `${k} ${v}`).join(' | ')}`);
  }
  for (const task of t.longTasks.slice(0, 8)) {
    console.log(`    long task ${task.ms} ms at +${task.at} ms`);
    console.log(`      self: ${task.selfMs.map(([k, v]) => `${k} ${v}`).join(' | ')}`);
    if (task.appMs.length) console.log(`      app code (samples): ${task.appMs.map(([k, v]) => `${k} ${v}`).join(' | ')}`);
    if (task.leafMs.length) console.log(`      leaf (samples): ${task.leafMs.map(([k, v]) => `${k} ${v}`).join(' | ')}`);
  }
};

// ---- orbit ----
const dragOrbit = async (page, box, ms = 3000) => {
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    const s = (Date.now() - t0) / 1000;
    await page.mouse.move(cx + 220 * Math.sin(s * 2.1), cy + 70 * Math.sin(s * 3.3));
    await pause(8);
  }
  await page.mouse.up();
  await pause(400);
};
const orbit = async () => {
  const page = await newPage();
  const openMs = await openModel(page, bikePath);
  await settleVsync(page);
  const canvas = page.locator('canvas').first();
  const box = await canvas.boundingBox();
  const idle = await measure(page, () => pause(2000));
  const rows = [];
  for (let i = 0; i < runs; i++) rows.push(await measure(page, () => dragOrbit(page, box)));
  const trace = await traced(page, 'orbit', () => dragOrbit(page, box));
  const out = { model: bikePath, openMs, gpu: await gpu(page), canvas: [Math.round(box.width), Math.round(box.height)], idle, runs: rows, summary: summary(rows), traced: trace };
  console.log(`\norbit: ${bikePath}, opened in ${(openMs / 1000).toFixed(1)} s; status bar: ${out.gpu}`);
  console.log(`  idle (no input): ${idle.frames} frames, median ${idle.median} ms, max ${idle.max} ms`);
  print('orbit drag, 3 s', rows);
  printTrace(trace);
  await page.close();
  return out;
};

// ---- sketch ----
const sweepPointer = async (page, box, ms = 3000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    const s = (Date.now() - t0) / 1000;   // a slow zig-zag across the sheet of edges
    await page.mouse.move(box.x + box.width * (0.5 + 0.3 * Math.sin(s * 1.3)), box.y + box.height * (0.5 + 0.3 * Math.sin(s * 2.9)));
    await pause(8);
  }
};
const sketch = async () => {
  const page = await newPage();
  const openMs = await openModel(page, sketchPath);
  await settleVsync(page);
  await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'edit', name: 'sketch1' } })));
  await page.locator('.sketch-editor path.sk-edge').nth(499).waitFor({ timeout: 60000 });
  await page.waitForTimeout(1500);
  const edges = await page.locator('.sketch-editor path.sk-edge').count();
  const sheet = await page.evaluate(() => {   // the bounds of the drawn edges on screen
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const p of document.querySelectorAll('.sketch-editor path.sk-edge')) { const r = p.getBoundingClientRect(); if (!r.width && !r.height) continue; x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom); }
    const panel = document.querySelector('aside.browser-tree')?.getBoundingClientRect();   // the Browser panel floats over the left of the sheet
    if (panel && panel.right > x0) x0 = panel.right + 10;
    return { x: x0, y: y0, width: x1 - x0, height: y1 - y0 };
  });
  const idle = await measure(page, () => pause(2000));
  const cases = {};
  // Select tool: hover only
  await page.keyboard.press('Escape');
  cases.select = [];
  for (let i = 0; i < runs; i++) cases.select.push(await measure(page, () => sweepPointer(page, sheet)));
  // Line tool after the first click: the ghost line follows the pointer
  await page.keyboard.press('l');
  await page.mouse.click(sheet.x + sheet.width * 0.5, sheet.y - 30);
  cases.line = [];
  for (let i = 0; i < runs; i++) cases.line.push(await measure(page, () => sweepPointer(page, sheet)));
  const trace = await traced(page, 'sketch-line', () => sweepPointer(page, sheet));
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
  const out = { model: sketchPath, openMs, edges, gpu: await gpu(page), sheet, idle, cases, summary: Object.fromEntries(Object.entries(cases).map(([k, v]) => [k, summary(v)])), traced: trace };
  console.log(`\nsketch: ${sketchPath}, ${edges} edges; status bar: ${out.gpu}`);
  console.log(`  idle: median ${idle.median} ms, max ${idle.max} ms`);
  print('sketch, Select tool, pointer sweep 3 s', cases.select);
  print('sketch, Line tool with ghost, pointer sweep 3 s', cases.line);
  printTrace(trace);
  await page.close();
  return out;
};

// ---- big edit ----
const edit = async () => {
  const page = await newPage();
  const openMs = await openModel(page, bikePath);
  await settleVsync(page);
  await page.evaluate(() => window.dispatchEvent(new CustomEvent('mt-open-parameters', { detail: { tab: 'parameters' } })));
  const field = page.getByLabel(`${param} expression`);
  await field.waitFor({ timeout: 20000 });
  const original = await field.inputValue();
  const one = async value => {
    await page.evaluate(() => { window.__fm.stats = []; window.__fm.painted = []; performance.clearResourceTimings(); });
    await field.fill(`${value} m`);
    let row;
    const stats = await measure(page, async () => {
      await field.press('Enter');
      // done when a scene update has come after the change, nothing has come for 3 s and no build is running
      const t0 = Date.now();
      for (;;) {
        await pause(250);
        const state = await page.evaluate(() => ({ n: window.__fm.stats.length, last: window.__fm.stats.at(-1) || 0, now: performance.now(), building: /Building solids/.test(document.body.innerText) }));
        if (state.n && !state.building && state.now - state.last > 3000) break;
        if (Date.now() - t0 > 300000) throw new Error('the edit did not finish in 5 minutes');
      }
      row = await page.evaluate(() => {
        const fm = window.__fm;
        const requests = performance.getEntriesByType('resource').filter(e => e.startTime >= fm.mark - 5 && /\/api\//.test(e.name))
          .map(e => ({ api: e.name.replace(/^.*\/api\//, '').split('?')[0], start: Math.round(e.startTime - fm.mark), waiting: Math.round(e.responseStart - e.requestStart), download: Math.round(e.responseEnd - e.responseStart), end: Math.round(e.responseEnd - fm.mark), kB: Math.round((e.encodedBodySize || e.transferSize || 0) / 1024) }));
        const painted = fm.painted.filter(([at]) => at >= fm.mark);
        return { meshes: document.querySelector('[data-mesh-updates]')?.dataset.meshUpdates || '', updates: painted.length, firstUpdateMs: painted.length ? Math.round(painted[0][0] - fm.mark) : null, onScreenMs: painted.length ? Math.round(painted.at(-1)[1] - fm.mark) : null, requests };
      });
    });
    return { value, ...row, stats };
  };
  const rows = [];
  for (let i = 0; i < Math.min(runs, values.length - 1); i++) rows.push(await one(values[i]));
  // the last value is the traced run
  mkdirSync(traceDir, { recursive: true });
  const tracePath = join(traceDir, 'edit.json');
  await browser.startTracing(page, { path: tracePath, screenshots: false, categories: ['devtools.timeline', 'disabled-by-default-devtools.timeline', 'v8.execute', 'disabled-by-default-v8.cpu_profiler', 'blink.user_timing', 'toplevel'] });
  await pause(800);
  const tracedRow = await one(values.at(-1));
  await browser.stopTracing();
  const trace = { row: tracedRow, trace: tracePath, ...analyseTrace(tracePath) };
  // put the value back (not measured)
  await field.fill(original); await field.press('Enter');
  await page.waitForTimeout(1000);
  await page.waitForFunction(() => !/Building solids/.test(document.body.innerText), null, { timeout: 300000, polling: 500 });
  const out = { model: bikePath, param, original, openMs, gpu: await gpu(page), runs: rows, traced: trace };
  console.log(`\nedit: ${bikePath} ${param} (was ${original}); status bar: ${out.gpu}`);
  for (const r of [...rows, tracedRow]) {
    console.log(`  ${param} = ${r.value} m: first update drawn at ${r.firstUpdateMs} ms, last at ${r.onScreenMs} ms (${r.updates} scene updates; meshes ${r.meshes}); frames: median ${r.stats.median} ms, max ${r.stats.max} ms, >33 ms: ${r.stats.over33}, long tasks ${r.stats.longTasks} (${r.stats.longTaskMs} ms, longest ${r.stats.longestTask})`);
    for (const q of r.requests) console.log(`      ${q.api}: sent +${q.start} ms, server ${q.waiting} ms, download ${q.download} ms, ${q.kB} kB, done +${q.end} ms`);
  }
  console.log('  (last row traced)');
  printTrace({ stats: tracedRow.stats, trace: tracePath, longTasks: trace.longTasks, busy: trace.busy });
  await page.close();
  return out;
};

console.log(uncapped ? 'uncapped: no vsync, no frame cap (a frame interval is the time the frame took)' : 'capped at the screen refresh (a real window)');
try {
  const todo = scenario === 'all' ? ['orbit', 'sketch', 'edit'] : [scenario];
  for (const name of todo) results.scenarios[name] = await ({ orbit, sketch, edit })[name]();
} finally {
  await browser.close();
}
results.vsync = vsync;
console.log(`
screen frame interval when idle: ${vsync} ms`);
if (jsonOut) { writeFileSync(jsonOut, JSON.stringify(results, null, 1)); console.log(`\nresults in ${jsonOut}`); }

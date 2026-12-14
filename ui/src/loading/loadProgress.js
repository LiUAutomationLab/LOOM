// What to say while a model loads. The server reports its stage and how many kernel solids it has built
// (see mtstudio/studio/load_progress.py); the browser adds the download and the first draw. The bar is a true
// fraction only when we know how many solids to expect (this file was opened before); otherwise it says so
// by sweeping, and the count still climbs.
const MEMORY_PREFIX = 'mt-studio.load.v1:';

// Where each stage sits on the bar. Building the solids is most of the wait on a large model.
const SPAN = { waiting: [0, 0.02], read: [0, 0.03], compile: [0.03, 0.1], build: [0.1, 0.8], prepare: [0.8, 0.85], send: [0.85, 0.88], receive: [0.88, 0.98], draw: [0.98, 1] };
const LABEL = { waiting: 'Starting', read: 'Reading the file', compile: 'Compiling the MT', build: 'Building solids', prepare: 'Preparing the workspace',
  send: 'Packing the model', receive: 'Receiving the model', draw: 'Drawing' };

const number = value => Math.round(value).toLocaleString('en-US');
const megabytes = bytes => bytes >= 10e6 ? `${Math.round(bytes / 1e6)} MB` : `${(bytes / 1e6).toFixed(1)} MB`;

export function describeLoad(state = {}) {
  const stage = SPAN[state.stage] ? state.stage : 'waiting';
  const expected = state.expected > 0 ? state.expected : null;
  const [from, to] = SPAN[stage];
  let fraction = null, detail = '';
  if (stage === 'build') {
    const built = state.built || 0;
    detail = expected ? `${number(Math.min(built, expected))} of ${number(expected)}` : built ? `${number(built)} so far` : '';
    if (expected) fraction = from + (to - from) * Math.min(1, built / expected);
  } else if (stage === 'receive') {
    const share = state.total > 0 ? Math.min(1, (state.received || 0) / state.total) : 0;
    detail = state.total > 0 ? `${megabytes(state.received || 0)} of ${megabytes(state.total)}` : state.received ? megabytes(state.received) : '';
    fraction = from + (to - from) * share;
  } else if (expected || stage === 'draw' || stage === 'prepare' || stage === 'send') fraction = from;
  const seconds = state.elapsed >= 3 ? `${Math.round(state.elapsed)} s` : '';
  return { stage, label: LABEL[stage], detail, fraction, seconds };
}

const storage = () => { try { return window.localStorage; } catch { return null; } };

// How many solids this file built last time, kept in this browser so a server restart does not lose it.
export function rememberedSolids(path, store = storage()) {
  try { const value = Number(JSON.parse(store.getItem(MEMORY_PREFIX + path) || 'null')?.built); return value > 0 ? value : null; } catch { return null; }
}

export function rememberSolids(path, built, store = storage()) {
  if (!path || !(built > 0)) return;
  try { store.setItem(MEMORY_PREFIX + path, JSON.stringify({ built })); } catch { /* storage unavailable: the next load sweeps */ }
}

export const newLoadId = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36);

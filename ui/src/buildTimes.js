import { useEffect, useState } from 'react';
import { formatMs } from './mtEfficiency.js';

// How long each step of the open model took in its last build (evaluation.module_timings) and which steps were not built at all, because an
// earlier build had already made them with the same inputs (evaluation.module_reused). The Browser shows it on hover (or beside each name:
// Preferences > Layout > Browser > Build time beside each step) and the status bar lists the slowest steps. module_reused gives the time a
// reused step took when it was really built, when the server still knows it (language/step_times.py).
export function readTimes(path, evaluation) {
  const timings = evaluation?.module_timings;
  if (!timings) return null;
  const reused = evaluation.module_reused || {};
  const rows = Object.entries(timings).filter(([, ms]) => Number.isFinite(ms)).map(([name, ms]) => ({ name, ms, reused: name in reused, built: name in reused ? reused[name] : ms }));
  const built = rows.filter(row => !row.reused).length;
  return { path, total: rows.reduce((sum, row) => sum + row.ms, 0), built, reused: rows.length - built, rows: rows.sort((a, b) => b.ms - a.ms) };
}

const longAgo = row => (row.built !== null && row.built >= 1 ? ` (${formatMs(row.built)} when it was built)` : '');
export const timeWords = row => (!row ? '' : row.reused ? `reused, not built again${longAgo(row)}` : `built in ${formatMs(row.ms)}`);
export const timeShort = row => (!row ? '' : row.reused ? 'reused' : formatMs(row.ms));

// The slowest steps that were built now, at most `limit`; a step under 1 ms says nothing. When nothing was built, what they took when they were.
export const slowest = (times, limit = 8) => (times?.built ? times.rows.filter(row => !row.reused) : (times?.rows || []).map(row => ({ ...row, ms: row.built || 0 })).sort((a, b) => b.ms - a.ms))
  .filter(row => row.ms >= 1).slice(0, limit);
export function summary(times) {
  if (!times || !times.rows.length) return '';
  return times.built ? `Built in ${formatMs(times.total)}` : 'Nothing rebuilt';
}

// One model at a time is on screen: LibraryWorkspace says its times, the Browser and the status bar read them.
let shown = null;
export function showTimes(times) {
  shown = times;
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('mt-build-times'));
}
export function useBuildTimes() {
  const [times, setTimes] = useState(shown);
  useEffect(() => {
    const on = () => setTimes(shown);
    on();
    window.addEventListener('mt-build-times', on);
    return () => window.removeEventListener('mt-build-times', on);
  }, []);
  return times;
}

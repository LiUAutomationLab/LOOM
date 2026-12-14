// What only the page can measure, sent to the server's always-on timing record (GET /api/perf shows it next to the server's own numbers).
// Fire and forget: a failure to report is never a failure of the thing measured.

/** Report one measurement, in milliseconds. */
export function reportTiming(name, ms, note = '') {
  if (!Number.isFinite(ms) || ms < 0) return;
  try {
    fetch('/api/perf/ui', {
      method: 'POST', keepalive: true,
      headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' },
      body: JSON.stringify({ name, ms: Math.round(ms * 10) / 10, note }),
    }).catch(() => {});
  } catch { /* nothing to do */ }
}

/** Start a stopwatch. `stop(note)` reports the time to the next painted frame (the model is on screen, not just in memory) once. */
export function stopwatch(name) {
  const began = performance.now();
  let done = false;
  return {
    elapsed: () => performance.now() - began,
    stop(note = '') {
      if (done) return;
      done = true;
      const finish = () => reportTiming(name, performance.now() - began, note);
      if (typeof requestAnimationFrame === 'function') requestAnimationFrame(() => requestAnimationFrame(finish));   // after the frame that shows the result
      else finish();
    },
  };
}

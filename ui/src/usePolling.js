import { useEffect, useRef } from 'react';

// Polling that stops while the page is hidden (another browser tab, a minimised window), so nothing asks the server or reads the
// layout that nobody sees (speed audit SPD-024). When the page shows again it runs once at once, then on its period.
//   const stop = everyWhileShown(load, 2000);          in an effect or at start-up; call stop() to end it
//   usePolling(load, 2000, { enabled: reading });      in a component: runs while `enabled`, with the newest `load`
const pageHidden = () => typeof document !== 'undefined' && document.visibilityState === 'hidden';

export function everyWhileShown(run, ms) {
  let timer = 0, stopped = false;
  const start = () => { if (!timer && !stopped && !pageHidden()) timer = window.setInterval(run, ms); };
  const pause = () => { if (timer) window.clearInterval(timer); timer = 0; };
  const changed = () => { if (stopped) return; if (pageHidden()) pause(); else if (!timer) { run(); start(); } };
  start();
  document.addEventListener('visibilitychange', changed);
  return () => { stopped = true; pause(); document.removeEventListener('visibilitychange', changed); };
}

export default function usePolling(run, ms, { enabled = true } = {}) {
  const latest = useRef(run);
  latest.current = run;
  useEffect(() => (enabled && ms > 0 ? everyWhileShown(() => latest.current(), ms) : undefined), [enabled, ms]);
}

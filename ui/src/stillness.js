// Has the person been away (no mouse, key, touch or wheel) for a while? Pictures that play by themselves then hold still: without a graphics
// card the start page's film alone took 9 processor cores for as long as the page was open (measured 2026-12-14).
export const AWAY_AFTER = 60000;      // ms: one run of the film

let last = 0;
const now = () => performance.now();
const mark = value => { if (typeof document !== 'undefined') { if (value) document.documentElement.dataset.away = 'yes'; else delete document.documentElement.dataset.away; } };

export function active(at = now()) { last = at; mark(false); }

export function away(at = now()) {
  const is = at - last > AWAY_AFTER;
  if (is) mark(true);
  return is;
}

if (typeof window !== 'undefined') for (const name of ['pointermove', 'pointerdown', 'keydown', 'wheel', 'touchstart']) window.addEventListener(name, () => active(), { passive: true, capture: true });

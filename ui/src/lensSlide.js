// The view switcher (3D, Code, Split, Nodes, Graph) keeps its look; only the highlight slides from the old view to the new one instead of
// jumping. One highlight per switcher sits behind the buttons and takes the active button's own fill, border and corners (whatever theme
// and place styles it), and the active button itself goes clear while the highlight is there. Nothing in the switcher's React code changes:
// this watches for switchers, so it works wherever one is drawn. Reduced motion (system or Preferences) makes it jump as before.
import { everyWhileShown } from './usePolling.js';

const SWITCH = '.lens-switch.compact';
const LOOK = ['backgroundColor', 'backgroundImage', 'boxShadow', 'borderRadius', 'borderTop', 'borderRight', 'borderBottom', 'borderLeft'];
const watched = new WeakSet();

function place(sw, first = false) {
  const active = sw.querySelector('.tab-slot > button.active');
  let thumb = sw.querySelector(':scope > .lens-thumb');
  if (!thumb) {
    thumb = document.createElement('span');
    thumb.className = 'lens-thumb fresh';
    thumb.setAttribute('aria-hidden', 'true');
    sw.prepend(thumb);
    first = true;
  }
  if (!active) { sw.classList.remove('lens-has-thumb'); thumb.style.opacity = '0'; return; }
  sw.classList.remove('lens-has-thumb');              // read the active button's own look, then let the highlight carry it
  const look = getComputedStyle(active);
  for (const key of LOOK) thumb.style[key] = look[key];
  sw.classList.add('lens-has-thumb');
  const box = sw.getBoundingClientRect(), at = active.getBoundingClientRect();
  thumb.style.opacity = '1';
  thumb.style.width = `${at.width}px`;
  thumb.style.height = `${at.height}px`;
  thumb.style.transform = `translate(${at.left - box.left - sw.clientLeft}px, ${at.top - box.top - sw.clientTop}px)`;
  if (first) window.setTimeout(() => thumb.classList.remove('fresh'), 50);   // no slide in from nowhere when it first appears
}

function watch(sw) {
  if (watched.has(sw)) return;
  watched.add(sw);
  let timer = 0;
  const soon = () => { window.clearTimeout(timer); timer = window.setTimeout(() => place(sw), 0); };
  new MutationObserver(records => { if (records.some(row => row.target !== sw && !row.target.classList?.contains('lens-thumb'))) soon(); })   // not its own class or the highlight's
    .observe(sw, { subtree: true, attributes: true, attributeFilter: ['class'], childList: true });
  new ResizeObserver(soon).observe(sw);
  place(sw, true);
}

export function installLensSlide() {
  const scan = () => document.querySelectorAll(SWITCH).forEach(watch);
  scan();
  everyWhileShown(scan, 1000);   // a switcher drawn later (another workspace, a reopened window) is picked up within a second; not while the page is hidden (SPD-024)
  window.addEventListener('resize', () => document.querySelectorAll(SWITCH).forEach(sw => place(sw)));
}

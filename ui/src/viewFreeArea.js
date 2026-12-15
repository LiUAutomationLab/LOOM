// The part of the 3D view that the panels over it leave free (hands-on HA-14, HA-16, 2026-12-08). The Browser floats over the left of the view and a
// command panel over the right (or the left, Preferences > panel on the left), so "the middle of the view" is not the middle of the canvas: Fit view,
// the preview note and the command panel itself work from the free part instead. Rectangles are screen pixels { left, top, right, bottom }.

const ROOM = 220;   // pixels across: less is too small to click faces in
const GAP = 10;   // the room kept between a panel and what is placed beside it

const sized = rect => rect && rect.right - rect.left > 0 && rect.bottom - rect.top > 0;
const across = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));

// How far in from each side of the view the panels reach. Only panels level with `band` count (the whole view's height by default): a panel low
// on the right does not cover a note at the top. A panel counts for the side its middle is on.
export function coveredSides(view, covers, band = null) {
  const top = band?.top ?? view.top, bottom = band?.bottom ?? view.bottom, middle = (view.left + view.right) / 2;
  let left = 0, right = 0;
  for (const rect of covers || []) {
    if (!sized(rect) || rect.bottom <= top || rect.top >= bottom || rect.right <= view.left || rect.left >= view.right) continue;
    if ((rect.left + rect.right) / 2 < middle) left = Math.max(left, rect.right - view.left + GAP);
    else right = Math.max(right, view.right - rect.left + GAP);
  }
  return { left, right };
}

// The free stretch across the view, in pixels from the view's left edge, and how far its middle is from the canvas's middle. When the panels
// would leave less than 40% of the view and too little to work in (a narrow window), the whole view counts as free, as Fit view always did.
export function freeSpan(view, covers, band = null) {
  const width = view.right - view.left, { left, right } = coveredSides(view, covers, band);
  const room = width - left - right >= Math.min(width * 0.4, ROOM), from = room ? left : 0, to = room ? width - right : width;
  return { from, to, width: to - from, shift: (from + to) / 2 - width / 2 };
}

// Where a note centred across the view goes (HA-14): the middle of the free stretch at its height, no wider than that stretch.
export function noteSpot(view, covers, band) {
  const span = freeSpan(view, covers, band);
  return { centre: (span.from + span.to) / 2, maxWidth: Math.max(120, span.width - 2 * GAP) };
}

// HA-16: the command panel moves to the other side of the view when the part just picked lies under it, and only if the part is less in the way
// there. `body` is the picked part's outline on screen, `here` the panel where it is, `there` where it would go.
export function panelShouldMove(body, here, there) {
  if (!sized(body) || !sized(here) || !sized(there)) return false;
  const grow = rect => ({ left: rect.left - GAP, top: rect.top - GAP, right: rect.right + GAP, bottom: rect.bottom + GAP });
  const now = across(body, grow(here));
  return now > 0 && across(body, grow(there)) < now;
}

// Hands-on HA-22 (2026-12-08): the panel also keeps clear of the parts still to pick. Mate: the cup picked under the panel moved it to the left,
// onto the box that was the next pick, and the second click hit the panel. `bodies` are the shown parts' outlines on screen, each { rect, picked }
// (picked: clicked since the panel opened). The panel moves only to a side that covers no part still to pick, and then only when that frees a
// part still to pick, or covers less of the shown parts than where it is. With no such side it stays docked where it is.
// Hands-on HA-24 (2026-12-08): the part picked last ({ last: true }) also counts as still to pick, since a tool that takes several picks (Break
// corner, Fillet edges, Rip) goes on picking on the same part: the panel moved onto the tray whose next corner was to be clicked.
export function panelClearMove(here, there, bodies) {
  if (!sized(here) || !sized(there)) return false;
  const grow = rect => ({ left: rect.left - GAP, top: rect.top - GAP, right: rect.right + GAP, bottom: rect.bottom + GAP });
  const cost = rect => {
    let waiting = 0, all = 0;
    for (const body of bodies || []) {
      if (!sized(body?.rect)) continue;
      const area = across(body.rect, grow(rect));
      all += area; if (!body.picked || body.last) waiting += area;
    }
    return { waiting, all };
  };
  const now = cost(here), then = cost(there);
  return then.waiting === 0 && (now.waiting > 0 || then.all < now.all);
}

// Hand-built assembly GAP-055 (2026-12-13): the Mate panel opened on top of two of three parts. When a command panel opens over a part of an assembly, the
// model slides into the stretch the panels leave free: { shift: pixels to the right, scale: how much further away (1 or more) }, or null when nothing is
// covered, when little of the only body is covered, or when the view is zoomed in on a detail (the parts already run past it).
// `bodies` are the whole outlines of the shown parts, `panel` the command panel (it grows downwards as rows open, so all below it counts as covered).
// `sure`: a slide already begun is measured again (a near part moves more on screen than a far one), so it is not asked whether to slide.
export function roomForParts(view, covers, panel, bodies, sure = false) {
  const parts = (bodies || []).filter(sized);
  if (!sized(view) || !sized(panel) || !parts.length) return null;
  const column = { left: panel.left - GAP, right: panel.right + GAP, top: panel.top - GAP, bottom: view.bottom };
  const area = rect => (rect.right - rect.left) * (rect.bottom - rect.top);
  if (!sure && !parts.some(rect => across(rect, column) > (parts.length > 1 ? 0 : area(rect) * 0.3))) return null;
  const left = Math.min(...parts.map(rect => rect.left)), right = Math.max(...parts.map(rect => rect.right)), width = view.right - view.left;
  if (!sure && (left < view.left - width * 0.05 || right > view.right + width * 0.05)) return null;
  const sides = coveredSides(view, covers), free = width - sides.left - sides.right;       // all the panels, also where they leave less than Fit view asks for
  if (free < ROOM) return null;       // a narrow window: no stretch is free enough
  const span = { width: free, shift: (sides.left - sides.right) / 2 };
  const scale = Math.max(sure ? 0 : 1, (right - left) / (span.width - 2 * GAP)), off = ((left + right) / 2 - (view.left + view.right) / 2) / scale;
  return { shift: span.shift - off, scale };
}

// Hands-on HA-23 (2026-12-08): how far down the view a note centred in `span` (freeSpan) goes, in pixels from the view's top: `top` where it would go,
// or just below every bar at the top of the view that it would touch (the breadcrumbs, the selection bar, the pick-mode bar, the warnings). The Mate note
// sat at 40px, under the pick-mode bar and the breadcrumbs, and its start was cut off. Only bars in the top half count; the note never goes lower than that.
export function noteTop(view, bars, span, top, height) {
  const left = view.left + span.from, right = view.left + span.to, half = (view.bottom - view.top) / 2;
  const up = (bars || []).filter(bar => sized(bar) && bar.top < view.top + half && bar.right > left && bar.left < right);
  let at = top;
  for (let round = 0; round < 8; round++) {   // a bar pushed past can put the note against the next one down
    const hit = up.filter(bar => bar.bottom > view.top + at && bar.top < view.top + at + height);
    if (!hit.length) break;
    at = Math.max(...hit.map(bar => bar.bottom - view.top + GAP / 2));
  }
  return Math.min(at, half);
}

// ---- the page: which elements cover the view

const rectOf = element => { const r = element?.getBoundingClientRect?.(); return r ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom } : null; };
// the Browser and the open command panel, as rectangles, for the 3D view inside `viewport` (.three-viewport)
export function viewCovers(viewport) {
  if (!viewport) return [];
  return [viewport.querySelector(':scope > .browser-tree'), viewport.querySelector(':scope > .feature-slot > *')].map(rectOf).filter(sized);
}
// HA-23: the bars along the top of the 3D view, as rectangles: the breadcrumbs, the selection bar, the pick-mode bar and the warnings
export function viewTopBars(viewport) {
  if (!viewport) return [];
  return [...viewport.querySelectorAll(':scope > .model-crumbs, :scope > .selection-bar, :scope > .entity-modes')].map(rectOf).filter(sized);
}

// Puts a note that is centred across the view (left: 50%) into the free part at its own height (HA-14), below the bars at the top of the view (HA-23).
// `container` is the element the note is placed in. The note wraps inside its width (CSS), so a long one grows downwards instead of being cut off.
export function placeNote(note, container) {
  const view = rectOf(container), viewport = container?.closest?.('.three-viewport');
  if (!note || !sized(view)) return;
  if (!note.dataset.baseTop) note.dataset.baseTop = String(note.offsetTop || 40);   // where the CSS puts it, read once: later calls set style.top
  const base = Number(note.dataset.baseTop), height = Math.max(note.offsetHeight || 0, 22), covers = viewCovers(viewport);
  const top = noteTop(view, viewTopBars(viewport), freeSpan(view, covers, { top: view.top + base, bottom: view.top + base + height }), base, height);
  const spot = noteSpot(view, covers, { top: view.top + top, bottom: view.top + top + height });
  note.style.top = `${Math.round(top)}px`;
  note.style.left = `${Math.round(spot.centre)}px`;
  note.style.maxWidth = `${Math.round(spot.maxWidth)}px`;
}

// HA-16: while a command panel is open, a pick on a part that the panel covers moves the panel to the other side of the view (CSS: .feature-slot[data-side]),
// so the next picks on that part are not clicks on the panel. The camera is not moved. When the panel closes, the next one opens where panels always open.
// HA-22: the move weighs every shown part, not only the one picked (panelClearMove): it never goes onto a part still to pick (Mate, Gusset, Weld at
// faces and the face fillet pick on two parts, all through these pick events).
export function attachPanelClear({ THREE, container, getCamera, meshes, makeRoom = null }) {
  const viewport = container.closest('.three-viewport'), slot = viewport?.querySelector(':scope > .feature-slot');
  if (!slot) return { dispose() {} };
  const outline = (mesh, whole = false) => {   // the part's bounding box, projected to the screen; `whole`: not cut at the view's edges
    const view = rectOf(container);
    if (!mesh || !sized(view)) return null;
    const box = new THREE.Box3().setFromObject(mesh), camera = getCamera();
    if (box.isEmpty()) return null;
    let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
    for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
      const p = new THREE.Vector3(x, y, z).project(camera), px = view.left + (p.x + 1) / 2 * (view.right - view.left), py = view.top + (1 - p.y) / 2 * (view.bottom - view.top);
      left = Math.min(left, px); right = Math.max(right, px); top = Math.min(top, py); bottom = Math.max(bottom, py);
    }
    if (whole) return { left, top, right, bottom };
    const rect = { left: Math.max(left, view.left), top: Math.max(top, view.top), right: Math.min(right, view.right), bottom: Math.min(bottom, view.bottom) };
    return sized(rect) ? rect : null;   // a part off screen is in no one's way
  };
  const shown = mesh => { for (let node = mesh; node; node = node.parent) if (node.visible === false) return false; return true; };
  let panelNow = slot.firstElementChild;
  const pickedIds = new Set();   // the parts clicked since this panel opened
  const picked = event => {
    const panel = slot.firstElementChild, here = rectOf(panel), view = rectOf(viewport), id = event.detail?.objectId;
    if (panel !== panelNow) { panelNow = panel; pickedIds.clear(); }
    if (!id || !meshes().has(id)) return;
    pickedIds.add(id);
    if (!panel || !sized(here) || !sized(view)) return;
    const bodies = [];
    for (const [key, mesh] of meshes()) { const rect = shown(mesh) ? outline(mesh) : null; if (rect) bodies.push({ rect, picked: pickedIds.has(key), last: key === id }); }
    if (!bodies.length) return;
    const onLeft = (here.left + here.right) / 2 < (view.left + view.right) / 2, width = here.right - here.left;
    const browser = rectOf(viewport.querySelector(':scope > .browser-tree')), besideBrowser = sized(browser) && browser.left < (view.left + view.right) / 2 ? browser.right + 12 : view.left + 10;
    const there = onLeft ? { left: view.right - 12 - width, right: view.right - 12, top: here.top, bottom: here.bottom } : { left: besideBrowser, right: besideBrowser + width, top: here.top, bottom: here.bottom };
    if (panelClearMove(here, there, bodies)) slot.dataset.side = onLeft ? 'right' : 'left';
  };
  const openedOver = () => {
    const panel = rectOf(slot.firstElementChild);
    if (!sized(panel)) return;
    const measure = sure => roomForParts(rectOf(container), viewCovers(viewport), panel, [...meshes().values()].filter(shown).map(mesh => outline(mesh, true)).filter(Boolean), sure);
    const room = measure(false);
    if (room) makeRoom(room, () => measure(true));
  };
  const watch = new MutationObserver(() => {
    if (slot.firstElementChild !== panelNow) {   // another panel: its own picks
      const opened = !panelNow; panelNow = slot.firstElementChild; pickedIds.clear();
      if (opened && panelNow && makeRoom) requestAnimationFrame(openedOver);   // laid out by then (GAP-055)
    }
    if (!slot.firstElementChild) delete slot.dataset.side;
  });
  watch.observe(slot, { childList: true });
  const names = ['mt-point-picked', 'mt-face-picked'];
  names.forEach(name => window.addEventListener(name, picked));
  return { dispose() { names.forEach(name => window.removeEventListener(name, picked)); watch.disconnect(); delete slot.dataset.side; } };
}

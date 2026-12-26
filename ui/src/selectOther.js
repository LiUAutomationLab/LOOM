import { reveal } from './reveal.js';
// Select Other: a list of everything under the pointer, nearest first: bodies behind each other, the faces the ray goes through, edges near the cursor, sketch lines and points.
// Alt + click, a click held still, or the "Select other" item of the right-click menu opens it; a pick in the list selects that thing. The list is built from the ray hits
// (pure, tested in ui/test-select-other.mjs); the popup is a plain DOM list so the scene needs no React for it.

const KIND_ORDER = { vertex: 0, edge: 1, sketch: 2, face: 3, body: 4 };

// `hits`: [{ kind: 'body' | 'face' | 'edge' | 'vertex' | 'sketch', key, label, distance, hidden? }] from any order. Same key twice keeps the nearer. Sorted nearest first (an edge or
// corner wins over the face at the same distance); at most `limit` rows. A body row follows each body's first face so the list reads "face of Body A, body A, face of Body B ...".
export function stackEntries(hits = [], limit = 14) {
  const best = new Map();
  for (const hit of hits) {
    if (!hit?.key) continue;
    const old = best.get(hit.key);
    if (!old || hit.distance < old.distance) best.set(hit.key, hit);
  }
  return [...best.values()]
    .sort((a, b) => (Math.abs(a.distance - b.distance) < 1e-9 ? KIND_ORDER[a.kind] - KIND_ORDER[b.kind] : a.distance - b.distance))
    .slice(0, limit);
}

// The row after stepping `delta` (1 or -1) from `current` (-1: none yet) in a list of `count` rows, wrapping round: the first Tab lands on the first row, the first Shift+Tab
// on the last. -1 for an empty list.
export function stepIndex(count, current, delta) {
  if (count <= 0) return -1;
  if (current < 0 || current >= count) return delta < 0 ? count - 1 : 0;
  return (current + delta + count) % count;
}

// The words for a row.
export function entryText(entry) {
  const kind = { body: 'Body', face: 'Face', edge: 'Edge', vertex: 'Corner', sketch: 'Sketch' }[entry.kind] || entry.kind;
  return `${kind}${entry.label ? ` · ${entry.label}` : ''}${entry.hidden ? ' (behind)' : ''}`;
}

// The popup at (x, y) inside `container`: one button per entry; `onPick(entry)` on a click, `onHover(entry | null)` while the pointer is over one. Closes on a pick, Escape or a
// click elsewhere. Returns a function that closes it.
export function showSelectOther(container, x, y, entries, { onPick, onHover } = {}) {
  const old = container.querySelector('.select-other');
  if (old) old.remove();
  if (!entries.length) return () => {};
  const box = document.createElement('div');
  box.className = 'select-other'; box.setAttribute('role', 'menu'); box.setAttribute('aria-label', 'Select other');
  const head = document.createElement('div'); head.className = 'so-head'; head.textContent = 'Select other'; box.appendChild(head);
  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true; box.remove(); onHover?.(null);
    window.removeEventListener('keydown', onKey, true); window.removeEventListener('pointerdown', outside, true);
  };
  // Tab, Shift+Tab and the arrow keys (and the wheel over the list) walk down and up the list, wrapping round, with the row highlighted in the view; Enter picks it
  // (SolidWorks' Select Other: "press Tab or roll the middle mouse button" to scroll through the list).
  const buttons = [];
  let active = -1;
  const mark = index => {
    active = index;
    buttons.forEach((button, i) => button.classList.toggle('so-active', i === index));
    if (index >= 0) { reveal(buttons[index], { block: 'nearest' }); onHover?.(entries[index]); }
  };
  const onKey = event => {
    if (event.key === 'Escape') { event.stopPropagation(); close(); return; }
    const delta = event.key === 'Tab' ? (event.shiftKey ? -1 : 1) : event.key === 'ArrowDown' ? 1 : event.key === 'ArrowUp' ? -1 : 0;
    if (delta) { event.preventDefault(); event.stopPropagation(); mark(stepIndex(entries.length, active, delta)); return; }
    if (event.key === 'Enter' && active >= 0) { event.preventDefault(); event.stopPropagation(); const entry = entries[active]; close(); onPick?.(entry); }
  };
  const outside = event => { if (!box.contains(event.target)) close(); };
  box.addEventListener('wheel', event => { if (!event.deltaY) return; event.preventDefault(); mark(stepIndex(entries.length, active, event.deltaY > 0 ? 1 : -1)); }, { passive: false });
  entries.forEach((entry, index) => {
    const item = document.createElement('button');
    item.type = 'button'; item.setAttribute('role', 'menuitem'); item.className = `so-item so-${entry.kind}`; item.textContent = entryText(entry);
    item.addEventListener('pointerenter', () => { active = index; buttons.forEach((button, i) => button.classList.toggle('so-active', i === index)); onHover?.(entry); });
    item.addEventListener('focus', () => onHover?.(entry));
    item.addEventListener('click', event => { event.stopPropagation(); close(); onPick?.(entry); });
    buttons.push(item); box.appendChild(item);
  });
  container.appendChild(box);
  const rect = container.getBoundingClientRect();
  box.style.left = `${Math.max(4, Math.min(x - rect.left, rect.width - 230))}px`;
  box.style.top = `${Math.max(4, Math.min(y - rect.top, rect.height - 28 - entries.length * 26))}px`;
  window.addEventListener('keydown', onKey, true);
  window.setTimeout(() => window.addEventListener('pointerdown', outside, true), 0);
  return close;
}

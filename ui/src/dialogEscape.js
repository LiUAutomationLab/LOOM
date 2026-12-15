// Esc closes every small window, wherever the keyboard is (2026-12-13: it did nothing in Insert DXF). A window that only listened on itself heard
// Esc only once something inside it had the keyboard, and nothing had it when the window opened from a button of the sketch or the ribbon.
//
// installDialogEscape (main.jsx): Esc pressed OUTSIDE the topmost small window closes that window, and nothing behind it hears the key.
// escCloses: for a window with no Esc of its own: <div className="modal-backdrop" onKeyDown={escCloses}>.
// Both press the window's own Cancel or Close button, so a window that is busy (its button is off) stays open.
// ui/test-dialog-escape.mjs checks that every small window has one of the two.
export const WINDOWS = '.modal-backdrop:not(.module-dock), .mtc-save-cmd-back, .mtc-drawing-zoom';

// A key pressed inside a small window belongs to that window. The editors under it listen on the whole page before it does, so they ask this first:
// the sketch took Esc from its own Insert DXF window (seen in the browser, 2026-12-14).
export const inSmallWindow = target => Boolean(target?.closest?.(WINDOWS));

const WORDS = ['Cancel', 'Close', 'Done', 'Open assembly', 'Open part'];   // the last two: the STEP import is done and that is its only button
const says = (button, words) => words.includes(String(button.textContent || '').trim());
const named = button => /^Close\b/.test(button.getAttribute('aria-label') || '') || /^Close\b/.test(button.getAttribute('title') || '');

export function closeButton(root) {
  const all = [...root.querySelectorAll('button')], foot = [...root.querySelectorAll('.modal-actions button, .p6-buttons button, footer button')];
  return foot.find(button => says(button, WORDS)) || all.find(named) || all.find(button => says(button, WORDS)) || null;
}

// true when the window had a way to close (it may be off while the window is busy)
export function closeWindow(root) {
  const button = closeButton(root);
  if (!button) return false;
  if (!button.disabled) button.click();
  return true;
}

export function escCloses(event) {
  if (event.key !== 'Escape' || event.defaultPrevented) return;
  event.preventDefault(); event.stopPropagation();
  closeWindow(event.currentTarget);
}

export function escapeOutside(event, doc = document) {
  if (event.key !== 'Escape' || event.defaultPrevented) return false;
  const top = [...doc.querySelectorAll(WINDOWS)].at(-1);
  if (!top || top.contains(event.target)) return false;   // inside: the window's own Esc, which may first close something of its own
  const other = event.target?.closest?.('.hb-panel, [role="menu"], [role="listbox"], [role="dialog"]');   // the helper's chat, or a list drawn on top of the window
  if (other && (other.matches('.hb-panel') || (top.compareDocumentPosition(other) & 4))) return false;
  event.preventDefault(); event.stopImmediatePropagation();
  if (!closeWindow(top)) top.click();                      // the enlarged picture: a click anywhere closes it
  return true;
}

export function installDialogEscape(win = window) {
  win.addEventListener('keydown', event => escapeOutside(event, win.document), true);
}

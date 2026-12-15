// The app's notices, as a pure reducer so the rules are testable (2026-12-07 redesign, proposal A):
//  - routine news (a success or a note with no buttons) is one line, one at a time: a new one replaces the one showing,
//    and a repeat counts up instead of stacking;
//  - a problem, a warning or anything with buttons is one line too, in its colour (2026-12-12, in place of cards): one at a
//    time, and it folds into the status bar's bell after FOLD_MS instead of staying over the model;
//  - everything shown goes into the session's notice list (newest first, LOG_KEPT long), so nothing missed is lost.
//    Problems and warnings stay "unread" (the bell's count) until the list is opened or the line is closed;
//    the bell counts one only once it has left the screen, so the same problem is never shown in two places.

// How long a routine line stays: 1.4 s plus reading time (20 ms a character), up to 3.5 s (user, 2026-12-12: 3 to 6 s was too long).
export const ROUTINE_MS = { base: 1400, perChar: 20, max: 3500 };
export const FOLD_MS = 8000;   // a problem's time on screen before it folds into the bell
export const LOG_KEPT = 50;
export const AUTO_MS = { success: ROUTINE_MS.max, info: ROUTINE_MS.max, warning: FOLD_MS, error: FOLD_MS };
export const autoMsFor = (kind, text = '') => (kind === 'success' || kind === 'info'
  ? Math.min(ROUTINE_MS.max, ROUTINE_MS.base + ROUTINE_MS.perChar * String(text).length) : FOLD_MS);

export const emptyNotices = () => ({ shown: [], log: [] });

/** Routine news; anything else is a problem line, with its buttons. */
export const isRoutine = item => (item.kind === 'success' || item.kind === 'info') && !(item.actions || []).length;
const needsReading = item => item.kind === 'error' || item.kind === 'warning';

export function normalise(input) {
  const kind = ['success', 'info', 'warning', 'error'].includes(input.kind) ? input.kind : 'info';
  const title = input.title || '', message = String(input.message ?? '');
  return {
    key: input.key || `${kind}|${title}|${message}`, kind, title, message, detail: input.detail || '', actions: input.actions || [],
    source: input.source || 'app', count: 1, sticky: Boolean(input.sticky),
    autoMs: input.sticky ? 0 : input.autoMs ?? autoMsFor(kind, `${title} ${message}`.trim()),
  };
}

/** The bell's count: problems and warnings in the list that have not been seen and are not on screen now. */
export const unreadCount = state => state.log.filter(item => !item.seen && !state.shown.some(shown => shown.key === item.key)).length;

export function reduce(state, action) {
  if (action.type === 'add') {
    const next = normalise(action.input);
    const same = state.shown.find(item => item.key === next.key), before = state.log.find(item => item.key === next.key);
    const count = (same || before) ? ((same || before).count + 1) : 1;
    // `stamp` starts the line's time: a repeat of routine news only counts up, so saving again and again does not keep it on screen
    const entry = { ...next, id: action.id, stamp: same && isRoutine(next) ? same.stamp : action.id, time: action.time ?? Date.now(), count, seen: !needsReading(next) };
    // one routine line and one problem line at a time: an older problem goes into the bell, where it stays unread
    const shown = [...state.shown.filter(item => item !== same && isRoutine(item) !== isRoutine(entry)), entry];
    const log = [entry, ...state.log.filter(item => item.key !== next.key)].slice(0, LOG_KEPT);
    return { shown, log };
  }
  if (action.type === 'fold') return { ...state, shown: state.shown.filter(item => item.id !== action.id) };   // off screen, still unread in the list
  if (action.type === 'dismiss') {   // closed by hand: off screen and read
    const gone = state.shown.find(item => item.id === action.id);
    return { shown: state.shown.filter(item => item.id !== action.id), log: gone ? state.log.map(item => item.key === gone.key ? { ...item, seen: true } : item) : state.log };
  }
  if (action.type === 'clear') {   // a caller cleared what it showed (setProblems([]) after it worked): off screen and no longer unread
    const hit = item => !action.source || item.source === action.source;
    return { shown: state.shown.filter(item => !hit(item)), log: state.log.map(item => hit(item) && !item.seen ? { ...item, seen: true } : item) };
  }
  if (action.type === 'seen') return { ...state, log: state.log.map(item => item.seen ? item : { ...item, seen: true }) };
  if (action.type === 'forget') return { ...state, log: action.id ? state.log.filter(item => item.id !== action.id) : [] };
  return state;
}

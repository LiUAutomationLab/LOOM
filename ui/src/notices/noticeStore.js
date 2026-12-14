// The app's notices, as a pure reducer so the rules are testable (2026-12-07 redesign, proposal A):
//  - routine news (a success or a note with no buttons) is one line, one at a time: a new one replaces the one showing,
//    and a repeat counts up instead of stacking;
//  - a problem, a warning or anything with buttons is a card; at most MAX_CARDS show, and a card folds into the
//    status bar's bell after FOLD_MS instead of staying over the model;
//  - everything shown goes into the session's notice list (newest first, LOG_KEPT long), so nothing missed is lost.
//    Problems and warnings stay "unread" (the bell's count) until the list is opened or the card is closed.

// How long a routine line stays: 3 s plus reading time (25 ms a character), up to 6 s.
export const ROUTINE_MS = { base: 3000, perChar: 25, max: 6000 };
export const FOLD_MS = 8000;   // a card's time on screen before it folds into the bell
export const MAX_CARDS = 2;
export const LOG_KEPT = 50;
export const AUTO_MS = { success: ROUTINE_MS.max, info: ROUTINE_MS.max, warning: FOLD_MS, error: FOLD_MS };
export const autoMsFor = (kind, text = '') => (kind === 'success' || kind === 'info'
  ? Math.min(ROUTINE_MS.max, ROUTINE_MS.base + ROUTINE_MS.perChar * String(text).length) : FOLD_MS);

export const emptyNotices = () => ({ shown: [], log: [] });

/** A routine notice is a one-line pill; anything else is a card. */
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

/** The bell's count: problems and warnings in the list that have not been seen. */
export const unreadCount = state => state.log.filter(item => !item.seen).length;

export function reduce(state, action) {
  if (action.type === 'add') {
    const next = normalise(action.input);
    const same = state.shown.find(item => item.key === next.key), before = state.log.find(item => item.key === next.key);
    const count = (same || before) ? ((same || before).count + 1) : 1;
    const entry = { ...next, id: action.id, stamp: action.id, time: action.time ?? Date.now(), count, seen: !needsReading(next) };
    let shown = state.shown.filter(item => item !== same && !(isRoutine(entry) && isRoutine(item)));   // one routine line at a time
    shown = [...shown, entry];
    const cards = shown.filter(item => !isRoutine(item));
    if (cards.length > MAX_CARDS) {   // too many cards: the oldest folds into the bell (it stays unread in the list)
      const drop = new Set(cards.slice(0, cards.length - MAX_CARDS));
      shown = shown.filter(item => !drop.has(item));
    }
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

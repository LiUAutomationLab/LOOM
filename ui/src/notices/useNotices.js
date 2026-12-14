import { useCallback, useMemo, useReducer, useRef } from 'react';
import { describeNotice, describeProblem } from './describeProblem.js';
import { emptyNotices, reduce, unreadCount } from './noticeStore.js';
import { recordError } from '../help/recorder.js';

/** The app's notices. `setNotice(text)` and `setProblems([text])` keep working for every existing caller (an empty value
 *  clears what that caller showed); `setNotice(text, kind)` says the kind instead of letting the words guess it;
 *  `notify` takes a full notice with a title and actions. `shown` is what is on screen, `log` the session's notice list. */
export default function useNotices() {
  const [state, dispatch] = useReducer(reduce, undefined, emptyNotices);
  const sequence = useRef(0);
  const notify = useCallback(input => dispatch({ type: 'add', id: ++sequence.current, time: Date.now(), input }), []);
  const dismiss = useCallback(id => dispatch({ type: 'dismiss', id }), []);
  const fold = useCallback(id => dispatch({ type: 'fold', id }), []);
  const clear = useCallback(source => dispatch({ type: 'clear', source }), []);
  const markSeen = useCallback(() => dispatch({ type: 'seen' }), []);
  const forget = useCallback(id => dispatch({ type: 'forget', id }), []);
  const setNotice = useCallback((text, kind) => {
    if (!text) { clear('notice'); return; }
    notify({ ...describeNotice(text, kind), source: 'notice' });
  }, [notify, clear]);
  const setProblems = useCallback(list => {
    const rows = (Array.isArray(list) ? list : [list]).filter(Boolean);
    if (!rows.length) { clear('problem'); return; }
    rows.forEach(text => {
      recordError(text);   // the help bot's trail, and opt-in error counts
      const described = describeProblem(text);
      notify({ ...described, actions: [...(described.actions || []), { id: 'help.explain', label: 'Explain' }], source: 'problem' });
    });
  }, [notify, clear]);
  const unread = unreadCount(state);
  return useMemo(() => ({ notices: state.shown, log: state.log, unread, notify, dismiss, fold, clear, markSeen, forget, setNotice, setProblems }),
    [state, unread, notify, dismiss, fold, clear, markSeen, forget, setNotice, setProblems]);
}

import { useEffect, useRef } from 'react';

export const SETTLE_MS = 900;   // typing changes the error with every key: only one that stays is told

/** What the open model's problems say as one notice: the first one, and how many more the Problems list has. Null when there is nothing to say. */
export function modelNotice(error, warnings) {
  const rows = [...new Set([error, ...warnings].filter(Boolean))];
  if (!rows.length) return null;
  const [first, ...rest] = rows;
  return { kind: error ? 'error' : 'warning', message: rest.length ? `${first} (and ${rest.length} more)` : first,
    detail: rest.length || first.length > 120 ? rows.join('\n') : '', actions: [{ id: 'problems.open', label: 'Show' }], source: 'model' };
}

/** The model's warnings as the app's one-line notice (2026-12-13, in place of the red card that stood over the view for as long as they held).
 *  The line leaves after its time; the status bar's count and the Problems list keep them. While the code is on screen its own bar says the code's
 *  error, so the notice leaves that one out (`codeShown`). */
export default function ModelWarnings({ active, error = '', warnings = [], codeShown = false, notify, clear }) {
  const notice = modelNotice(codeShown ? '' : error, warnings), told = useRef(''), text = notice ? `${notice.kind}|${notice.message}` : '';
  useEffect(() => {
    if (!active) return undefined;
    if (!text) { if (told.current) { told.current = ''; clear('model'); } return undefined; }
    if (told.current === text) return undefined;
    const timer = window.setTimeout(() => { clear('model'); told.current = text; notify(notice); }, SETTLE_MS);
    return () => window.clearTimeout(timer);
  }, [active, text]);   // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

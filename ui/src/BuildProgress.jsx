import React, { useEffect, useState } from 'react';
import { api } from './model.js';
import { t } from './i18n/index.js';

export default function BuildProgress({ path }) {
  const [state, setState] = useState(null), [asked, setAsked] = useState(false);
  useEffect(() => {
    if (!path) return undefined;
    let stopped = false, timer = 0;
    setAsked(false);
    setState(null);
    // Asks while a build runs (every 0.6 s). With nothing running it asks every 2 s, and not at all while the window is hidden: it used to ask every 0.6 s for as long as the document was open.
    const poll = () => {
      if (stopped) return;
      if (document.hidden) { timer = window.setTimeout(poll, 5000); return; }
      api(`/api/library/build?path=${encodeURIComponent(path)}`).then(row => {
        if (stopped) return;
        setState(row);
        if (!row.running) setAsked(false);
        timer = window.setTimeout(poll, row.running ? 600 : 2000);
      }).catch(() => { if (!stopped) timer = window.setTimeout(poll, 5000); });
    };
    poll();
    const wake = () => { if (!document.hidden && !stopped) { window.clearTimeout(timer); poll(); } };
    document.addEventListener('visibilitychange', wake);
    return () => { stopped = true; window.clearTimeout(timer); document.removeEventListener('visibilitychange', wake); };
  }, [path]);
  const cancel = async () => {
    setAsked(true);
    try { const result = await api('/api/library/cancel', { method: 'POST', body: JSON.stringify({ path }) }); if (!result.cancelled) setAsked(false); }
    catch { setAsked(false); }
  };
  return <span className="build-progress">
    {state?.running && state.total > 0 && <span className="build-progress-count">{` ${Math.min(state.done + 1, state.total)} of ${state.total}`}{state.seconds >= 2 ? ` · ${Math.round(state.seconds)} s` : ''}</span>}
    {state?.operations?.length > 0 && <span>{state.operations.join(' + ')}</span>}
    {state?.running && <button type="button" className="build-progress-cancel" disabled={asked} onClick={cancel} title={t('Stop this build')}>{asked ? t('Stopping…') : t('Cancel')}</button>}
  </span>;
}

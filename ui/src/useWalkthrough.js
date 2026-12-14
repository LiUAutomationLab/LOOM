import { useCallback, useEffect, useState } from 'react';
import { dismissWalkthrough, markStep, progress, readWalkthrough, resetWalkthrough, saveWalkthrough } from './walkthrough.js';

// The Get-started state: read from this browser, ticked by what happens in the app. Things that happen elsewhere say so with a
// `mt-walkthrough` event ({ step }); the one the app already sends, `mt-feature-added`, ticks "Make it solid".
export default function useWalkthrough() {
  const [state, setState] = useState(() => readWalkthrough(typeof window !== 'undefined' ? window.localStorage : null));
  const change = useCallback(next => setState(previous => { const value = typeof next === 'function' ? next(previous) : next; if (value !== previous) saveWalkthrough(window.localStorage, value); return value; }), []);
  const tick = useCallback(id => change(previous => markStep(previous, id)), [change]);
  useEffect(() => {
    const said = event => { if (event.detail?.step) tick(event.detail.step); };
    const added = () => tick('feature');
    window.addEventListener('mt-walkthrough', said); window.addEventListener('mt-feature-added', added);
    return () => { window.removeEventListener('mt-walkthrough', said); window.removeEventListener('mt-feature-added', added); };
  }, [tick]);
  return { state, tick, ...progress(state), dismissed: state.dismissed,
    dismiss: () => change(previous => dismissWalkthrough(previous, true)), show: () => change(previous => dismissWalkthrough(previous, false)), reset: () => change(resetWalkthrough()) };
}

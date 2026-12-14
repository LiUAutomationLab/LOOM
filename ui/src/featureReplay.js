// History replay feature by feature (SC159). The History strip's Play steps through the features one at a time: for feature N the server
// writes a copy of the draft that builds only features 1..N (history.upto: later modules left out, the newest result of each chain made a
// model output), and the 3D view builds and shows that copy instead of the draft. The draft and the file are never changed; leaving the
// replay shows the whole model again. Play waits for each feature's build to be on screen before it holds it for the chosen time.
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { api } from './model.js';
import { historyMarker, historyPreview } from './historyMarker.js';
import { isReferenceModule } from './classPresentation.js';

export const REPLAY_SPEEDS = [['slow', 'Slow', 2200], ['normal', 'Normal', 1200], ['fast', 'Fast', 500]];
export const speedMs = id => (REPLAY_SPEEDS.find(row => row[0] === id) || REPLAY_SPEEDS[1])[2];

// The features the replay steps through: the History strip's chips (points and planes left out), not the suppressed ones.
// Reference geometry (planes, single points, joint origins) is not a step: the Browser lists it apart (classPresentation.js).
export const replayFeatures = (modules = []) => modules.filter(module => !module.suppressed && module.class && !isReferenceModule(module));

// The replay's position: { active, index (1..count; count + 1 never happens), playing }. `count` is the number of features.
export const REPLAY_OFF = { active: false, index: 0, playing: false };
export function replayReducer(state, action) {
  const count = action.count ?? 0, clamp = index => Math.min(Math.max(index, 1), Math.max(count, 1));
  const endOf = (row, total) => (row.end == null ? {} : { end: Math.min(Math.max(row.end, 1), Math.max(total, 1)) });
  switch (action.type) {
    // `end`: Play stops after this feature (the History bar's place when rolled back); without it, after the last.
    case 'start': return count ? { active: true, index: 1, playing: true, ...endOf(action, count) } : REPLAY_OFF;
    case 'stop': return REPLAY_OFF;
    case 'goto': return count ? { active: true, index: clamp(action.index), playing: false } : REPLAY_OFF;
    case 'first': return count ? { active: true, index: 1, playing: false } : REPLAY_OFF;
    case 'prev': return count ? { active: true, index: clamp((state.active ? state.index : count + 1) - 1), playing: false } : REPLAY_OFF;
    case 'next': return !count ? REPLAY_OFF : state.active && state.index >= count ? REPLAY_OFF : { active: true, index: clamp(state.active ? state.index + 1 : 1), playing: false };
    case 'toggle':
      if (!count) return REPLAY_OFF;
      if (state.playing) return { ...state, playing: false };
      return !state.active || state.index >= (state.end ?? count) ? { active: true, index: 1, playing: true, ...endOf(action, count) } : { ...state, playing: true };
    case 'tick':   // the held feature has been shown long enough: the next one, or, after the last, the whole model
      if (!state.active || !state.playing) return state;
      return state.index >= Math.min(state.end ?? count, count) ? REPLAY_OFF : { ...state, index: state.index + 1 };
    case 'fit':    // the features changed under the replay (an edit): keep the place if it is still there
      return state.active && state.index > count ? (count ? { ...state, index: count, playing: false } : REPLAY_OFF) : state;
    default: return state;
  }
}

// The History marker of a file (historyMarker.js), kept current: "Roll History Marker Here" on a chip sets it, "Roll Marker to the End" clears it.
export function useHistoryMarker(path) {
  const [marker, setMarker] = useState(() => historyMarker(path));
  useEffect(() => {
    setMarker(historyMarker(path));
    const on = event => { if ((event.detail?.path || '') === (path || '')) setMarker(event.detail?.name || null); };
    window.addEventListener('mt-history-marker', on);
    return () => window.removeEventListener('mt-history-marker', on);
  }, [path]);
  return marker;
}

// The marker the 3D view builds to: the Browser bar's drag preview while one is on (historyMarker.js), else the marker itself.
export function useShownMarker(path) {
  const marker = useHistoryMarker(path);
  const [preview, setPreview] = useState(() => historyPreview(path));
  useEffect(() => {
    setPreview(historyPreview(path));
    const on = event => { if ((event.detail?.path || '') === (path || '')) setPreview(historyPreview(path)); };
    window.addEventListener('mt-history-preview', on);
    return () => window.removeEventListener('mt-history-preview', on);
  }, [path]);
  return preview ? preview.name : marker;
}

// Rolled back: with the marker on a feature before the last, the model is built only up to it, as a CAD history marker does: the later
// features are greyed and not built, a sketch or feature before the marker can be edited in that state, and new features go in after it.
// "Roll Marker to the End" builds everything again. A replay (Play, the step buttons) takes over the view while it runs.
export const rolledBackTo = (features = [], marker = null) => {
  const at = marker ? features.findIndex(row => row.name === marker) + 1 : 0;
  return at > 0 && at < features.length ? { name: marker, index: at } : null;
};

// The hook the 3D view uses: `source` is what it should build instead of the draft while the replay is on, or while the History marker is
// rolled back (null otherwise). `loading` is the view's own "a build is running" flag, so Play holds each feature only once it is drawn.
export function useFeatureReplay({ modules = [], source = '', path = '', loading = false, marker = null }) {
  const features = replayFeatures(modules), count = features.length;
  const rolled = rolledBackTo(features, marker);
  const [state, dispatchRaw] = useReducer(replayReducer, REPLAY_OFF);
  const [speed, setSpeed] = useState(() => { try { return localStorage.getItem('mt-replay-speed') || 'normal'; } catch { return 'normal'; } });
  const [shown, setShown] = useState(null), [error, setError] = useState('');   // shown: { index, name, source } of the build on screen
  const cache = useRef(new Map()), countNow = useRef(count);
  countNow.current = count;
  const dispatch = useCallback(action => dispatchRaw({ ...(typeof action === 'string' ? { type: action } : action), count: countNow.current }), []);
  useEffect(() => { try { localStorage.setItem('mt-replay-speed', speed); } catch { /* not remembered */ } }, [speed]);
  useEffect(() => { cache.current.clear(); dispatch('fit'); }, [source, path, count, dispatch]);
  useEffect(() => { dispatch('stop'); setShown(null); }, [path, dispatch]);
  const name = state.active ? features[state.index - 1]?.name : rolled ? rolled.name : null;
  const slot = state.active ? state.index : rolled ? 'marker' : null;   // what the build on screen is for: a replay step, or the rolled-back marker
  useEffect(() => {
    if (!slot || !name) { setShown(null); setError(''); return undefined; }
    let cancelled = false;
    const key = `${name}\n${source}`;
    const request = cache.current.get(key) || api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: 'history.upto', params: { name }, source_path: path, source }) });
    cache.current.set(key, request);
    request.then(result => { if (!cancelled) { setShown({ index: slot, name, source: result.replay_source }); setError(''); } })
      .catch(failure => { if (!cancelled) { cache.current.delete(key); setError(failure.message || String(failure)); if (slot !== 'marker') dispatch({ type: 'goto', index: state.index }); } });
    return () => { cancelled = true; };
  }, [slot, name, source, path, dispatch]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // rolled back: fetch the copies one feature either side too, so moving the bar by one step does not wait for them
    if (state.active || !rolled) return;
    for (const neighbour of [features[rolled.index - 2], features[rolled.index]]) {
      if (!neighbour || neighbour === features[count - 1]) continue;   // the last feature is the whole model: nothing to fetch
      const key = `${neighbour.name}\n${source}`;
      if (cache.current.has(key)) continue;
      const request = api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: 'history.upto', params: { name: neighbour.name }, source_path: path, source }) });
      request.catch(() => cache.current.delete(key));
      cache.current.set(key, request);
    }
  }, [rolled?.name, source, path, state.active]);   // eslint-disable-line react-hooks/exhaustive-deps
  const ready = Boolean(shown && state.active && shown.index === state.index && !loading);
  useEffect(() => {   // Play: hold the feature on screen for the chosen time, then the next
    if (!state.playing || !ready) return undefined;
    const timer = window.setTimeout(() => dispatch('tick'), speedMs(speed));
    return () => window.clearTimeout(timer);
  }, [state.playing, ready, speed, state.index, dispatch]);
  const built = state.active ? (shown ? shown.source : null) : rolled && shown?.index === 'marker' && shown.name === rolled.name ? shown.source : null;
  return { ...state, count, features, feature: state.active ? features[state.index - 1] || null : null, source: built,
    rolledTo: state.active ? null : rolled, ready, error, speed, setSpeed, dispatch };
}

import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from './model.js';
import { projectSourcePayload } from './previewOutputs.js';
const clone = value => structuredClone(value);
function snapshot(geometry, recipe, positions) {
  const values = new Map((geometry?.parameters || []).map(row => [row.id, row.default_value]));
  return {
    geometry,
    recipe: recipe && {
      ...recipe,
      parameters: (recipe.parameters || []).map(row => values.has(row.id) ? {
        ...row,
        default_value: values.get(row.id)
      } : row)
    },
    ...(positions !== undefined ? {
      node_positions: Object.fromEntries(Object.entries(positions).sort(([a], [b]) => a.localeCompare(b)))
    } : {})
  };
}
export default function useModelEditing({
  scopeKey,
  architecture,
  geometry,
  recipe,
  librarySourcePath = '',
  enabled = true,
  libraryDocument,
  onSourceWorkspace,
  layoutPositions
}) {
  const [source, setSource] = useState(''),
    [locations, setLocations] = useState({});
  const [error, setError] = useState(''),
    [pending, setPending] = useState(false);
  const [draftVersion, setDraftVersion] = useState(0),
    [historyVersion, setHistoryVersion] = useState(0);
  const [modelEpoch, setModelEpoch] = useState(0),
    [hasSourceEdits, setHasSourceEdits] = useState(false);
  const current = useRef({}),
    request = useRef(0),
    accepted = useRef(''),
    dirty = useRef(false);
  const history = useRef([]),
    cursor = useRef(-1),
    observed = useRef(''),
    skipGeneration = useRef('');
  const compiled = useRef(false);
  current.current = {
    architecture,
    ...snapshot(geometry, recipe, layoutPositions),
    onSourceWorkspace,
    library_source_path: librarySourcePath,
    libraryDocument
  };
  const signature = geometry && recipe ? JSON.stringify(snapshot(geometry, recipe, layoutPositions)) : '';
  const record = useCallback((model, text) => {
    const entry = {
      ...clone(model),
      source: text,
      hasSourceEdits: compiled.current
    };
    history.current = [...history.current.slice(0, cursor.current + 1), entry].slice(-80);
    cursor.current = history.current.length - 1;
    setHistoryVersion(value => value + 1);
  }, []);
  useEffect(() => {
    request.current++;
    dirty.current = false;
    accepted.current = '';
    observed.current = '';
    skipGeneration.current = '';
    history.current = [];
    cursor.current = -1;
    compiled.current = false;
    setSource('');
    setLocations({});
    setError('');
    setPending(false);
    setHasSourceEdits(false);
    setHistoryVersion(value => value + 1);
  }, [scopeKey]);
  useEffect(() => {
    if (!signature || !enabled) return;
    if (observed.current !== signature) {
      observed.current = signature;
      record(snapshot(geometry, recipe, layoutPositions), '');
    }
    if (!accepted.current && !dirty.current) {
      accepted.current = libraryDocument.source;
      setSource(libraryDocument.source);
      setLocations(libraryDocument.source_map || {});
      if (history.current[cursor.current]) history.current[cursor.current].source = libraryDocument.source;
      return;
    }
    if (dirty.current || skipGeneration.current === signature) return;
    const token = ++request.current;
    setPending(true);
    const timer = window.setTimeout(() => api('/api/library/project', {
      method: 'POST',
      body: JSON.stringify(projectSourcePayload({sourcePath:librarySourcePath,source:accepted.current,
        geometry:current.current.geometry,recipe:current.current.recipe,nodePositions:current.current.node_positions}))
    }).then(result => {
      if (request.current !== token) return;
      accepted.current = result.source;
      setSource(result.source);
      setLocations(result.source_map || {});
      setError('');
      if (history.current[cursor.current]) history.current[cursor.current].source = result.source;
      const next = snapshot(result.geometry, result.recipe, result.layout_positions);
      observed.current = JSON.stringify(next);
      skipGeneration.current = observed.current;
      if (history.current[cursor.current]) Object.assign(history.current[cursor.current], clone(next));
      setPending(false);
      current.current.onSourceWorkspace?.(result);
      setModelEpoch(value => value + 1);
    }).catch(failure => {
      if (request.current === token) setError(failure.message);
    }).finally(() => {
      if (request.current === token) setPending(false);
    }), 100);
    return () => {
      window.clearTimeout(timer);
      if (request.current === token) request.current++;
    };
  }, [scopeKey, signature, architecture, enabled, record, Boolean(libraryDocument)]);
  const editSource = useCallback(text => {
    request.current++;
    dirty.current = true;
    setSource(text);
    setPending(true);
    setError('');
    setDraftVersion(value => value + 1);
  }, []);
  const acceptSaved = useCallback(result => {
    request.current++;
    dirty.current = false;
    accepted.current = result.source;
    compiled.current = false;
    const next = snapshot(result.geometry, result.recipe, result.layout_positions);
    observed.current = JSON.stringify(next);
    skipGeneration.current = observed.current;
    if (history.current[cursor.current]) {
      Object.assign(history.current[cursor.current], clone(next), { source: result.source, hasSourceEdits: false });
    }
    setSource(result.source);
    setLocations(result.source_map || {});
    setError('');
    setPending(false);
    setHasSourceEdits(false);
    current.current.onSourceWorkspace?.(result);
    setModelEpoch(value => value + 1);
  }, []);
  const acceptDraft = useCallback(result => {
    request.current++;
    dirty.current = false;
    accepted.current = result.source;
    compiled.current = true;
    const next = snapshot(result.geometry,result.recipe,result.layout_positions);
    observed.current = JSON.stringify(next);
    skipGeneration.current = observed.current;
    record(next,result.source);
    setSource(result.source);
    setLocations(result.source_map || {});
    setError('');setPending(false);setHasSourceEdits(true);
    current.current.onSourceWorkspace?.(result);
    setModelEpoch(value=>value+1);
  }, [record]);
  useEffect(() => {
    if (!dirty.current || !enabled || !draftVersion) return;
    const text = source,
      token = ++request.current;
    const timer = window.setTimeout(() => api('/api/library/edit', {
      method: 'POST',
      body: JSON.stringify({
        source_path: librarySourcePath,
        source: text
      })
    }).then(result => {
      if (request.current !== token) return;
      const next = snapshot(result.geometry, result.recipe, result.layout_positions),
        nextSignature = JSON.stringify(next);
      observed.current = nextSignature;
      skipGeneration.current = nextSignature;
      compiled.current = true;
      record(next, text);
      accepted.current = text;
      dirty.current = false;
      setLocations(result.source_map || {});
      setError('');
      setHasSourceEdits(true);
      setPending(false);
      current.current.onSourceWorkspace?.(result);
      setModelEpoch(value => value + 1);
    }).catch(failure => {
      if (request.current === token) setError(failure.message);
    }).finally(() => {
      if (request.current === token) setPending(false);
    }), 450);
    return () => {
      window.clearTimeout(timer);
      if (request.current === token) request.current++;
    };
  }, [draftVersion, scopeKey, enabled, record, Boolean(libraryDocument)]);
  const restore = useCallback(direction => {
    if (dirty.current) {
      request.current++;
      dirty.current = false;
      setSource(accepted.current);
      setError('');
      setPending(false);
      return;
    }
    const index = cursor.current + direction,
      entry = history.current[index];
    if (!entry) return;
    const restoreToken=++request.current;
    cursor.current = index;
    const next = snapshot(clone(entry.geometry), clone(entry.recipe), entry.node_positions);
    observed.current = JSON.stringify(next);
    skipGeneration.current = entry.source ? observed.current : '';
    compiled.current = entry.hasSourceEdits;
    accepted.current = entry.source;
    setSource(entry.source);
    setError('');
    setPending(Boolean(entry.source));
    setHasSourceEdits(entry.hasSourceEdits);
    current.current.onSourceWorkspace?.({
      ...current.current.libraryDocument,
      geometry: next.geometry,
      recipe: next.recipe,
      layout_positions: next.node_positions || {},
      source: entry.source
    });
    setModelEpoch(value => value + 1);
    setHistoryVersion(value => value + 1);
    if (entry.source) api('/api/library/edit', {
      method: 'POST',
      body: JSON.stringify({
        source_path: current.current.library_source_path,
        source: entry.source
      })
    }).then(result => {
      if (request.current===restoreToken && observed.current === JSON.stringify(next)) {
        // Re-evaluation can refresh derived geometry after a shared MT/backend
        // change. Rebase this history entry instead of recording a new user edit
        // that would discard the redo branch or loop on stale preview metadata.
        const refreshed=snapshot(result.geometry,result.recipe,result.layout_positions);
        observed.current=JSON.stringify(refreshed);
        skipGeneration.current=observed.current;
        Object.assign(entry,clone(refreshed));
        setLocations(result.source_map || {});
        current.current.onSourceWorkspace?.(result);
      }
    }).catch(failure => {if(request.current===restoreToken)setError(failure.message);})
      .finally(()=>{if(request.current===restoreToken)setPending(false);});
  }, []);
  const undo = useCallback(() => restore(-1), [restore]),
    redo = useCallback(() => restore(1), [restore]);
  useEffect(() => {
    const handler = event => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName) || event.target.isContentEditable) return;
      if (!(event.ctrlKey || event.metaKey)) return;
      if (event.key.toLowerCase() === 'z') {
        event.preventDefault();
        (event.shiftKey ? redo : undo)();
      }
      if (event.key.toLowerCase() === 'y') {
        event.preventDefault();
        redo();
      }
    };
    if (enabled && signature) window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [enabled, signature, undo, redo]);
  return {
    source,
    locations,
    error,
    pending,
    editSource,
    acceptSaved,
    acceptDraft,
    undo,
    redo,
    modelEpoch,
    hasSourceEdits,
    sourceBacked: Boolean(libraryDocument),
    canUndo: dirty.current || cursor.current > 0,
    canRedo: cursor.current < history.current.length - 1,
    locked: dirty.current,
    historyVersion
  };
}

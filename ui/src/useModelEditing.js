import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useKeptCallback } from './keptCallbacks.js';   // SPD-037: callbacks that hold only the newest render, not the first model
import { api } from './model.js';
import { built as previewBuilt } from './previewDifference.js';
import { projectSourcePayload, expectEditReply } from './previewOutputs.js';
import { revertSteps } from './editHistory.js';
import { signatureOf, leanHistory } from './modelSignature.js';
import { instanceRow } from './workspaceTransport.js';
import { liveBuildOf } from './chat/liveBuilds.js';
import { buildUptoFor } from './editRollback.js';   // Round 3 PF-031: a panel's preview built up to the edited feature
// History copies. The meshes' big number lists (vertices, triangles and the like) are shared with the reply they came from: nothing changes
// them in place, and copying them took 0.4 s at every edit of the Bicycle (P8, docs/benchmarks/FRAME_TIMES_2026-11-21.md). Everything else is still
// a deep copy, in the same key order (the signatures compare it, modelSignature.js).
const copyValue = value => value !== null && typeof value === 'object' ? structuredClone(value) : value;
const cloneRow = row => {
  if (!row || typeof row !== 'object' || Array.isArray(row)) return copyValue(row);
  const placed = Object.prototype.hasOwnProperty.call(row, 'localVertices'), out = {};
  for (const key of Object.keys(row)) {
    const value = placed && key === 'vertices' ? row.localVertices : row[key];      // a placed copy stays one: reading its `vertices` makes a list of its own
    out[key] = Array.isArray(value) ? value : copyValue(value);
  }
  return placed && out.instance ? instanceRow(out) : out;
};
// The wireframe holds the bulk of a reply (on the Bicycle: 21 MB of meshes and a 31 MB program trace): its meshes are copied row by row as
// above and its other lists (the program trace, points, edges, curves) are shared whole.
const cloneWireframe = wireframe => {
  if (!wireframe || typeof wireframe !== 'object' || Array.isArray(wireframe)) return copyValue(wireframe);
  const out = {};
  for (const [key, value] of Object.entries(wireframe)) out[key] = key === 'meshes' && Array.isArray(value) ? value.map(cloneRow) : Array.isArray(value) ? value : copyValue(value);
  return out;
};
const cloneGeometry = geometry => {
  const out = {};
  for (const [key, value] of Object.entries(geometry)) out[key] = key === 'meshes' && Array.isArray(value) ? value.map(cloneRow) : key === 'wireframe' ? cloneWireframe(value) : copyValue(value);
  return out;
};
const isGeometry = value => Boolean(value && typeof value === 'object' && (Array.isArray(value.meshes) || (value.wireframe && typeof value.wireframe === 'object')));
const clone = value => {
  if (isGeometry(value)) return cloneGeometry(value);
  if (isGeometry(value?.geometry)) {
    const out = {};
    for (const [key, item] of Object.entries(value)) out[key] = key === 'geometry' ? cloneGeometry(item) : copyValue(item);
    return out;
  }
  return structuredClone(value);
};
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
  keysEnabled = true,
  libraryDocument,
  onSourceWorkspace,
  layoutPositions
}) {
  const [source, setSource] = useState(''),
    [locations, setLocations] = useState({});
  const sourceNow = useRef(''); sourceNow.current = source;
  // a live build (chat/LiveBuildCard.jsx) is writing this file: only its own steps (group live-<run>) change the draft meanwhile; any other
  // edit (3D, Inspect, a ribbon command, Undo) is refused with the mt-live-locked event, so the agent's steps never land on a changed draft
  const liveLocked = (text, group) => Boolean(liveBuildOf(librarySourcePath)) && !String(group || '').startsWith('live-') && text !== sourceNow.current;
  const refuseLive = () => window.dispatchEvent(new CustomEvent('mt-live-locked', { detail: { path: librarySourcePath } }));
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
  const editGroup = useRef(null), editFinal = useRef(false);
  const immediate = useRef(false);   // a finished command (OK, Finish sketch) builds at once; typing waits for a pause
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
  // a short name of the whole model (every mesh included): only when it changed, not on every render as before
  const signature = useMemo(() => geometry && recipe ? signatureOf(snapshot(geometry, recipe, layoutPositions)) : '', [geometry, recipe, layoutPositions]);
  // `own`: the step is the edit that set the group (its build came back), so it takes the group and the OK mark. A step recorded for a model
  // seen from outside (the observation below) must not take them: it did, when the view changed while an OK was being built, and the OK's
  // own step then came without its mark, so a panel's revert could undo it (hand build item 48)
  const record = useKeptCallback((model, text, own = true) => {
    const entry = {
      ...clone(model),
      source: text,
      hasSourceEdits: compiled.current,
      group: own ? editGroup.current : null,
      final: own ? editFinal.current : false     // a panel's OK: its preview group is closed, no later revert of that group touches it (editHistory.js)
    };
    if (own) {
      editGroup.current = null;   // only the edit that set it; the drag's next send sets it again
      editFinal.current = false;
    }
    // the edits of one gesture (a number dragged in the Code view) are one undo step: a later one replaces the earlier
    if (entry.group && history.current[cursor.current]?.group === entry.group) history.current = [...history.current.slice(0, cursor.current), entry];
    else history.current = [...history.current.slice(0, cursor.current + 1), entry].slice(-80);
    cursor.current = history.current.length - 1;
    history.current = leanHistory(history.current, cursor.current);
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
      record(snapshot(geometry, recipe, layoutPositions), '', false);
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
      observed.current = signatureOf(next);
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
  const editSource = useKeptCallback((text, options) => {
    if (liveLocked(text, options?.group)) { refuseLive(); return false; }
    editGroup.current = options?.group || null;   // edits sharing a group become one undo step
    editFinal.current = Boolean(options?.group && options?.final);
    immediate.current = Boolean(options?.immediate);
    request.current++;
    dirty.current = true;
    setSource(text);
    setPending(true);
    setError('');
    setDraftVersion(value => value + 1);
  }, []);
  const acceptSaved = useKeptCallback(result => {
    request.current++;
    dirty.current = false;
    accepted.current = result.source;
    compiled.current = false;
    const next = snapshot(result.geometry, result.recipe, result.layout_positions);
    observed.current = signatureOf(next);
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
  const acceptDraft = useKeptCallback(result => {
    request.current++;
    dirty.current = false;
    accepted.current = result.source;
    compiled.current = true;
    const next = snapshot(result.geometry,result.recipe,result.layout_positions);
    observed.current = signatureOf(next);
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
    const timer = window.setTimeout(() => {
      const upto = buildUptoFor(librarySourcePath, { group: editGroup.current, final: editFinal.current });   // Round 3 PF-031: a panel's preview while a feature is edited
      const given = api('/api/library/edit', {
        method: 'POST',
        body: JSON.stringify({
          source_path: librarySourcePath,
          source: text,
          ...(upto ? { build_upto: upto } : {})
        })
      }).then(result => {
        if (request.current !== token) return false;     // a newer change replaced it: the view is not given this reply
        const next = snapshot(result.geometry, result.recipe, result.layout_positions),
          nextSignature = signatureOf(next);
        observed.current = nextSignature;
        skipGeneration.current = nextSignature;
        compiled.current = true;
        record(next, text);
        previewBuilt(text);     // a panel's preview: ask for its exact removed and added material (F-c)
        accepted.current = text;
        dirty.current = false;
        setLocations(result.source_map || {});
        setError('');
        setHasSourceEdits(true);
        setPending(false);
        current.current.onSourceWorkspace?.(result);
        setModelEpoch(value => value + 1);
        return Boolean(current.current.onSourceWorkspace);
      });
      expectEditReply(librarySourcePath, text, given);     // the 3D view takes its model from this reply and does not ask /evaluate for the same text
      given.catch(failure => {
        if (request.current === token) setError(failure.message);
      }).finally(() => {
        if (request.current === token) setPending(false);
      });
    }, immediate.current ? 0 : 450);
    return () => {
      window.clearTimeout(timer);
      if (request.current === token) request.current++;
    };
  }, [draftVersion, scopeKey, enabled, record, Boolean(libraryDocument)]);
  const restore = useKeptCallback(direction => {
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
    observed.current = signatureOf(next);
    skipGeneration.current = entry.source ? observed.current : '';
    compiled.current = entry.hasSourceEdits;
    accepted.current = entry.source;
    setSource(entry.source);
    setError('');
    setPending(Boolean(entry.source));
    setHasSourceEdits(entry.hasSourceEdits);
    if (entry.geometry && entry.recipe) current.current.onSourceWorkspace?.({
      ...current.current.libraryDocument,
      geometry: next.geometry,
      recipe: next.recipe,
      layout_positions: next.node_positions || {},
      source: entry.source
    });
    setModelEpoch(value => value + 1);
    setHistoryVersion(value => value + 1);
    if (!entry.source) return;
    const given = api('/api/library/edit', {
      method: 'POST',
      body: JSON.stringify({
        source_path: current.current.library_source_path,
        source: entry.source
      })
    }).then(result => {
      if (request.current===restoreToken && observed.current === signatureOf(next)) {
        // Re-evaluation can refresh derived geometry after a shared MT/backend
        // change. Rebase this history entry instead of recording a new user edit
        // that would discard the redo branch or loop on stale preview metadata.
        if (entry.node_positions) result.layout_positions = entry.node_positions;
        const refreshed=snapshot(result.geometry,result.recipe,result.layout_positions);
        observed.current=signatureOf(refreshed);
        skipGeneration.current=observed.current;
        Object.assign(entry,clone(refreshed));
        history.current=leanHistory(history.current,cursor.current);
        setLocations(result.source_map || {});
        current.current.onSourceWorkspace?.(result);
        return Boolean(current.current.onSourceWorkspace);
      }
      return false;
    });
    expectEditReply(current.current.library_source_path, entry.source, given);
    given.catch(failure => {if(request.current===restoreToken)setError(failure.message);})
      .finally(()=>{if(request.current===restoreToken)setPending(false);});
  }, []);
  // A panel taking back its own live preview: only that preview, never a confirmed edit or someone else's (editHistory.js, item 36)
  const revertGroup = useKeptCallback(group => {
    const top = history.current[cursor.current];
    for (const step of revertSteps({ pending: dirty.current ? { group: editGroup.current, final: editFinal.current } : null, top: top ? { group: top.group, final: top.final } : null }, group)) {
      restore(-1);
      if (step === 'cancel') { editGroup.current = null; editFinal.current = false; }
    }
  }, [restore]);
  const undo = useKeptCallback(() => { if (Boolean(liveBuildOf(librarySourcePath))) { refuseLive(); return; } restore(-1); }, [restore, librarySourcePath]),   // eslint-disable-line react-hooks/exhaustive-deps
    redo = useKeptCallback(() => { if (Boolean(liveBuildOf(librarySourcePath))) { refuseLive(); return; } restore(1); }, [restore, librarySourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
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
    if (enabled && signature && keysEnabled) window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [enabled, keysEnabled, signature, undo, redo]);
  return {
    checkpoint() {
      const entries = history.current.map(({source, group, final, hasSourceEdits, node_positions, ...rest}) =>
        source ? { source, group, final, hasSourceEdits, node_positions } : { source, group, final, hasSourceEdits, node_positions, ...rest });
      return { entries, cursor: cursor.current };
    },
    restoreCheckpoint(state, text) {
      history.current = state.entries.slice();
      cursor.current = state.cursor;
      const acceptedText = history.current[cursor.current]?.source;
      dirty.current = false;
      if (acceptedText) restore(0);
      if (acceptedText !== text) editSource(text, { immediate: true });
    },
    source,
    locations,
    error,
    pending,
    editSource,
    acceptSaved,
    acceptDraft,
    undo,
    redo,
    revertGroup,
    modelEpoch,
    hasSourceEdits,
    sourceBacked: Boolean(libraryDocument),
    canUndo: dirty.current || cursor.current > 0,
    canRedo: cursor.current < history.current.length - 1,
    locked: dirty.current,
    historyVersion
  };
}

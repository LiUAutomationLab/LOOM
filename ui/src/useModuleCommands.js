import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './model.js';
import { rememberPreview, forget as forgetPreview } from './previewDifference.js';
import { createLibraryLists } from './libraryLists.js';
import { modulesPresent } from './moduleCommands.js';
import { setClassShows } from './classPresentation.js';

// The class lists last loaded, for a file opened later: it starts with them, so its ribbon is there at once. A file waited for the browser to be
// idle before its ribbon came, and the ribbon arriving moved the dock and the Chat under it 138 px down, during a build too (2026-12-22).
const known = { catalog: [], symbols: [] };

const libraryLists = createLibraryLists(command => api('/api/library/command', { method: 'POST', body: JSON.stringify({ command }) }).then(result => result.classes || []));

// Talks to POST /api/library/command. `run` sends the current draft source with a command and, when the
// server returns new source, hands it to the draft editor (editSource), so undo, compile and save behave
// exactly as they do for typed edits.
export default function useModuleCommands({ sourcePath, source, editSource, undo, revertGroup, enabled = true }) {
  const [activeComponent, setActiveComponent] = useState('');
  useEffect(() => setActiveComponent(''), [sourcePath]);
  const sourceNow = useRef(source); sourceNow.current = source;   // the draft as it is now, for a preview that starts from it
  const listed = useRef(null);   // the source whose modules, parameters and document a command reply already gave
  const [modulesFor, setModulesFor] = useState(null);   // the model the module list belongs to: the ribbon tells a model just opened from features just added
  const [modules, setModules] = useState([]), [parameters, setParameters] = useState([]), [catalog, setCatalog] = useState(() => known.catalog), [symbols, setSymbols] = useState(() => known.symbols);
  const listsFor = useRef({});   // the file each list was last read from: code that does not read keeps them, as the 3D view keeps its model (2026-12-13)
  const [fileDoc, setFileDoc] = useState({ units: null, precision: null, properties: {}, views: [] });   // what the file says about itself
  const post = useCallback((command, params = {}, withSource = true, from) => api('/api/library/command', {
    method: 'POST',
    body: JSON.stringify({ command, params, ...(withSource ? { source_path: sourcePath, source: from ?? sourceNow.current } : {}) }),
  }), [sourcePath]);   // the draft is read when sent (sourceNow): typing does not make new tools, so the ribbon and every tab do not draw again per key (SPD-032)
  useEffect(() => {
    if (!enabled || !source) { setModules([]); setModulesFor(null); setParameters([]); return undefined; }
    if (source === listed.current) { listed.current = null; return undefined; }   // the command that made this text sent its lists with it (once: an undo back to it asks again)
    let cancelled = false;
    const timer = window.setTimeout(() => {
      const keep = kind => listsFor.current[kind] === sourcePath;
      // the three lists in one request (draft.lists): a live build changes the draft at every step, and each list read the text again (#16, 2026-12-22)
      const lists = post('draft.lists');
      const reads = lists.then(result => { if (!cancelled) { listsFor.current.modules = sourcePath; setModules(result.modules || []); setModulesFor(sourcePath); if (result.document) setFileDoc(result.document); } return true; })
        .catch(() => { if (!cancelled && !keep('modules')) { setModules([]); setModulesFor(null); } return false; });
      // text that does not read keeps the parameters it had, when they were this file's
      Promise.all([reads, lists.then(result => result.parameters || [], () => null)]).then(([read, rows]) => {
        if (cancelled || ((!read || !rows) && keep('parameters'))) return;
        if (read && rows) listsFor.current.parameters = sourcePath;
        setParameters(rows || []);
      });
    }, 250);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [enabled, source, post]);
  // The insertable classes do not depend on the draft, so they load once for every open file (libraryLists.js), and again when the library
  // changes: a class can be added while the app runs (Create MT class, a new file, an import), and the editor would flag it as unknown.
  const described = useRef(new Map());
  useEffect(() => {
    let stop = null;   // the latest load's guard: a load that answers after a newer one, or after the file closed, is not shown
    let unsubscribe = null;
    // The two lists are 0.9 MB between them and nothing on screen needs them before the model is drawn: ask when the browser is idle (at the latest
    // after 1.5 s), so they do not compete with the model's own reply at load. The 3D view and the tree do not read them.
    const begin = () => {
      unsubscribe = libraryLists.subscribe(lists => {
        let current = true;
        stop?.(); stop = () => { current = false; };
        lists.catalog.then(classes => { known.catalog = classes; if (current) { setClassShows(classes); setCatalog(classes); described.current.clear(); } }).catch(() => {});   // how each class shows: the server's word (classPresentation.js)
        lists.symbols.then(classes => { known.symbols = classes; if (current) setSymbols(classes); }).catch(() => {});
      });
    };
    const idle = window.requestIdleCallback ? window.requestIdleCallback(begin, { timeout: 1500 }) : window.setTimeout(begin, 400);
    return () => { (window.cancelIdleCallback || window.clearTimeout)(idle); unsubscribe?.(); stop?.(); };
  }, []);
  // `options.from` runs the command on that source instead of the draft as it is now, and `options.group` makes the edit replace an earlier one of the same group in the undo
  // history: a panel's live preview and the final OK on it are one step, and the OK does not insert twice.
  const run = useCallback(async (command, params, options) => {
    const scoped = activeComponent && command === 'module.insert' && params.class !== 'Geometry.Assembly.Component';
    const result = await post(command, scoped ? { ...params, activeComponent } : params, true, options?.from);
    if (options?.isStale?.()) return null;   // the panel moved on (another change, Cancel) while this preview was being built: it is not shown
    if (result.source !== undefined) {
      listed.current = result.source;
      if (options?.group && !options.final && typeof options.from === 'string') rememberPreview(sourcePath, options.from, result.source);   // F-c: its build asks for the exact difference
      else if (options?.final) forgetPreview();
      options?.onApplied?.();   // said at once, before anything else can run: an OK pressed now knows the preview is in the draft (item 36)
      editSource(result.source, { immediate: true, ...(options?.group ? { group: options.group, final: Boolean(options.final) } : {}) });   // a finished command: build it now, not after a typing pause
      setModules(result.modules || []); setModulesFor(sourcePath); setParameters(result.parameters || []); if (result.document) setFileDoc(result.document);
    }
    return result;
  }, [post, editSource, activeComponent]);
  // A class's inputs do not depend on the draft, so ask once per class: reopening a command shows its fields at once.
  const describe = useCallback(cls => {
    if (!described.current.has(cls)) {
      const request = post('module.describe', { class: cls }, false);
      described.current.set(cls, request);
      request.catch(() => described.current.delete(cls));   // a failure is not remembered
    }
    return described.current.get(cls);
  }, [post]);
  // A preview that fails is not applied, and says why: the panel shows the server's message at once, not only when OK is pressed. A stale one says nothing.
  const preview = useCallback(async (command, params, options) => {
    try { return await run(command, params, options); } catch (failure) { return options?.isStale?.() ? null : { previewError: failure?.message || 'The preview could not be built' }; }
  }, [run]);
  const currentSource = useCallback(() => sourceNow.current, []);
  // a panel's preview group taken back: only that unconfirmed preview (useModelEditing.revertGroup); without a group, a plain undo
  const revert = useCallback(group => (group && revertGroup ? revertGroup(group) : undo?.()), [undo, revertGroup]);
  const sweep = useCallback(params => post('inspect.sweep', params), [post]);
  const fitted = useCallback(params => post('inspect.fitted', params), [post]);   // the best variants solved again with Fitted
  const variantDifference = useCallback(params => post('inspect.variant_difference', params), [post]);
  const sweepMeasures = useCallback(() => post('inspect.measures', {}), [post]);   // what a sweep, gallery or compare can measure besides volume, mass, size
  const briefLimits = useCallback(() => post('inspect.brief_limits', {}), [post]);   // the Brief's numeric requirements as limits (EXP-052)
  const pickWords = useCallback((solid, picks) => post('pick.words', { solid, picks }), [post]);   // selector words that name picked faces, if every pick has one
  const pickEdgeWords = useCallback((solid, picks) => post('pick.edge_words', { solid, picks }), [post]);   // `edge:top/normal:-y`: the two faces a picked edge joins
  const pickCornerWords = useCallback((solid, picks) => post('pick.corner_words', { solid, picks }), [post]);   // `corner:top/normal:-x/normal:-y`: the three faces that meet at a picked corner
  // One object per change, not per render: the app stores it, so a new object every render made it re-render forever.
  // After a panel's Cancel the draft is back at once but the module list follows ~250 ms later: a panel opened in that gap guessed a module that is gone ("No module
  // named 'flange2'"). A listed module whose name is nowhere in the draft is left out until the list catches up.
  const presentWas = useRef(null);   // the same list while typing leaves it the same (SPD-032)
  const present = useMemo(() => {
    const next = modulesPresent(modules, source), was = presentWas.current;
    if (was && was.length === next.length && was.every((row, at) => row === next[at])) return was;
    presentWas.current = next;
    return next;
  }, [modules, source]);
  return useMemo(() => ({ path: sourcePath, activeComponent, setActiveComponent, modules: present, modulesFor, parameters, document: fileDoc, catalog, symbols, run, preview, currentSource, revert, describe, sweep, fitted, sweepMeasures, briefLimits, variantDifference, pickWords, pickEdgeWords, pickCornerWords }), [sourcePath, activeComponent, present, modulesFor, parameters, fileDoc, catalog, symbols, run, preview, currentSource, revert, describe, sweep, fitted, sweepMeasures, briefLimits, variantDifference, pickWords, pickEdgeWords, pickCornerWords]);
}

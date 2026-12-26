import { noteOpenWork, openWorkNames } from './openWork.js'; import { clearSketchDraft, draftOffer, holdSketchDraft, readSketchDraft, releaseSketchDraft, saveSketchDraft } from './sketch/sketchDrafts.js';
import { LIST_NAMES } from './sketch/linkedEdges.js';
import React, { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { arrowLengths } from './directionArrows.js';
import { useKeptCallback } from './keptCallbacks.js';
import { useMoveArrow } from './useMoveArrow.js';   // tool guide batch F (2026-12-09)
import { createPortal } from 'react-dom';
import { historyMarker, rollTo, setHistoryMarker } from './historyMarker.js';
import { effectiveMarker, rolledNames } from './treeRollback.js';
import { replayFeatures } from './featureReplay.js';
import { PanelTopClose, RefreshCw, Save } from 'lucide-react';
import { ActiveContext, useSlots } from './Slots.jsx';
import { api } from './model.js';
import { bringIn } from './InPlaceBar.jsx';
import { isNeighbour, useInPlace, withNeighbours } from './inPlace.js';
import { lengthMetres, lengthSign } from './moduleCommands.js';
import useInstant3D from './useInstant3D.js';
import { useDisplayUnits } from './documentSettings.js';
import { faceBoundarySegments, faceSketchOrigin, planeAxes } from './sketch/sketchUnderlay.js';
import { setModelReach } from './modelScale.js';
import { setPortRules } from './portRules.js';
import { friendlyWarning } from './workspaceMessages.js';
import ModelWarnings from './notices/ModelWarnings.jsx';
import { keepWithDisk } from './diskWatch.js';
import PendingNote, { hasSolids } from './PendingNote.jsx';
import PanelHandle from './PanelHandle.jsx';
import usePanelSize from './usePanelSize.js';
import { limitFor } from './panelSize.js';
import ThreeWireframe from './ThreeWireframe.jsx';
import { featureViewHeld, forgetCamera } from './cameraMemory.js';
import ChatPanel from './ChatPanel.jsx';
import { CHAT_ROOM_EVENT, chatRoom, roomyWidth, setChatRoom } from './chat/chatRoom.js';
import ModelHistoryButtons from './ModelHistoryButtons.jsx';
import useModelEditing from './useModelEditing.js';
import useModuleCommands from './useModuleCommands.js';
import { WatchChip } from './MoreChecks.jsx';
import SubDCagePanel from './SubDCagePanel.jsx';
import ChecksTab from './checks/ChecksTab.jsx';
import { recordCheck } from './checks/checksModel.js';
import AnalysisPanel, { analysisKindOf, stampNow } from './AnalysisPanel.jsx';   // P5: measure, sections, surface quality, checks, history
import { exportUrl } from './actions.js';
import ProblemsPanel from './ProblemsPanel.jsx';
import { resumePanel, savedWithout, setPanelAside } from './panelSave.js';
import ModelBreadcrumbs from './ModelBreadcrumbs.jsx';
import { breadcrumbTrail } from './breadcrumbs.js';
import { featureKind } from './browserColours.js';
import { modelKind, modelViewName } from './modelKind.js';
import TimelinePanel from './TimelinePanel.jsx';
import { applyEdits, collectProblems, countProblems } from './mtProblems.js';
import { readTimes, showTimes } from './buildTimes.js';
import { indexSource } from './mtSymbols.js';
import { IDLE_MS, addSnapshot, ago } from './localHistory.js';
import { downloadFile, exportNotice } from './downloadFile.js';

// Drawing sheet exports (svg, pdf) carry the sheet options from Preferences > Design > Drawing sheets.
function sheetQuery(format) {
  if (format !== 'svg' && format !== 'pdf') return productionQuery(format);   // the shop, the batch and the milling options (Production > Shop and batch)
  const values = getValues();
  const query = { size: values['design.sheetSize'] || 'auto', projection: values['design.projection'] || 'first',
    hidden: values['design.sheetHidden'] === false ? '0' : '1', iso: values['design.sheetIso'] === false ? '0' : '1', holetable: values['design.sheetHoleTable'] === true ? '1' : '0' };
  if (values['design.sheetOrientation'] && values['design.sheetOrientation'] !== 'auto') query.orientation = values['design.sheetOrientation'];
  return query;
}

const NO_PARAMETERS = { component_id: 'live-part', parameters: [] };
const EXPORT_EXTENSION = { step: 'step', stl: 'stl', stlbinary: 'stl', stlfine: 'stl', stlbodies: 'zip', bomjson: 'json', iges: 'igs', vrml: 'wrl', brep: 'brep', xbf: 'xbf', glb: 'glb', geocheck: 'csv', svg: 'svg', pdf: 'pdf', bom: 'csv', analysis: 'json', dxf: 'dxf', dxfnotes: 'dxf', dxfsingle: 'dxf', dxfarcs: 'dxf', dxfparts: 'zip', bends: 'csv', cutlist: 'csv', cutlistparts: 'csv', weldpoints: 'csv', weldtable: 'csv', cutplan: 'csv', sheetcheck: 'csv', cost: 'csv', fabdrawing: 'svg', tubebends: 'csv', nest: 'svg', nestcsv: 'csv', buy: 'csv', steps: 'csv', nestbest: 'svg', threadtable: 'csv', fastenercheck: 'csv', decals: 'csv', routecheck: 'csv', linelist: 'csv', pcf: 'pcf', spoollist: 'csv', supportlist: 'csv', linecompare: 'csv', isometric: 'svg', wirelist: 'csv', harnessbill: 'csv', nailboard: 'svg', harnesssheet: 'svg', harnesspdf: 'pdf', plytable: 'csv', plyshear: 'csv', kbl: 'kbl', shopcheck: 'csv', moldcheck: 'csv', weldcheck: 'csv', strengthcheck: 'csv', vec: 'vec', holetable: 'csv', holecheck: 'csv', holegcode: 'nc', holeexcellon: 'zip', holetools: 'csv', drillchart: 'csv', route: 'csv', workorders: 'csv', traveller: 'html', camsim: 'svg', camsetup: 'csv', lca: 'csv', decalsheet: 'svg', packaging: 'json', camgcode: 'nc', kerfdxf: 'dxf', radiuscheck: 'csv', '3mf': '3mf' };
import { useSetting } from './useSettings.js';
import { productionQuery } from './p6/productionPrefs.js';
import { getValues } from './settings.js';
import { locationForObject, objectForLocationKey, sourceLinkIndex } from './sourceLinks.js';
import { clearDraft, readThumbnail, saveDraft, saveThumbnail } from './workspaceMemory.js';
import { DockTabs, StructureList } from './WorkspaceDock.jsx';
import SplitView from './SplitView.jsx';
import { setSourceProvider } from './help/sourceProvider.js';
import Ribbon from './Ribbon.jsx';
import ErrorBoundary from './ErrorBoundary.jsx';
import DockedPanel from './DockedPanel.jsx';
import { addConverted, listItems, readSketch, stringsIn, writeSketch } from './sketch/sketchModel.js';
import ModelLoading from './loading/ModelLoading.jsx';
import { registerFileViews } from './namedViews.js';
import { setDocumentDisplay } from './documentSettings.js';
import { newLoadId, rememberSolids, rememberedSolids } from './loading/loadProgress.js';
import { stopwatch } from './perf.js';
import { runAtMarker } from './historyMarker.js';
import defer from './defer.jsx';
import { builtPlanes, describePlane, resolvePlane, sketchPlane } from './sketchProfiles.js';
import { pickOnce } from './pickOnce.js';
import { asClassOf, classOf } from './draftClass.js';
import { toggleSheetFlat } from './sheetFlat.js';
import { LIVE_EVENT } from './chat/LiveBuildCard.jsx';
import { liveBuildOf } from './chat/liveBuilds.js';
import MtCode from './MtCode.jsx';
import { drawnOf, liveProductOf, partPath, shownOf, subscribe as subscribeLivePart } from './chat/livePart.js';
import PartStrip from './chat/PartStrip.jsx';
const NodeModeller = defer(() => import('./NodeModeller.jsx'));
const MTBodyGraph = defer(() => import('./MTBodyGraph.jsx'));
const KnowledgeExplorer = defer(() => import('./KnowledgeExplorer.jsx'));
const OptimizeWorkspace = defer(() => import('./optimize/OptimizeWorkspace.jsx'));
const AgenticWorkspace = defer(() => import('./agentic/AgenticWorkspace.jsx'));
const DocumentsWorkspace = defer(() => import('./documents/DocumentsWorkspace.jsx'));
const DrawingWorkspace = defer(() => import('./drawing/DrawingWorkspace.jsx'));
const TwinView = defer(() => import('./TwinView.jsx'));
const CameraView = defer(() => import('./CameraView.jsx'));
const LcaDialog = defer(() => import('./LcaDialog.jsx'));
const InspectDialog = defer(() => import('./InspectDialog.jsx'));
// The code editor (CodeMirror) and the sketch editor come when first opened, not with the first page.
const ModelSource = defer(() => import('./ModelSource.jsx'));
const SketchEditor = defer(() => import('./sketch/SketchEditor.jsx'));
const fullGeometrySymbol = value => value ? (value.startsWith('geometry.') ? value : 'geometry.' + value.replace(/^geometryObjects\./, '')) : '';
const sameJson = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);

// Where the 3D view goes when a sketch ends (Preferences > Design > Sketching > When a sketch ends): the isometric view once it is finished,
// back to the view the sketch was opened from, or nowhere. The sketch is flat-on while it is drawn.
function endSketchView(finished, frame = null) {
  const mode = getValues()['design.afterSketch'];
  const action = mode === 'previous' ? 'view:restore' : mode === 'iso' && finished ? 'view:iso' : mode === 'plane' && finished && frame ? 'view:frame' : (mode === 'fit' || mode === 'plane') && finished ? 'fit' : 'view:forget';
  if (finished && ['view:frame', 'view:iso', 'fit'].includes(action)) {   // the 3D view rebuilds after the commit and would put its own camera back: do it once the new build is in (or after a few seconds, if none comes)
    waitView({ action, frame });
    return;
  }
  setTimeout(() => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action, frame } })), 250);
}
let waitingView = null, waitingTimer = 0;
// One view waits at a time, with its own fallback: an earlier OK's fallback must not move the camera before this build has drawn.
function waitView(view) { waitingView = view; clearTimeout(waitingTimer); waitingTimer = setTimeout(flushView, 4000); }
function flushView() {
  clearTimeout(waitingTimer);
  if (!waitingView) return;
  const view = waitingView; waitingView = null;
  if (featureViewHeld(view, Boolean(window.document.querySelector('.module-form.step-panel')))) return;   // HS-11: a command is open: its picks need the camera where it is
  window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: view.action, frame: view.frame } }));
}
// A feature was added (Extrude, Fillet, ...): once its build has drawn, show it as Preferences say: the isometric view fitted to the screen (the default), a plain fit, or no change.
function fitAfterFeature() { const mode = getValues()['design.afterFeature']; if (mode === 'stay') return; waitView({ action: mode === 'fit' ? 'fit' : 'view:iso', frame: null, feature: true }); }

// Where to look when a sketch ends: the plane's centre on the sketch, and half the side of the square of grid that holds it (with room round it). `bounds` is the
// sketch's points in the plane's own u, v (metres); null when the plane or the points are not known, and the view then fits the model.
export function sketchFrame(plane, bounds) {
  if (!plane?.origin || !plane?.normal || !bounds) return null;
  const { u, v } = planeAxes(plane), [[u0, v0], [u1, v1]] = bounds, cu = (u0 + u1) / 2, cv = (v0 + v1) / 2;
  return { center: plane.origin.map((value, i) => value + u[i] * cu + v[i] * cv), normal: plane.normal, half: Math.max((u1 - u0) / 2, (v1 - v0) / 2, 0.02) * 1.5 };
}

// What the workspace remembers between renders is made out here, from only what it needs: made inside, each kept a whole old render (keptCallbacks.js)
const nodes3dToggle = setNodes3d => () => setNodes3d(value => { try { localStorage.setItem('mt-nodes-beside-3d', value ? '0' : '1'); } catch { /* not remembered */ } return !value; });
const moduleFinder = links => Object.assign(objectId => (links.current?.keysById.get(objectId) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || null,
  { output: objectId => links.current?.outputById.get(objectId) || null });
const buildKeeper = (path, setBuilt) => value => setBuilt(value ? { path, value } : null);
const layoutKeeper = setPositions => (changed, replace) => setPositions(current => replace ? changed : { ...current, ...changed });
const parameterChanger = (locked, setGeometry) => (id, value) => {
  if (locked) return;
  setGeometry(current => ({ ...current, parameters: current.parameters.map(item => item.id === id ? { ...item, default_value: value } : item) }));
};
const snapshotKeeper = path => (text, reason) => addSnapshot(path, text, reason).then(row => { if (row) window.dispatchEvent(new CustomEvent('mt-history-snapshot', { detail: { path } })); return row; });
const locationFinder = (locations, links) => id => locationForObject(id, locations, links);
const objectFinder = links => key => objectForLocationKey(key, links);
const thumbnailKeeper = path => url => { if (!readThumbnail(path)) saveThumbnail(path, url); };
export default function LibraryWorkspace({
  onKind = null,
  sourcePath,
  initialWorkspace,
  mode,
  rightPanel,
  onRightPanelChange,
  dockHidden = false,      // the side panel is folded away (the button is in the top bar, next to Home and the Library)
  onDockHidden,
  popoutTargets = {},
  onDockPopout,
  onPanelPopout,
  onPanelDock,
  onViewDock,
  onViewFocus,
  setNotice,
  setProblems, notify, clearNotices,
  onDirtyChange,
  onModuleTools,
  active = true,
  recovery = null,
  onRestoreApplied,
  onShowSource,
  onShowNode,
  onShowThree,
  onShowSplit,
  libraryPaths = [],
  onOpenSource,
  onOpenInCode,
  onDelete
}) {
  const [nodes3d, setNodes3d] = useState(() => { try { return localStorage.getItem('mt-nodes-beside-3d') === '1'; } catch { return false; } });   // Nodes view: the 3D model beside the graph
  const toggleNodes3d = useMemo(() => nodes3dToggle(setNodes3d), []);
  const [graphPreview, setGraphPreview] = useState(null);   // the node graph from the declarations, shown while the model builds
  const [document, setDocument] = useState(null),
    [geometry, setGeometry] = useState(null);
  const [preview, setPreview] = useState(null),
    [positions, setPositions] = useState({});
  const [error, setError] = useState(''),
    [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState({ stage: 'waiting' }), [loader, setLoader] = useState('shown');   // shown -> leaving -> gone once the model is drawn
  const [parameterBusy,setParameterBusy]=useState(false);
  // a product of many parts an agent is building: the strip under the 3D view, and the part shown large instead of the assembly (chat/PartStrip.jsx)
  const liveParts = useSyncExternalStore(subscribeLivePart, () => liveProductOf(sourcePath)), [partPicked, setPartPicked] = useState(null), [partFiles, setPartFiles] = useState({});
  const partShown = shownOf(liveParts, partPicked), partRow = liveParts?.parts.find(row => row.name === partShown), partDrawn = drawnOf(liveParts, partShown);
  const partKey = partShown && !partDrawn ? `${partShown}/${partRow?.size}` : '';
  useEffect(() => { if (!liveParts) { setPartPicked(null); setPartFiles({}); } }, [Boolean(liveParts)]);
  useEffect(() => {   // a part that is finished is read from its file
    if (!partKey || partFiles[partKey]) return undefined;
    let here = true;
    const path = partRow?.path || partPath(liveParts.project, partShown);
    api('/api/library/source?path=' + encodeURIComponent(path)).then(found => { if (here) setPartFiles(now => ({ ...now, [partKey]: { name: partShown, path, source: found.source } })); })
      .catch(() => { if (here) setPartPicked(null); });
    return () => { here = false; };
  }, [partKey]);
  const drawn = partDrawn || partFiles[partKey] || null;
  const [liveBuild, setLiveBuild] = useState(() => Boolean(liveBuildOf(sourcePath)));   // /live working on this file: its code is read-only meanwhile
  useEffect(() => {
    setLiveBuild(Boolean(liveBuildOf(sourcePath)));
    const follow = event => {
      if (event.detail?.path !== sourcePath) return;
      setLiveBuild(Boolean(event.detail.running));
      if (!event.detail.running && event.detail.steps) setNotice('Live build finished: the code can be edited again. Save the file to keep the result.');
    };
    const refused = event => { if (event.detail?.path === sourcePath) setNotice('A live build is changing this model: wait for it to finish, or press Stop on its card in the Chat, then edit.'); };
    window.addEventListener(LIVE_EVENT, follow);
    window.addEventListener('mt-live-locked', refused);   // an edit from 3D, Inspect, a command or Undo while it builds (useModelEditing)
    return () => { window.removeEventListener(LIVE_EVENT, follow); window.removeEventListener('mt-live-locked', refused); };
  }, [sourcePath]);
  const parameterRequest=useRef(false), parameterSource=useRef({});
  const sourceLinksRef = useRef(null);   // the object -> module links, read by selectObject (which is defined before they are)
  const [selectedObjectId, setSelectedObjectId] = useState(null),
    [saving, setSaving] = useState(false);
  const slots = useSlots();
  const [selectedMtSymbol, setSelectedMtSymbol] = useState(null);
  const [reviewSelectedSymbols, setReviewSelectedSymbols] = useState([]);
  const [nodeFocusRequest, setNodeFocusRequest] = useState(null);
  const [reusePlan, setReusePlan] = useState(null), [reuseStep, setReuseStep] = useState(null);
  const [profileFocus, setProfileFocus] = useState(null);
  const viewRef = useRef(null);
  // The warnings float over the top right of the 3D view (next to the Inspect panel) when it is showing, so the browser tree keeps its place.
  const [warnHost, setWarnHost] = useState(null);
  useLayoutEffect(() => { const viewport = viewRef.current?.querySelector('.three-viewport') || null; if (viewport !== warnHost) setWarnHost(viewport); });
  // the right-hand panel: Inspector, Structure, Product, Chat. 340 px left the chat about 230 px of text: a wider start on a wide window
  const dockWidth = usePanelSize('mt-dock-width', { initial: Math.round(Math.min(440, Math.max(340, window.innerWidth * 0.26))), min: 260, max: limitFor(640, window.innerWidth) });
  const widthBeforeRoom = useRef(null);
  useEffect(() => {   // "More room for the chat" (chat/chatRoom.js): wider while it is on, the width it had after; not stored
    const follow = event => {
      if (event.detail?.on && widthBeforeRoom.current == null) {
        widthBeforeRoom.current = dockWidth.size;
        dockWidth.set(roomyWidth(dockWidth.size, window.innerWidth, dockWidth.max), false);
      } else if (!event.detail?.on && widthBeforeRoom.current != null) {
        dockWidth.set(widthBeforeRoom.current, false);
        widthBeforeRoom.current = null;
      }
    };
    window.addEventListener(CHAT_ROOM_EVENT, follow);
    return () => window.removeEventListener(CHAT_ROOM_EVENT, follow);
  }, [dockWidth]);
  useEffect(() => { if (rightPanel !== 'chat' && chatRoom.on) setChatRoom(false); }, [rightPanel]);   // another panel in the dock: the usual layout
  useEffect(() => {   // notices are drawn at the app level: tell them how wide the right-hand panel is so they stay clear of it instead of covering it
    const root = window.document.documentElement.style;   // not `document`: this component's own `document` is the open model
    if (popoutTargets.dock) root.removeProperty('--notice-inset-right'); else root.setProperty('--notice-inset-right', `${dockWidth.size + 18}px`);
    return () => root.removeProperty('--notice-inset-right');
  }, [dockWidth.size, Boolean(popoutTargets.dock)]);
  const chatHostRef = useRef(null);
  const chatContainer = useRef(null);
  if (!chatContainer.current) chatContainer.current = window.document.createElement('div');
  const [dockBounds, setDockBounds] = useState(null);
  const workspaceId = 'library:' + sourcePath;
  const chatGeometryItems = useMemo(() => (geometry?.geometry_objects || [])
    .filter(object => object.definition?.mt_symbol).map(object => ({
      symbol: fullGeometrySymbol(object.definition.mt_symbol), label: object.label, type: object.type
    })), [geometry?.geometry_objects]);
  const reviewSelectedObjectIds = useMemo(() => {
    const symbols = new Set(reviewSelectedSymbols);
    return (geometry?.geometry_objects || []).filter(object =>
      symbols.has(fullGeometrySymbol(object.definition?.mt_symbol))).map(object => object.id);
  }, [geometry?.geometry_objects, reviewSelectedSymbols]);
  const recipe = preview?.recipe || document?.recipe;
  const place = useInPlace();      // the assembly this part is edited in, if any
  const [sketch, setSketch] = useState(null), [choosingPlane, setChoosingPlane] = useState(false), [wireframe, setWireframe] = useState(null);
  const editing = useModelEditing({
    scopeKey: `${sourcePath}:${refresh}`,
    architecture: document?.architecture,
    geometry,
    recipe,
    enabled: Boolean(document),
    keysEnabled: active && !sketch,
    librarySourcePath: sourcePath,
    libraryDocument: document,
    layoutPositions: positions,
    onSourceWorkspace: result => {
      setDocument(result);
      setGeometry(result.geometry);
      setPreview({
        designId: workspaceId,
        recipe: result.recipe
      });
      if (result.layout_positions) setPositions(result.layout_positions);
    }
  });
  const saveRef = useRef(null), stateRef = useRef({});
  const [docInspect, setDocInspect] = useState(null);   // the Inspect tab's place while Documents is open: the workspace draws the chosen line there
  const docSave = useRef(null), [docOwnsSave, setDocOwnsSave] = useState(false);   // the Documents workspace shows a document: Save, Undo and Redo are the document's
  useEffect(() => {   // Ctrl+S (the Save command) saves the model that is on screen, once the MT has finished validating
    if (!active) return undefined;
    const save = async () => {
      if (docSave.current) { docSave.current(); return; }
      // waits for the MT check and for a rebuild under way (an OK just pressed): saveFile did nothing while the model was locked, so a
      // Ctrl+S straight after a feature's OK was lost (sketch pass 5)
      const busy = () => stateRef.current.pending || stateRef.current.locked;
      for (let waited = 0; busy() && waited < 600; waited++) await new Promise(resolve => window.setTimeout(resolve, 100));
      if (stateRef.current.error) { setNotice('Fix the error in the MT before saving.'); return; }
      if (busy()) { setNotice('The model is still updating: press Ctrl+S again when it is done.'); return; }
      // A sketch open in the editor is written first and stays open (SolidWorks saves the sketch you are in): a reload lost a new sketch
      // that was not finished yet (sketch pass 7). One that cannot be written yet (no closed profile) is left out, and the notice says so.
      const open = stateRef.current.sketchOpen;
      if (open) {
        const out = sketchSave.current?.();
        if (!sketchSave.current) setNotice('Saved without the open sketch: go back to the 3D view and save there to save it too.');
        if (out?.problem) setNotice(`Saved without the open sketch: ${out.problem}`);
        else if (out) {
          let written;
          try { written = await open(out); out.saved(); } catch (failure) { setNotice(`The open sketch was not saved: ${failure.message}`); return; }
          // the save below is the one of the next render: wait until that render has the sketch in its MT (it saved the text from before)
          const landed = () => !written?.source || stateRef.current.source === written.source;
          for (let waited = 0; (busy() || !landed()) && waited < 600; waited++) await new Promise(resolve => window.setTimeout(resolve, 100));
        }
      }
      // a feature panel's preview is not part of the model until OK: it comes out for the save and goes back after (GAP-014)
      const aside = setPanelAside();
      if (aside) for (let waited = 0; (busy() || stateRef.current.source !== aside.base) && waited < 600; waited++) await new Promise(resolve => window.setTimeout(resolve, 100));
      if (aside && stateRef.current.source !== aside.base) { resumePanel(); setNotice(`Not saved: press OK or Cancel in the open ${aside.name} panel first.`); return; }
      const saved = await saveRef.current?.();
      resumePanel();
      if (aside && saved) setNotice(savedWithout(aside.name));
    };
    window.addEventListener('mt-save', save);
    return () => window.removeEventListener('mt-save', save);
  }, [active]);
  const commandTools = useModuleCommands({ sourcePath, source: editing.source, editSource: editing.editSource, undo: editing.undo, revertGroup: editing.revertGroup, enabled: Boolean(document) });
  const sourceForHelp = useRef('');
  sourceForHelp.current = editing.source || document?.source || '';
  useEffect(() => { if (active) setSourceProvider(() => sourceForHelp.current); }, [active]);   // a bug report may attach the open model's text
  // which module of this file made a clicked body (the one nearest the output), so a panel can fill its body field from a click on one of its faces
  // (`moduleOfObject.output` says which output of it, `slide.slider`: a step can make more than one body)
  const moduleOfObject = useMemo(() => moduleFinder(sourceLinksRef), []);
  // every panel gets it: the ribbon in the 3D view as well as the one the App shows (a Weld bead's face click filled no body: only the App's had it)
  // `source` is read when asked (a getter on the newest draft), not held: a new object per key re-drew App, the ribbon and every open tab (SPD-032)
  const toolsSource = useRef(''); toolsSource.current = editing.source;
  const moduleTools = useMemo(() => commandTools && Object.defineProperty({ ...commandTools, moduleOfObject }, 'source', { get: () => toolsSource.current, enumerable: true }), [commandTools, moduleOfObject]);
  // the view of the model is named after what the file is: Part, Assembly or Document (App.jsx has the buttons)
  const kindText = editing.source || document?.source || '';
  const fileKind = useMemo(() => (kindText.trim() ? modelKind({ source: kindText, classes: (moduleTools?.modules || []).map(row => row.class) }).kind : ''), [kindText, moduleTools?.modules]);
  useEffect(() => { onKind?.(sourcePath, fileKind); }, [sourcePath, fileKind]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (active) onModuleTools?.(moduleTools); }, [moduleTools, active]);
  // The file's own units, precision and saved views: shown while this model's tab is the active one.
  useEffect(() => {
    if (!active) return undefined;
    const failed = failure => setNotice?.(failure.message);
    registerFileViews(sourcePath, moduleTools.document?.views, {
      save: view => moduleTools.run('document.view.save', view).catch(failed),
      remove: name => moduleTools.run('document.view.delete', { name }).catch(failed),
    });
    setDocumentDisplay(moduleTools.document);
    return () => { registerFileViews(null); setDocumentDisplay(null); };
  }, [active, sourcePath, moduleTools]);
  // Sketch mode: `sketch` is what the editor over the 3D view is working on; `source` says where a new one will sit.
  // While editing an existing sketch show its position in this model's history.
  // Finish, Cancel and leaving the document all release the temporary rollback.
  useLayoutEffect(() => {
    if (!sketch?.name || sketch.editPath !== sourcePath) return;
    const previous = historyMarker(sourcePath);
    setHistoryMarker(sourcePath, sketch.name);
    return () => setHistoryMarker(sourcePath, previous);
  }, [sourcePath, sketch?.editPath, sketch?.name]);
  useEffect(() => { if (!active) return undefined; const undo = () => editing.undo(); window.addEventListener('mt-undo-feature', undo); return () => window.removeEventListener('mt-undo-feature', undo); }, [active, editing.undo]);     // Ctrl+Z in a sketch with nothing left to undo goes on to the features
  // HS-11: the file is closed (or another opened here): it is fitted again when it opens. A moment later: the 3D view inside keeps its camera as it closes, after this
  useEffect(() => () => { window.setTimeout(() => forgetCamera(sourcePath), 0); }, [sourcePath]);
  useEffect(() => { if (!active) return undefined; window.addEventListener('mt-feature-added', fitAfterFeature); return () => window.removeEventListener('mt-feature-added', fitAfterFeature); }, [active]);
  useEffect(() => { if (active) setModelReach(wireframe); }, [wireframe, active]);   // the size of the model, for defaults in proportion to it (modelScale.js)
  useEffect(() => { if (active && waitingView && wireframe) { const timer = setTimeout(flushView, 120); return () => clearTimeout(timer); } return undefined; }, [wireframe, active]);   // a finished sketch's plane is framed once its build has drawn (the replies that follow a command carry the same build, so a short pause is enough)
  const [built, setBuilt] = useState(null);   // the 3D view's latest build of this file: { path, value }, for the code view's module status
  const rememberBuild = useMemo(() => buildKeeper(sourcePath, setBuilt), [sourcePath]);
  const selectedPlane = useRef(null);   // the origin plane selected in the 3D view or the Browser, if any
  useEffect(() => { const on = event => { selectedPlane.current = event.detail?.plane || null; }; window.addEventListener('mt-origin-selected', on); return () => window.removeEventListener('mt-origin-selected', on); }, []);
  // audit SK-044: also kept on window, so a 3D view that mounts after the event (New sketch opens the view first) still lights the planes
  useEffect(() => { window.mtPlaneChoosing = choosingPlane; window.dispatchEvent(new CustomEvent('mt-plane-choosing', { detail: { active: choosingPlane } })); return () => { window.mtPlaneChoosing = false; window.dispatchEvent(new CustomEvent('mt-plane-choosing', { detail: { active: false } })); }; }, [choosingPlane]);
  const facePurpose = useRef(null), touching = useRef(null), framing = useRef(null), sketchContext = useRef({}), selectedSketch = useRef('');
  useEffect(() => {   // the feature picked in the Browser: the ribbon's Edit sketch opens it when it is a sketch
    const picked = event => { selectedSketch.current = event.detail?.name || ''; };
    window.addEventListener('mt-feature-selected', picked);
    return () => window.removeEventListener('mt-feature-selected', picked);
  }, []);
  const [faceOptions, setFaceOptions] = useState({ fixed: false, outline: false });
  sketchContext.current = { wireframe, moduleTools, sketch };
  // F10 + Instant3D (audit PF-014, PF-015): a dragged face edits the size of the feature that made it (else a Press pull); a double-clicked face shows its maker's sizes as pills
  const faceUnits = useDisplayUnits();
  useInstant3D({ active, moduleTools, wireframe, units: faceUnits.units, decimals: faceUnits.decimals, setNotice, notify });
  // The way a plane-and-length feature being made will grow (the form reports `mt-direction-hint`): the typed plane resolved to its origin and normal, turned by the
  // sign of the length. The viewer draws it (`mt-direction-arrow`); an unresolved plane (a pick, an expression) draws nothing.
  useEffect(() => {
    if (!active) return undefined;   // every open document has a workspace: only the one on screen answers
    const planeOf = (text, depth = 0) => {
      const { wireframe: model, moduleTools: tools } = sketchContext.current, name = String(text || '').split('.')[0];
      const row = builtPlanes(model).find(item => item.module === name);
      if (row) return { origin: row.origin, normal: row.normal };
      const owner = tools?.modules.find(item => item.name === name);
      return owner?.bindings?.plane && depth < 8 ? planeOf(owner.bindings.plane, depth + 1) : null;
    };
    const onHint = event => {
      const detail = event.detail, plane = detail ? planeOf(detail.plane) : null;
      const parameters = sketchContext.current.moduleTools?.parameters || [];
      const sign = lengthSign(detail?.length, parameters), typed = lengthMetres(detail?.anyLength, parameters, detail?.units);
      const sizes = arrowLengths(detail, typed, detail?.second !== undefined ? lengthMetres(detail.second, parameters, detail?.units) : null);   // PF-032: a second arrow for Direction 2 or a mid plane
      window.dispatchEvent(new CustomEvent('mt-direction-arrow', { detail: plane ? { origin: plane.origin, direction: plane.normal.map(value => value * sign), normal: plane.normal,
        length: sizes.length, ...(sizes.length2 !== null ? { length2: sizes.length2 } : {}), signed: Boolean(detail?.length) } : null }));
    };
    window.addEventListener('mt-direction-hint', onHint);
    return () => { window.removeEventListener('mt-direction-hint', onHint); window.dispatchEvent(new CustomEvent('mt-direction-arrow', { detail: null })); };
  }, [active]);
  useEffect(() => {
    if (!active) return undefined;
    const ORIGIN_PLANES = { XY: [0, 0, 1], XZ: [0, -1, 0], YZ: [1, 0, 0] };
    // `front.plane` -> the evaluated plane of module `front`, following a sketch's own plane output; an origin or standard plane is read from
    // its binding, so a sketch in a model whose build failed (the failed build has no planes; an open sketch of several chains was such a
    // failure before it built as paths) still opens: it got a null plane and the editor threw on it, leaving a blank page.
    const planeOfBinding = text => { const { wireframe: model, moduleTools: tools } = sketchContext.current; return resolvePlane(text, tools?.modules || [], builtPlanes(model)); };
    const NO_PLANE = 'The sketch\'s plane is not built yet, so the sketch cannot be opened. Fix the error that stops the build, then open it again.';
    const begin = (source, title, plane) => { setChoosingPlane(false); window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:remember' } })); const look = { XZ: 'front', XY: 'top', YZ: 'right' }[source.orientation]; if (look) window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:${look}` } }));  /* the camera turns face-on to the plane */ setSketch({ source, title, plane, planeLabel: describePlane(source.ref || (source.orientation ? `Origin.${source.orientation}` : ''), sketchContext.current.moduleTools?.modules || [], builtPlanes(sketchContext.current.wireframe)), entities: [], dimensions: [] }); };
    const onCommand = event => {
      const { command, choice } = event.detail || {};
      let name = event.detail?.name;
      if (command === 'stop-choosing') { setChoosingPlane(false); return; }     // another feature opened: the plane chooser makes way
      if (command === 'new' && !sketchContext.current.sketch) {
        const chosen = selectedPlane.current;
        if (chosen) { window.dispatchEvent(new CustomEvent('mt-origin-select', { detail: { plane: null } })); begin({ orientation: chosen }, `${chosen} plane`, { origin: [0, 0, 0], normal: ORIGIN_PLANES[chosen] }); }   // a plane is selected: sketch on it
        else setChoosingPlane(true);
      }
      else if (command === 'plane-on-face') { facePurpose.current = 'plane'; setNotice('Click a face of a solid to put a plane on it. Esc cancels.'); window.dispatchEvent(new CustomEvent('mt-pick-face')); }
      else if (command === 'begin') {
        if (choice.orientation) begin({ orientation: choice.orientation }, `${choice.orientation} plane`, { origin: [0, 0, 0], normal: ORIGIN_PLANES[choice.orientation] });
        else if (choice.ref) { const plane = planeOfBinding(choice.ref); if (plane) begin({ ref: choice.ref }, choice.ref.split('.')[0], plane); else setNotice(NO_PLANE); }
        else { setChoosingPlane(false); facePurpose.current = { sketch: true, ...choice }; setNotice('Click a face of a solid to sketch on it. Esc cancels.'); window.dispatchEvent(new CustomEvent('mt-pick-face')); }
      } else if (command === 'set-origin' || command === 'set-along') {      // gap audit SK-004
        const along = command === 'set-along', only = along ? 'edge' : null;
        framing.current?.(); setNotice(along ? `Click the straight edge ${name}'s horizontal runs along. Esc cancels.` : `Click the corner, or the round edge, ${name}'s origin goes on. Esc cancels.`);
        framing.current = pickOnce({ only, snap: along ? null : 'vertex' }, detail => {
          const made = (sourceLinksRef.current?.keysById.get(detail.objectId) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || null;
          sketchContext.current.moduleTools.run('sketch.set_frame', { name, [along ? 'along' : 'origin']: { point: detail.point, kind: detail.kind, module: made } }).catch(failure => setProblems([failure.message]));
        }, () => { framing.current = null; setNotice(''); });
      } else if (command === 'to-face') { facePurpose.current = { move: name }; setNotice(`Click the flat face ${name} goes to. Esc cancels.`); window.dispatchEvent(new CustomEvent('mt-pick-face')); }      // gap audit SK-006
      else if (command === 'edit') {
        // the ribbon's Edit sketch names none: the selected sketch, else the only one
        const sketches = (sketchContext.current.moduleTools?.modules || []).filter(item => item.class === 'Geometry.Sketches.Sketch' && !item.suppressed);
        if (!name) name = sketches.find(item => item.name === selectedSketch.current)?.name || (sketches.length === 1 ? sketches[0].name : '');
        if (!name) { setNotice(sketches.length ? 'Select the sketch to edit in the Browser (or double-click it there).' : 'This model has no sketch yet: Sketch > New sketch starts one.'); return; }
        const module = sketchContext.current.moduleTools?.modules.find(item => item.name === name);
        const plane = module && sketchPlane(module, sketchContext.current.moduleTools?.modules || [], builtPlanes(sketchContext.current.wireframe));
        if (module?.bindings.held) setNotice(`${name} is locked. Right-click it in the Browser and choose Unlock to change it.`);      // SK-140
        else if (module && !plane) setNotice(NO_PLANE);
        else if (module) setSketch({ name, editPath: sourcePath, title: name, planeRef: module.bindings.plane, plane, planeLabel: describePlane(module.bindings.plane, sketchContext.current.moduleTools?.modules || [], builtPlanes(sketchContext.current.wireframe)), entities: stringsIn(module.bindings.entities), references: listItems(module.bindings.references), dimensions: listItems(module.bindings.dimensions), angles: listItems(module.bindings.angles), counts: listItems(module.bindings.counts), sizes: listItems(module.bindings.sizes), ...Object.fromEntries(LIST_NAMES.map(list => [list, listItems(module.bindings[list])])) });
      }
    };
    const onFace = async event => {
      const purpose = facePurpose.current, { point, normal, objectId } = event.detail;
      if (purpose && isNeighbour(objectId) && event.detail.planar !== false) {      // a face of another part of the assembly: it comes in as a plane first (SK-135)
        facePurpose.current = null; setNotice('');
        try {
          const brought = await bringIn({ mesh: objectId, point, kind: 'face' });
          if (purpose.sketch) begin({ ref: brought.reference }, brought.words, { origin: brought.points[0], normal });
          else if (purpose.move) await sketchContext.current.moduleTools.run('module.edit', { name: purpose.move, bindings: { plane: brought.reference } });
        } catch (failure) { setProblems([failure.message]); }
        return;
      }
      if (purpose && event.detail.planar === false) {      // a hole's wall took a sketch on the plane touching it at the click, without a word (hand trial 2026-12-13)
        const made = (sourceLinksRef.current?.keysById.get(objectId) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || null;
        touching.current = made ? { purpose, face: { point, normal, module: made, curved: true } } : null;      // SK-003: one click more makes the plane that touches it there
        window.dispatchEvent(new CustomEvent('mt-notify', { detail: { kind: 'info', key: 'curved-face', title: '', message: 'That face is curved: click a flat one. Esc cancels.', source: 'notice',
          actions: made ? [{ id: 'sketch.tangent-plane', label: purpose.sketch ? 'Make a tangent plane here and sketch on it' : purpose.move ? `Put ${purpose.move} on a tangent plane here` : 'Make a tangent plane here' }] : [] } }));
        window.dispatchEvent(new CustomEvent('mt-pick-face')); return;
      }
      facePurpose.current = null; setNotice('');
      // the module that made the clicked solid (the one nearest the output): the server writes Plane from face on its solid with the click as a
      // Pick, so the plane follows the face when the part changes (Plane on face with numbers if the object is not one of this file's modules)
      const module = (sourceLinksRef.current?.keysById.get(objectId) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || null;
      const face = { point, normal, ...(module ? { module } : {}) };
      if (purpose?.sketch) {
        const attachment = purpose.fixed ? { point, normal } : face;
        const plane = { origin: faceSketchOrigin(point, normal, attachment.module), normal };
        let mesh = sketchContext.current.wireframe?.meshes?.find(row => row.id === objectId);
        const triangle = event.detail.triangle;
        if (mesh && Number.isInteger(triangle) && mesh.face_ends?.length) {
          const end = mesh.face_ends.findIndex(value => triangle < value);
          if (end >= 0) mesh = { ...mesh, triangles: mesh.triangles.slice(mesh.face_ends[end - 1] || 0, mesh.face_ends[end]) };
        }
        const segments = purpose.outline && mesh ? faceBoundarySegments([mesh], plane) : [];
        begin({ face: attachment }, 'the picked face', plane);
        if (segments.length) setSketch(previous => ({ ...previous, entities: writeSketch(addConverted(readSketch(), segments, false)) }));
      }
      else if (purpose?.move) sketchContext.current.moduleTools.run('sketch.move_to_face', { name: purpose.move, face }).catch(failure => setProblems([failure.message]));
      else if (purpose === 'plane') runAtMarker(sketchContext.current.moduleTools, 'module.plane_on_face', face).catch(failure => setProblems([failure.message]));
    };
    const onPickCancelled = () => { facePurpose.current = null; touching.current = null; setNotice(''); };
    const onTangent = async () => {
      const asked = touching.current, tools = sketchContext.current.moduleTools;
      if (!asked) { setNotice('Click the curved face again first.'); return; }
      const { purpose, face } = asked;
      window.dispatchEvent(new CustomEvent('mt-pick-face', { detail: { active: false } })); touching.current = null; facePurpose.current = null; setNotice('');
      try {
        if (purpose.sketch) begin({ face }, 'the plane touching the picked face', await api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: 'face.tangent', params: face, source: tools.source, source_path: sourcePath }) }));
        else if (purpose.move) await tools.run('sketch.move_to_face', { name: purpose.move, face });
        else await runAtMarker(tools, 'module.plane_on_face', face);
      } catch (failure) { setProblems([failure.message]); }
    };
    window.addEventListener('mt-tangent-plane', onTangent);
    window.addEventListener('mt-sketch-command', onCommand); window.addEventListener('mt-face-picked', onFace); window.addEventListener('mt-face-pick-cancelled', onPickCancelled);
    return () => { framing.current?.(); window.removeEventListener('mt-tangent-plane', onTangent); window.removeEventListener('mt-sketch-command', onCommand); window.removeEventListener('mt-face-picked', onFace); window.removeEventListener('mt-face-pick-cancelled', onPickCancelled); };
  }, [active, sourcePath, setNotice, setProblems]);
  useEffect(() => {      // a face clicked while the plane is asked for: the same as Pick a face, with its two options, and the click itself is the pick
    if (!choosingPlane) return undefined;
    const onClick = () => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { face: true, ...faceOptions } } }));
    window.addEventListener('mt-sketch-face-click', onClick);
    return () => window.removeEventListener('mt-sketch-face-click', onClick);
  }, [choosingPlane, faceOptions]);
  const stopChoosing = () => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'stop-choosing' } }));   // an event, so the ribbon drops the command that was waiting for the sketch
  useEffect(() => { setSketch(null); setChoosingPlane(false); setSketchOffer(null); }, [sourcePath]);
  // The model's numbers (status bar, Inspect) are greyed and marked while an edit or a panel's preview is still being built, so the result of
  // the value typed before is not read as the new one, nor OK pressed on it (hand build item 49)
  const [previewBusy, setPreviewBusy] = useState(false);
  useEffect(() => {
    const on = event => setPreviewBusy(Boolean(event.detail?.busy));
    window.addEventListener('mt-preview-busy', on);
    return () => window.removeEventListener('mt-preview-busy', on);
  }, []);
  const updating = active && (editing.pending || previewBusy);
  useEffect(() => {
    window.document.body.classList.toggle('mt-model-updating', Boolean(updating));     // window.: `document` here is the model's
    return () => window.document.body.classList.remove('mt-model-updating');
  }, [updating]);
  const activeNow = useRef(active);
  activeNow.current = active;
  const [inspect, setInspect] = useState(null), [lca, setLca] = useState(false);   // Inspect dialog; Production > Packaging LCA dialog
  const [analysis, setAnalysis] = useState(null);   // the Analysis panel (P5): { kind, target, at }
  const [cageEdit, setCageEdit] = useState(null);   // Solid > Edit cage (gap 10), Surface > Edit points (gap 16): { at, prefer }
  const quality = useSetting('graphics.quality'), qualityAtLoad = useRef(quality);
  const refreshModel = useRef(() => {});   // set below, once `dirty` exists
  useEffect(() => {   // the Refresh button beside the tabs: rebuild this model from its code (the draft, if it has unsaved changes) and redraw the 3D view
    if (!active) return undefined;
    const onRefresh = () => refreshModel.current();
    window.addEventListener('mt-refresh-model', onRefresh);
    return () => window.removeEventListener('mt-refresh-model', onRefresh);
  }, [active]);
  useEffect(() => {   // Sheet > Flatten (audit SM-005): this file's sheet parts shown flat or folded again, rebuilt with the X-Sheet-Flat header; the model is not changed
    if (!active) return undefined;
    const onFlatten = () => {
      const flat = toggleSheetFlat(sourcePath);
      setNotice?.(flat ? 'Sheet-metal parts shown flat (display only; Flatten again to fold them).' : 'Sheet-metal parts shown folded.');
      refreshModel.current();
    };
    window.addEventListener('mt-sheet-flatten', onFlatten);
    return () => window.removeEventListener('mt-sheet-flatten', onFlatten);
  }, [active, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // a new display quality needs a fresh mesh: recompile the draft, or reload the saved file
    if (qualityAtLoad.current === quality) return;
    qualityAtLoad.current = quality;
    if (editing.source && dirty) editing.editSource(editing.source); else setRefresh(value => value + 1);
  }, [quality]);
  useEffect(() => {   // ribbon actions that belong to this model: inspect it, export it
    const onAction = event => {
      if (!active) return;
      const action = event.detail?.action || '';
      if (action === 'inspect:history-play') window.dispatchEvent(new CustomEvent('mt-history-play'));
      else if (action === 'subd:edit-cage' || action === 'patch:edit-points') { setAnalysis(null); setCageEdit({ at: Date.now(), prefer: action === 'patch:edit-points' ? 'patch' : 'subd' }); }
      else if (analysisKindOf(action)) setAnalysis({ kind: analysisKindOf(action), target: event.detail?.target || null, at: Date.now() });
      else if (action.startsWith('inspect:')) setInspect(action.slice(8));
      else if (action === 'packaging:lca') setLca(true);
      else if (action === 'edit:undo') editing.undo();
      else if (action === 'edit:redo') editing.redo();
      else if (action.startsWith('export:')) { const format = action.slice(7), only = event.detail?.only || event.detail?.target?.only, module = event.detail?.module, lay = event.detail?.target?.lay; setProblems([]); downloadFile(exportUrl(sourcePath, format, { ...sheetQuery(format), ...(only?.length ? { only: only.join(',') } : {}), ...(module ? { module } : {}), ...(Array.isArray(lay) ? { lay: lay.join(',') } : {}), ...(event.detail?.options || {}) }), `${sourcePath.split('/').pop().replace(/\.mt$/, '')}.${EXPORT_EXTENSION[format] || format}`, { notify: exportNotice(setNotice, dirtyRef.current), fail: message => { setNotice(''); setProblems([message]); } }); }
    };
    window.addEventListener('mt-action', onAction);
    return () => window.removeEventListener('mt-action', onAction);
  }, [sourcePath, active]);
  useEffect(() => () => { if (activeNow.current) onModuleTools?.(null); }, []);
  useEffect(() => {
    let cancelled = false;
    setReusePlan(null); setReuseStep(null); setProfileFocus(null);
    setDocument(null);
    setGeometry(null);
    setPreview(null);
    setPositions({});
    setError('');
    setSelectedObjectId(null);
    setSelectedMtSymbol(null);
    setReviewSelectedSymbols([]);
    setNodeFocusRequest(null);
    // Progress: the server reports its stage and solid count under this load id; the browser adds the download.
    const load = newLoadId(), remembered = rememberedSolids(sourcePath), started = performance.now();
    let latest = { stage: 'waiting', built: 0, expected: remembered }, receiving = false;
    const show = next => { latest = { ...latest, ...next, elapsed: (performance.now() - started) / 1000 }; if (!cancelled) setLoading(latest); };
    show({});
    setLoader('shown');
    const poll = window.setInterval(() => {
      if (receiving) return;
      api('/api/library/progress?load=' + load).then(row => {
        if (cancelled || receiving) return;
        show({ stage: row.stage === 'waiting' ? latest.stage : row.stage, built: row.built, expected: row.expected || remembered });
      }).catch(() => {});
    }, 400);
    const supplied = refresh === 0 && initialWorkspace?.entry?.source_path === sourcePath ? initialWorkspace : null;
    (supplied ? Promise.resolve(supplied) : api('/api/library/workspace?path=' + encodeURIComponent(sourcePath) + '&load=' + load, {
      onReceive: (received, total) => { receiving = true; show({ stage: 'receive', received, total }); }
    })).then(result => {
      window.clearInterval(poll);
      if (cancelled) return;
      rememberSolids(sourcePath, latest.built);
      show({ stage: 'draw' });
      setDocument(result);
      setGeometry(result.geometry);
      if (result.node_positions) setPositions(Object.fromEntries(result.node_positions.map(row => [row.node_id, {
        x: row.x,
        y: row.y
      }])));
    }).catch(failure => {
      window.clearInterval(poll);
      if (!cancelled) setError(failure.message);
    });
    return () => {
      cancelled = true;
      window.clearInterval(poll);
    };
  }, [sourcePath, refresh]);
  if (document?.port_rules) setPortRules(document.port_rules);
  useEffect(() => {   // Nodes view: show the graph from the declarations alone (about a second) while the model builds (can be many)
    if (mode !== 'recipe' || document) return undefined;
    let cancelled = false;
    api('/api/library/graph?path=' + encodeURIComponent(sourcePath)).then(result => { if (!cancelled) setGraphPreview(result); }).catch(() => {});
    return () => { cancelled = true; };
  }, [mode, sourcePath, Boolean(document)]);
  // A saved file with an error in its code opens on the code, where the error is and can be put right (2026-12-13). Once per opening: the view is then the person's.
  const shownBroken = useRef(null);
  useEffect(() => {
    if (!document) { shownBroken.current = null; return; }
    if (!active || shownBroken.current) return;
    shownBroken.current = 'done';
    if (document.compilation_error && document.source === document.saved_source && mode === 'three') onShowSource?.();
  }, [active, document]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!document && graphPreview?.port_rules) setPortRules(graphPreview.port_rules);   // the node editor's type rules: the server's, held before any child renders
  useEffect(() => {   // the 3D scene is built in the commit that shows the model; two frames later it has been drawn, so the loader fades
    if (!document || !geometry || loader !== 'shown') return undefined;
    let frame = window.requestAnimationFrame(() => { frame = window.requestAnimationFrame(() => setLoader('leaving')); });
    return () => window.cancelAnimationFrame(frame);
  }, [document, geometry, loader]);
  useEffect(() => {
    if (loader !== 'leaving') return undefined;
    const timer = window.setTimeout(() => setLoader('gone'), 400);
    return () => window.clearTimeout(timer);
  }, [loader]);
  useEffect(() => { setReusePlan(null); setReuseStep(null); }, [editing.source]);
  const rememberLayout = useMemo(() => layoutKeeper(setPositions), []);
  const changeParameter = useMemo(() => parameterChanger(editing.locked, setGeometry), [editing.locked]);
  parameterSource.current={sourcePath,source:editing.source};
  const pendingEdit=useRef(null);
  const runEdit=async (control,change)=>{
    parameterRequest.current=true;setParameterBusy(true);
    const basis={sourcePath:parameterSource.current.sourcePath,source:parameterSource.current.source}, watch=stopwatch('parameter-edit');   // edit to model on screen, for the timing record (GET /api/perf)
    try {
      const result=await api(control.node_id?'/api/library/input':'/api/library/configuration',{method:'POST',body:JSON.stringify({
        source_path:basis.sourcePath,source:basis.source,...control.target,...(control.node_id?{node_id:control.node_id}:{}),...change
      })});
      if(parameterSource.current.sourcePath!==basis.sourcePath || parameterSource.current.source!==basis.source) throw new Error('The MT source changed during this edit. Apply it again against the current source.');
      editing.acceptDraft(result);
      watch.stop();
    } finally {parameterRequest.current=false;setParameterBusy(false);}
  };
  // A parameter edit while another is still being applied does not fail: it waits, and a newer one replaces it (only the last value typed
  // matters), then runs on the result of the one before once that is on screen.
  const editParameter=(control,change)=>new Promise((resolve,reject)=>{
    if(editing.locked || editing.pending || saving){reject(new Error('Wait for the current MT edit to finish.'));return;}
    if(parameterRequest.current){const older=pendingEdit.current;pendingEdit.current={control,change,resolve,reject};older?.resolve();return;}
    runEdit(control,change).then(resolve,reject);
  });
  useEffect(()=>{
    if(parameterBusy || !pendingEdit.current) return;
    const next=pendingEdit.current;pendingEdit.current=null;
    runEdit(next.control,next.change).then(next.resolve,next.reject);
  },[parameterBusy,editing.source]);
  const applyOptimisedDesign = async (values, configuration = null) => {   // an optimisation result becomes the unsaved draft; undo and Save work as for any edit (a choice variable picks a configuration)
    if (parameterRequest.current || editing.locked || editing.pending || saving) throw new Error('Wait for the current MT edit to finish.');
    parameterRequest.current = true; setParameterBusy(true);
    const basis = { sourcePath, source: editing.source };
    try {
      const result = await api('/api/optimization/apply', { method: 'POST', body: JSON.stringify({ source_path: basis.sourcePath, source: basis.source, values, ...(configuration ? { configuration } : {}) }) });
      if (parameterSource.current.sourcePath !== basis.sourcePath || parameterSource.current.source !== basis.source) throw new Error('The MT source changed during this edit. Apply the design again.');
      editing.acceptDraft(result);
    } finally { parameterRequest.current = false; setParameterBusy(false); }
  };
  useEffect(() => {   // an Agentic ribbon command brings the chat forward in the open model's tab
    const open = () => { if (active) { onRightPanelChange?.('chat'); onDockHidden?.(false); } };
    window.addEventListener('mt-chat-command', open);
    return () => window.removeEventListener('mt-chat-command', open);
  }, [active, onRightPanelChange]);
  const selectObject = useKeptCallback(id => {
    if (id) {   // an open Insert or Edit dialog fills the field being edited from this click
      const module = (sourceLinksRef.current?.keysById.get(id) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean);
      if (module) window.dispatchEvent(new CustomEvent('mt-object-picked', { detail: { module, output: sourceLinksRef.current?.outputById.get(id) || null } }));
    }
    setSelectedObjectId(id);
    setSelectedMtSymbol(null);
    if (id && rightPanel !== 'chat' && !popoutTargets['panel:chat']) onRightPanelChange('inspector');
  }, [onRightPanelChange, rightPanel, popoutTargets]);
  const inspectDocument = useKeptCallback(asked => {   // a line chosen in a document: Inspect comes forward unless the person is in the Chat, as for a feature; `asked` is a button that names it
    if (!asked && (rightPanel === 'chat' && !dockHidden)) return;
    onRightPanelChange?.('inspector'); if (asked) onDockHidden?.(false);
  }, [onRightPanelChange, onDockHidden, rightPanel, dockHidden]);
  const selectSymbol = symbol => {
    const normalized = fullGeometrySymbol(symbol);
    const object = geometry?.geometry_objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === normalized);
    setSelectedObjectId(object?.id || null);
    setSelectedMtSymbol(normalized || null);
  };
  const locateReuse = (alias, view, objects = geometry?.geometry_objects) => {
    const object = objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === `geometry.${alias}`);
    if (object) {
      setSelectedObjectId(object.id);
      setSelectedMtSymbol(null);
      setNodeFocusRequest({ id: object.id, key: Date.now() });
    }
    if (view === 'source') onShowSource?.();
    else if (view === 'nodes') onShowNode?.();
  };
  // A finding from the agentic workspace points at a solid (by label) or at a symbol in the text: select it in the saved model and show it.
  const locatePlace = place => {
    const objects = geometry?.geometry_objects || [];
    if (place?.kind === 'symbol') {
      const found = objects.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === fullGeometrySymbol(place.symbol));
      if (!found) { setNotice(`${place.symbol} is not in the saved model (it may exist only in a proposal).`); return; }
      locateReuse(fullGeometrySymbol(place.symbol).replace('geometry.', ''), 'nodes');
      return;
    }
    const meshes = geometry?.wireframe?.meshes || [];   // solids live here, one mesh each; geometry_objects only holds the model's outputs as a group
    const found = meshes.find(item => (place?.id && item.id === place.id) || item.id === place?.label || item.label === place?.label) || objects.find(item => item.label === place?.label);
    if (found) { setSelectedObjectId(found.id); setSelectedMtSymbol(null); } else setNotice(`${place?.label} is not in the saved model (it may exist only in a proposal), so the 3D view is shown without a selection.`);
    onShowThree?.();
  };
  // Unsaved changes? The geometry holds every mesh (tens of MB as JSON for a large model): compare only when an input changed, and
  // the same object is the same model, so the text comparison runs only after a real edit. It used to run on every render.
  const dirty = useMemo(() => Boolean(document && geometry && (
    editing.locked || editing.pending ||
    (editing.source && editing.source !== document.saved_source) ||
    !sameJson(geometry, document.geometry) ||
    !sameJson(recipe, document.recipe) ||
    !sameJson(positions, document.layout_positions || {})
  )), [document, geometry, recipe, positions, editing.locked, editing.pending, editing.source]);
  refreshModel.current = () => { if (editing.source && dirty) editing.editSource(editing.source); else setRefresh(value => value + 1); };
  useEffect(() => { onDirtyChange?.(dirty); }, [dirty, onDirtyChange]);
  // Problems: one list for the Problems tab, the status bar chip and the squiggles in the code (mtProblems.js)
  const [selectedFeature, setSelectedFeature] = useState('');   // what the Browser has selected, for the breadcrumbs
  useEffect(() => {
    const picked = event => setSelectedFeature(event.detail?.name || ''), cleared = () => setSelectedFeature('');
    window.addEventListener('mt-feature-selected', picked); window.addEventListener('mt-clear-selection', cleared);
    return () => { window.removeEventListener('mt-feature-selected', picked); window.removeEventListener('mt-clear-selection', cleared); };
  }, []);
  useEffect(() => { setSelectedFeature(''); }, [sourcePath]);
  const classMap = useMemo(() => new Map((moduleTools?.symbols || []).map(row => [row.class, row])), [moduleTools?.symbols]);
  const problemText = editing.source || document?.source || '';
  const problemIndex = useMemo(() => indexSource(problemText), [problemText]);
  // the Browser's assembly reading (assembly.mates) sends its findings here, so they join the Problems list (audit AS-004)
  const [assemblyFindings, setAssemblyFindings] = useState({ path: '', findings: [] });
  useEffect(() => {
    const take = event => setAssemblyFindings({ path: event.detail?.path || '', findings: Array.isArray(event.detail?.findings) ? event.detail.findings : [] });
    window.addEventListener('mt-assembly-findings', take);
    return () => window.removeEventListener('mt-assembly-findings', take);
  }, []);
  const problems = useMemo(() => document ? collectProblems({ text: problemText, index: problemIndex, classes: classMap, validationError: editing.error || document.compilation_error || '', evaluation: built?.path === sourcePath ? built.value : document, modules: moduleTools?.modules || [], sourcePath, hints: true, warnings: [document.node_edit_error, ...(document.warnings || [])], assemblyFindings: assemblyFindings.path === sourcePath ? assemblyFindings.findings : [] }) : [],
    [document, problemText, problemIndex, classMap, editing.error, built, moduleTools?.modules, sourcePath, assemblyFindings]);
  const problemCounts = useMemo(() => countProblems(problems), [problems]);
  const timedBuild = built?.path === sourcePath ? built.value : document;
  useEffect(() => {   // the Browser's and the status bar's build times (buildTimes.js)
    if (!active) return undefined;
    showTimes(readTimes(sourcePath, timedBuild));
    return () => showTimes(null);
  }, [active, sourcePath, timedBuild]);
  useEffect(() => {   // the status bar's chip
    if (!active) return undefined;
    window.dispatchEvent(new CustomEvent('mt-problems-count', { detail: { path: sourcePath, errors: problemCounts.errors, warnings: problemCounts.warnings } }));
    return () => window.dispatchEvent(new CustomEvent('mt-problems-count', { detail: { path: '', errors: 0, warnings: 0 } }));
  }, [active, sourcePath, problemCounts.errors, problemCounts.warnings]);
  useEffect(() => {   // the chip, Ctrl+Shift+M and the palette bring the tab forward; the History command does the same for the timeline
    if (!active) return undefined;
    const show = panel => () => { onRightPanelChange?.(panel); onDockHidden?.(false); };
    const problemsOn = show('problems'), historyOn = show('timeline'), inspectorOn = show('inspector');      // the last: the sketch's Relations and Inspect lists
    window.addEventListener('mt-open-problems', problemsOn); window.addEventListener('mt-open-history', historyOn); window.addEventListener('mt-open-inspector', inspectorOn);
    return () => { window.removeEventListener('mt-open-problems', problemsOn); window.removeEventListener('mt-open-history', historyOn); window.removeEventListener('mt-open-inspector', inspectorOn); };
  }, [active, onRightPanelChange, onDockHidden]);
  // Recover: autosave unsaved source edits to this browser so a closed tab or crash
  // does not lose them. Cleared on Save or an explicit discard, never on load.
  const draftObserved = useRef(null);
  const [previewingSource, setPreviewingSource] = useState(false);     // a panel's preview is in the source: not a draft worth keeping
  useEffect(() => {
    const on = event => setPreviewingSource((event.detail?.count || 0) > 0);
    window.addEventListener('mt-preview-source', on);
    return () => window.removeEventListener('mt-preview-source', on);
  }, []);
  useEffect(() => {
    if (!document || !editing.source) return undefined;
    const previous = draftObserved.current;
    draftObserved.current = { path: sourcePath, source: editing.source };
    if (editing.source === document.saved_source) {
      // Clear a cancelled/undone preview, but preserve recovery when merely
      // opening the saved copy of a file that has a separate recovery draft.
      if (previous?.path === sourcePath && previous.source !== editing.source) clearDraft(sourcePath);
      return undefined;
    }
    if (previewingSource) return undefined;
    const timer = window.setTimeout(() => { if (getValues()['general.drafts']) saveDraft(sourcePath, editing.source, document.saved_source); }, 800);
    return () => window.clearTimeout(timer);
  }, [editing.source, document, sourcePath, previewingSource]);
  // Local history: a snapshot when the file is opened, when it is saved, and after a pause in editing (localHistory.js)
  const snapshot = useMemo(() => snapshotKeeper(sourcePath), [sourcePath]);
  useEffect(() => { if (document?.saved_source) snapshot(document.saved_source, 'opened'); }, [document?.content_hash, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!document || !editing.source || editing.source === document.saved_source || previewingSource) return undefined;
    const text = editing.source, timer = window.setTimeout(() => { snapshot(text, 'edited'); }, IDLE_MS);
    return () => window.clearTimeout(timer);
  }, [editing.source, document?.saved_source, previewingSource]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Apply a draft chosen on the start screen once the file has loaded.
  const restored = useRef(null), sketchCheckpoint = useRef(null), sketchSave = useRef(null), draftKept = useRef(false), offered = useRef(''), [sketchOffer, setSketchOffer] = useState(null);
  const [savedSketchName, setSavedSketchName] = useState(null);     // the name a new sketch got when Ctrl+S wrote it while still open
  useEffect(() => {      // once per opened file, when its modules are read
    if (!active || !moduleTools?.modules || sketch || offered.current === sourcePath) return;
    offered.current = sourcePath;
    const kept = getValues()['general.drafts'] && readSketchDraft(sourcePath);
    if (kept) { holdSketchDraft(sourcePath); setSketchOffer(kept); }
  }, [active, sourcePath, Boolean(moduleTools?.modules), sketch]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!sketch) { setSavedSketchName(null); noteOpenWork(sourcePath, '2d', ''); } }, [sketch]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const capture = ({ detail }) => {
      if (active && detail.path === sourcePath) {
        const { checkpoint, ...session } = sketch || {};
        detail.editor = { source: editing.source, history: editing.checkpoint(), sketch: sketch ? { ...session, checkpoint: sketchCheckpoint.current?.() || checkpoint } : null };
      }
    };
    window.addEventListener('mt-capture-checkpoint', capture);
    return () => window.removeEventListener('mt-capture-checkpoint', capture);
  }, [active, sourcePath, editing, sketch]);
  useEffect(() => {
    if (!recovery || recovery.nonce === restored.current || !document || !editing.source || editing.pending) return;
    restored.current = recovery.nonce;
    if (recovery.editor?.history) {
      editing.restoreCheckpoint(recovery.editor.history, recovery.source);
      setSketch(recovery.editor.sketch ? { ...recovery.editor.sketch, restoreKey: recovery.nonce } : null);
      if (recovery.editor.sketch || recovery.editor.sketch3d) onShowThree?.();
      window.dispatchEvent(new CustomEvent('mt-restore-sketch3d', { detail: { path: sourcePath, sketch3d: recovery.editor.sketch3d } }));
    } else if (recovery.source !== editing.source) editing.editSource(recovery.source);
    setNotice('Recovered unsaved draft. Review it, then save or discard.');
    onRestoreApplied?.();
  }, [recovery, document, editing.source, editing.pending]);
  const sourceLinks = useMemo(() => sourceLinkIndex(geometry?.wireframe, sourcePath), [geometry?.wireframe, sourcePath]);
  sourceLinksRef.current = sourceLinks;
  useMoveArrow({ active, meshes: geometry?.wireframe?.meshes, links: sourceLinks.byKey });   // a Move's or a pattern's arrow starts on its body (TG-225)
  const locationFor = useMemo(() => locationFinder(editing.locations, sourceLinks), [editing.locations, sourceLinks]);
  const objectForKey = useMemo(() => objectFinder(sourceLinks), [sourceLinks]);
  const saveThumbnailOnce = useMemo(() => thumbnailKeeper(sourcePath), [sourcePath]);
  useLayoutEffect(() => {
    const view = viewRef.current;
    let tabs = view?.querySelector('.dock-tabs'), panel = tabs?.parentElement;
    if (mode === 'documents' && !tabs) setDockBounds(null);      // a page without the dock: the chat lay over it, where the dock was last
    if (!view || (mode !== 'documents' && (!tabs || !panel))) return;
    const measure = () => {
      if (!tabs?.isConnected || !panel) return;
      const container = view.getBoundingClientRect();
      const header = tabs.getBoundingClientRect();
      const body = panel.getBoundingClientRect();
      const next = { left: header.left - container.left, top: header.bottom - container.top,
        width: header.width, height: Math.max(0, body.bottom - header.bottom) };
      setDockBounds(current => current && Object.keys(next).every(key => Math.abs(current[key] - next[key]) < 1) ? current : next);
    };
    measure();
    const observer = new ResizeObserver(measure);
    const watch = () => { observer.disconnect(); observer.observe(view); if (tabs) { observer.observe(panel); observer.observe(tabs); } };
    watch();
    window.addEventListener('resize', measure);
    // Documents draws its panel again when the view changes (Document, Split): without this the chat stayed where the old panel was
    const redrawn = mode === 'documents' ? new MutationObserver(() => { if (tabs?.isConnected) return; const next = view.querySelector('.dock-tabs'); if (!next) return; tabs = next; panel = next.parentElement; watch(); measure(); }) : null;
    redrawn?.observe(view, { childList: true, subtree: true });
    return () => { observer.disconnect(); redrawn?.disconnect(); window.removeEventListener('resize', measure); };
  }, [mode, document?.entry?.source_path, Boolean(popoutTargets.dock)]);
  useLayoutEffect(() => {
    const panelTarget = popoutTargets['panel:chat'];
    const target = panelTarget || popoutTargets.dock || chatHostRef.current;
    if (!target) return;
    const container = chatContainer.current;
    target.appendChild(container);
    container.className = panelTarget ? 'panel-popout-chat' : popoutTargets.dock ? 'dock-popout-chat' : 'dock-chat-surface';
    container.removeAttribute('style');
    if (!panelTarget && !popoutTargets.dock) {
      if (dockBounds) {
        container.style.left = `${dockBounds.left}px`;
        container.style.top = `${dockBounds.top}px`;
        container.style.width = `${dockBounds.width}px`;
        container.style.height = `${dockBounds.height}px`;
      } else container.style.display = 'none';
    }
    container.hidden = (rightPanel !== 'chat' || dockHidden) && !panelTarget;
  }, [popoutTargets['panel:chat'], popoutTargets.dock, dockBounds, rightPanel, document, dockHidden]);
  const reloadFile = (force = false) => {   // force: the file on disk is already what the person wants (a generator's script was changed and run)
    if (force !== true && dirty && !window.confirm('Discard unsaved MT changes?')) return;   // only a literal true: an event passed by a click must still ask
    onDirtyChange?.(false);
    clearDraft(sourcePath);
    // drop the edited document in the same update: the editing state is reset by the reload, and if it still saw the edited
    // document it took its text back, and kept it when the file from disk built the same geometry (a comment edit): Modified stayed
    setDocument(null); setGeometry(null); setPreview(null);
    setRefresh(value => value + 1);
  };
  const reloadRef = useRef(reloadFile);
  reloadRef.current = reloadFile;
  useEffect(() => {   // File menu actions that belong to the open model
    if (!active) return undefined;
    const onFile = event => { if (event.detail?.action === 'reload') reloadRef.current(); };
    window.addEventListener('mt-file-action', onFile);
    return () => window.removeEventListener('mt-file-action', onFile);
  }, [active]);
  const dirtyRef = useRef(dirty);
  dirtyRef.current = dirty;
  useEffect(() => {   // a proposal applied on Agents > Proposals wrote this file: reload it when nothing is unsaved, so the next save is not refused (audit AW-019)
    const onChanged = event => {
      if (event.detail?.path !== sourcePath) return;
      const name = sourcePath.split('/').pop(), seenHere = Boolean(event.detail.hash);   // `hash`: written outside the Studio (diskWatch.js)
      if (!dirtyRef.current && !stateRef.current.sketchOpen) { reloadRef.current(true); if (seenHere) setNotice(`${name} was changed outside the Studio: the new version is open.`); }
      else if (seenHere) setNotice(`${name} was changed outside the Studio, and you have unsaved changes here. File > Reload from disk opens the new version and drops yours.`);
    };
    window.addEventListener('mt-file-changed-on-disk', onChanged);
    return () => window.removeEventListener('mt-file-changed-on-disk', onChanged);
  }, [sourcePath]);
  const heldText = useRef(null);
  heldText.current = saving || editing.locked || !document || !geometry ? null : document.content_hash;
  useEffect(() => keepWithDisk(sourcePath, () => heldText.current), [sourcePath]);
  if ((!document || !geometry) && mode === 'recipe' && !error && graphPreview?.source_path === sourcePath && graphPreview.body_graph) {
    const done = loading?.built || 0, expected = loading?.expected;
    return <section className="library-model-workspace model-loading-host"><div className="graph-preview-host">
      <div className="graph-build-banner" role="status">Building {graphPreview.entry?.name || 'the model'}{expected ? ` · ${done} of ${expected}` : done ? ` · ${done} built` : ''}{loading?.elapsed ? ` · ${Math.round(loading.elapsed)} s` : ''}</div>
      <MTBodyGraph preview graph={graphPreview.body_graph} sourcePath={sourcePath} layoutPositions={graphPreview.layout_positions || {}} onSource={() => {}} signature={graphPreview.entry?.method_signature} />
    </div></section>;
  }
  if (!document || !geometry) return <section className="library-model-workspace model-loading-host"><ModelLoading key={sourcePath} path={sourcePath} progress={loading} error={error} /></section>;
  const restoreDraft = (path, text, version) => {   // Versions > Open this version as a draft: into the editor, unsaved
    if (path !== sourcePath || editing.locked || saving) { setProblems(['Open that file, and finish what it is doing, before loading an older version.']); return; }
    editing.editSource(text);
    setNotice(`Loaded version ${version || ''} as an unsaved draft. Save to keep it, or undo to go back.`);
  };
  const saveFile = async () => {
    if (parameterRequest.current || editing.pending || editing.locked || editing.error || document.compilation_error || !editing.source) return;
    setSaving(true);
    try {
      const result = await api('/api/library/save', {
        method: 'POST',
        body: JSON.stringify({
          source_path: sourcePath,
          source: editing.source,
          content_hash: document.content_hash,
          node_positions: positions
        })
      });
      editing.acceptSaved(result);
      clearDraft(sourcePath);
      snapshot(editing.source, 'saved');
      window.dispatchEvent(new CustomEvent('mt-walkthrough', { detail: { step: 'save' } }));
      if (result.version) window.dispatchEvent(new CustomEvent('mt-versions-changed', { detail: { path: sourcePath, version: result.version } }));   // the project keeps a history: this save is a version
      // Saved while rolled back (the roll-back bar is kept in the file): say so, since the file opens that way and the features under the bar
      // are not built for anyone who opens it. Read from the bar the file keeps, not the marker of a sketch being edited (that one is temporary).
      const kept = effectiveMarker(moduleTools?.modules || [], moduleTools?.document?.rollback ?? null);
      if (kept) {
        const left = replayFeatures(moduleTools.modules).filter(row => rolledNames(moduleTools.modules, kept).has(row.name)).length;
        setNotice(`Saved rolled back after ${kept}: ${left} feature${left === 1 ? ' is' : 's are'} not built, and the file opens this way. Roll to end in the Browser builds them.`);
      } else setNotice('MT file saved.');
      window.dispatchEvent(new Event('mt-library-changed'));
      window.dispatchEvent(new CustomEvent('mt-file-saved', { detail: { path: sourcePath, source: editing.source } }));   // a file opened from disk writes its original too (App.jsx, originalFiles.js)
      return result;
    } catch (failure) {
      setProblems([failure.message]);
    } finally {
      setSaving(false);
    }
  };
  saveRef.current = saveFile;
  // The sketch being drawn is kept in this browser until Finish or Cancel (sketchDrafts.js), with the lists the file has now, and offered back after a reload
  const sketchInFile = name => {
    const module = name && moduleTools?.modules?.find(item => item.name === name && item.class === 'Geometry.Sketches.Sketch' && !item.suppressed);
    return module ? { name, editPath: sourcePath, title: name, planeRef: module.bindings.plane, entities: stringsIn(module.bindings.entities),
      ...Object.fromEntries(['dimensions', 'angles', 'counts', 'sizes', 'references', ...LIST_NAMES].map(list => [list, listItems(module.bindings[list])])) } : null;
  };
  const keepSketch = checkpoint => {
    if (!checkpoint) { if (draftKept.current) dropSketchDraft(); return; }
    if (getValues()['general.drafts'] && saveSketchDraft(sourcePath, { ...sketch, ...sketchInFile(sketch.name || savedSketchName) }, checkpoint)) draftKept.current = true;
  };
  const dropSketchDraft = () => { if (!sketchOffer || draftKept.current) clearSketchDraft(sourcePath); draftKept.current = false; };
  const offer = sketchOffer && draftOffer(sketchOffer, sketchInFile(sketchOffer.session.name));
  const answerOffer = restore => {
    if (!restore) { setSketchOffer(null); draftKept.current = false; clearSketchDraft(sourcePath); return; }
    if (sketch && openWorkNames(sourcePath).length) { setNotice('Finish or cancel the open sketch first, then restore the kept one.'); return; }
    const plane = resolvePlane(offer.session.planeRef || '', moduleTools?.modules || [], builtPlanes(wireframe)) || sketchOffer.session.plane;
    releaseSketchDraft(sourcePath); draftKept.current = true; setSketchOffer(null);
    onShowThree?.();
    setSketch({ ...sketchOffer.session, ...offer.session, plane, source: offer.session.source || (offer.session.planeRef ? { ref: offer.session.planeRef } : sketchOffer.session.source), checkpoint: sketchOffer.checkpoint, restoreKey: `draft:${sketchOffer.savedAt}` });
  };
  // Writes the open sketch into the MT: a new one is added where the history marker is, and remembered by the name it got, so the next
  // Save or Finish updates it rather than adding it again
  const commitSketch = async out => {
    if (out.unchanged) return null;
    const name = sketch.name || savedSketchName;
    const run = name ? moduleTools.run.bind(moduleTools) : (cmd, params) => runAtMarker(moduleTools, cmd, params);
    const result = await run('sketch.commit', { ...(name ? { name } : { plane: sketch.source }), entities: out.entities, dimensions: out.dims, angles: out.angles, ...(out.counts ? { counts: out.counts } : {}), ...(out.sizes ? { sizes: out.sizes, renamed: out.renamed || {} } : {}), ...(out.references?.length || sketch.references?.length ? { references: out.references || [] } : {}), ...Object.fromEntries(Object.entries(out.others || {}).filter(([list, values]) => values?.length || sketch[list]?.length)) });
    if (!name && result?.name) setSavedSketchName(result.name);
    window.dispatchEvent(new CustomEvent('mt-walkthrough', { detail: { step: 'sketch' } }));   // the Get-started list
    return result;
  };
  stateRef.current = { pending: editing.pending, locked: editing.locked || parameterRequest.current, error: editing.error || document.compilation_error, source: editing.source, sketchOpen: sketch && moduleTools ? commitSketch : null };
  const validationError = editing.error || document.compilation_error;
  const planFocus = profileFocus ? { ...profileFocus,
    geometry_ids: (geometry?.geometry_objects || []).filter(object =>
      profileFocus.symbols.includes(fullGeometrySymbol(object.definition?.mt_symbol))).map(object => object.id)
  } : reusePlan?.steps.find(step => step.id === reuseStep) || null;
  const told = [validationError, document.node_edit_error, ...(document.warnings || [])].filter(Boolean), warnings = [...new Set(told.map(friendlyWarning))];
  // a click on a problem: the feature is selected, and the code shows the place (the Split view opens when the code is not on screen)
  const goProblem = problem => {
    if (problem.module) window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: problem.module } }));
    const go = () => window.dispatchEvent(new CustomEvent('mt-code-goto', { detail: { path: sourcePath, from: problem.from, line: problem.line } }));
    if (mode === 'source' || mode === 'split') go(); else { onShowSplit?.(); window.setTimeout(go, 350); }
  };
  const fixProblem = async (problem, fix) => {
    try {
      if (saving) { setNotice('The file is being saved: try the fix again in a moment.'); return; }   // an edit still validating is fine: the fix replaces it, and a draft with an error is what most fixes are for
      if (fix.edits) { editing.editSource(applyEdits(editing.source, fix.edits)); setNotice(`${fix.label}: done. Undo takes it back.`); }
      else if (fix.apply) {   // a fix written for the code editor (remove unused code): run against the text, collect its changes
        const changes = [];
        fix.apply({ state: { doc: { toString: () => editing.source } }, dispatch: spec => changes.push(...[].concat(spec.changes || [])) });
        if (changes.length) { editing.editSource(applyEdits(editing.source, changes.map(change => ({ from: change.from, to: change.to ?? change.from, insert: change.insert || '' })))); setNotice(`${fix.label}: done. Undo takes it back.`); }
      } else if (fix.command) { await moduleTools.run(fix.command, fix.params || {}); setNotice(`${fix.label}: done.`); }
      else if (fix.rollBefore) {
        const names = (moduleTools?.modules || []).filter(row => !row.suppressed).map(row => row.name), at = names.indexOf(fix.rollBefore);
        if (at > 0) { rollTo(sourcePath, names[at - 1]); setNotice(`Rolled back to ${names[at - 1]}, the feature before ${fix.rollBefore}. Roll to end in the History strip builds everything again.`); }
        else setNotice(`${fix.rollBefore} is the first feature: there is nothing before it to roll back to.`);
      } else if (fix.event) window.dispatchEvent(new CustomEvent(fix.event, { detail: fix.detail }));      // Mate, Fix in place (unmatedParts.js)
      else if (fix.ask) window.dispatchEvent(new CustomEvent('mt-help', { detail: { error: fix.ask } }));
    } catch (failure) { setProblems([failure.message]); }
  };
  const restoreSnapshot = (text, row) => {   // History > Restore: that text as an unsaved draft
    if (saving) { setProblems(['The file is being saved: restore in a moment.']); return; }
    editing.editSource(text);
    setNotice(`Loaded the ${row.reason} snapshot from ${ago(row.at)} as an unsaved draft. Save to keep it, or undo to go back.`);
  };
  const problemsPanel = <ProblemsPanel problems={problems} onGo={goProblem} onFix={fixProblem} />;
  const timelinePanel = <TimelinePanel path={sourcePath} current={editing.source || document.source} onRestore={restoreSnapshot} />;
  // the part instead of the assembly, in the same 3D view (another view would mount the Chat in its dock again, and the build's card with it)
  const partProps = drawn && !sketch ? { libraryPreviewPath: drawn.path, librarySource: drawn.source, sourceWorkspace: null, recipePreview: null, configurationParameters: [], geometry: NO_PARAMETERS,
    moduleTools: null, selectedObjectId: null, reviewSelectedObjectIds: [], previewGeometry: false, editingLocked: true, onWireframe: undefined, onEvaluated: undefined, onThumbnail: null, onParameterEdit: null,
    onObjectSelect: () => {}, onModuleError: () => {}, told: undefined, onCreateGroup: null } : null;
  const sourceFor = (detached, followSteps = false) => partProps ? <div className="live-part-code"><p>{drawn.name}.mt, {partDrawn ? 'as it is written. Read only until the part is in.' : 'the part you picked in the strip. Read only here.'}</p><MtCode text={drawn.source} firstLine={1} className="live-part-source" label={`The code of ${drawn.name}`} /></div> : <ModelSource followSteps={followSteps} problems={detached ? null : problems} architecture={document.architecture} editor={editing} validationError={validationError} setNotice={setNotice} selectedObjectId={selectedObjectId} onSelectObject={detached ? undefined : selectObject} locationFor={locationFor} objectForKey={objectForKey} filename={sourcePath.split('/').pop()} onSave={saveFile} onReloadFromDisk={() => reloadFile(true)} saving={saving || parameterBusy} following={liveBuild} readOnly={detached || liveBuild} readOnlyWhy={liveBuild ? 'An agent is building this model. You can edit again when it is done.' : detached ? 'This window only shows the code. Edit it in the main window.' : ''} saveLabel="Save MT file" moduleTools={moduleTools} onOpenFile={onOpenInCode} baseline={document.saved_source} evaluation={built?.path === sourcePath ? built.value : document} sourcePath={sourcePath} />;
  const product = <div className="library-file-details"><h2>{document.entry.name}</h2><p className="library-path">{document.entry.source_path}</p>
    <p>{document.entry.summary}</p><span>{document.entry.kind}</span></div>;
  const structure = <StructureList groups={[{
    label: 'Objects / Modules',
    items: (preview?.recipe || document.recipe).objects
  }, {
    label: 'Parameters',
    items: geometry.parameters
  }]} onSelect={item => selectObject(item.id)} />;
  const dock = <DockTabs value={rightPanel} onChange={onRightPanelChange} onPopout={onDockPopout} onPanelPopout={onPanelPopout} detachedPanels={popoutTargets} detached={Boolean(popoutTargets.dock)} problemCounts={problemCounts} />;
  const docInspectPlace = <div className="dc-inspect-place" ref={setDocInspect} />;
  const rightContent = rightPanel === 'structure' ? structure : rightPanel === 'product' ? product : rightPanel === 'problems' ? problemsPanel : rightPanel === 'timeline' ? timelinePanel : mode === 'documents' && rightPanel === 'inspector' ? docInspectPlace : null;
  const panelContent = panel => mode === 'documents' && panel === 'inspector' ? docInspectPlace : panel === 'product' ? product : panel === 'structure' ? structure : panel === 'problems' ? problemsPanel : panel === 'timeline' ? timelinePanel : panel === 'inspector'
    ? renderMode('recipe', true)
    : null;
  const dockTarget = popoutTargets.dock;
  const renderMode = (view, detached = false, embedded = false, strip = null) => {   // strip: the Optimise results under the 3D view
    const target = detached ? null : dockTarget;
    const side = <aside className="inspector">{detached ? null : dock}{detached ? null : rightContent}</aside>;
    if (view === 'knowledge') return <main className="workspace knowledge-workspace"><KnowledgeExplorer sourcePath={sourcePath} onOpenSource={onOpenSource} onSelectSymbol={selectSymbol} reviewSelectedSymbols={reviewSelectedSymbols} reusePlan={reusePlan} planFocus={planFocus} />{detached ? null : target ? createPortal(side, target) : side}</main>;
    const optimisePage = <OptimizeWorkspace sourcePath={sourcePath} modelSource={editing.source ?? document.saved_source} setNotice={setNotice} setProblems={setProblems} onApplyDesign={detached || editing.locked || editing.pending || saving || parameterBusy ? null : applyOptimisedDesign} />;
    // Optimise is laid out as every workspace is (2026-12-24): the Browser (the model, and the study's setup in a tab of its own), the 3D view in the
    // middle with the chosen design in it, the results in a strip under it, and the dock (Chat) on the right
    if (view === 'optimize') return <main className="workspace optimize-workspace">{moduleTools && moduleTools.catalog.length > 0 && <Ribbon tools={moduleTools} home="optimise" />}{renderMode('three', detached, true, optimisePage)}</main>;
    if (view === 'agentic') return <main className="workspace agentic-workspace">{moduleTools && moduleTools.catalog.length > 0 && <Ribbon tools={moduleTools} home="agentic" />}
      <AgenticWorkspace sourcePath={sourcePath} source={editing.source || document.source} setNotice={setNotice} setProblems={setProblems} onRestoreDraft={detached ? null : restoreDraft} onLocate={detached ? null : locatePlace} onOpenModel={detached ? null : onOpenSource} />
      {detached ? null : target ? createPortal(side, target) : side}</main>;   // the chat stays docked beside it
    if (view === 'drawingcheck') return <main className="workspace agentic-workspace drawing-check-page">{moduleTools && moduleTools.catalog.length > 0 && <Ribbon tools={moduleTools} home="review" initialTab="drawing_check" />}
      <DrawingWorkspace sourcePath={sourcePath} setNotice={setNotice} setProblems={setProblems} />
      {detached ? null : target ? createPortal(side, target) : side}</main>;   // the dock has a column of its own: the Chat lay over the report
    if (view === 'documents') return <><DocumentsWorkspace sourcePath={sourcePath} setNotice={setNotice} setProblems={setProblems} assistant={detached || target ? null : side} saveRef={docSave} onOwnSave={setDocOwnsSave} inspectHost={docInspect} onInspect={inspectDocument}
      ribbon={openTab => moduleTools && moduleTools.catalog.length > 0 ? <Ribbon tools={moduleTools} home="documents" initialTab={openTab} /> : null} />
      {detached || !target ? null : createPortal(side, target)}</>;   // the dock (chat, inspect) has a column of its own, as in the other workspaces; the ribbon goes over the document, so Split keeps the code beside it
    if (view === 'camera') return <main className="workspace twin-workspace">{moduleTools && moduleTools.catalog.length > 0 && <Ribbon tools={moduleTools} home="robotics" />}<CameraView meshes={geometry?.wireframe?.meshes} modelName={document.entry.name} />{detached ? null : target ? createPortal(side, target) : side}</main>;   // the dock has a column of its own: the Chat lay over the camera's figures (audit ROB-002)
    if (view === 'twin') return <main className="workspace twin-workspace">{moduleTools && moduleTools.catalog.length > 0 && <Ribbon tools={moduleTools} home="robotics" />}<TwinView tools={moduleTools} modelName={document.entry.name} sourcePath={document.entry.source_path || ''} />{detached ? null : target ? createPortal(side, target) : side}</main>;
    if (view === 'split') return <SplitView leftLabel="Code" rightLabel="3D" left={sourceFor(false, true)} right={renderMode('three')} />;   // Split: the code marks the step picked in the Browser or the 3D view (selectedStep.js)
    if (view === 'source') return <main className="workspace source-workspace">{sourceFor(detached)}{detached ? null : target ? createPortal(side, target) : side}</main>;
    if (view === 'three') return <ThreeWireframe viewportOverlay={!detached && active && sketch ? <ErrorBoundary key={sketch.restoreKey || sketch.name || sketch.title} label="The sketch editor" closeText="Close the sketch" onClose={() => { setSketch(null); endSketchView(false); }}><SketchEditor checkpointRef={sketchCheckpoint} session={sketch} modelSource={editing.source || document.source} sourcePath={sourcePath} parameters={moduleTools.parameters} meshes={withNeighbours(wireframe, place, sourcePath)?.meshes} onCancel={() => { dropSketchDraft(); window.dispatchEvent(new CustomEvent('mt-sketch-cancelled')); setSketch(null); endSketchView(false); }}
      saveRef={sketchSave} savedAs={savedSketchName} onDraft={keepSketch}
      onFinish={async (entities, dimensions, angles, bounds, references, counts, others, named) => { const made = await commitSketch(entities ? { entities, dims: dimensions, angles, references, counts, others, ...named } : { unchanged: true }); dropSketchDraft(); const finished = sketch.name || made?.name || savedSketchName; if (finished) window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: finished } })); const framed = sketchFrame(sketch.plane, bounds); setSketch(null);
        endSketchView(true, framed); }} /></ErrorBoundary> : null} workspace={strip ? 'optimise' : null} bottomRow={strip || (!detached && !sketch && liveParts?.parts.length ? <PartStrip product={liveParts} home={sourcePath} shown={partShown} following={partPicked == null}
      onPick={setPartPicked} onFollow={on => setPartPicked(on ? null : partShown)} /> : null)} onWireframe={detached ? undefined : setWireframe} onEvaluated={detached ? undefined : rememberBuild} told={told} designId={workspaceId} componentId={geometry.component_id} geometryScope="component" geometry={geometry} geometryRevision={0} recipePreview={preview || {
      designId: workspaceId, recipe: document.recipe
    }} libraryPreviewPath={sourcePath} sourceWorkspace={document} librarySource={editing.source} configurationParameters={document.configuration_parameters || []} moduleTools={detached || !active ? null : moduleTools} ribbonTools={detached ? null : moduleTools} showRibbon={!embedded} active={active} onModuleError={message => setProblems([message])} onModuleNotice={setNotice} onParameterEdit={detached ? null : editParameter} onParameterChange={detached ? () => {} : changeParameter} onReset={() => setGeometry(document.geometry)} saving={saving} catalog={document.catalog} selectedObjectId={selectedObjectId} reviewSelectedObjectIds={reviewSelectedObjectIds} onObjectSelect={selectObject} previewGeometry={editing.hasSourceEdits} editingLocked={detached || editing.locked || editing.pending || saving} parameterBusy={parameterBusy} onShowSource={() => onShowSource?.()} onOpenMTDefinition={onOpenSource} dockHeader={detached ? null : dock} rightPanelContent={detached ? null : rightContent} dockTarget={target} planFocus={planFocus} locationFor={locationFor} onThumbnail={detached ? null : saveThumbnailOnce} {...partProps} />;
    const nodeView = <NodeModeller onOpenMTDefinition={onOpenSource} beside3d={detached ? null : { on: nodes3d, toggle: toggleNodes3d }} designId={workspaceId} componentId={geometry.component_id} setNotice={setNotice} setProblems={setProblems} onRecipeChange={detached ? () => {} : setPreview} initialRecipePreview={preview} workspacePreview={document} initialPreviewLayout={positions} onPreviewLayoutChange={detached ? () => {} : rememberLayout} sourcePanel={sourceFor(detached)} rightPanel={detached ? 'inspector' : rightPanel} onRightPanelChange={detached ? () => {} : onRightPanelChange} onDockPopout={detached ? null : onDockPopout} onPanelPopout={detached ? null : onPanelPopout} detachedPanels={popoutTargets} dockTarget={target} productPanel={product} problemsPanel={problemsPanel} timelinePanel={timelinePanel} problemCounts={problemCounts} geometryRevision={0} geometryParameters={geometry.parameters} onParameterChange={detached ? () => {} : changeParameter} geometry={geometry} selectedObjectId={selectedObjectId} reviewSelectedObjectIds={reviewSelectedObjectIds} focusRequest={nodeFocusRequest} onObjectSelect={selectObject} modelEpoch={editing.modelEpoch} editingLocked={detached || editing.locked || saving || Boolean(validationError || document.node_edit_error || document.body_graph)} bodyEditingLocked={detached || editing.locked || editing.pending || saving || Boolean(validationError)} onSourceEdit={detached ? null : editing.editSource} onParameterEdit={detached ? null : editParameter} workingSource={editing.source} />;
    return !detached && nodes3d ? <SplitView storageKey="mt-split-ratio-nodes" initial={0.6} leftLabel="Nodes" rightLabel="3D" left={nodeView} right={renderMode('three', false, true)} /> : nodeView;
  };
  return <ActiveContext.Provider value={active}><section className={`library-model-workspace ${warnings.length ? 'with-warnings' : ''}`} aria-label="Library MT workspace" data-source-path={sourcePath}>
    {loader !== 'gone' && <ModelLoading key={sourcePath} path={sourcePath} progress={loading} leaving={loader === 'leaving'} />}
    {offer && active && <div className="sk-draft-offer" role="alertdialog" aria-label={offer.title}><strong>{offer.title}</strong><span>{offer.text}</span>
      <div><button type="button" className="button" onClick={() => answerOffer(false)}>Discard</button><button type="button" className="button primary" onClick={() => answerOffer(true)}>Restore</button></div></div>}
    {choosingPlane && createPortal(<DockedPanel>   {/* docked at the side: the origin planes light up in the 3D view and a click on one starts the sketch */}
      <div className="modal module-form" role="dialog" aria-modal="false" aria-labelledby="sketch-plane-title" onKeyDown={event => { if (event.key === 'Escape') stopChoosing(); }}>
        <div className="modal-heading"><h2 id="sketch-plane-title">Sketch on which plane?</h2></div>
        <div className="modal-body"><p className="module-summary">Click a flat face or a lit-up plane in the 3D view, or pick one here.</p><div className="sk-chooser">
          {[['XZ', 'Front'], ['XY', 'Top'], ['YZ', 'Side']].map(([orientation, label], index) => <button key={orientation} type="button" autoFocus={index === 0} onClick={() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { orientation } } }))}><b>{orientation}</b><span>{label}</span><small>origin plane</small></button>)}
          {builtPlanes(wireframe).filter(row => !/^plane_(xy|xz|yz)$/.test(row.module) && !/\.Sketch(?:3D)?$/.test(moduleTools?.modules?.find(item => item.name === row.module)?.class || '')).map(row => <button key={row.id || row.module} type="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { ref: `${row.module}.${row.port || 'plane'}` } } }))}><b>{row.module}</b><small>reference plane</small></button>)}
          {(wireframe?.meshes || []).length > 0 && <><button type="button" onClick={() => window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { face: true, ...faceOptions } } }))}><b>Pick a face</b><small>click a solid</small></button><div className="sk-face-options">
            <label><input type="checkbox" checked={faceOptions.fixed} onChange={event => setFaceOptions({ ...faceOptions, fixed: event.target.checked })} />Keep the plane where I click</label>
            <label><input type="checkbox" checked={faceOptions.outline} onChange={event => setFaceOptions({ ...faceOptions, outline: event.target.checked })} />Start with the face's outline</label></div></>}
        </div></div>
        <div className="modal-actions"><button type="button" className="button" onClick={stopChoosing}>Cancel</button></div>
      </div></DockedPanel>, window.document.body)}
    {inspect && createPortal(<InspectDialog path={sourcePath} draft={editing.source && editing.source !== document.saved_source ? editing.source : null} startTab={inspect} onClose={() => setInspect(null)}
      onStability={result => recordCheck(sourcePath, 'stability', { result, stamp: stampNow(document.saved_source) })} />, window.document.body)}
    {lca && createPortal(<LcaDialog path={sourcePath} onClose={() => setLca(false)} />, window.document.body)}
    {cageEdit && active && createPortal(<SubDCagePanel key={`${sourcePath}|${cageEdit.at}`} tools={moduleTools} selected={selectedFeature} prefer={cageEdit.prefer} onClose={() => setCageEdit(null)} />, window.document.body)}
    {active && sourcePath && <ChecksTab key={`checks:${sourcePath}`} path={sourcePath} source={editing.source ?? document.saved_source} draft={editing.source && editing.source !== document.saved_source ? editing.source : null} fit={document.fitting_checks}
      onOpen={request => (request.kind === 'stability' ? setInspect('stability') : setAnalysis(request))} />}
    {analysis && active && createPortal(<AnalysisPanel source={editing.source ?? document.saved_source} key={sourcePath} path={sourcePath} request={analysis} tools={moduleTools} unsaved={dirty} draft={editing.source && editing.source !== document.saved_source ? editing.source : null} onClose={() => setAnalysis(null)} />, window.document.body)}
    {active && slots.status && createPortal(<WatchChip path={sourcePath} draft={editing.source && editing.source !== document.saved_source ? editing.source : null} built={built?.value} notify={setNotice}
      onOpen={() => setAnalysis({ kind: 'watched', target: null, at: Date.now() })} />, slots.status)}
    {active && slots.status && (editing.locked || editing.pending || validationError) && createPortal(<PendingNote error={Boolean(validationError) && !editing.pending} seen={mode === 'three' || mode === 'split' || mode === 'optimize' || (mode === 'recipe' && nodes3d)} built={hasSolids(built?.path === sourcePath ? built.value : null)} />, slots.status)}
    {active && !(docOwnsSave && mode === 'documents') && slots.actions && createPortal(<>
      <ModelHistoryButtons editor={editing} />
      <button className={`icon-button save-button${dirty ? ' is-dirty' : ''}`} title={dirty ? 'Save (Ctrl+S): there are unsaved changes' : 'Save (Ctrl+S)'} aria-label="Save" disabled={saving || parameterBusy || editing.locked || editing.pending || Boolean(validationError)} onClick={saveFile}><Save size={16} />{dirty && <i className="save-dot" aria-hidden="true" />}</button></>, slots.actions)}
    {warnHost && createPortal(<button type="button" className="view-rebuild" title="Rebuild the 3D view from the code as it is now (including unsaved changes)" aria-label="Rebuild the 3D view"
      onClick={() => { if (editing.source && dirty) editing.editSource(editing.source); else setRefresh(value => value + 1); }}><RefreshCw size={12} /></button>, warnHost)}
    {warnHost && mode === 'three' && createPortal(<ModelBreadcrumbs trail={breadcrumbTrail({ sourcePath, libraryPaths, modules: moduleTools?.modules || [], selectedFeature, classes: classMap, kindOf: featureKind })} onOpen={path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path } }))} onSelect={name => window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name } }))} />, warnHost)}
    <ModelWarnings active={active} error={validationError ? friendlyWarning(validationError) : ''} warnings={warnings.filter(row => row !== friendlyWarning(validationError || ''))}
      codeShown={mode === 'source' || mode === 'split'} notify={notify} clear={clearNotices} />
    <div ref={viewRef} className={`library-view ${rightPanel === 'chat' ? 'chat-dock-active' : ''}${dockTarget ? ' dock-detached' : ''}${dockHidden && !dockTarget ? ' dock-hidden' : ''}`} style={{ '--dock-width': `${dockHidden && !dockTarget ? 0 : dockWidth.size}px` }}>
      {!dockTarget && !dockHidden && !popoutTargets[`view:${mode}`] && <PanelHandle panel={dockWidth} direction={-1} label="Resize the right panel" className="dock-handle" />}
      {popoutTargets[`view:${mode}`] ? <div className="popout-placeholder"><strong>{mode === 'recipe' ? 'Node modeller' : mode === 'three' ? modelViewName(fileKind) : mode === 'source' ? 'Code' : mode === 'split' ? 'Code and 3D' : 'Knowledge graph'} is in another window</strong><button className="button" onClick={() => onViewFocus?.(mode)}>Show window</button><button className="button secondary" onClick={() => onViewDock?.(mode)}>Dock here</button></div> : renderMode(mode)}
      <div ref={chatHostRef} />
    </div>
    {Object.entries(popoutTargets).filter(([id]) => id.startsWith('view:')).map(([id, target]) => createPortal(<div className="popout-view library-view" key={id}>
      <div className="popout-heading"><strong>{document.entry.name} · {id.slice(5) === 'recipe' ? 'Node modeller' : id.slice(5) === 'three' ? modelViewName(fileKind) : id.slice(5) === 'source' ? 'Code' : 'Knowledge graph'}</strong><button className="icon-button" title="Dock view" onClick={() => onViewDock?.(id.slice(5))}><PanelTopClose size={16} /></button></div>
      {renderMode(id.slice(5), true)}</div>, target))}
    {Object.entries(popoutTargets).filter(([id]) => id.startsWith('panel:')).map(([id, target]) => createPortal(<div className={`popout-panel popout-panel-${id.slice(6)}`} key={id}>
      <div className="popout-heading"><strong>{document.entry.name} · {id.slice(6)}</strong><button className="icon-button" title="Dock panel" onClick={() => onPanelDock?.(id.slice(6))}><PanelTopClose size={16} /></button></div>
      <div className="popout-panel-content">{panelContent(id.slice(6))}</div></div>, target))}
    {createPortal(<ChatPanel active={active} visible={rightPanel === 'chat' || Boolean(popoutTargets['panel:chat'])} onShowDraft={() => (onShowSplit || onShowSource)?.()} compact workspace={mode} sourcePath={sourcePath} source={editing.source || document.source}
      selectedSymbol={selectedMtSymbol || fullGeometrySymbol(geometry.geometry_objects?.find(object => object.id === selectedObjectId)?.definition?.mt_symbol)}
      geometryItems={chatGeometryItems}
      onGeometrySelectionChange={setReviewSelectedSymbols}
      onSelectSymbol={selectSymbol}
      blocked={editing.pending} draftError={validationError || ''}
      reusePlan={reusePlan} onReusePlan={value => { setReusePlan(value); setReuseStep(value?.steps[0]?.id || null); }} onReuseStep={setReuseStep}
      onReuseApplied={(result, alias) => { editing.acceptSaved(result.workspace); locateReuse(alias, null, result.workspace.geometry.geometry_objects); setReusePlan(null); setReuseStep(null); setNotice('Reusable group applied and MT file saved.'); window.dispatchEvent(new Event('mt-library-changed')); }}
      onReuseUndone={result => { editing.acceptSaved(result.workspace); setSelectedObjectId(null); setSelectedMtSymbol(null); setNodeFocusRequest(null); setNotice('Reusable group change undone.'); window.dispatchEvent(new Event('mt-library-changed')); }}
      onLocateReuse={locateReuse}
      onProfileFocus={setProfileFocus}
      onInsertDraft={plan => {   // the text takes this file's class name: a Chat part (MT Small_Box) put in as it was could not be built here (draftClass.js)
        const source = asClassOf(plan.proposed_source, sourcePath), was = classOf(plan.proposed_source), now = classOf(source);
        setProfileFocus(null);
        if (editing.editSource(source, plan.group ? { group: plan.group } : undefined) === false) return false;   // refused (a live build is writing this file): the Chat must not say Applied (CH-005)
        if (plan.live) { setNotice(`${plan.label}. The code is read-only until the live build finishes.`); return true; }
        setNotice(`${plan.label} added to the unsaved MT draft${was && was !== now ? ` as ${now} (this file's class; it was ${was})` : ''}. Review it in MT source and save when ready.`);
        if (!plan.auto) (onShowSplit || onShowSource)?.();
        return true; }}   // Split: the new text and the part it builds, side by side; a change the Chat put in by itself keeps the view (the Chat's receipt has Show)
      moduleOfObject={moduleOfObject} marker={effectiveMarker(moduleTools?.modules || [], moduleTools?.document?.rollback ?? null) || ''}
      onShowObject={symbol => {
        const object = geometry.geometry_objects?.find(item => fullGeometrySymbol(item.definition?.mt_symbol) === symbol);
        if (object) selectSymbol(symbol);
        onShowSource?.();
      }} />, chatContainer.current)}
  </section></ActiveContext.Provider>;
}

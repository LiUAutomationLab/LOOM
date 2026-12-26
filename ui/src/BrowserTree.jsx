import { LAYOUT_EVENT } from './layouts.js';
import { itemTag, useItemNumbers } from './itemNumbers.js';
import { drawStage, stageItems } from './drawingStage.js';
import { tabSlotItems } from './tabSlotParts.js';
import { tellNearClash } from './nearClash.js';
import { hintFromView, showHint } from './hints.js';
import { useActive } from './Slots.jsx';
import { convertStepPart, convertible, onePartImport } from './convertPart.js';
import { isShown } from './constructionGeometry.js';
import AskFlyout from './AskFlyout.jsx';
import { ICONS as RIBBON_ICONS } from './Ribbon.jsx';
import { iconFor } from './moduleIcons.js';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowUpDown, Link2, Lock, ListOrdered, Puzzle, StickyNote, Columns3, Folder, FolderOpen, PencilLine, AlertTriangle, FileSymlink, MessageCircleQuestion, Bookmark, CircleDashed, Box, ChevronsDownUp, Search, ChevronsUpDown, LayoutGrid, PanelBottom, PanelLeft, PanelRight, PanelTop, Square, SquareDashed, Component, PackagePlus, Crosshair, Camera, ChevronDown, ChevronRight, ChevronUp, Eye, EyeOff, FileText, FunctionSquare, Grid3x3, History, Layers, MapPin, Palette, PenLine, Pencil, Scissors, Settings, Trash2, Type, Wand2, XCircle, Star, Tag, Paperclip, X } from 'lucide-react';
import { favouriteItem, favouriteRows, parseTags, renameFavourite, renameTagged, tagCounts, tagItems, tagsOf, withTags, isFavourite } from './browserMarks.js';
import { findMatches, findStatus, goTo, stepFind } from './browserFind.js';
import { AttachmentRows } from './AttachmentRows.jsx';
import { addFolder, deleteFolder, folderOf, freeFolderName, inOwnOrder, layoutFeatures, moveInto, orderAfterDrop, removeFrom, renameFolder, renameMember } from './browserFolders.js';
import { pruneSelection, rangeBetween } from './browserSelection.js';
import { groupModules } from './browserGroups.js';
import { relatedTo } from './featureLinks.js';
import { moveFailure } from './browserMoveNote.js';
import { findingText, isStage, unmatedNote } from './unmatedParts.js';
import { filterBodies, filterModules, filterParameters, filterSummary, matchesQuery, problemSummary, toggleAllBodies } from './browserFilter.js';
import { Network } from 'lucide-react';
import SpoolRows from './SpoolRows.jsx';
import { filterSpools } from './spools.js';
import { AXIS_COLOURS, KIND_COLOURS, PLANE_COLOURS, SECTION_COLOURS, VIEW_COLOURS, colourFlags, featureKind, moduleProblems, stoppedLine, unbuiltModules, DEFINED_MARKS } from './browserColours.js';

// The icon of each feature kind (see browserColours.js); shown when Browser colours include kinds.
const KIND_ICONS = { sketch: PenLine, add: Box, cut: Scissors, modify: Wand2, pattern: Grid3x3, material: Palette, reference: MapPin, layout: LayoutGrid, other: Component };

// The icon of each module-menu command (the commands themselves are listed in moduleCommands.js).
const MODULE_MENU_ICONS = { tabSlotParts: FileSymlink, drawStage: FileText, freezeHere: Snowflake, unfreeze: Snowflake, rollHere: History, rollEnd: History, convertPart: Wand2, ask: MessageCircleQuestion, openPart: FileSymlink, extract: PackagePlus, editSketch: Pencil, edit: Pencil, rename: Type, suppress: EyeOff, unsuppress: Eye, delete: Trash2 };
import { updateSetting } from './settings.js';
import { KnowledgeMark, KnowledgeRows, knowledgeMarks, useKnowledge } from './KnowledgeRows.jsx';
import KnowledgeCard from './KnowledgeCard.jsx';
import { useSetting } from './useSettings.js';
import { bodiesLabel, browserSections } from './browserTree.js';
import { currentAssembly, noComponentsText } from './assemblyTree.js';
import SubAssemblyParts from './SubAssemblyParts.jsx';
import { inPlace } from './inPlace.js';
import { broughtFrom, lockItems, readMark, shareItems } from './sketchReads.js';
import { configurationOf, dropPlace, missingNote, partWorkItems, startPartWork } from './partWork.js';   // replace, copy with mates, sub-assemblies, configurations
import { timeShort, timeWords, useBuildTimes } from './buildTimes.js';
import { startEditInContext } from './EditInContext.jsx';   // AS-025 edit in context (the panel is App's: one for the file on screen)
import { modelKind } from './modelKind.js';
import { deleteDialog, deleteParams, isReference, isShownOutput, moduleMenu, needsBypass, shortClass, suggestionsFor } from './moduleCommands.js';
import { sketchPlaneChoices } from './sketchPlaneChoices.js';
import { plainName } from './plainWords.js';
import { referenceFor } from './featureGuide.js';
import PanelHandle from './PanelHandle.jsx';
import usePanelSize from './usePanelSize.js';
import { displayWords } from './displayStates.js';
import { deleteView, onViewsChanged, readViews, renameView } from './namedViews.js';
import { ANGLE_CHOICES, DRAWING_STANDARD_CHOICES, GENERAL_TOLERANCE_CHOICES, MASS_CHOICES, PRECISION_CHOICES, PROJECTION_CHOICES, UNIT_CHOICES } from './documentSettings.js';
import DesignPropertiesDialog from './DesignPropertiesDialog.jsx';
import ModuleForm from './ModuleForm.jsx';
import { featurePanelOpen } from './featurePicking.js';
import SceneMenu, { fitMenu, ICONS as SCENE_ICONS } from './SceneMenu.jsx';
import { useWorkspaceTab } from './workspaceTabs.js';
import WorkspaceSlot from './WorkspaceSlot.jsx';
import { browserFolded, browserOpenKey } from './browserOpen.js';
import { Bot as WsBot, Hand as WsHand, RotateCw as WsTurn, MoveHorizontal as WsSlide, Crosshair as WsTarget, Radar as WsRadar, Camera as WsCamera, ScanLine as WsScan,
  Gauge as WsGauge, Wrench as WsWrench, SlidersHorizontal as WsStudy, CheckCircle2 as WsReached, Play as WsPlay, Route as WsRoute, Map as WsMap } from 'lucide-react';
import { featureLinkItems, folderMenu, originMenu, parameterMenu, sectionMenu, viewMenu } from './browserRowMenus.js';
import { meshDetailFor } from './meshDetail.js';
import { partOfModule } from './partOfOutput.js';
import { bodyRowMenu, outputMaker, shapeRowMenu, sketchRowItems, componentRowItems, componentPartModule } from './sceneContext.js';
import { assemblyMotions } from './dofTriad.js';
import { mateFrameItems } from './mateFrameItems.js';
import { sketchPlaneOf } from './planeFrames.js';
import { displayOf } from './sketchProfiles.js';   // CM052 what the 3D view shows of a sketch
import { setSketchChoice, sketchChoices } from './sketchDisplay.js';

import { historyMarker, moduleClipboard, rollTo, runAtMarker, setHistoryMarker, setHistoryPreview } from './historyMarker.js';
import { replayFeatures, useHistoryMarker } from './featureReplay.js';
import { editRollbackTo, setEditRollback } from './editRollback.js';
import { freezeCommand, freezeItems, freezeMove, freezeRow, freezeStep, freezeTarget, frozenNames } from './freezeBar.js';   // Round 3 PF-057; dragged: round 4
import { Anchor, Bolt, Flame, Maximize2, Link as LinkIcon, Ruler, Snowflake, Unlink } from 'lucide-react';
import { classView } from './classPresentation.js';
import { sketchPairs } from './historyStrip.js';
import { ROLL_TIP_KEY, barRow, barTarget, effectiveMarker, pointRow, rolledNames, sectionBars, showRollTip, stepMarker } from './treeRollback.js';
import AskDialog from './AskDialog.jsx';
import ParametersDialog from './ParametersDialog.jsx';
import VariantGallery from './VariantGallery.jsx';
import { readConfigurations } from './configurations.js';
import { readRules, tableSource } from './p6/configTools.js';
import { useMadeBy } from './faceMakers.js';
import { freedomTips, partFreedoms } from './mateFreedom.js';
import { useCountedFreedom } from './countedFreedom.js';
import { partMark, RING_LEGEND } from './partState.js';
import InfoTip from './InfoTip.jsx';
import { isFlexible } from './componentPattern.js';
import { cableTravelParams, cableTravelStart } from './cableTravelAsk.js';   // tool guide TG-014: Cable travel from one cable
import { editClassParam, radiusToggleFor, switchedEdit } from './multiRadius.js';   // Audit PF-007: Multiple radius in the edit panel
import { placeEditTarget } from './placeBindings.js';   // Place...: the Edit panel on its Place rows, with the drag handles (2026-12-09)
import { publishStep } from './selectedStep.js';
import { t } from './i18n/index.js';   // the selected step, which the code view in Split marks
import { reveal } from './reveal.js';

// A class as the Browser names it when it has no label of its own: ExtrudeClosedProfile reads Extrude closed profile (Audit X-004, 2026-12-08)
const classWords = cls => plainName(shortClass(cls));

// CAD-style browser over the 3D view: bodies with eye toggles, parameters, named views and the model's
// features. With `moduleTools`, Features lists the modules of the MT source (right-click or double-click to
// edit, rename, suppress or delete); every change is a command on the source, never a canvas edit.
function Section({ title, detail, count, open, onToggle, children, icon, tone, onMenu, badge = null, tip = null }) {   // tip: what the marks in this list mean, behind an icon beside the header
  return <div className={`browser-section${count === 0 ? ' is-empty' : ''}${tip ? ' has-tip' : ''}`}>
    <button type="button" className="browser-row browser-head" aria-expanded={open} onClick={onToggle} onContextMenu={onMenu}>
      {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}{tone ? <span className="browser-tone" style={{ color: tone }}>{icon}</span> : icon}<span>{title}</span>{detail && <em className="browser-kind-chip">{detail}</em>}{badge}{count !== undefined && <small>{count}</small>}
    </button>
    {tip && <InfoTip about={title}>{tip}</InfoTip>}
    {open && <div className="browser-children">{children}</div>}
  </div>;
}

// The standard views, by what they look at: an icon whose bar sits on the side being viewed (Top: the top edge), tinted by the axis it looks along.
const VIEW_ICONS = { front: Square, back: SquareDashed, left: PanelLeft, right: PanelRight, top: PanelTop, bottom: PanelBottom, iso: Box };

// One Document Settings row that reads as text: the value is shown right-aligned (dim while it is only the default, bright with a dot once the
// file sets it) and the real select lies invisibly over it, so a click on the value opens the choices.
function SettingSelect({ label, aria, set, shown, value, title, onChange, children }) {
  return <label className={`browser-row browser-setting${set ? ' is-set' : ''}`} title={title}>
    <span>{label}</span>
    <div className="setting-value"><em>{shown}</em><ChevronDown size={11} aria-hidden="true" />
      <select aria-label={aria} value={value} onChange={event => onChange(event.target.value)}>{children}</select></div></label>;
}

// The normals of the origin planes (model axes), for Normal To on a sketch drawn on one or on the plane itself
const ORIGIN_NORMALS = { 'Origin.XY': [0, 0, 1], 'Origin.XZ': [0, -1, 0], 'Origin.YZ': [1, 0, 0] };

// The server's last reading of each open assembly: code that does not read keeps it, as the 3D view keeps its last good model (2026-12-13)
const ASSEMBLY_READ = new Map();

// A component's state as one mark (partState.js): an anchor, a dot, or a ring with its DOF; pointing at it says it in words.
const STATE_ICONS = { Anchor, Flame, MapPin, Link: LinkIcon, Bolt, Ruler, Unlink };
function PartState({ state, freedom }) {
  const mark = partMark(state, freedom), Icon = STATE_ICONS[mark.icon];
  return <em className={`browser-part-state ${mark.tone} ${mark.kind}`} role="img" aria-label={mark.label} title={mark.label}>{Icon ? <Icon size={13} aria-hidden="true" /> : mark.kind === 'ring' ? <i>{mark.text}</i> : <i />}</em>;
}

// the place a part is open in, when this file is that part
const inPlaceOf = path => (inPlace()?.file === path ? inPlace() : null);
// The icons a workspace's tab (workspaceTabs.js) may name, beside SceneMenu's.
const WORKSPACE_ICONS = { Bot: WsBot, Hand: WsHand, Turn: WsTurn, Slide: WsSlide, Target: WsTarget, Radar: WsRadar, Camera: WsCamera, Scan: WsScan, Gauge: WsGauge, Wrench: WsWrench, Study: WsStudy,
  Reached: WsReached, Missed: XCircle, Play: WsPlay, Route: WsRoute, Map: WsMap, Pose: Bookmark, Program: ListOrdered, Limits: Ruler, Scene: Box };
const readTab = space => { try { return localStorage.getItem(`mt-browser-tab:${space}`) === 'parts' ? 'parts' : 'workspace'; } catch { return 'workspace'; } };

export { BROWSER_OPEN_IN, browserOpenKey, browserFolded } from './browserOpen.js';

export default function BrowserTree({ home = null, spools = [], onSelectIds, construction = null, name, groups, hidden, steps, position, parameters, viewKey, moduleTools, warnings, moduleStates, moduleBlockedBy, sketchStates, source, onError, onNotice, onToggleBody, onFeature, onView, onSavedView, bodyTarget, onSceneRun, lockedBodies, onFeatureSelection }) {
  const colours = colourFlags(useSetting('layout.browserColours'));
  const buildTimes = useBuildTimes(), showBuildTimes = useSetting('layout.browserTimes');   // how long each step took (buildTimes.js)
  const timeOf = useMemo(() => new Map((buildTimes?.path === viewKey ? buildTimes.rows : []).map(row => [row.name, row])), [buildTimes, viewKey]);
  const madeBy = useMadeBy();   // the step that made the face picked in the 3D view: its row is marked and brought into view
  const onScreen = useActive();   // this model's workspace is the one in front: only then does it answer the window's commands with a hint (HA-18)
  useEffect(() => {
    if (!madeBy?.module) return;
    setOpen(current => current.features ? current : { ...current, features: true });
    window.setTimeout(() => { reveal(treeRef.current?.querySelector(`[data-module="${CSS.escape(madeBy.module)}"]`), { block: 'nearest' }); }, 60);
  }, [madeBy?.module]);
  const tone = key => colours.sections ? SECTION_COLOURS[key] : undefined;
  const closedSections = { favourites: false, doc: false, binder: false, parameters: false, views: false, origin: false, reference: false, bodies: false, spools: false, features: false, knowledge: false, configs: false, components: true, mates: true, partsList: false, notes: false };
  const [open, setOpen] = useState(closedSections);
  const knowledge = useKnowledge(viewKey, source);
  const knowledgeOn = knowledgeMarks(knowledge), [knowledgeFocus, setKnowledgeFocus] = useState(null), [knowledgeCard, setKnowledgeCard] = useState(null);   // the card a bookmark opens: { element, rect }
  const showKnowledge = ids => { setOpen(current => ({ ...current, knowledge: true, notes: true })); setKnowledgeFocus(ids); window.setTimeout(() => setKnowledgeFocus(null), 2500); };   // a row's mark opens the group and lights its objects
  useEffect(() => setOpen(closedSections), [viewKey]);   // every section starts collapsed whenever a different model is opened
  const showAxes = useSetting('graphics.axes');
  const planeXY = useSetting('graphics.planeXY'), planeXZ = useSetting('graphics.planeXZ'), planeYZ = useSetting('graphics.planeYZ');
  const showO = useSetting('graphics.origin'), axisX = useSetting('graphics.axisX'), axisY = useSetting('graphics.axisY'), axisZ = useSetting('graphics.axisZ');
  // The built-in origin, as in a CAD browser: the point O, the axes and the three planes. Planes start hidden; clicking one starts a sketch on it.
  const originRows = [{ id: 'graphics.origin', label: 'O', title: 'Origin point', on: showO, kind: 'point' },
    { id: 'graphics.axisX', label: 'X', title: 'X axis', on: axisX && showAxes, kind: 'axis' }, { id: 'graphics.axisY', label: 'Y', title: 'Y axis', on: axisY && showAxes, kind: 'axis' }, { id: 'graphics.axisZ', label: 'Z', title: 'Z axis', on: axisZ && showAxes, kind: 'axis' },
    { id: 'graphics.planeXY', label: 'XY', title: 'Plane XY (top)', on: planeXY, kind: 'plane' }, { id: 'graphics.planeXZ', label: 'XZ', title: 'Plane XZ (front)', on: planeXZ, kind: 'plane' }, { id: 'graphics.planeYZ', label: 'YZ', title: 'Plane YZ (side)', on: planeYZ, kind: 'plane' }];
  const toggleOrigin = row => { if (row.kind === 'axis' && !showAxes) { updateSetting('graphics.axes', true); updateSetting(row.id, true); } else updateSetting(row.id, !row.on); };
  const [want, setWant] = useState(null);     // the type of the origin item the open panel's field takes: Point, Line or Plane
  useEffect(() => { const on = event => setWant(event.detail?.type || null); window.addEventListener('mt-origin-want', on); return () => window.removeEventListener('mt-origin-want', on); }, []);
  const originFits = row => want !== null && { Point: 'point', Line: 'axis', Plane: 'plane' }[want] === row.kind;
  const pickOrigin = row => window.dispatchEvent(new CustomEvent('mt-origin-picked', { detail: { name: `Origin.${row.label}` } }));
  const [pickedPlane, setPickedPlane] = useState(null);   // the origin plane selected in the 3D view or here
  useEffect(() => { const on = event => setPickedPlane(event.detail?.plane || null); window.addEventListener('mt-origin-selected', on); return () => window.removeEventListener('mt-origin-selected', on); }, []);
  const selectPlane = plane => window.dispatchEvent(new CustomEvent('mt-origin-select', { detail: { plane } }));
  const lookAtPlane = plane => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:${{ XY: 'top', XZ: 'front', YZ: 'right' }[plane]}` } }));
  const sketchOn = orientation => { if (moduleTools) window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { orientation } } })); else showHint('noModel'); };
  // The ring beside the title: filled, the Browser is pinned at the top left; open, it is free and the title bar drags it (the place is remembered).
  const treeRef = useRef(null), dragMoved = useRef(false);
  const pathRef = useRef(''); pathRef.current = moduleTools?.path || '';
  // a feature chosen here: the Inspector shows its values (mt-feature-selected), and it is the selected step (selectedStep.js)
  const announce = name => { faceFollow.current = false; window.dispatchEvent(new CustomEvent('mt-feature-selected', { detail: { name } })); if (pathRef.current) publishStep({ path: pathRef.current, module: name, from: 'tree' }); };
  const [free, setFree] = useState(() => { try { return localStorage.getItem('mt-browser-free') === '1'; } catch { return false; } });
  const [spot, setSpot] = useState(() => { try { const saved = JSON.parse(localStorage.getItem('mt-browser-spot') || 'null'); return saved && Number.isFinite(saved.x) && Number.isFinite(saved.y) ? saved : null; } catch { return null; } });
  const [side, setSide] = useState(() => { try { return localStorage.getItem('mt-browser-side') === 'right' ? 'right' : 'left'; } catch { return 'left'; } }), [panelMenu, setPanelMenu] = useState(null);
  const dock = where => {   // the panel ... menu: dock left or right (pinned), or float
    setPanelMenu(null);
    if (where === 'float') { if (!free) togglePin(); return; }
    if (free) togglePin();
    setSide(where); try { localStorage.setItem('mt-browser-side', where); } catch { /* not remembered */ }
  };
  const togglePin = () => setFree(value => { try { localStorage.setItem('mt-browser-free', value ? '0' : '1'); } catch { /* not remembered */ } return !value; });
  const keepSpot = next => { setSpot(next); try { localStorage.setItem('mt-browser-spot', JSON.stringify(next)); } catch { /* not remembered */ } };
  const startDrag = event => {
    if (!free || event.button !== 0 || event.target.closest('.browser-pin-dot')) return;
    const tree = treeRef.current, area = tree?.offsetParent; if (!tree || !area) return;
    const from = { x: event.clientX, y: event.clientY, left: tree.offsetLeft, top: tree.offsetTop }; dragMoved.current = false;
    const clamp = (value, size, room) => Math.max(0, Math.min(value, Math.max(0, room - Math.min(size, room))));
    const move = e => {
      if (Math.abs(e.clientX - from.x) + Math.abs(e.clientY - from.y) > 3) dragMoved.current = true;
      if (dragMoved.current) setSpot({ x: clamp(from.left + e.clientX - from.x, tree.offsetWidth, area.clientWidth - 40), y: clamp(from.top + e.clientY - from.y, 36, area.clientHeight - 36) });
    };
    const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); if (dragMoved.current) { setSpot(now => { if (now) keepSpot(now); return now; }); setTimeout(() => { dragMoved.current = false; }, 0); } };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
  };
  // Tell the feature panel how wide the Browser really is, so the panel sits beside it and not under it.
  useEffect(() => {
    const tree = treeRef.current, area = tree?.parentElement; if (!tree || !area) return;
    const places = [area, area.closest('.three-layout')].filter(Boolean);   // the layout too: Optimise's results stand beside the Browser
    const sync = () => places.forEach(place => place.style.setProperty('--browser-width', `${tree.offsetWidth}px`));
    sync(); const watch = new ResizeObserver(sync); watch.observe(tree);
    return () => { watch.disconnect(); places.forEach(place => place.style.removeProperty('--browser-width')); };
  }, []);
  // The Browser panel starts open where parts are modelled and checked (Design, Review) and folded to its tab in the other workspaces,
  // where a workspace panel of its own stands at the left (Robotics, Simulation, ...); each workspace keeps the user's own choice
  // ('mt-browser-open' in Design and Review, as layouts.js saves it; 'mt-browser-open:<workspace>' elsewhere). Sections inside start
  // collapsed (see closedSections).
  const [space, setSpace] = useState(() => { if (home) return home; try { return localStorage.getItem('mt-workspace') || 'design'; } catch { return 'design'; } });
  const [collapsed, setCollapsed] = useState(() => browserFolded(space));
  const spaceRef = useRef(space); spaceRef.current = space;   // the layout listener below is made once
  // The workspace's own tab beside the model's (workspaceTabs.js; Robotics: the robot), chosen per workspace; its sections fold on their own.
  const wsTab = useWorkspaceTab(space);
  const [tabView, setTabView] = useState(() => readTab(space));
  useEffect(() => setTabView(readTab(space)), [space]);
  const showWorkspace = Boolean(wsTab) && tabView === 'workspace';
  const wsViews = ['parts', 'workspace'];   // the two tabs, left to right, the same in every workspace: the open model, then the workspace's own
  const pickTab = view => { setTabView(view); try { localStorage.setItem(`mt-browser-tab:${space}`, view); } catch { /* not remembered */ } };
  const [wsClosed, setWsClosed] = useState(() => new Set());
  const wsKeys = (wsTab?.sections || []).map(section => section.key);
  const wsAnyOpen = wsKeys.some(key => !wsClosed.has(key));
  useEffect(() => {   // where the Browser ends, for a workspace's panel to stand beside it (robotics.css --browser-right): 0 when it floats or docks right
    const tree = treeRef.current; if (!tree) return undefined;
    const root = document.documentElement;
    let mine = null;   // a Browser of a view not shown (another tab's 3D view) has no size and leaves the value to the one shown
    // a floating Browser counts when it stands in the left half (RUI-04: the Robotics card covered it)
    const sync = () => { const box = tree.getBoundingClientRect(); if (!box.width) return; mine = (free ? box.left + box.width / 2 < window.innerWidth / 2 : side !== 'right') ? `${Math.round(box.right)}px` : '0px'; root.style.setProperty('--browser-right', mine); };
    sync(); const watch = new ResizeObserver(sync); watch.observe(tree); window.addEventListener('resize', sync);
    return () => { watch.disconnect(); window.removeEventListener('resize', sync); if (mine !== null && root.style.getPropertyValue('--browser-right') === mine) root.style.removeProperty('--browser-right'); };
  }, [free, side, collapsed, spot]);
  useEffect(() => {
    const follow = event => { const next = event.detail?.space; if (!next) return; setSpace(next); setCollapsed(browserFolded(next)); };
    window.addEventListener('mt-workspace-change', follow);
    return () => window.removeEventListener('mt-workspace-change', follow);
  }, []);
  useEffect(() => {   // a command asks for the workspace's own tab (workspaceTabs.js showWorkspaceTab)
    const show = event => { if (event.detail?.space !== spaceRef.current) return; setCollapsed(false); setTabView('workspace'); };
    window.addEventListener('mt-browser-show', show);
    return () => window.removeEventListener('mt-browser-show', show);
  }, []);
  const [grouped, setGrouped] = useState(() => { try { return localStorage.getItem('mt-browser-group') !== '0'; } catch { return true; } });   // fold alike holes and fasteners into one row
  const [openGroups, setOpenGroups] = useState(() => new Set());
  useEffect(() => {   // a layout was applied (layouts.js): take the Browser's place and state it saved
    const again = () => {
      try {
        setFree(localStorage.getItem('mt-browser-free') === '1');
        const saved = JSON.parse(localStorage.getItem('mt-browser-spot') || 'null'); setSpot(saved && Number.isFinite(saved.x) && Number.isFinite(saved.y) ? saved : null);
        setSide(localStorage.getItem('mt-browser-side') === 'right' ? 'right' : 'left');
        setCollapsed(browserFolded(spaceRef.current)); setGrouped(localStorage.getItem('mt-browser-group') !== '0');
      } catch { /* not readable: stays as it is */ }
    };
    window.addEventListener(LAYOUT_EVENT, again);
    return () => window.removeEventListener(LAYOUT_EVENT, again);
  }, []);
  const itemNumbers = useItemNumbers(moduleTools?.path || '', moduleStates);      // TR-025
  const toggleGrouping = () => setGrouped(value => { try { localStorage.setItem('mt-browser-group', value ? '0' : '1'); } catch { /* not remembered */ } return !value; });
  const [query, setQuery] = useState(''), [searchOpen, setSearchOpen] = useState(false), [onlyProblems, setOnlyProblems] = useState(false);
  const toggleBrowser = () => setCollapsed(value => { try { localStorage.setItem(browserOpenKey(space), value ? '1' : '0'); } catch { /* not remembered */ } return !value; });
  const [askIn, setAskIn] = useState(null);   // the question typed into the context menu (null: the menu item is still a plain item)
  const [menu, setMenu] = useState(null), [editing, setEditing] = useState(null), [ask, setAsk] = useState(null), [paramsOpen, setParamsOpen] = useState(false), [galleryOpen, setGalleryOpen] = useState(null), [paramsTab, setParamsTab] = useState('parameters'), [selected, setSelected] = useState(''), [picked, setPicked] = useState(() => new Set()), [propsOpen, setPropsOpen] = useState(false), [viewAsk, setViewAsk] = useState(false), [, bump] = useState(0);
  // Browser -> 3D: the feature under the pointer and the ones selected here light their bodies in the 3D view (ThreeWireframe listens)
  const treeHover = modules => window.dispatchEvent(new CustomEvent('mt-tree-hover', { detail: { modules } }));
  // a row selected because a face or edge of its body was picked: it does not light the whole body, which would cover the picked face's glow
  const faceFollow = useRef(false);
  useEffect(() => {
    window.dispatchEvent(new CustomEvent('mt-tree-focus', { detail: { modules: picked.size ? [...picked] : selected && !faceFollow.current ? [selected] : [] } }));
  }, [picked, selected]);
  useEffect(() => () => { treeHover([]); window.dispatchEvent(new CustomEvent('mt-tree-focus', { detail: { modules: [] } })); }, []);
  useEffect(() => {   // 3D -> Browser: bodies picked in the 3D view select (and bring into view) the features that made them
    const fromScene = event => {
      const names = (event.detail?.modules || []).filter(name => (moduleTools?.modules || []).some(row => row.name === name));
      // `face`: a face, edge or corner was picked. Its feature's row is selected and brought into view, but the pick stays the selection:
      // the body is not lit whole, and the feature is not handed to the ribbon's commands as a picked body would be
      const face = Boolean(event.detail?.face);
      if (face && !names.length && !faceFollow.current) return;   // picks cleared: a row the person selected here stays
      faceFollow.current = face;
      setPicked(new Set(names.length > 1 ? names : [])); setSelected(names.length === 1 ? names[0] : ''); if (!face) onFeatureSelection?.(names);
      if (names.length) window.setTimeout(() => { reveal(treeRef.current?.querySelector(`[data-module="${CSS.escape(names[0])}"]`), { block: 'nearest' }); }, 60);
    };
    window.addEventListener('mt-scene-select', fromScene);
    return () => window.removeEventListener('mt-scene-select', fromScene);
  }, [moduleTools, onFeatureSelection]);
  useEffect(() => {   // Esc in the 3D view (ThreeWireframe) takes the highlight off: the rows selected here go with it
    const clear = () => { setPicked(new Set()); setSelected(''); onFeatureSelection?.([]); };
    window.addEventListener('mt-clear-selection', clear);
    return () => window.removeEventListener('mt-clear-selection', clear);
  }, [onFeatureSelection]);
  useEffect(() => {   // a finished sketch is the selected feature (as in SolidWorks), so the Extrude or Cut that follows takes it, not an older one still selected
    const select = event => { const name = event.detail?.name; if (!name) return; setPicked(new Set()); setSelected(name); announce(name); };
    window.addEventListener('mt-select-feature', select);
    return () => window.removeEventListener('mt-select-feature', select);
  }, []);
  useEffect(() => onViewsChanged(() => bump(count => count + 1)), []);   // a view saved in or deleted from the file
  useEffect(() => {
    const hint = (kind, detail) => { const shown = hintFromView(onScreen, kind); if (shown) showHint(shown, detail); };   // only the Browser on screen answers (HA-18)
    const open = event => { if (moduleTools) { setParamsTab(event.detail?.tab || 'parameters'); setParamsOpen(true); } else hint('noModel'); };
    const gallery = event => { if (moduleTools) { setParamsOpen(false); setGalleryOpen({ start: event?.detail || null }); } else hint('noModel'); };   // Review > Gallery; Compare in 3D from Configurations names the ones to show
    window.addEventListener('mt-open-gallery', gallery);
    const edit = event => { const module = moduleTools?.modules.find(row => row.name === event.detail?.name && !row.suppressed); if (module) setEditing(module); };
    const key = event => { const module = moduleTools?.modules.find(row => row.name === selected); if (module) actRef.current?.(event.detail?.action, module); else hint(moduleTools ? 'noSelection' : 'noModel', event.detail?.action); };
    window.addEventListener('mt-open-parameters', open);
    window.addEventListener('mt-edit-module', edit);
    window.addEventListener('mt-module-key', key);
    return () => { window.removeEventListener('mt-open-gallery', gallery); window.removeEventListener('mt-open-parameters', open); window.removeEventListener('mt-edit-module', edit); window.removeEventListener('mt-module-key', key); };
  }, [moduleTools, selected, onScreen]);
  const flip = key => setOpen(previous => ({ ...previous, [key]: !previous[key] }));
  // the eye on a sketch, profile, curve, plane or point row: shows or hides it in 3D, kept in the file (document.display.set), never as an output
  const constructionOf = useMemo(() => new Map((construction?.items || []).map(item => [item.module, item])), [construction]);
  const toggleConstruction = (name, on) => {
    const display = construction?.display || {}, item = constructionOf.get(name);
    const action = on ? 'hide' : (!item?.used && !(display.hide_construction || []).includes(item?.kind) ? 'reset' : 'show');   // back to the default when that shows it
    const hidden = (display.hidden || []).filter(row => row !== name).concat(action === 'hide' ? [name] : []), shown = (display.shown || []).filter(row => row !== name).concat(action === 'show' ? [name] : []);
    window.dispatchEvent(new CustomEvent('mt-construction-display', { detail: { hidden, shown } }));
    window.dispatchEvent(new CustomEvent('mt-run-command', { detail: { command: 'document.display.set', params: { [action]: name }, quiet: true } }));
  };
  useEffect(() => {   // a ribbon command opens a section (Manage > Design > Design units: Document Settings)
    const show = event => { const section = event.detail?.section; if (section) setOpen(previous => ({ ...previous, [section]: true })); };
    window.addEventListener('mt-browser-section', show);
    return () => window.removeEventListener('mt-browser-section', show);
  }, []);
  const anyOpen = Object.values(open).some(Boolean);   // one button: collapse everything, or when all are closed, open everything
  // What the button does follows the sections as drawn (a head showing open), not the stored flags alone: the first click on it opened every
  // section while one was showing open (hand build item 5)
  const foldAll = () => {
    if (showWorkspace) { setWsClosed(wsAnyOpen ? new Set(wsKeys) : new Set()); return; }
    const showingOpen = Boolean(treeRef.current?.querySelector('.browser-head[aria-expanded="true"]')) || anyOpen;
    setOpen(previous => Object.fromEntries(Object.keys(previous).map(key => [key, !showingOpen])));
  };
  const saved = readViews(viewKey);
  const settingsUnits = useSetting('design.units'), settingsDecimals = useSetting('design.lengthDecimals');
  const fileDocument = moduleTools?.document || { units: null, precision: null, properties: {}, views: [], materials: [] };
  const setDocument = values => attempt(() => moduleTools.run('document.properties.set', { values }));
  // Round 3 PF-057: the freeze bar; while it is dragged (freezeDrag: the module it would go under, null for none; undefined: no drag) the
  // rows above it are marked where it would be, and the file is written once when it is let go
  const [freezeDrag, setFreezeDrag] = useState(undefined);
  const freezeAt = fileDocument.freeze || null, freezeShown = freezeDrag !== undefined ? freezeDrag : freezeAt, frozen = frozenNames(moduleTools?.modules || [], freezeShown);
  const favourites = fileDocument.favourites || [], fileTags = fileDocument.tags || {}, binder = fileDocument.binder || [];   // starred rows, tags on features and the design binder, kept in the file (browserMarks.js)
  const setBinder = entries => attempt(() => moduleTools.run('document.binder.set', { entries }));
  // Find (Ctrl+F in the tree) steps through the features whose name, class or tags match; Go To (Ctrl+G) jumps to one by name (browserFind.js)
  const [find, setFind] = useState(null), [found, setFound] = useState('');   // find: null (closed) | { mode: 'find' | 'goto', text }
  const findRows = (moduleTools?.modules || []).map(row => ({ name: row.name, class: row.class, tags: tagsOf(fileTags, row.name), bindings: row.bindings }));
  const findMatchList = find?.mode === 'find' ? findMatches(findRows, find.text) : [];
  const jump = name => { setFound(name); rowRunner.current?.({ action: 'find', name }); announce(name); };
  const stepFinding = direction => { const next = stepFind(findMatchList, found, direction); if (next) jump(next); };
  const typeFind = (mode, text) => { setFind({ mode, text }); if (mode === 'find') { const first = findMatches(findRows, text)[0]; if (first) jump(first); else setFound(''); } };
  const submitFind = event => {
    if (event.key === 'Escape') { event.stopPropagation(); setFind(null); return; }
    if (event.key !== 'Enter') return;
    event.preventDefault();
    if (find.mode === 'goto') { const name = goTo(findRows, find.text); if (name) jump(name); else (onNotice || (() => {}))(`No single feature matches "${find.text}".`); }
    else stepFinding(event.shiftKey ? -1 : 1);
  };
  const treeKeys = event => {
    if (!(event.ctrlKey || event.metaKey) || event.altKey || !moduleTools) return;
    const key = event.key.toLowerCase();
    if (key !== 'f' && key !== 'g') return;
    event.preventDefault(); event.stopPropagation();
    setFind(current => ({ mode: key === 'g' ? 'goto' : 'find', text: current?.text || '' }));
    window.setTimeout(() => treeRef.current?.querySelector('.browser-find input')?.focus(), 0);
  };
  const tree = browserSections({ groups, hidden, steps, position, parameters, savedViews: saved });
  // Another design tab in front takes the tools away: the Edit panel stays, hidden, with what was typed in it, as the ribbon's Insert panel does
  const toolsKept = useRef(null); if (moduleTools) toolsKept.current = moduleTools;
  const panelTools = moduleTools || toolsKept.current;
  const modules = moduleTools?.modules || [];
  // The roll-back bar (treeRollback.js): the History marker of this file, and where the bar is while it is dragged (undefined: no drag)
  const catalogBy = useMemo(() => new Map((moduleTools?.catalog || []).map(row => [row.class, row])), [moduleTools?.catalog]);   // a class's summary and outputs
  const [openNested, setOpenNested] = useState(() => new Set());   // features whose sketch is shown under them
  const rollPath = moduleTools?.path || '', rollMarker = useHistoryMarker(rollPath), [barDrag, setBarDrag] = useState(undefined);
  // Round 3 PF-031: while a feature is edited the 3D view builds only up to it (editRollback.js); closing the panel builds the whole model again
  const editRollOn = useSetting('design.previewFeatureOnly') !== false && useSetting('design.livePreview') !== false;
  useEffect(() => {
    const name = editRollbackTo({ editing, modules: moduleTools?.modules || [], marker: rollMarker, on: editRollOn });
    if (!name) return undefined;
    setEditRollback(rollPath, name);
    return () => setEditRollback(rollPath, null);
  }, [editing?.name, rollPath, editRollOn]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [tipSeen, setTipSeen] = useState(() => { try { return localStorage.getItem(ROLL_TIP_KEY) === '1'; } catch { return false; } });
  const seeTip = () => { setTipSeen(true); try { localStorage.setItem(ROLL_TIP_KEY, '1'); } catch { /* not remembered: the tip comes back next time */ } };
  // The bar's place is kept in the file (document.rollback.set): opening a file puts the bar where it was left, and every move the user
  // makes (rollTo: the bar, the History strip, Roll to end) is written a moment after the bar comes to rest, never during a drag.
  const fileRollback = moduleTools?.document?.rollback ?? null, rollKeep = useRef({});
  rollKeep.current = { tools: moduleTools, path: rollPath, saved: fileRollback };
  useEffect(() => {
    if (moduleTools && historyMarker(rollPath) !== fileRollback) setHistoryMarker(rollPath, fileRollback);
  }, [rollPath, fileRollback, Boolean(moduleTools)]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    let timer = 0;
    const keep = event => {
      if ((event.detail?.path || '') !== rollKeep.current.path) return;
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        const { tools, saved } = rollKeep.current;
        const name = tools ? effectiveMarker(tools.modules, historyMarker(rollKeep.current.path)) : null;
        if (tools && name !== saved) tools.run('document.rollback.set', name ? { name } : {}).catch(() => { /* not kept: the bar still works for this session */ });
      }, 700);
    };
    window.addEventListener('mt-history-roll', keep);
    return () => { window.clearTimeout(timer); window.removeEventListener('mt-history-roll', keep); };
  }, []);
  const playHistory = () => window.dispatchEvent(new CustomEvent('mt-history-play'));   // the History strip's Play (HistoryTimeline listens)
  const barMarker = barDrag !== undefined ? barDrag : effectiveMarker(modules, rollMarker), rolled = rolledNames(modules, barMarker);
  const fail = failure => (onError || (() => {}))(failure.message || String(failure));
  const actRef = useRef(null);
  const width = usePanelSize('mt-browser-width', { initial: 230, min: 180, max: 520 });
  const attempt = async work => { try { await work(); } catch (failure) { fail(failure); } };
  // Ctrl-click adds or removes a module, Shift-click takes the range from the last one clicked; a plain click is one module again.
  const lastClick = useRef({ name: '', at: 0 });     // a second, slow click on the feature that is already selected renames it (as in a file manager); a quick one is a double click
  const renameTimer = useRef(0);
  useEffect(() => () => clearTimeout(renameTimer.current), []);
  const choose = (name, event) => {
    const now = Date.now(), before = lastClick.current;
    lastClick.current = { name, at: now };
    clearTimeout(renameTimer.current);   // the second click of a double click cancels a rename the first one started
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey) setRelation(null);   // a plain click ends the "what depends on this" view
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey && event.detail === 1 && selected === name && picked.size <= 1 && before.name === name && now - before.at > 600 && now - before.at < 1800) {
      const module = modules.find(row => row.name === name);
      // wait past the double-click time: the click may be the first of a double click, which edits instead
      if (module && !module.suppressed && !featurePanelOpen()) { renameTimer.current = setTimeout(() => act('rename', module), 450); return; }
    }
    // With a feature panel open, a click on a feature is a pick: its output of the field's type goes into the field the panel is on (a list
    // field adds it). Ctrl/Cmd+click picks too, as a SolidWorks user adds a loft's second profile (pass 5: it only selected the row).
    if (featurePanelOpen() && event.detail <= 1 && !event.shiftKey) window.dispatchEvent(new CustomEvent('mt-object-picked', { detail: { module: name } }));
    const drawn = [...(treeRef.current?.querySelectorAll('[data-module]') || [])].map(row => row.dataset.module);   // a Shift range is over the rows as drawn, not over hidden ones
    let next = new Set();
    if (event.ctrlKey || event.metaKey) {
      next = new Set(picked.size ? picked : (selected ? [selected] : []));
      if (next.has(name)) next.delete(name); else next.add(name);
    } else if (event.shiftKey && selected) {
      next = new Set(rangeBetween(drawn, selected, name));
    }
    setPicked(next);
    onFeatureSelection?.([...next]);
    if (!event.shiftKey) { setSelected(name); if (!event.ctrlKey && !event.metaKey) announce(name); }   // the Inspector shows its values
  };
  // a module that is a part kept in this model's own project folder (ExampleBeam.library.Bracket in User Library/ExampleBeam/...): its file, so it can be opened in a tab of its own
  // a component opens the part it is made of (Audit AS-005); any other row its own part file
  const convertTarget = module => convertible(partPath(module)) ? partPath(module) : /\.ImportStep$/.test(module?.class || '') ? onePartImport(viewKey, source) : '';
  const partFile = module => openablePart(module) || (path => (/^User Library\//.test(path || '') ? path : ''))(catalogBy.get(module?.class)?.source_path);   // also a part from another project
  const openablePart = module => partPath(module) || (module?.class === 'Geometry.Assembly.Component' ? partPath(componentPartModule(module, moduleTools?.modules || []) || {}) || partOfModule(source, module.name, viewKey) : '');   // through a material, a cut or a fillet too
  // a shown body a component makes, for Isolate on its row: the first body whose modules include the component
  // Isolate keeps every body it makes, not only the first one's group (AS-005 round 3): the target carries all their ids
  const componentBody = module => { if (!bodyTarget) return null; const all = []; for (const body of tree.bodies) { const found = bodyTarget(body.key); if (found?.id && (found.modules || []).includes(module.name)) all.push(found); } return all.length ? { ...all[0], ids: all.map(row => row.id) } : null; };
  const partPath = module => { const [folder, ...rest] = String(module.class || '').replace(/\.Variant_(?:[0-9a-f]{2})+$/, '').split('.'), own = String(viewKey || '').split('/'); return own[0] === 'User Library' && folder === own[1] && rest.length ? `User Library/${folder}/${rest.join('/')}.mt` : ''; };
  useEffect(() => { if (!menu) setAskIn(null); }, [menu]);
  const askAbout = (module, question) => {   // the helper answers about this module, in the chat
    const text = question.trim();
    if (!text) return;
    setMenu(null);
    window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'ask', text: `About ${module.name} (${shortClass(module.class)}): ${text}`, at: Date.now() } }));
  };
  const dragName = useRef(null), [dropMark, setDropMark] = useState(null);     // a feature row dragged onto another: module.move puts it before or after (refused when it would come ahead of what it reads)
  // the selection follows a renamed feature and drops a deleted one (browserSelection.js)
  const renames = useRef({});
  useEffect(() => {
    if (!modules.length) return;
    const next = pruneSelection({ selected, picked }, modules.map(row => row.name), renames.current);
    if (next.selected !== selected) setSelected(next.selected);
    if (next.picked !== picked) { setPicked(next.picked); onFeatureSelection?.([...next.picked]); }
  }, [moduleTools?.modules]);
  const [closedFolders, setClosedFolders] = useState(() => new Set()), [moveNote, setMoveNote] = useState(null), [relation, setRelation] = useState(null);
  useEffect(() => { if (!moveNote) return undefined; const timer = window.setTimeout(() => setMoveNote(null), 6000); return () => window.clearTimeout(timer); }, [moveNote]);
  useEffect(() => { setRelation(null); setClosedFolders(new Set()); setMoveNote(null); }, [viewKey]);
  const folders = fileDocument.folders || [];      // the user's folders of the Features list, kept in the file (module.folder)
  // `from`: the source a command just returned. A second command in the same handler must start from it: `run` sends the draft of the render it was made in,
  // which does not have the first command's change yet (the first drop-out-of-a-folder lost its move this way).
  const setFolders = (next, from) => moduleTools.run('module.folder', { folders: next }, from ? { from } : undefined);
  // A drag that is refused says why next to where it was dropped (the row), not only in the status line; the model is left as it was.
  const moveRow = async (name, where, targetName, at) => {
    try {
      let already = null, moved = null;
      const listed = componentRows.map(row => row.module.name);
      if (listed.includes(name) && listed.includes(targetName)) {   // the Components list has an order of its own: what is built first does not change (AS-019)
        const names = orderAfterDrop(inOwnOrder(assembly.components, fileDocument.component_order).map(row => row.module.name), name, where, targetName);
        moved = await moduleTools.run('component.order', { names });
      } else try { moved = await moduleTools.run('module.move', { name, [where]: targetName }); } catch (failure) { if (!moveFailure(failure).ignore) throw failure; already = failure; }
      const into = folderOf(folders, targetName), was = folderOf(folders, name);   // dropped among the features of a folder: it joins it; among loose ones: it leaves its folder
      if (into !== was) await setFolders(into ? moveInto(folders, into, [name]) : removeFrom(folders, [name]), moved?.source);
      else if (already) throw already;
    } catch (failure) { setMoveNote({ ...at, text: moveFailure(failure).text }); }
  };
  const moveLevel = async params => {   // a part into a sub-assembly, or out of one (AS-007); the sub-assembly's own file changes
    try { const result = await moduleTools.run('component.move_level', params); if (result?.summary) (onNotice || (() => {}))(result.summary); } catch (failure) {
      if (/would change with it/.test(failure.message || '') && !params.everywhere) setAsk({ title: 'Change it everywhere?', message: `${failure.message}.`, confirmLabel: 'Change everywhere', onSubmit: () => { setAsk(null); moveLevel({ ...params, everywhere: true }); } });
      else fail(failure);
    }
  };
  const dropIntoFolder = async (name, folderName, at) => {
    if (folderOf(folders, name) === folderName) return;
    try { await setFolders(moveInto(folders, folderName, [name])); } catch (failure) { setMoveNote({ ...at, text: moveFailure(failure).text }); }
  };
  const act = async (action, module) => {
    setMenu(null);
    if (action === 'convertPart') { convertStepPart(convertTarget(module)); return; }
    if (action === 'rollHere') { rollTo(rollPath, effectiveMarker(modules, module.name)); return; }
    if (action === 'rollEnd') { rollTo(rollPath, null); return; }
    if (action === 'freezeHere' || action === 'unfreeze') { const [command, params] = freezeCommand(action, module); attempt(() => moduleTools.run(command, params)); return; }   // Round 3 PF-057
    if (action === 'tabSlotParts') { attempt(() => moduleTools.run('component.tab_slot', { name: module.name })); return; }   // audit TR-048
    if (action === 'drawStage') { drawStage(rollPath, module.name); return; }   // audit TR-043
    if (action === 'usedIn') { window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'manage:used-in', target: { path: partFile(module) } } })); return; }
    if (action === 'openPart') { window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: openablePart(module) } })); return; }
    const run = (command, params) => attempt(() => moduleTools.run(command, params));
    if (action === 'extract') {
      const names = picked.size > 1 && picked.has(module.name) ? modules.map(row => row.name).filter(row => picked.has(row)) : [module.name];
      setAsk({ title: 'Create MT class', value: '', confirmLabel: 'Create class',
        message: `Moves ${names.join(', ')} into a new class file with this project's parts and puts one instance of it in their place. Their inputs and outputs become the class's. The model stays exactly the same, or nothing happens.`,
        onSubmit: className => { setAsk(null); attempt(async () => {
          const result = await moduleTools.run('module.extract', { class_name: className, names });
          setPicked(new Set());
          window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: result.class_path } }));
          (onNotice || (() => {}))(`Created ${result.class_path} and put ${result.instance} in its place. Save to keep the change.`);
        }); } });
    } else if (action === 'editSketch') window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'edit', name: module.name } }));
    else if (action === 'edit' && module.class === 'Geometry.Sketches.Sketch3D') window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'sketch3d-edit', name: module.name } }));   // the 3D sketch editor (SC289)
    else if (action === 'edit') setEditing(module);
    else if (action === 'merge') await run('module.merge_series', { name: module.name });
    else if (action === 'ground') await attempt(async () => {      // one way to ground a part (gap audit AS-036, 2026-12-13): the ribbon's Ground is Fix in place / Float
      const on = !(String(module.bindings?.grounded ?? '').trim() === 'true' || (fileDocument.fixed || []).includes(module.name));
      const result = await moduleTools.run('component.fix', { name: module.name, fixed: on });
      if (result?.summary) (onNotice || (() => {}))(result.summary);
    });
    else if (action === 'flexible') await attempt(async () => {   // Audit AS-014 (2026-12-08): flexible lifts the sub-assembly's joints here, again makes it rigid
      const result = await moduleTools.run('component.flexible', { name: module.name, flexible: !isFlexible(module) });
      if (result?.summary) (onNotice || (() => {}))(result.summary);
    });
    else if (action === 'cableTravel') setAsk({ title: `Cable travel for ${module.name}`, value: cableTravelStart(moduleTools?.modules), confirmLabel: 'Make',   // tool guide TG-014 (2026-12-09)
      message: 'The joint the cable crosses, then its value at the first pose and at the second, separated by commas (deg for a hinge, mm for a slider), and if you like the allowance in mm: hinge, 0, 90, 20. The route is copied at each pose (steps ending _poseA and _poseB) and a Cable travel sizes the cable over both.',
      onSubmit: text => { setAsk(null); const params = cableTravelParams(text, module.name); if (!params) { (onNotice || (() => {}))('Type the joint and its two values, for example hinge, 0, 90.'); return; }
        attempt(async () => { const result = await moduleTools.run('cable.travel', params); if (result?.summary) (onNotice || (() => {}))(result.summary); }); } });
    else if (action === 'replaceClass') startPartWork({ mode: 'replace', name: module.name });   // a list of the parts, and the mates that lost their face (AS-017)
    else if (action === 'unsuppress') await run('module.unsuppress', { name: module.name });
    else if (action === 'rename') setAsk({ title: `Rename ${module.name}`, value: module.name, confirmLabel: 'Rename',
      onSubmit: next => { setAsk(null); if (next !== module.name) attempt(async () => {
        renames.current = { [module.name]: next };
        const renamed = await moduleTools.run('module.rename', { name: module.name, new_name: next });
        let latest = renamed?.source;
        if (folderOf(folders, module.name)) latest = (await setFolders(renameMember(folders, module.name, next), latest))?.source || latest;   // the folder keeps the feature under its new name
        if (isFavourite(favourites, 'module', module.name)) latest = (await moduleTools.run('document.favourites.set', { favourites: renameFavourite(favourites, module.name, next) }, { from: latest }))?.source || latest;   // so do its star and tags
        if (tagsOf(fileTags, module.name).length) await moduleTools.run('document.tags.set', { tags: renameTagged(fileTags, module.name, next) }, { from: latest });
      }); } });
    else if (action === 'delete') await attempt(async () => {
      // a dry run first (module.delete_plan): the dialog says what goes with it (SC043). A feature in the middle goes on its own when it can, the
      // next feature working on what it worked on (bridge); deleting the modules that read it too is the second answer (moduleCommands.deleteDialog)
      const { plan = {} } = await moduleTools.run('module.delete_plan', { name: module.name }) || {};
      const ask = deleteDialog(plan, module.name);
      setAsk({ title: ask.title, message: ask.message, confirmLabel: ask.confirmLabel, danger: ask.danger, check: ask.check,
        onSubmit: (_, ticked) => { setAsk(null); const params = deleteParams(ask, ticked); if (params) run('module.delete', params); },
        alternative: ask.alternative && { label: ask.alternative.label, onSubmit: () => { setAsk(null); run('module.delete', ask.alternative.params); } } });
    });
    else if (action === 'suppress') await attempt(async () => {
      try { await moduleTools.run('module.suppress', { name: module.name }); } catch (failure) {
        if (!needsBypass(failure.message)) throw failure;
        // Audit PF-035 (2026-12-08): or suppress the features that use it as well (SolidWorks' suppress with children); Unsuppress brings each back
        setAsk({ title: `Suppress ${module.name}?`, message: `${failure.message.split('. ')[0]}. Suppress them with it, or suppress it anyway and feed its input to the modules that use it?`, confirmLabel: 'Suppress anyway',
          onSubmit: () => { setAsk(null); run('module.suppress', { name: module.name, bypass: true }); },
          alternative: { label: 'Suppress with dependents', onSubmit: () => { setAsk(null); run('module.suppress', { name: module.name, cascade: true }); } } });
      }
    });
  };
  actRef.current = act;
  // Browser actions asked for from elsewhere (the 3D view's and the History strip's menus): mt-module-act { action, name, names, with }.
  const [bodyMenu, setBodyMenu] = useState(null), [flash, setFlash] = useState('');
  // Right-click on a section heading, a parameter, a named view or an origin row (browserRowMenus.js): every row of the Browser has a menu.
  const [rowMenu, setRowMenu] = useState(null);
  useEffect(() => {   // Esc closes the tree's menus, as everywhere else (it did nothing: a menu stayed until a click outside)
    if (!menu && !rowMenu && !bodyMenu && !panelMenu) return undefined;
    const close = event => { if (event.key !== 'Escape') return; event.stopPropagation(); setMenu(null); setRowMenu(null); setBodyMenu(null); setPanelMenu(null); setAskIn(null); };
    window.addEventListener('keydown', close, true);
    return () => window.removeEventListener('keydown', close, true);
  }, [menu, rowMenu, bodyMenu, panelMenu]);
  const openRowMenu = items => event => { event.preventDefault(); event.stopPropagation(); setMenu(null); setBodyMenu(null); setRowMenu({ x: event.clientX, y: event.clientY, items }); };
  const runRowMenu = item => {
    setRowMenu(null);
    if (typeof item.run === 'function') { item.run(); return; }   // a workspace tab's row (workspaceTabs.js) brings its own action
    const all = value => setOpen(Object.fromEntries(Object.keys(closedSections).map(key => [key, value])));
    const actions = {
      unstar: row => unstar(row), toggleSection: key => flip(key), expandAll: () => all(true), collapseAll: () => all(false),
      designProperties: () => setPropsOpen(true), manageParameters: tab => { setParamsTab(tab || 'parameters'); setParamsOpen(true); },
      saveView: () => setViewAsk(true), presetView: id => onView(id), savedView: view => onSavedView(view),
      renameView: view => setAsk({ title: `Rename view ${view.name}`, value: view.name, confirmLabel: 'Rename', onSubmit: next => { setAsk(null); renameView(viewKey, view.name, next); } }),
      deleteView: view => deleteView(viewKey, view.name),
      originAll: on => { originRows.forEach(row => { if (row.kind !== 'plane' || !on) updateSetting(row.id, on); }); if (on) updateSetting('graphics.axes', true); },
      toggleOrigin: row => toggleOrigin(row), sketchOn: plane => sketchOn(plane), lookAtPlane: plane => lookAtPlane(plane), selectPlane: plane => selectPlane(plane),
      openParts: () => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'manage:open-parts' } })),
      mateLines: () => attempt(async () => { const result = await moduleTools.run('module.mate_lines', {}); if (result?.summary) (onNotice || (() => {}))(result.summary); }),
      partsLight: on => moduleTools.run('component.lightweight', { names: componentRows.map(row => row.module.name), lightweight: on }).catch(fail),
      bodiesAll: on => tree.bodies.forEach(body => { if (body.visible !== on) onToggleBody(body.key, on); }),
      folderToggle: name => setClosedFolders(previous => { const next = new Set(previous); if (next.has(`folder:${name}`)) next.delete(`folder:${name}`); else next.add(`folder:${name}`); return next; }),
      folderRename: name => setAsk({ title: `Rename folder ${name}`, value: name, confirmLabel: 'Rename', onSubmit: next => { setAsk(null); if (next.trim() && next.trim() !== name) attempt(() => setFolders(renameFolder(folders, name, next))); } }),
      folderDelete: name => attempt(() => setFolders(deleteFolder(folders, name))),
      historyPlay: () => playHistory(),
      copyText: text => { try { navigator.clipboard?.writeText(text); } catch { /* the clipboard is not available here */ } },
    };
    actions[item.do]?.(item.arg);
  };
  const sectionMenuFor = key => openRowMenu(sectionMenu(key, { open, hasModel: Boolean(moduleTools), bodies: tree.bodies, parts: componentRows.map(row => row.module.name), lightweight, mates: mateRows.map(row => row.module) }));
  const rowRunner = useRef(null);
  rowRunner.current = async ({ action, name: target, names = [], with: other, relation: kind }) => {
    if (!moduleTools) return;
    const modules = moduleTools.modules, module = modules.find(row => row.name === target);
    const run = (command, params) => attempt(() => moduleTools.run(command, params));
    if (action === 'find') {
      if (!module) return;
      setOpen(current => ({ ...current, [isReference(module) ? 'reference' : 'features']: true })); setPicked(new Set());
      const folder = folderOf(folders, module.name); if (folder) setClosedFolders(current => { const next = new Set(current); next.delete(`folder:${folder}`); return next; }); setSelected(module.name); setFlash(module.name);
      window.setTimeout(() => { reveal(treeRef.current?.querySelector(`[data-module="${CSS.escape(module.name)}"]`), { block: 'nearest' }); }, 30);
      window.setTimeout(() => setFlash(''), 1600);
    } else if (action === 'tag') {
      if (!module) return;
      const used = tagCounts(fileTags).map(row => row.tag).join(', ');
      setAsk({ title: `Tags on ${module.name}`, value: tagsOf(fileTags, module.name).join(' '), confirmLabel: 'Save tags', message: `One word per tag, separated by spaces. Type tag:word in the search box to list the features that carry it. Saved in the file.${used ? ` Already used: ${used}.` : ''}`,
        onSubmit: text => { setAsk(null); attempt(() => moduleTools.run('document.tags.set', { tags: withTags(fileTags, module.name, parseTags(text)) })); } });
    } else if (action === 'folderNew') {
      const members = (names.length ? names : [target]).filter(each => modules.some(row => row.name === each && !isReference(row)));   // the Reference section has no folders
      if (members.length) setAsk({ title: 'New folder', value: freeFolderName(folders, 'Folder'), confirmLabel: 'Create folder',
        message: `Groups ${members.length === 1 ? members[0] : `${members.length} rows`} in a folder of the list. Only the tree changes: the model and its order stay as they are. The folder is saved in the file.`,
        onSubmit: label => { setAsk(null); attempt(() => setFolders(addFolder(folders, label, members))); } });
    }
    else if (action === 'folderOut') await attempt(() => setFolders(removeFrom(folders, names.length ? names : [target])));
    else if (action === 'relate') {   // light up what depends on the feature, or what it reads, in the tree (Esc or the note clears it)
      if (!module) return;
      const found = relatedTo(module.name, kind, modules);
      setOpen(current => ({ ...current, features: true, ...(kind === 'reads' ? { reference: true } : {}) })); setClosedFolders(new Set());
      setRelation({ name: module.name, kind, names: new Set(found) });
      if (!found.length) (onNotice || (() => {}))(kind === 'feeds' ? `Nothing reads ${module.name}.` : `${module.name} reads no other feature.`);
    } else if (action === 'edit' || action === 'editSketch') { if (module) act(module.class === 'Geometry.Sketches.Sketch' ? 'editSketch' : 'edit', module); }
    else if (action === 'editProfile') {   // the sketch that the feature (or the first of these features that has one) was made from
      const sketches = new Set(modules.filter(row => row.class === 'Geometry.Sketches.Sketch').map(row => row.name));
      const found = (names.length ? names : [target]).map(each => modules.find(row => row.name === each)).filter(Boolean)
        .map(row => (Object.values(row.bindings || {}).join(' ').match(/\b[A-Za-z_]\w*(?=\.)/g) || []).find(word => sketches.has(word))).find(Boolean);
      if (found) act('editSketch', modules.find(row => row.name === found)); else (onNotice || (() => {}))('That feature was not made from a sketch of this file.');
    }
    else if (['delete', 'rename', 'suppress', 'unsuppress'].includes(action)) { if (module) act(action, module); }
    else if (action === 'extract') { if (module) { setPicked(new Set(names.length ? names : [target])); window.setTimeout(() => actRef.current?.('extract', module), 0); } }
    else if (action === 'copy') { if (module) { moduleClipboard.value = { class: module.class, bindings: { ...(module.bindings || {}) } }; (onNotice || (() => {}))(`Copied ${module.name}. Paste puts a copy after the module you paste on.`); } }
    else if (action === 'paste') { if (moduleClipboard.value) await attempt(() => runAtMarker(moduleTools, 'module.insert', { class: moduleClipboard.value.class, bindings: moduleClipboard.value.bindings, ...(module ? { after: module.name } : {}) })); }
    else if (action === 'look') {   // Normal To: face the plane a sketch is drawn on, as the build reports it (a plane of its own or a face too), else its origin plane (PF-019)
      const built = sketchPlaneOf(window.mtGuideTrace, target), named = ORIGIN_NORMALS[String(module?.bindings?.plane || '').trim()];
      const frame = built ? { center: built.origin, normal: built.normal, half: 0 } : named ? { center: [0, 0, 0], normal: named, half: 0 } : null;
      window.dispatchEvent(new CustomEvent('mt-view-command', { detail: frame ? { action: 'view:normal-to', frame, asked: true } : { action: 'view:top' } }));
    }
    else if (action === 'replace') {   // every module that reads this sketch reads the other one instead
      const pattern = new RegExp(`\\b${target}\\.`, 'g');
      for (const row of modules) {
        if (row.name === target) continue;
        const changed = Object.fromEntries(Object.entries(row.bindings || {}).filter(([, text]) => new RegExp(pattern.source).test(String(text))).map(([key, text]) => [key, String(text).replace(pattern, `${other}.`)]));
        if (Object.keys(changed).length) await run('module.edit', { name: row.name, bindings: changed });
      }
    }
    else if (action === 'remove-output') await run('output.remove', { name: target });
  };
  useEffect(() => {
    const listen = event => { if (event.detail?.action && event.detail.action !== 'timeline') rowRunner.current?.(event.detail); };
    window.addEventListener('mt-module-act', listen);
    return () => window.removeEventListener('mt-module-act', listen);
  }, []);
  // Normal To (Ctrl+8) with no flat face picked in the 3D view asks here (mt-normal-to): the sketch or plane feature selected in the tree, else the origin plane
  // selected. Audit PF-019 (2026-12-08)
  const normalTo = useRef(null);
  normalTo.current = () => {
    const name = selected || (picked.size === 1 ? [...picked][0] : ''), module = name && moduleTools?.modules.find(row => row.name === name);
    if (module && (sketchPlaneOf(window.mtGuideTrace, name) || ORIGIN_NORMALS[String(module.bindings?.plane || '').trim()])) { rowRunner.current?.({ action: 'look', name }); return; }
    const plane = pickedPlane && ORIGIN_NORMALS[`Origin.${pickedPlane}`];
    if (plane) { window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:normal-to', frame: { center: [0, 0, 0], normal: plane, half: 0 }, asked: true } })); return; }
    (onNotice || (() => {}))('Normal To: pick a flat face in the 3D view, or select a sketch or a plane in the Browser, then press Ctrl+8.');
  };
  useEffect(() => {
    const ask = () => normalTo.current?.();
    window.addEventListener('mt-normal-to', ask);
    return () => window.removeEventListener('mt-normal-to', ask);
  }, []);
  const placeComponent = module => attempt(async () => {   // Audit AS-014 round 3 (2026-12-09): where the component is, asked and written on its one node
    const node = (await moduleTools.run('component.node', { name: module.name }))?.node || {};
    // 2026-12-09: the Edit panel of what places it opens on its Place rows (or a PlaceSolid's angle), so the arrows and the ring can be dragged in
    // the 3D view and the rows typed; the typed box below stays for a part with no panel to open
    const target = moduleTools.modules.find(row => row.name === (node.placement || module.name) && !row.suppressed);
    if (target) { setEditing(placeEditTarget(target)); return; }
    const now = ['dx', 'dy', 'dz', 'angle'].map(key => String(node.transform?.[key] ?? '0').replace(/\s*(mm|deg)$/, '')).join(', ');
    setAsk({ title: `Place ${module.name}`, value: now, confirmLabel: 'Place',
      message: `${node.file ? `Part file: ${node.file}. ` : ''}Where it is in the assembly: X, Y, Z in mm, then the turn about the vertical axis in degrees.`,
      onSubmit: text => { setAsk(null); const numbers = String(text || '').split(/[,;\s]+/).filter(Boolean).map(Number);
        if (numbers.length < 3 || numbers.some(value => !Number.isFinite(value))) { (onNotice || (() => {}))('Type X, Y, Z in mm and the turn, for example 100, 0, 0, 90.'); return; }
        const [dx, dy, dz, angle = 0] = numbers;
        attempt(async () => { const result = await moduleTools.run('component.place', { name: module.name, dx, dy, dz, angle }); if (result?.summary) (onNotice || (() => {}))(result.summary); }); } });
  });
  const runRowItem = (item, target) => {   // a SceneMenu row from a Browser menu
    const run = item.run || {}, fire = (eventName, detail) => window.dispatchEvent(new CustomEvent(eventName, { detail }));
    setMenu(null); setBodyMenu(null);
    if (run.type === 'module') { if (run.action === 'timeline') fire('mt-module-act', run); else rowRunner.current?.(run); }
    else if (run.type === 'command' && moduleTools) attempt(async () => { const result = await moduleTools.run(run.command, run.params); if (result?.summary && /^component\./.test(run.command)) (onNotice || (() => {}))(result.summary); });
    else if (run.type === 'part-work') startPartWork(run.detail);
    else if (run.type === 'insert') fire('mt-insert-module', { class: run.class, bindings: run.bindings || {} });
    else if (run.type === 'local' && run.format === 'sketchdxf') fire('mt-action', { action: 'export:sketchdxf', module: run.module });
    else if (run.type === 'local' && run.name === 'place' && menu?.module && moduleTools) placeComponent(menu.module);   // one component node (AS-014 round 3)
    else if (run.type === 'sketch') fire('mt-sketch-command', { command: run.command, name: run.name });
    else if (run.type === 'sketch-display') setSketchChoice(viewKey, run.module, { [run.what]: run.value });   // CM052: Show/Hide, Hide Profile, Show Dimensions
    else if (onSceneRun) onSceneRun(item, target);
  };
  const kind = modelKind({ source, classes: (moduleTools?.modules || []).map(row => row.class), bodies: tree.bodyCount, names: tree.bodies.length });
  // An assembly lists its parts, what connects them and how many of each part file in sections of their own; the rest stays under Features
  const isAssembly = Boolean(moduleTools) && kind.kind === 'Assembly';
  const [assemblyRecord, setAssemblyRecord] = useState(null);   // the server's reading (assembly.mates): follows lists, in-context parts, fasteners
  useEffect(() => {
    if (!isAssembly) { setAssemblyRecord(null); return undefined; }
    let live = true;
    const timer = window.setTimeout(() => { moduleTools.run('assembly.mates', {}).then(found => { const record = found ? { ...found, forSource: source } : null; if (record && viewKey) ASSEMBLY_READ.set(viewKey, record); if (live) setAssemblyRecord(record); }).catch(() => { if (live) setAssemblyRecord(ASSEMBLY_READ.get(viewKey) || { failed: true }); }); }, 300);
    return () => { live = false; window.clearTimeout(timer); };
  }, [isAssembly, source]);   // eslint-disable-line react-hooks/exhaustive-deps
  const allProblems = moduleTools ? moduleProblems(moduleTools.modules, warnings, viewKey, source) : new Map();
  // the server's assembly check (assembly.mates findings: a free part, a part placed by coordinates, a mate onto typed coordinates) marks its rows
  // as warnings and goes to the Problems list (audit AS-004: it was worked out and never shown)
  for (const finding of (isAssembly && assemblyRecord?.findings) || []) if (finding?.item && finding.item !== 'assembly' && !isStage(finding) && !allProblems.has(finding.item)) allProblems.set(finding.item, { level: 'warning', message: findingText(finding) });
  const unmated = isAssembly ? unmatedNote(assemblyRecord?.findings || []) : null;      // parts not mated yet: one quiet line with its button (GAP-041, GAP-053)
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-assembly-findings', { detail: { path: viewKey, findings: (isAssembly && assemblyRecord?.findings) || [] } })); }, [isAssembly, assemblyRecord, viewKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  // after a failure, what it left unbuilt is greyed, like a CAD timeline; it also names the failed module when no warning did,
  // so the "only problems" filter (allProblems) and the marks (problems) agree
  const blocked = moduleTools ? unbuiltModules(modules, allProblems, moduleStates, stoppedLine(warnings, viewKey), moduleBlockedBy) : new Map();
  const problems = colours.model ? allProblems : new Map();
  // The Problems row at the top: features that failed or warn, and knowledge notes with an issue (a target that is gone, a missing field)
  const knowledgeIssues = (knowledge?.issues || []).filter(issue => issue.object && issue.level !== 'info');
  const problemNames = [...allProblems.keys()], problemCount = problemNames.length + knowledgeIssues.length;
  const problemTitle = [...problemNames.map(name => `${name}: ${allProblems.get(name)?.message || 'problem'}`), ...knowledgeIssues.map(issue => `${issue.object}: ${issue.message}`)].slice(0, 10).join('\n');
  // What kind of model this is (Part, Assembly, Document): the declared role, else read from the modules. Two quiet notes under the name: a part with many bodies and no
  // connections ("is this an assembly?", dismissable per model) and a declared assembly with nothing connected yet.
  const noteKey = `mt-kind-note:${viewKey}`, [dismissedNote, setDismissedNote] = useState(null);
  useEffect(() => { try { setDismissedNote(localStorage.getItem(noteKey)); } catch { setDismissedNote(null); } }, [noteKey]);
  const dismissNote = which => { try { localStorage.setItem(noteKey, which); } catch { /* not remembered */ } setDismissedNote(which); };
  const goToFirstProblem = () => {
    if (problemNames.length) { setOpen(current => ({ ...current, features: true, reference: true })); jump(problemNames[0]); }
    else if (knowledgeIssues.length) {   // a note with a problem: open the group, light that note and scroll it into view (opening an already open group showed nothing)
      showKnowledge([knowledgeIssues[0].object]);
      window.setTimeout(() => reveal(document.querySelector(`[data-knowledge="${CSS.escape(knowledgeIssues[0].object)}"]`), { block: 'center', behavior: 'smooth' }), 80);
    }
  };
  const configurations = fileDocument.configurations || [];
  const shapeOf = name => constructionOf.has(name) ? null : tree.shapes.find(shape => shape.label === name && modules.some(module => module.name === name && isReference(module)));
  const moduleRow = (module, note, tag, nest = null) => { if (typeof tag !== 'string') tag = undefined; if (typeof note !== 'string') note = undefined; if (!nest || typeof nest !== 'object' || !nest.sketch) nest = null;
    const times = tag ? / ×\d+/.exec(note || '')?.[0] : '';   // "×14" stands beside the component's name: it must not be cut with the part's
    if (times) note = note.replace(times, '');
    const view = classView(module.class, { entry: catalogBy.get(module.class), module }), about = view.summary ? ` · ${view.summary.length > 160 ? `${view.summary.slice(0, 157)}…` : view.summary}` : '';   // never a .map index or array (React error #31 blanked the Studio)
    const kind = featureKind(module.class, module.builds_on), Icon = (iconFor(module.class) !== 'Box' && RIBBON_ICONS[iconFor(module.class)]) || KIND_ICONS[kind] || Component, problem = problems.get(module.name), waitsOn = colours.model ? blocked.get(module.name) : undefined; return <div role="button" tabIndex={0} draggable={!module.suppressed && Boolean(moduleTools)} data-drop={dropMark?.name === module.name ? dropMark.where : undefined}
          onDragStart={event => { dragName.current = module.name; event.dataTransfer.effectAllowed = 'move'; event.dataTransfer.setData('text/plain', module.name); }}
          onDragOver={event => { if (!dragName.current || dragName.current === module.name) return; event.preventDefault(); const box = event.currentTarget.getBoundingClientRect(), where = dropPlace(box, event.clientY, Boolean(componentRows.find(row => row.module.name === module.name)?.parts) && componentRows.some(row => row.module.name === dragName.current)); if (dropMark?.name !== module.name || dropMark.where !== where) setDropMark({ name: module.name, where }); }}
          onDragLeave={() => setDropMark(mark => mark?.name === module.name ? null : mark)}
          onDrop={event => { event.preventDefault(); const name = dragName.current, where = dropMark?.name === module.name ? dropMark.where : 'before'; dragName.current = null; setDropMark(null); if (name && name !== module.name && where === 'into') moveLevel({ name, into: module.name }); else if (name && name !== module.name) moveRow(name, where, module.name, { x: event.clientX, y: event.clientY }); }}
          onDragEnd={() => { dragName.current = null; setDropMark(null); }} data-module={module.name} className={`browser-row browser-action browser-module ${dropMark?.name === module.name && dropMark.where === 'into' ? 'drop-into ' : ''}${flash === module.name ? 'browser-flash' : ''} ${module.suppressed ? 'browser-muted browser-struck' : (fileDocument.notOpen || []).includes(module.name) ? 'browser-muted' : ''} ${picked.has(module.name) || (!picked.size && selected === module.name) ? 'browser-selected' : ''} ${problem?.level === 'failed' ? 'browser-failed' : ''} ${waitsOn ? 'browser-blocked' : ''}${rolled.has(module.name) ? ' browser-rolled' : ''}${frozen.has(module.name) ? ' browser-frozen' : ''}${view.step ? ' browser-step' : ''}${relation?.names.has(module.name) ? ` browser-related ${relation.kind}` : ''}${relation?.name === module.name ? ' browser-related-origin' : ''}${madeBy?.module === module.name ? ' browser-made-by' : ''}`}
          key={module.name} onMouseEnter={() => treeHover([module.name])} onMouseLeave={() => treeHover([])} onClick={event => choose(module.name, event)} title={(fileDocument.notOpen || []).includes(module.name) ? t('{name} is not open: the window does not build it. Right-click to open it', { name: module.name }) : module.suppressed ? t('{name} is suppressed', { name: module.name }) : `${module.name} · ${view.label || shortClass(module.class)}${view.step ? ' (a step: it makes nothing to see)' : ''}${about}${nest ? ` · made from ${nest.sketch.name}` : ''}${problem ? ` · ${problem.level === 'failed' ? 'failed' : 'warning'}: ${problem.message}` : ''}${waitsOn ? (waitsOn.reason === 'depends' ? ` · not built: it depends on ${waitsOn.root}, which failed` : ` · not run: the model stopped at ${waitsOn.root}, which failed`) : ''}${dofTips.has(module.name) ? ` · ${dofTips.get(module.name)}` : ''}${tag && tag !== 'checking' ? ` · ${tag}` : ''}${tag && lightweight.includes(module.name) ? ' · graphics only' : ''}${rolled.has(module.name) ? ' · rolled back: not built (drag the roll-back bar down to build it)' : ''}${frozen.has(module.name) ? ' · frozen: above the freeze bar, not rebuilt' : ''}${timeOf.has(module.name) ? ` · ${timeWords(timeOf.get(module.name))}` : ''} · double-click to edit, right-click for more`}
          onDoubleClick={() => !module.suppressed && !featurePanelOpen() && act(module.class === 'Geometry.Sketches.Sketch' ? 'editSketch' : 'edit', module)} onContextMenu={event => { event.preventDefault(); setRowMenu(null); if (!picked.has(module.name)) { setPicked(new Set()); setSelected(module.name); } setMenu({ x: event.clientX, y: event.clientY, module }); }}
          onKeyDown={event => { if (event.key === 'Escape' && relation) { event.stopPropagation(); setRelation(null); } else if (event.key === 'Enter' && !module.suppressed) act('edit', module); else if (event.key === 'F2') { event.preventDefault(); act('rename', module); } else if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) { event.preventDefault(); const box = event.currentTarget.getBoundingClientRect(); setMenu({ x: box.left + 20, y: box.bottom, module }); } }}>
          {nest && <button type="button" className="browser-nest-toggle" aria-expanded={nest.open} aria-label={`${nest.open ? 'Hide' : 'Show'} ${nest.sketch.name} under ${module.name}`} title={`${nest.open ? 'Hide' : 'Show'} the sketch it was made from (${nest.sketch.name})`}
            onClick={event => { event.stopPropagation(); nest.toggle(); }} onDoubleClick={event => event.stopPropagation()}>{nest.open ? <ChevronDown size={11} /> : <ChevronRight size={11} />}</button>}
          {colours.kinds && <Icon size={13} className="browser-kind" style={KIND_COLOURS[kind] ? { color: KIND_COLOURS[kind] } : undefined} aria-hidden="true" />}{(mark => mark && <span className={`browser-defined ${sketchStates.get(module.name)}`} title={mark[1]}>{mark[0]}</span>)(sketchStates?.get(module.name) && DEFINED_MARKS[sketchStates.get(module.name)])}{nest && !nest.open && (mark => mark && <span className={`browser-defined ${sketchStates.get(nest.sketch.name)}`} title={`${nest.sketch.name}: ${mark[1]}`}>{mark[0]}</span>)(sketchStates?.get(nest.sketch.name) && DEFINED_MARKS[sketchStates.get(nest.sketch.name)])}<span>{module.name}</span>{times && <span className="browser-times">{times.trim()}</span>}{(mark => mark && <small className="browser-reads" title={mark.title}>{mark.locked ? <Lock size={11} aria-label="locked" /> : <Link2 size={11} aria-hidden="true" />}{mark.parts.join(', ')}</small>)(readMark(module, moduleTools?.modules, broughtFrom(inPlaceOf(moduleTools?.path))))}{isFavourite(favourites, 'module', module.name) && <Star size={11} className="browser-star" aria-label="favourite" />}{tagsOf(fileTags, module.name).length > 0 && <em className="browser-tags" title={t('Tags: {value}', { value: tagsOf(fileTags, module.name).join(', ') })}>{tagsOf(fileTags, module.name).map(tag => `#${tag}`).join(' ')}</em>}
          {waitsOn && <CircleDashed size={13} className="browser-problem blocked" aria-label={waitsOn.reason === 'depends' ? t('not built: depends on {root}', { root: waitsOn.root }) : t('not run: stopped at {root}', { root: waitsOn.root })} />}
          {problem && (problem.level === 'failed' ? <XCircle size={13} className="browser-problem failed" aria-label="failed" /> : <AlertTriangle size={13} className="browser-problem warning" aria-label="warning" />)}
          {knowledgeOn.get(module.name) && <KnowledgeMark mark={knowledgeOn.get(module.name)} onOpen={(ids, rect) => setKnowledgeCard(card => card?.element === module.name ? null : { element: module.name, ids, rect })} />}
          {(item => item && (on => <button type="button" className="icon-button browser-module-eye" aria-pressed={on} aria-label={`${on ? 'Hide' : 'Show'} ${module.name} in 3D`}
            title={on ? t('Hide {name} in 3D', { name: module.name }) : `Show ${module.name} in 3D${item.used ? ' (a feature uses it, so it is hidden by default)' : ''}`}
            onClick={event => { event.stopPropagation(); toggleConstruction(module.name, on); }}>{on ? <Eye size={13} /> : <EyeOff size={13} />}</button>)(isShown(item, construction.display)))(constructionOf.get(module.name))}
          {(shape => shape && <button type="button" className="icon-button browser-module-eye" aria-pressed={shape.visible} aria-label={`${shape.visible ? 'Hide' : 'Show'} ${shape.label}`} title={`${shape.visible ? 'Hide' : 'Show'} ${shape.label} in 3D`}
            onClick={event => { event.stopPropagation(); onToggleBody(shape.key, !shape.visible); }}>{shape.visible ? <Eye size={13} /> : <EyeOff size={13} />}</button>)(shapeOf(module.name))}
          {(item => item && <span className="browser-item" title={item.title}>{item.text}</span>)(itemTag(itemNumbers.items, module))}
          <small>{note ?? (showBuildTimes && timeOf.has(module.name) ? timeShort(timeOf.get(module.name)) : view.label || classWords(module.class))}</small>{tag && <PartState state={tag} freedom={freedoms.get(module.name)} />}</div>; };
  const q = query.trim(), filtering = Boolean(q) || onlyProblems;
  const ownRow = new Set(modules.filter(isReference).map(module => module.name));   // an output named as its step has the eye on that step's row, not a row of its own
  const featureRow = module => {
    const sketch = nestedSketch.get(module.name);
    if (!sketch) return moduleRow(module);
    const open = openNested.has(module.name) || selected === sketch.name || picked.has(sketch.name) || allProblems.has(sketch.name) || Boolean(relation?.names.has(sketch.name)) || madeBy?.module === sketch.name;
    const toggle = () => setOpenNested(previous => { const next = new Set(previous); if (next.has(module.name)) next.delete(module.name); else next.add(module.name); return next; });
    return <React.Fragment key={module.name}>{moduleRow(module, undefined, undefined, { sketch, open, toggle })}{open && <div className="browser-nested">{moduleRow(sketch)}</div>}</React.Fragment>;
  };
  // a group row opens by a click, when a module inside it is selected, and while a search or the problems filter is on
  const renderItems = (items, draw = featureRow, list = 'features') => items.map(item => {
    if (item.type === 'module') return withBar(item.module.name, draw(item.module), list);
    if (item.type === 'folder') {   // a user folder (browserFolders.js): open unless closed; a drop on its head puts the dragged feature in it
      const members = item.modules.map(module => module.name), isOpen = filtering || !closedFolders.has(item.key) || (relation && members.some(name => relation.names.has(name) || relation.name === name));
      const failing = members.filter(name => problems.has(name)).length, FolderIcon = isOpen ? FolderOpen : Folder;
      return closedBar(isOpen, <div className="browser-group browser-folder" key={item.key} data-folder={item.name}>
        <button type="button" className="browser-row browser-action browser-group-head" data-bar-last={item.modules[item.modules.length - 1]?.name} data-bar-first={item.modules[0]?.name} aria-expanded={isOpen} data-drop={dropMark?.name === item.key ? 'into' : undefined} title={t('{name}: {value}. Drag rows here; right-click to rename or delete it.', { name: item.name, value: members.join(', ') })}
          onClick={() => runRowMenu({ do: 'folderToggle', arg: item.name })} onContextMenu={openRowMenu(folderMenu({ name: item.name }, { open: isOpen }))}
          onKeyDown={event => { if (event.key === 'F2') { event.preventDefault(); runRowMenu({ do: 'folderRename', arg: item.name }); } }}
          onDragOver={event => { if (!dragName.current) return; event.preventDefault(); if (dropMark?.name !== item.key) setDropMark({ name: item.key, where: 'into' }); }}
          onDragLeave={() => setDropMark(mark => mark?.name === item.key ? null : mark)}
          onDrop={event => { event.preventDefault(); const name = dragName.current; dragName.current = null; setDropMark(null); if (name) dropIntoFolder(name, item.name, { x: event.clientX, y: event.clientY }); }}>
          {isOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}<FolderIcon size={13} className="browser-kind" aria-hidden="true" /><span>{item.name} <em>×{members.length}</em></span>
          {failing > 0 && <XCircle size={13} className="browser-problem failed" aria-label={t('{failing} with problems', { failing: failing })} />}
          <small>folder</small></button>
        {isOpen && <div className="browser-group-body">{renderItems(item.items, draw, list)}</div>}
      </div>, members, list);
    }
    const names = item.modules.map(module => module.name), isOpen = filtering || openGroups.has(item.key) || names.includes(selected) || names.some(name => picked.has(name)) || Boolean(relation && names.some(name => relation.names.has(name)));
    const failing = names.filter(name => problems.has(name)).length;
    // folded, the group says the worst state of the sketches in it (over before under), so a (-) is not hidden inside
    const worst = ['over', 'under'].find(state => !isOpen && names.some(name => sketchStates?.get(name) === state)), held = worst && names.filter(name => sketchStates.get(name) === worst);
    return closedBar(isOpen, <div className="browser-group" key={item.key}>
      <button type="button" className="browser-row browser-action browser-group-head" data-bar-last={names[names.length - 1]} data-bar-first={names[0]} aria-expanded={isOpen} title={`${names.length} ${item.label}${item.kind === 'family' ? ' (named alike)' : ''}: ${names.join(', ')}`}
        onClick={() => setOpenGroups(previous => { const next = new Set(previous); if (next.has(item.key)) next.delete(item.key); else next.add(item.key); return next; })}>
        {isOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}{worst && <span className={`browser-defined ${worst}`} title={`${DEFINED_MARKS[worst][1]}: ${held.join(', ')}`}>{DEFINED_MARKS[worst][0]}</span>}<span>{item.label} <em>×{names.length}</em></span>
        {failing > 0 && <XCircle size={13} className="browser-problem failed" aria-label={t('{failing} with problems', { failing: failing })} />}
        <small>{item.kind === 'family' ? classWords(item.cls) : 'group'}</small></button>
      {isOpen && <div className="browser-group-body">{item.modules.map(module => withBar(module.name, featureRow(module)))}</div>}
    </div>, names);
  });
  const filter = { query: q, onlyProblems, problems: allProblems, tags: fileTags };
  // the rows on the part right-clicked: its configurations are read when the menu opens (AS-030)
  const menuClass = isAssembly && menu && !menu.module.suppressed ? String(menu.module.class || '') : '', [menuConfigurations, setMenuConfigurations] = useState([]);
  useEffect(() => { let live = true; setMenuConfigurations([]);
    if (menuClass && !/^(Geometry|Collections)\./.test(menuClass)) moduleTools.describe(menuClass.split('.Variant_')[0]).then(found => { if (live) setMenuConfigurations((found?.configurations || []).map(row => row.name || row)); }).catch(() => {});
    return () => { live = false; }; }, [menuClass]);   // eslint-disable-line react-hooks/exhaustive-deps
  const favouriteList = favouriteRows(favourites, modules, [...tree.bodies, ...tree.shapes]);
  const unstar = row => attempt(() => moduleTools.run('document.favourites.set', { favourites: favourites.filter(entry => entry !== `${row.kind}:${row.name}`) }));
  const assembly = isAssembly ? currentAssembly(assemblyRecord, modules, source) : null;   // the server's reading, or the Browser's own while that is behind (HA-06)
  const [builtTrace, setBuiltTrace] = useState(null);   // what the joints of the last build gave: the freedom of a part that several mates hold (AS-087)
  useEffect(() => { const read = () => setBuiltTrace(window.mtGuideTrace || null); read(); window.addEventListener('mt-guide-trace', read); return () => window.removeEventListener('mt-guide-trace', read); }, []);
  const counted = useCountedFreedom(moduleTools?.run, builtTrace, Boolean(onScreen && assembly?.mates?.length), source);   // each part's own number, from all the mates together
  const movedPart = row => /^(\S+) → /.exec(row.label || '')?.[1] || '', freedoms = partFreedoms(assembly?.mates || [], movedPart, modules, builtTrace, counted);   // the ring's number on a mated part
  const dofTips = freedomTips(assembly?.mates || [], movedPart, modules, builtTrace, counted);   // "1 DOF left: turns about Z" on mated parts and mates (AS-013)
  const motionsText = JSON.stringify(assemblyMotions(assembly, viewKey || '', counted));   // the DOF triad on the part selected in 3D reads the same (AS-013, dofTriad.js)
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-assembly-motions', { detail: JSON.parse(motionsText) })); }, [motionsText]);
  // A sketch read only by the feature right after it sits under that feature, folded (historyStrip.sketchPairs, as the History strip pairs them)
  const nestedSketch = useMemo(() => { const pairs = sketchPairs(modules.filter(row => !row.suppressed), source || ''), byName = new Map(modules.map(row => [row.name, row]));
    return new Map([...pairs].filter(([sketch, feature]) => byName.has(sketch) && byName.has(feature)).map(([sketch, feature]) => [feature, byName.get(sketch)])); }, [modules, source]);
  const nestedNames = new Set([...nestedSketch.values()].map(row => row.name));
  const referenceModules = filterModules(modules.filter(isReference), filter), featureModules = filterModules(modules.filter(module => !isReference(module) && !assembly?.shown.has(module.name) && (filtering || !nestedNames.has(module.name))), filter);
  // The bar is drawn under its feature's row (or after a closed group or folder holding it), at the top, or at the end of the list. An
  // assembly has one build order across Components, Mates and Features, so one marker and one bar, at a fixed place under the three (2026-12-24). While
  // it is dragged a line shows the cut in each section where that says something (treeRollback.sectionBars); at rest the greyed rows show it.
  const componentRows = assembly ? inOwnOrder(assembly.components, fileDocument.component_order).filter(row => filterModules([row.module], filter).length) : [];
  const partWords = Math.max(4, ...componentRows.map(row => String(row.note || classWords(row.module.class)).length));   // the column of part names is as wide as the longest one
  const lightweight = moduleTools?.document?.lightweight || [], withLight = (name, note) => [note, lightweight.includes(name) && 'graphics only', (moduleTools?.document?.notOpen || []).includes(name) && 'not open', { box: 'box', outline: 'outline', outer: 'outer faces' }[moduleTools?.document?.simplified?.[name]], (moduleTools?.document?.reference_only || []).includes(name) ? 'reference only' : (moduleTools?.document?.not_in_parts_list || []).includes(name) ? 'not in parts list' : (moduleTools?.document?.one_line_in_parts_list || []).includes(name) && 'one line in parts list'].filter(Boolean).join(' · ');   // AS-030: kept as last built while others are edited
  const menuRow = menuClass ? componentRows.find(row => row.module.name === menu.module.name) : null;
  const partMenu = menuRow && { kind: menuRow.parts ? 'assembly' : menuClass === 'Geometry.Assembly.Component' ? 'body' : 'part', names: componentRows.map(row => row.module.name).filter(name => picked.has(name)), layout: (moduleTools?.document?.layout_parts || []).includes(menu.module.name),
    configurations: menuConfigurations, current: configurationOf(menuClass) };
  const mateRows = assembly ? assembly.mates.filter(row => filterModules([row.module], filter).length) : [];
  // a component's and a mate's row, for the folders of their lists (AS-020); a sub-assembly's parts fold out under it, read only (HA-07)
  const componentRow = module => {
    const row = componentRows.find(each => each.module.name === module.name) || { module }, node = moduleRow(module, withLight(module.name, row.note || classWords(module.class)), row.state);
    return row.parts ? <React.Fragment key={module.name}>{node}<SubAssemblyParts name={module.name} parts={row.parts} onMoveOut={moduleTools && !module.suppressed ? part => moveLevel({ name: module.name, part, out: true }) : null} /></React.Fragment> : node;
  };
  const mateRow = module => moduleRow(module, mateRows.find(each => each.module.name === module.name)?.label || classWords(module.class));
  const rollFeatures = replayFeatures(modules);
  const rollSections = assembly ? { components: componentRows.map(row => row.module.name), mates: mateRows.map(row => row.module.name), features: featureModules.map(row => row.name) }
    : { features: featureModules.map(row => row.name) };
  const showBar = Boolean(moduleTools) && !filtering && rollFeatures.length > 1;
  const barPlaces = !showBar ? {} : assembly ? (barDrag === undefined ? {} : sectionBars(modules, barMarker, rollSections)) : { features: barRow(modules, barMarker, new Set(rollSections.features)) };
  const placeOf = where => (where in barPlaces ? barPlaces[where] : undefined);
  const rollCount = rollFeatures.filter(row => rolled.has(row.name)).length;
  const rolledIn = where => (rollSections[where] || []).filter(name => rolled.has(name)).length;
  const startBarDrag = event => {
    if (event.button !== 0 || event.target.closest('.browser-rollback-end')) return;
    event.preventDefault();
    const list = event.currentTarget.closest('.browser-roll-list, .browser-build');
    let target = barMarker, timer = 0;
    setBarDrag(target); seeTip();
    // the rows of this list in screen order, read again on every move (the bar moving shifts them); found by height, so rows inside an open
    // folder or group (indented) count too
    const rowsNow = () => [...(list?.querySelectorAll('[data-module], [data-bar-last]') || [])].filter(el => !el.closest('.browser-rollback')).map(el => {
      const box = el.getBoundingClientRect(), first = el.dataset.barFirst || null;
      return { module: el.dataset.module || el.dataset.barLast, first, open: Boolean(first) && el.getAttribute('aria-expanded') === 'true', top: box.top, bottom: box.bottom };
    });
    const move = e => {
      const box = list?.getBoundingClientRect(); if (!box) return;
      const rows = rowsNow();
      let next = target;
      if (e.clientY < box.top) next = assembly && rows.length ? barTarget(modules, rows[0].first || rows[0].module, false) : barTarget(modules, null, false, { above: true });
      else if (e.clientY > box.bottom) next = assembly && rows.length ? barTarget(modules, rows[rows.length - 1].module, true) : null;
      else {
        const hit = pointRow(rows, e.clientY);
        if (hit) next = barTarget(modules, hit.row, hit.lower);
      }
      if (next === target) return;
      target = next; setBarDrag(next);
      window.clearTimeout(timer); timer = window.setTimeout(() => setHistoryPreview(rollPath, next), 150);   // the 3D view follows once the bar rests
    };
    const finish = keep => {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('keydown', key, true);
      window.clearTimeout(timer); setHistoryPreview(rollPath, undefined); setBarDrag(undefined);
      if (keep) rollTo(rollPath, target);
    };
    const up = () => finish(true);
    const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(false); } };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('keydown', key, true);
  };
  const barKey = where => event => {
    if (!['ArrowUp', 'ArrowDown', 'Home', 'End', 'PageUp', 'PageDown'].includes(event.key)) return;
    event.preventDefault(); event.stopPropagation(); seeTip();
    rollTo(rollPath, stepMarker(modules, rollMarker, event.key));
    window.requestAnimationFrame(() => (treeRef.current?.querySelector(`.browser-rollback[data-roll-where="${where}"]`) || treeRef.current?.querySelector('.browser-rollback'))?.focus());   // the bar is drawn in its new place
  };
  const builtCount = rollFeatures.length - rollCount, shownMarker = barMarker || '';
  const rollBarIn = where => <div key={`roll-back-bar-${where}`} data-roll-where={where} data-marker={shownMarker} className={`browser-rollback${assembly ? ' browser-rollback-fixed' : ''}${barDrag !== undefined ? ' dragging' : ''}${rollCount ? ' rolled' : ''}`} role="slider" tabIndex={0}
    aria-label={t('Roll-back bar')} aria-orientation="vertical" aria-valuemin={1} aria-valuemax={rollFeatures.length} aria-valuenow={builtCount}
    aria-valuetext={rollCount ? `Rolled back: ${builtCount} of ${rollFeatures.length} ${assembly ? 'steps' : 'features'} built` : `All ${assembly ? 'steps' : 'features'} built`}
    title={`Roll-back bar: drag it up to see the model as it was built, ${assembly ? 'step by step (Components, Mates and Features share one build order)' : 'feature by feature'}; the features under it are not built and new ones go in above it. ↑ ↓ Home End move it; Esc while dragging puts it back.${rollCount ? ` ${rollCount} feature${rollCount === 1 ? '' : 's'} rolled back.` : ''}`}
    onPointerDown={startBarDrag} onKeyDown={barKey(where)}>
    <span className="browser-rollback-line" aria-hidden="true" />
    {assembly && rollCount > 0 && <small className="browser-rollback-count">{t('{built} of {count} steps built', { built: builtCount, count: rollFeatures.length })}</small>}
    {!rollCount && barDrag === undefined && <ArrowUpDown size={12} className="browser-rollback-grip" aria-hidden="true" />}
    {rollCount > 0 && barDrag === undefined && <button type="button" className="browser-rollback-end" title={t('Build every feature again (the bar goes to the end)')} onClick={() => rollTo(rollPath, null)}>{t('Roll to end')}</button>}
  </div>;
  const cutLine = where => <div key={`roll-back-cut-${where}`} className="browser-rollback-cut" aria-hidden="true" />;
  const barAt = where => (assembly ? cutLine(where) : rollBarIn(where));   // an assembly's bar itself stays under its three sections
  const tipWhere = Object.keys(barPlaces).find(where => barPlaces[where] === null) || null;
  const rollTip = showRollTip({ features: rollFeatures.length, seen: tipSeen, rolled: rollCount > 0, dragging: barDrag !== undefined, filtering }) && <div key="roll-back-tip" className="browser-rollback-tip" role="note">
    <span>{t('Drag this bar up to watch how the')} {assembly ? 'assembly' : 'part'} {t('was built, step by step.')}</span>
    <div><button type="button" className="button" onClick={() => { seeTip(); playHistory(); }}>{t('Show me')}</button><button type="button" className="button" onClick={seeTip}>{t('Got it')}</button></div>
  </div>;
  const rolledRow = (name, node, where) => (placeOf(where) === name ? <React.Fragment key={name}>{node}{barAt(where)}</React.Fragment> : node);
  // Round 3 PF-057: the freeze bar under the last frozen feature (freezeBar.js); right-click a feature for Freeze up to here / Unfreeze all
  // Round 4 PF-057: the bar is dragged like the roll-back bar (the rows under the pointer found the same way, treeRollback.pointRow; where it
  // lands, freezeBar.freezeTarget); above every row unfreezes. ↑ ↓ Home End move it from the keyboard; Esc while dragging puts it back.
  const moveFreeze = to => { const command = freezeMove(freezeAt, to); if (command) attempt(() => moduleTools.run(...command)); };
  const startFreezeDrag = event => {
    if (event.button !== 0 || event.target.closest('button')) return;
    event.preventDefault();
    const list = event.currentTarget.closest('.browser-roll-list');
    let target = freezeAt;
    setFreezeDrag(target);
    const rowsNow = () => [...(list?.querySelectorAll('[data-module], [data-bar-last]') || [])].filter(el => !el.closest('.browser-rollback') && !el.closest('.browser-freeze-bar')).map(el => {
      const box = el.getBoundingClientRect(), first = el.dataset.barFirst || null;
      return { module: el.dataset.module || el.dataset.barLast, first, open: Boolean(first) && el.getAttribute('aria-expanded') === 'true', top: box.top, bottom: box.bottom };
    });
    const move = e => {
      const box = list?.getBoundingClientRect(); if (!box) return;
      let next = target;
      if (e.clientY < box.top) next = freezeTarget(modules, null, false, { above: true });
      else if (e.clientY > box.bottom) next = freezeTarget(modules, null, true);
      else { const hit = pointRow(rowsNow(), e.clientY); if (hit) next = freezeTarget(modules, hit.row, hit.lower); }
      if (next !== target) { target = next; setFreezeDrag(next); }
    };
    const finish = keep => {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('keydown', key, true);
      setFreezeDrag(undefined);
      if (keep) moveFreeze(target);
    };
    const up = () => finish(true);
    const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(false); } };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('keydown', key, true);
  };
  const freezeKey = event => {
    if (!['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault(); event.stopPropagation();
    moveFreeze(freezeStep(modules, freezeAt, event.key));
  };
  const freezeRowName = freezeRow(modules, freezeShown, new Set(featureModules.map(module => module.name)));
  const freezeBarRow = <div key="freeze-bar" className={`browser-freeze-bar${freezeDrag !== undefined ? ' dragging' : ''}`} role="slider" tabIndex={0} aria-label={t('Freeze bar')} aria-orientation="vertical"
    aria-valuetext={frozen.size ? `${frozen.size} frozen` : 'Nothing frozen'} onPointerDown={startFreezeDrag} onKeyDown={freezeKey}
    title={`Freeze bar: the ${frozen.size} feature${frozen.size === 1 ? '' : 's'} above it keep their last result and are not rebuilt, even when a parameter they read changes; kept on disk with the project, so they stay frozen after a restart. Editing one of them builds it again. Drag the bar (or ↑ ↓ Home End) to move it; drag it above the first feature to unfreeze.`}>
    <Snowflake size={11} aria-hidden="true" /><span>{freezeDrag !== undefined && !frozen.size ? t('Nothing frozen') : t('Frozen above')}</span><button type="button" onClick={() => attempt(() => moduleTools.run(...freezeCommand('unfreeze')))}>{t('Unfreeze')}</button></div>;
  const freezeHere = freezeAt || freezeDrag !== undefined;    // the bar is drawn while there is one, and all through a drag (even above every row)
  const withBar = (name, node, where = 'features') => { const out = rolledRow(name, node, where); return where === 'features' && freezeHere && name === freezeRowName ? <React.Fragment key={`${name}-frozen`}>{out}{freezeBarRow}</React.Fragment> : out; };
  const closedBar = (isOpen, node, names, where = 'features') => (!isOpen && placeOf(where) && names.includes(placeOf(where)) ? <React.Fragment key={node.key}>{node}{barAt(where)}</React.Fragment> : node);
  // one list the bar can be dragged in: the bar at the top or the end of it, the one-time tip under the bar at the end
  const rollList = (where, body) => <div className={`browser-roll-list${where === 'features' ? ' browser-features-list' : ''}`}>{placeOf(where) === '' && barAt(where)}{where === 'features' && freezeHere && (freezeRowName === '' || (freezeDrag !== undefined && freezeRowName === null)) && freezeBarRow}{body}{!assembly && placeOf(where) === null && rollBarIn(where)}{!assembly && placeOf(where) === null && tipWhere === where && rollTip}</div>;
  // the header of a section with rolled-back rows says so (they are greyed below, but a folded section hides them)
  const rolledBadge = where => (rolledIn(where) > 0 ? <em className="browser-rolled-badge" title={t('{value} of {length} not built: the roll-back bar is above them. Roll to end (or End on the bar) builds them.', { value: rolledIn(where), length: (rollSections[where] || []).length })}>{t('Rolled back')}</em> : null);
  const rollItems = module => {
    const at = rollFeatures.findIndex(row => row.name === module.name);
    if (at === -1 || !moduleTools) return [];
    return [...(at < rollFeatures.length - 1 && effectiveMarker(modules, rollMarker) !== module.name ? [{ id: 'rollHere', label: 'Roll back to here' }] : []),
      ...(effectiveMarker(modules, rollMarker) ? [{ id: 'rollEnd', label: 'Roll to end' }] : [])];
  };
  // Features is the part of the tree you work in, so it opens by itself for a model that has some (once per opened model; the other sections stay collapsed,
  // and closing it again is respected).
  const featureCount = moduleTools ? modules.filter(module => !isReference(module)).length : tree.features.length, featuresOpenedFor = useRef('');
  useEffect(() => {
    if (featureCount > 0 && featuresOpenedFor.current !== viewKey) { featuresOpenedFor.current = viewKey; setOpen(current => ({ ...current, features: true })); }
  }, [viewKey, featureCount]);
  const makerOf = body => outputMaker(source, bodyTarget?.(body.key)?.output || body.label);   // the step a result comes from, as the file says it
  // one output of the file with its eye: a body under Bodies, a point, plane or curve under Reference
  const outputRow = body => <div className={`browser-row ${body.visible ? '' : 'browser-muted'}${lockedBodies?.has(body.key) ? ' browser-locked' : ''}`} key={body.key}
      onContextMenu={event => { if (!bodyTarget) return; event.preventDefault(); setMenu(null); setRowMenu(null); setBodyMenu({ x: event.clientX, y: event.clientY, target: { ...bodyTarget(body.key), visible: body.visible, ...(body.solids ? {} : { shape: true, maker: makerOf(body) }) } }); }}
      {...(body.solids || !moduleTools ? {} : { tabIndex: 0, title: `A result of this file${makerOf(body) ? `, made by ${makerOf(body)}` : ''}. Del takes it off the results; the step stays.`,   // a div with a tab stop takes the focus on a click, so Del is for it
        onKeyDown: event => { if (event.target !== event.currentTarget || event.key !== 'Delete') return; event.preventDefault(); event.stopPropagation(); window.dispatchEvent(new CustomEvent('mt-module-act', { detail: { action: 'remove-output', name: bodyTarget?.(body.key)?.output || body.label } })); } })}>
      {colours.model && <span className="browser-swatches" aria-hidden="true">{body.colours.map(colour => <i key={colour} style={{ background: colour }} />)}</span>}
      <span title={body.material ? `${body.label} · ${body.material}` : body.label}>{body.label}</span>{isFavourite(favourites, 'body', body.key) && <Star size={11} className="browser-star" aria-label="favourite" />}<small>{!body.solids ? (makerOf(body) ? t('from {value}', { value: makerOf(body) }) : 'result') : colours.model && body.material ? `${body.material} · ${body.count}` : body.count}</small>
      <button type="button" className="icon-button" title={body.visible ? t('Hide {label}', { label: body.label }) : t('Show {label}', { label: body.label })} aria-label={`${body.visible ? 'Hide' : 'Show'} ${body.label}`} aria-pressed={body.visible}
        onClick={() => onToggleBody(body.key, !body.visible)}>{body.visible ? <Eye size={13} /> : <EyeOff size={13} />}</button>
    </div>;
  const shownShapes = onlyProblems ? [] : filterBodies(tree.shapes.filter(shape => !ownRow.has(shape.label) || constructionOf.has(shape.label)), q);
  const shownBodies = onlyProblems ? [] : filterBodies(tree.bodies, q), shownParameters = onlyProblems ? [] : filterParameters(moduleTools ? moduleTools.parameters : [], q);
  const shownSpools = onlyProblems ? [] : filterSpools(spools, q, matchesQuery), pieceCount = rows => rows.reduce((sum, row) => sum + row.pieces.length, 0);
  const shownCount = pieceCount(shownSpools) + referenceModules.length + featureModules.length + componentRows.length + mateRows.length + shownBodies.length + shownShapes.length + shownParameters.length, totalCount = pieceCount(spools) + modules.length + tree.bodies.length + tree.shapes.length + (moduleTools ? moduleTools.parameters.length : 0);
  const shown = key => filtering || open[key];   // while filtering, every section that has a match is open
  const allBodiesVisible = tree.bodies.length > 0 && tree.bodies.every(body => body.visible);
  const [revealing, setRevealing] = useState(false);
  const loading = Boolean(moduleTools) && !modules.length && /^\s*module\s+[A-Za-z_]/m.test(source || '');      // the file has steps and their list has not come yet (GAP-083)
  const solidClasses = new Set((moduleTools?.catalog || []).filter(row => (row.outputs || []).some(isShownOutput)).map(row => row.class));
  const solidFeatures = modules.filter(row => !row.suppressed && solidClasses.has(row.class));
  const hiddenResult = tree.bodyCount === 0 && solidFeatures.length && !solidFeatures.some(row => row.exposed) ? solidFeatures.at(-1) : null;
  const revealResult = async () => {
    setRevealing(true);
    try { await moduleTools.run('module.edit', { name: hiddenResult.name, expose: true }); }
    catch (failure) { onError?.(failure.message); }
    finally { setRevealing(false); }
  };
  const colourMode = useSetting('layout.browserColours'), coloursOn = colourMode !== 'off';
  // The workspace's tab (workspaceTabs.js), drawn with the Browser's own sections, rows, colours, eye and right-click menus; search filters its rows.
  function wsIcon(name, size = 13) { const Icon = WORKSPACE_ICONS[name] || SCENE_ICONS[name]; return Icon ? <Icon size={size} aria-hidden="true" /> : null; }
  function workspaceBody() {
    if (wsTab.host) return <WorkspaceSlot host={wsTab.host} />;
    const needle = q.toLowerCase();
    const found = section => ({ ...section, rows: needle ? section.rows.filter(row => `${row.label} ${row.detail || ''}`.toLowerCase().includes(needle)) : section.rows,
      sections: (section.sections || []).map(found).filter(inner => !needle || inner.rows.length || inner.sections.length) });
    const sections = found({ rows: [], sections: wsTab.sections || [] }).sections;
    const flipWs = key => setWsClosed(old => { const next = new Set(old); if (next.has(key)) next.delete(key); else next.add(key); return next; });
    // a section's rows, then the sections inside it (a robot: its joints, its poses)
    const drawSection = section => <Section key={section.key} title={section.label} detail={section.detail} count={section.count === false ? undefined : section.count ?? section.rows.length} open={Boolean(needle) || !wsClosed.has(section.key)}
        onToggle={() => flipWs(section.key)} icon={wsIcon(section.icon)} tone={colours.sections && section.tone ? KIND_COLOURS[section.tone] : undefined}>
        {section.rows.map(row => <div key={row.key} role="button" tabIndex={0} title={row.title || undefined} aria-current={row.active ? 'true' : undefined}
            className={`browser-row browser-action browser-ws-row${row.active ? ' browser-selected' : ''}${row.eye && !row.eye.shown ? ' browser-muted' : ''}`}
            onClick={() => { if (row.ids) onSelectIds?.(row.ids); row.onPick?.(); }} onKeyDown={event => { if (event.target !== event.currentTarget) return; if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.currentTarget.click(); } else if (row.menu && (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10'))) { event.preventDefault(); const box = event.currentTarget.getBoundingClientRect(); setMenu(null); setBodyMenu(null); setRowMenu({ x: box.left + 20, y: box.bottom, items: row.menu }); } }}
            onContextMenu={row.menu ? event => { event.preventDefault(); setMenu(null); setBodyMenu(null); setRowMenu({ x: event.clientX, y: event.clientY, items: row.menu }); } : undefined}>
          {row.icon && <span className="browser-tone" style={colours.kinds && row.tone ? { color: KIND_COLOURS[row.tone] } : undefined}>{wsIcon(row.icon)}</span>}
          <span>{row.label}</span>
          {row.detail && <small className={row.mark ? `browser-ws-${row.mark}` : undefined}>{row.detail}</small>}
          {row.eye && <button type="button" className="icon-button" aria-pressed={row.eye.shown} title={row.eye.shown ? t('Hide {label}', { label: row.label }) : t('Show {label}', { label: row.label })}
            aria-label={row.eye.shown ? t('Hide {label}', { label: row.label }) : t('Show {label}', { label: row.label })} onClick={event => { event.stopPropagation(); row.eye.toggle(); }}>{row.eye.shown ? <Eye size={13} /> : <EyeOff size={13} />}</button>}
        </div>)}
        {!section.rows.length && section.empty && <div className="browser-row browser-muted browser-ws-empty"><span>{section.empty}</span></div>}
        {section.sections.map(drawSection)}
      </Section>;
    return <div className="browser-body browser-workspace-body">
      <div className="browser-row browser-model">{wsIcon(wsTab.icon || 'Bot')}<span title={wsTab.name}>{wsTab.name || wsTab.label}</span>{wsTab.chip && <em className="browser-kind-chip">{wsTab.chip}</em>}</div>
      {wsTab.status && <div className="browser-row browser-muted browser-ws-status" role="status"><span>{wsTab.status}</span></div>}
      {needle && !sections.length && <div className="browser-row browser-muted" role="status"><span>{t('Nothing matches')}</span></div>}
      {sections.map(drawSection)}
    </div>;
  }
  // An assembly's notes have a section of their own, under the roll-back bar (2026-12-24); in a part they stay with the rest of its knowledge
  const isNote = object => object.kind === 'note' || object.kind === 'noteset', notesApart = Boolean(assembly) && Boolean(knowledge);
  const knowledgeShown = notesApart ? { ...knowledge, objects: knowledge.objects.filter(object => !isNote(object)) } : knowledge;
  const noteData = notesApart ? { ...knowledge, objects: knowledge.objects.filter(isNote), inherited: [], error: '' } : null;
  const knowledgeProps = { focus: knowledgeFocus, path: viewKey, source, selection: picked.size ? [...picked] : selected ? [selected] : [], onHover: names => treeHover(names),
    onSelect: name => choose(name, {}), run: (command, params) => moduleTools.run(command, params), onError,
    facePick: moduleTools?.pickWords && moduleTools.moduleOfObject ? { moduleOfObject: moduleTools.moduleOfObject, words: moduleTools.pickWords, edgeWords: moduleTools.pickEdgeWords, cornerWords: moduleTools.pickCornerWords,
      solidOf: owner => referenceFor(owner, 'Solid', suggestionsFor(moduleTools.modules, moduleTools.catalog, moduleTools.parameters)) } : null };
  return <aside ref={treeRef} className={`browser-tree${width.size < 280 ? ' browser-narrow' : ''}${free ? ' browser-free' : ''}${!free && side === 'right' ? ' browser-right' : ''}`} data-free={free ? '1' : undefined} aria-label={t('Browser')} onKeyDown={treeKeys} style={{ '--browser-width': `${width.size}px`, '--part-words': `${partWords}ch`, ...(free && spot ? { left: spot.x, top: spot.y } : null) }}>
    {!collapsed && <PanelHandle panel={width} direction={1} label={t('Resize the Browser')} className="browser-handle" />}
    <div className="browser-titlebar" onPointerDown={startDrag} onDoubleClick={() => { if (free) { setSpot(null); try { localStorage.removeItem('mt-browser-spot'); } catch { /* not remembered */ } } }}>
      <button type="button" className={`browser-pin-dot${free ? '' : ' on'}`} aria-pressed={!free} aria-label={free ? t('Pin the Browser') : t('Free the Browser')} title={free ? t('Free: drag the title bar to move it (double-click it to put it back). Click to pin it at the top left.') : t('Pinned at the top left. Click to make it movable.')} onClick={togglePin} />
      <button type="button" className="browser-title" aria-expanded={!collapsed} onClick={event => { if (dragMoved.current) { dragMoved.current = false; event.preventDefault(); return; } toggleBrowser(); }}>
        <strong>{t('Browser')}</strong><small>{bodiesLabel(tree.bodyCount)}</small>{collapsed ? <ChevronRight size={13} /> : <ChevronDown size={13} />}
      </button>
      <button type="button" className="icon-button browser-panel-more" aria-haspopup="menu" aria-expanded={Boolean(panelMenu)} title={t('Panel: dock left or right, float, collapse')} aria-label={t('Browser panel options')} onPointerDown={event => event.stopPropagation()} onClick={event => { const rect = event.currentTarget.getBoundingClientRect(); setPanelMenu(current => current ? null : { x: rect.left, y: rect.bottom + 2 }); }}>…</button>
    </div>
    {!collapsed && wsTab && <div className="browser-tabs" role="tablist" aria-label={t('Browser view')}
      onKeyDown={event => { const to = { ArrowLeft: wsViews[0], Home: wsViews[0], ArrowRight: wsViews[1], End: wsViews[1] }[event.key]; if (!to) return; event.preventDefault(); pickTab(to); event.currentTarget.querySelectorAll('[role=tab]')[wsViews.indexOf(to)]?.focus(); }}>
      {wsViews.map(view => { const on = showWorkspace === (view === 'workspace'); return <button key={view} type="button" role="tab" aria-selected={on} tabIndex={on ? 0 : -1} className={on ? 'on' : ''} onClick={() => pickTab(view)}>
        {view === 'workspace' ? <>{wsIcon(wsTab.icon || 'Bot', 13)}{wsTab.label}</> : <>{isAssembly ? <Puzzle size={13} /> : <Box size={13} />}{isAssembly ? t('Assembly') : t('Part')}</>}</button>; })}
    </div>}
    {!collapsed && !(showWorkspace && wsTab.host) && <div className="browser-toolbar" role="toolbar" aria-label={t('Browser tools')}>
      <button type="button" className="browser-tool" title={t('Search the tree')} aria-label={t('Search the tree')} aria-pressed={searchOpen} onClick={() => { setSearchOpen(value => !value); if (searchOpen) setQuery(''); }}><Search size={14} /></button>
      <button type="button" className="browser-tool" title={allBodiesVisible ? t('Hide all bodies') : t('Show all bodies')} aria-label={allBodiesVisible ? t('Hide all bodies') : t('Show all bodies')} disabled={!tree.bodies.length}
        onClick={() => toggleAllBodies(tree.bodies).changes.forEach(key => onToggleBody(key, !allBodiesVisible))}>{allBodiesVisible ? <Eye size={14} /> : <EyeOff size={14} />}</button>
      <button type="button" className="browser-tool" title={onlyProblems ? t('Show everything') : t('Show only what has a problem')} aria-label={t('Problems only')} aria-pressed={onlyProblems} disabled={!moduleTools} onClick={() => setOnlyProblems(value => !value)}>
        <AlertTriangle size={14} />{allProblems.size > 0 && <b>{allProblems.size}</b>}</button>
      <button type="button" className="browser-tool" title={grouped ? t('Show every hole and fastener on its own row') : t('Fold alike holes and fasteners into one row')} aria-label={t('Group alike features')} aria-pressed={grouped} disabled={!moduleTools} onClick={toggleGrouping}><Layers size={14} /></button>
      <button type="button" className="browser-tool" title={coloursOn ? t('Turn the colour marks off') : t('Turn the colour marks on')} aria-label={t('Browser colours')} aria-pressed={coloursOn} onClick={() => updateSetting('layout.browserColours', coloursOn ? 'off' : 'combined')}><Palette size={14} /></button>
      <button type="button" className="browser-tool browser-fold" title={(showWorkspace ? wsAnyOpen : anyOpen) ? t('Collapse all sections') : t('Expand all sections')} aria-label={(showWorkspace ? wsAnyOpen : anyOpen) ? t('Collapse all sections') : t('Expand all sections')} onClick={foldAll}>
        {(showWorkspace ? wsAnyOpen : anyOpen) ? <ChevronsDownUp size={14} /> : <ChevronsUpDown size={14} />}</button>
    </div>}
    {!collapsed && searchOpen && <div className="browser-search"><Search size={12} aria-hidden="true" />
      <input type="search" autoFocus aria-label={t('Search the Browser')} placeholder={t('Name, class, material or tag:word')} value={query} spellCheck={false} onChange={event => setQuery(event.target.value)}
        onKeyDown={event => { if (event.key === 'Escape') { event.stopPropagation(); if (query) setQuery(''); else setSearchOpen(false); } }} /></div>}
    {!collapsed && find && <div className="browser-find" role="search"><Search size={12} aria-hidden="true" />
      <input autoFocus aria-label={find.mode === 'goto' ? t('Go to a feature') : t('Find in the tree')} placeholder={find.mode === 'goto' ? t('Go to feature by name') : t('Find: Enter next, Shift+Enter previous')} value={find.text} spellCheck={false}
        onChange={event => typeFind(find.mode, event.target.value)} onKeyDown={submitFind} />
      {find.mode === 'find' && <small role="status">{findStatus(findMatchList, found, find.text)}</small>}
      <button type="button" className="icon-button" title={find.mode === 'goto' ? t('Switch to Find') : t('Switch to Go To')} aria-label={find.mode === 'goto' ? t('Switch to Find') : t('Switch to Go To')} onClick={() => typeFind(find.mode === 'goto' ? 'find' : 'goto', find.text)}>{find.mode === 'goto' ? t('Find') : t('Go to')}</button>
      <button type="button" className="icon-button" title={t('Close Find')} aria-label={t('Close Find')} onClick={() => setFind(null)}><X size={12} /></button></div>}
    {!collapsed && filtering && <div className="browser-filter-note" role="status">{onlyProblems ? problemSummary(shownCount) : filterSummary(shownCount, totalCount)}</div>}
    {!collapsed && showWorkspace && workspaceBody()}
    {!collapsed && !showWorkspace && <div className="browser-body">
      <div className="browser-row browser-model">{isAssembly ? <Puzzle size={13} /> : <Box size={13} />}<span title={name}>{name || t('Model')}</span>
        {moduleTools && kind.shown && <em className={`browser-kind-chip${kind.kind === 'Assembly' ? ' assembly' : ''}`} title={kind.loose ? t('Bodies that nothing connects yet: not an assembly') : kind.declared ? t('Declared in the file: role {declared}', { declared: kind.declared }) : t('Read from the modules: joints, mates, ground and components make an assembly')}>{kind.label}</em>}</div>
      {moduleTools && !filtering && kind.nudge && dismissedNote !== 'nudge' && <div className="browser-kind-note" role="status">
        <span>{kind.turns ? t(kind.turns === 1 ? '{bodyCount} bodies, turned by one parameter. Is this an assembly?' : '{bodyCount} bodies, turned by {turns} parameters. Is this an assembly?', { bodyCount: tree.bodyCount, turns: kind.turns }) : t('{bodyCount} bodies and no joints. Is this an assembly?', { bodyCount: tree.bodyCount })}</span>
        <button type="button" className="browser-link-button" title={t('Writes role Assembly into the file. The model does not change.')} onClick={() => setDocument({ role: 'Assembly' })}>{t('Make it an assembly')}</button>
        <button type="button" className="browser-link-button" onClick={() => dismissNote('nudge')}>{t('Not now')}</button></div>}
      {moduleTools && missingNote(warnings) && <div className="browser-stage-note" role="alert" title={missingNote(warnings)}><span>{t('A part file is missing.')}</span><button type="button" className="browser-link-button" onClick={() => startPartWork({ mode: 'missing' })}>{t('Find it…')}</button></div>}
      {moduleTools && !filtering && unmated && <div className="browser-stage-note" role="status" title={unmated.names.join(', ')}>
        <span>{unmated.text}</span><button type="button" className="browser-link-button" onClick={() => window.dispatchEvent(new CustomEvent(unmated.fix.event, { detail: unmated.fix.detail }))}>{unmated.fix.label}</button>
        {unmated.names.length > 0 && <button type="button" className="browser-link-button" title={t('Looks for the mates that hold the parts where they stand. You tick the ones to keep.')} onClick={() => startPartWork({ mode: 'mates' })}>{t('Find mates…')}</button>}</div>}
      {moduleTools && !filtering && problemCount > 0 && <div className="browser-problems-row" role="status" title={problemTitle}>
        <AlertTriangle size={13} aria-hidden="true" /><span>{problemCount} {problemCount === 1 ? 'problem' : 'problems'}</span>
        <button type="button" className="browser-link-button" onClick={goToFirstProblem}>{t('Go to')}</button>
        {problemNames.length > 1 && <button type="button" className="browser-link-button" onClick={() => setOnlyProblems(true)}>{t('Show all')}</button>}</div>}
      {relation && <div className="browser-relation" role="status"><span>{relation.kind === 'feeds' ? `${relation.names.size} ${relation.names.size === 1 ? 'feature depends' : 'features depend'} on ${relation.name}` : `${relation.name} is built from ${relation.names.size} ${relation.names.size === 1 ? 'feature' : 'features'}`}</span>
        <button type="button" className="icon-button" title={t('Clear (Esc)')} aria-label={t('Clear the dependents view')} onClick={() => setRelation(null)}><XCircle size={13} /></button></div>}
      {filtering && shownCount === 0 && !onlyProblems && <div className="browser-row browser-muted" role="status"><span>{t('Nothing matches')}</span></div>}
      {moduleTools && !filtering && favouriteList.length > 0 && <Section title={t('Favorites')} onMenu={sectionMenuFor('favourites')} tone={tone('favourites')} count={favouriteList.length} open={open.favourites} onToggle={() => flip('favourites')} icon={<Star size={13} />}>
        {favouriteList.map(row => <div className="browser-row browser-action browser-favourite" key={`${row.kind}:${row.name}`} data-favourite={row.name} role="button" tabIndex={0} title={row.kind === 'module' ? t('{name}: click to select it in the tree', { name: row.name }) : t('{label}: click to show it in Bodies', { label: row.label })}
          onClick={() => row.kind === 'module' ? jump(row.name) : setOpen(current => ({ ...current, bodies: true }))} onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.click(); }}
          onContextMenu={openRowMenu([favouriteItem(favourites, row.kind, row.name)].map(item => ({ ...item, do: 'unstar', arg: row })))}>
          <Star size={12} className="browser-star" aria-hidden="true" /><span>{row.label}</span><small>{row.kind === 'module' ? classWords(row.class) : 'body'}</small>
          <button type="button" className="icon-button" title={t('Remove {label} from Favorites', { label: row.label })} aria-label={t('Remove {label} from Favorites', { label: row.label })} onClick={event => { event.stopPropagation(); unstar(row); }}><X size={12} /></button></div>)}
      </Section>}
      {moduleTools && !filtering && <div className="browser-group-head">{t('About the design')}</div>}
      {moduleTools && !filtering && <Section title={t('Document Settings')} onMenu={sectionMenuFor('doc')} tone={tone('doc')} open={open.doc} onToggle={() => flip('doc')} icon={<Settings size={13} />}>
        <SettingSelect label={t('Units')} aria="Display units" set={!!fileDocument.units} shown={fileDocument.units || settingsUnits} value={fileDocument.units || ''} title={fileDocument.units ? t('Saved in this file') : t('Not set in this file: the Preferences value is used')}
          onChange={value => setDocument({ units: value || null })}>
          <option value="">{fileDocument.units ? t('Default') : t('Default ({settingsUnits})', { settingsUnits: settingsUnits })}</option>{UNIT_CHOICES.map(unit => <option key={unit} value={unit}>{unit}</option>)}</SettingSelect>
        <SettingSelect label={t('Decimals')} aria="Length decimals" set={Number.isInteger(fileDocument.precision)} shown={Number.isInteger(fileDocument.precision) ? String(fileDocument.precision) : String(settingsDecimals)} value={Number.isInteger(fileDocument.precision) ? String(fileDocument.precision) : ''}
          title={Number.isInteger(fileDocument.precision) ? t('Saved in this file') : t('Not set in this file: the Preferences value is used')} onChange={value => setDocument({ precision: value === '' ? null : Number(value) })}>
          <option value="">{Number.isInteger(fileDocument.precision) ? t('Default') : t('Default ({settingsDecimals})', { settingsDecimals: settingsDecimals })}</option>{PRECISION_CHOICES.map(count => <option key={count} value={count}>{count}</option>)}</SettingSelect>
        {[['angle_units', 'Angles', ANGLE_CHOICES, 'Default (deg)', 'deg'], ['mass_units', 'Mass', MASS_CHOICES, 'Default (kg)', 'kg'],
          ['material', 'Material', (fileDocument.materials || []).map(name => [name, name]), 'None', 'None', 'What a body without its own material is made of: its colour in 3D, and its mass in Review'],
          ['general_tolerance', 'General tolerance', GENERAL_TOLERANCE_CHOICES, 'Not set', 'Not set', 'For sizes without a tolerance of their own: new drawings and stack-ups use it'],
          ['drawing_standard', 'Drawing standard', DRAWING_STANDARD_CHOICES, 'Not set', 'ISO', 'The rules a new drawing of this model follows. ASME: sizes read from the bottom, third angle'],
          ['projection', 'Projection', PROJECTION_CHOICES, 'Not set', 'Not set', 'How views are laid out on a drawing of this model']].map(([key, label, choices, empty, fallback, help]) =>
          <SettingSelect key={key} label={label} aria={label} set={!!fileDocument[key]} shown={(choices.find(([value]) => value === fileDocument[key]) || [0, fileDocument[key] || fallback])[1]} value={fileDocument[key] || ''}
            title={help || (fileDocument[key] ? t('Saved in this file') : t('Not set in this file'))} onChange={value => setDocument({ [key]: value || null })}>
            <option value="">{empty}</option>{choices.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</SettingSelect>)}
        <div className="browser-subhead">{t('Sheet metal')}</div>
        {[['sheet_thickness', 'Thickness'], ['bend_radius', 'Bend radius'], ['k_factor', 'K-factor']].map(([key, label]) =>
          <label key={key} className={`browser-row browser-setting${fileDocument[key] ? ' is-set' : ''}`} title={key === 'k_factor' ? t('Sheet metal rule: where the neutral axis sits in a bend, from 0 (inside) to 1 (outside); 0.44 is typical. New sheet metal features start with it.') : t('Sheet metal rule: new sheet metal features start with it. A length such as 2 mm; empty removes it.')}>
            <span>{label}</span>
            <input aria-label={t('Sheet metal {value}', { value: label.toLowerCase() })} key={fileDocument[key] || ''} defaultValue={fileDocument[key] || ''} placeholder={t('not set')} spellCheck={false}
              onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); }}
              onBlur={event => { const text = event.target.value.trim(); if (text !== (fileDocument[key] || '')) setDocument({ [key]: text || null }); }} /></label>)}
        <button type="button" className="browser-row browser-action" onClick={() => setPropsOpen(true)}><FileText size={13} /><span>{t('Design Properties…')}</span></button>
      </Section>}
      {!filtering && moduleTools && knowledge && <Section title={t('Knowledge')} count={knowledgeShown.objects.length} open={open.knowledge} onToggle={() => flip('knowledge')} icon={<Bookmark size={13} />}>
        <KnowledgeRows data={knowledgeShown} {...knowledgeProps} />
      </Section>}
      {moduleTools && !filtering && <Section title={t('Attachments')} onMenu={sectionMenuFor('binder')} tone={tone('binder')} count={binder.length} open={open.binder} onToggle={() => flip('binder')} icon={<Paperclip size={13} />}>
        <AttachmentRows binder={binder} setBinder={setBinder} onMoveNotes={() => attempt(() => moduleTools.run('knowledge.from_binder', {}))} onCopy={text => runRowMenu({ do: 'copyText', arg: text })} />
      </Section>}
      {moduleTools && !filtering && <div className="browser-group-head">{t('Values and views')}</div>}
      {(!filtering || shownParameters.length > 0) && <Section title={t('Parameters')} onMenu={sectionMenuFor('parameters')} tone={tone('parameters')} count={moduleTools ? (filtering ? shownParameters.length : moduleTools.parameters.length) : tree.parameters.length} open={shown('parameters')} onToggle={() => flip('parameters')} icon={<FunctionSquare size={13} />}>
        {moduleTools && <button type="button" className="browser-row browser-action" onClick={() => { setParamsTab('parameters'); setParamsOpen(true); }}><span>{t('Manage, sweep, configurations…')}</span></button>}
        {moduleTools ? shownParameters.map(parameter => <div className="browser-row" key={parameter.name} onContextMenu={openRowMenu(parameterMenu(parameter))} title={`${parameter.name} · used by ${parameter.users.join(', ') || 'nothing'}`}><span>{parameter.name}</span><small>{parameter.default}</small></div>)
          : tree.parameters.length ? tree.parameters.map(parameter => <div className="browser-row" key={parameter.name}><span>{parameter.name}</span><small>{parameter.type}</small></div>)
          : <div className="browser-row browser-muted"><span>{t('None')}</span></div>}
      </Section>}
      {moduleTools && !filtering && <Section title={t('Configurations')} count={configurations.length} open={open.configs} onToggle={() => flip('configs')} icon={<Columns3 size={13} />}>
        {configurations.map(config => <div className="browser-row browser-attach" key={config.name} title={`${config.name}: ${Object.keys(config.values || {}).length} values${Object.keys(config.features || {}).length ? `, ${Object.keys(config.features).length} features` : ''}. Apply sets them in one step (Ctrl+Z undoes it).`}>
          <span className="browser-attach-text">{config.name}</span>
          <button type="button" className="browser-link-button browser-apply" onClick={() => attempt(() => moduleTools.run('configuration.apply', { name: config.name }))}>{t('Apply')}</button></div>)}
        <button type="button" className="browser-row browser-action" onClick={() => { setParamsTab('configurations'); setParamsOpen(true); }}><span>{configurations.length ? t('Manage configurations…') : t('Save a set of values…')}</span></button>
      </Section>}
      {!filtering && <Section title={t('Named Views')} onMenu={sectionMenuFor('views')} tone={tone('views')} count={tree.views.presets.length + saved.length} open={open.views} onToggle={() => flip('views')} icon={<Camera size={13} />}>
        {tree.views.presets.map(view => { const Icon = VIEW_ICONS[view.id]; return <button type="button" className="browser-row browser-action" key={view.id} onClick={() => onView(view.id)} onContextMenu={openRowMenu(viewMenu(view))}>{colours.kinds && Icon && <Icon size={13} className="browser-kind" style={{ color: VIEW_COLOURS[view.id] }} aria-hidden="true" />}<span>{view.label}</span></button>; })}
        {saved.map(view => <div className="browser-row browser-action browser-saved-view" key={view.name} onContextMenu={openRowMenu(viewMenu(view, { saved: true }))}>
          <button type="button" className="browser-view-go" title={[view.inFile ? 'Saved in this file' : 'Saved in this browser only; save it again to keep it in the file', displayWords(view.display)].filter(Boolean).join(' · ')} onClick={() => onSavedView(view)}><Bookmark size={13} /><span>{view.name}</span><small>{view.inFile ? 'file' : 'browser'}</small></button>
          <button type="button" className="icon-button" title={t('Rename view {name}', { name: view.name })} aria-label={t('Rename view {name}', { name: view.name })} onClick={() => setAsk({ title: `Rename view ${view.name}`, value: view.name, confirmLabel: 'Rename',
            onSubmit: next => { setAsk(null); renameView(viewKey, view.name, next); } })}><PencilLine size={13} /></button>
          <button type="button" className="icon-button" title={t('Delete view {name}', { name: view.name })} aria-label={t('Delete view {name}', { name: view.name })} onClick={() => deleteView(viewKey, view.name)}><Trash2 size={13} /></button></div>)}
        {(fileDocument.explodedViews || []).map(view => <button type="button" className="browser-row browser-action" key={`exploded ${view.name}`} title={`Show ${view.name}: ${view.steps.length} step${view.steps.length === 1 ? '' : 's'}`} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'manage:exploded', target: { view: view.name } } }))}><Maximize2 size={12} /><span>{view.name}</span><small>exploded</small></button>)}
        <button type="button" className="browser-row browser-action" onClick={() => setViewAsk(true)}><span>{t('Save current view…')}</span></button>
      </Section>}
      {moduleTools && !filtering && <div className="browser-group-head">{t('Geometry')}</div>}
      {moduleTools && !filtering && <SettingSelect label={<span className="browser-material-label"><Palette size={13} aria-hidden="true" />{t('Material')}</span>} aria="Model material" set={!!fileDocument.material}
        shown={fileDocument.material || 'None'} value={fileDocument.material || ''} title={t('What a body without its own material is made of: its colour in 3D and its mass in Review. Saved in this file.')}
        onChange={value => setDocument({ material: value || null })}><option value="">{t('None')}</option>{(fileDocument.materials || []).map(material => <option key={material} value={material}>{material}</option>)}</SettingSelect>}
      {!filtering && <Section title={t('Origin')} onMenu={sectionMenuFor('origin')} tone={tone('origin')} count={originRows.filter(row => row.on).length} open={open.origin} onToggle={() => flip('origin')} icon={<Crosshair size={13} />}>
        {originRows.map(row => <div className={`browser-row browser-origin-row ${row.on ? '' : 'browser-muted'}`} key={row.id} data-origin={row.label} onContextMenu={openRowMenu(originMenu(row))}>
          {colours.kinds && <span className={`browser-origin-mark ${row.kind}`} aria-hidden="true" style={{ '--mark': row.kind === 'axis' ? AXIS_COLOURS[row.label] : row.kind === 'plane' ? PLANE_COLOURS[row.label] : undefined }} />}
          {row.kind === 'plane' ? <><button type="button" className={`browser-origin-name ${pickedPlane === row.label ? 'browser-origin-picked' : ''}`} aria-pressed={pickedPlane === row.label} title={t('Select {title}. Double-click to look at it.', { title: row.title })} onClick={() => originFits(row) ? pickOrigin(row) : selectPlane(pickedPlane === row.label ? null : row.label)} onDoubleClick={() => lookAtPlane(row.label)}>{row.label}</button>
          <button type="button" className="browser-origin-sketch" title={t('Sketch on {title}', { title: row.title })} onClick={() => sketchOn(row.label)}>sketch</button></> : originFits(row) ? <button type="button" className="browser-origin-name browser-origin-want" title={t('Use {title} in the field', { title: row.title })} onClick={() => pickOrigin(row)}>{row.label}</button> : <span title={row.title}>{row.label}</span>}
          <button type="button" className="icon-button" title={row.on ? t('Hide {title}', { title: row.title }) : t('Show {title}', { title: row.title })} aria-label={`${row.on ? 'Hide' : 'Show'} ${row.title}`} aria-pressed={row.on} onClick={() => toggleOrigin(row)}>{row.on ? <Eye size={13} /> : <EyeOff size={13} />}</button>
        </div>)}
      </Section>}
      {(!filtering || referenceModules.length + shownShapes.length > 0) && <Section title={t('Reference')} onMenu={sectionMenuFor('reference')} tone={tone('reference')} count={moduleTools ? referenceModules.length : undefined} open={shown('reference')} onToggle={() => flip('reference')} icon={<Layers size={13} />}>
        {moduleTools ? (referenceModules.length ? renderItems(groupModules(referenceModules, { enabled: grouped })) : shownShapes.length ? null : <div className="browser-row browser-muted"><span>{t('No points or planes of your own yet')}</span></div>)
          : <div className="browser-row browser-muted"><span>{t('No model open')}</span></div>}
        {shownShapes.map(outputRow)}
      </Section>}
      {hiddenResult && <div className="browser-empty-result" role="status"><p>{t('No solid feature is shown in 3D.')}</p><button type="button" className="button" disabled={revealing} onClick={revealResult}>{revealing ? t('Showing…') : t('Show {name}', { name: hiddenResult.name })}</button></div>}
      {(!filtering || shownBodies.length > 0) && <Section title={t('Bodies')} onMenu={sectionMenuFor('bodies')} tone={tone('bodies')} count={filtering ? shownBodies.length : tree.bodyCount} open={shown('bodies')} onToggle={() => flip('bodies')} icon={<Box size={13} />}>
        {tree.bodies.length ? shownBodies.map(outputRow) : <div className="browser-row browser-muted"><span>{t('No bodies yet')}</span></div>}
      </Section>}
      {shownSpools.length > 0 && <Section title={t('Spools')} tone={tone('bodies')} count={shownSpools.length} open={shown('spools')} onToggle={() => flip('spools')} icon={<Network size={13} />}
        tip={t('The pieces of pipe welded together in the workshop. The numbers follow the model: a new flange joint makes a new spool.')}><SpoolRows spools={shownSpools} onSelect={onSelectIds} unfolded={filtering} /></Section>}
      {assembly && !filtering && assembly.partsList.length > 0 && <Section title={t('Parts list')} tone={tone('features')} count={assembly.partsList.reduce((sum, row) => sum + row.count, 0)} open={shown('partsList')} onToggle={() => flip('partsList')} icon={<ListOrdered size={13} />}>
        {assembly.partsList.map(row => <div className="browser-row browser-part-row" key={`${row.class} ${row.part} ${row.number || ''}`} title={`${row.number ? `${row.number}, ` : ''}${row.part}: ${row.count} in this assembly${row.more ? ', and the copies a pattern puts in holes or at points (the bill of materials counts them)' : ''}`}><span>{row.part}</span><small>×{row.count}{row.more ? '+' : ''}</small></div>)}
      </Section>}
      {/* the build steps, and in an assembly the one bar that rolls them back, always under the three lists */}
      <div className="browser-build">
        {assembly && (!filtering || componentRows.length > 0) && <Section title={t('Components')} tip={open.components && componentRows.length > 0 ? RING_LEGEND : null} onMenu={sectionMenuFor('components')} badge={rolledBadge('components')} tone={tone('features')} count={componentRows.length} open={shown('components')} onToggle={() => flip('components')} icon={<Puzzle size={13} />}>
          {componentRows.length ? rollList('components', renderItems(layoutFeatures(componentRows.map(row => row.module), folders, { grouped: false }), componentRow, 'components')) : <div className="browser-row browser-muted"><span>{noComponentsText(assembly, loading)}</span></div>}
        </Section>}
        {assembly && (!filtering || mateRows.length > 0) && <Section title={t('Mates')} onMenu={sectionMenuFor('mates')} badge={rolledBadge('mates')} tone={tone('features')} count={mateRows.length} open={shown('mates')} onToggle={() => flip('mates')} icon={<Link2 size={13} />}>
          {mateRows.length ? rollList('mates', renderItems(layoutFeatures(mateRows.map(row => row.module), folders, { grouped: false }), mateRow, 'mates')) : <div className="browser-row browser-muted"><span>{loading ? t('Loading…') : t('No mates yet')}</span></div>}
        </Section>}
        {(!filtering || featureModules.length > 0) && <Section title={t('Features')} badge={rolledBadge('features')} onMenu={sectionMenuFor('features')} tone={tone('features')} count={moduleTools ? featureModules.length : tree.features.length} open={shown('features')} onToggle={() => flip('features')} icon={<History size={13} />}>
          {moduleTools ? (featureModules.length ? rollList('features', renderItems(layoutFeatures(featureModules, folders, { grouped }))) : <div className="browser-row browser-muted"><span>{loading ? t('Loading…') : !modules.length ? t('No steps yet') : assembly ? t('None') : t('Only points and planes so far')}</span></div>)
            : tree.features.map(feature => <button type="button" className={`browser-row browser-action ${feature.state === 'pending' ? 'browser-muted' : ''}`} key={feature.key}
              title={t('Roll the preview back to this step')} onClick={() => onFeature(feature.index + 1)}><span>{feature.label}</span><small>{feature.count}</small></button>)}
        </Section>}
        {assembly && showBar && <>{rollBarIn('assembly')}{rollTip}</>}
      </div>
      {assembly && noteData && !filtering && <Section title={t('Notes')} onMenu={sectionMenuFor('notes')} tone={tone('doc')} count={noteData.objects.length} open={open.notes} onToggle={() => flip('notes')} icon={<StickyNote size={13} />}
        tip={t('What is written about this assembly. Notes are not build steps, so the roll-back bar leaves them alone.')}>
        <KnowledgeRows data={noteData} adds="note" {...knowledgeProps} />
      </Section>}
    </div>}
    {knowledgeCard && knowledge && <KnowledgeCard element={knowledgeCard.element} anchor={knowledgeCard.rect} data={knowledge} run={(command, params) => moduleTools.run(command, params)} onError={onError}
      onClose={() => setKnowledgeCard(null)} onShowGroup={() => showKnowledge(knowledgeCard.ids)}
      onOpenPart={file => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: file } }))} />}
    {menu && createPortal(<><div className="scene-context-shield" onPointerDown={() => setMenu(null)} onContextMenu={event => { event.preventDefault(); setMenu(null); }} />
      <div ref={fitMenu} className="scene-context-menu" role="menu" aria-label={t('{name} actions', { name: menu.module.name })} style={{ left: Math.max(4, Math.min(menu.x, window.innerWidth - 200)), top: Math.max(4, Math.min(menu.y, window.innerHeight - 170)) }}>
        <div className="menu-sub"><button role="menuitem" aria-expanded={askIn !== null} className={askIn !== null ? 'open' : ''} onClick={() => setAskIn(askIn === null ? '' : null)}>{(() => { const Icon = MODULE_MENU_ICONS.ask; return Icon ? <Icon size={14} /> : null; })()}{t('Ask about this')}<ChevronUp size={13} style={{ marginLeft: 'auto' }} /></button>
          {askIn !== null && <AskFlyout name={menu.module.name} onClose={() => setAskIn(null)} onAsk={question => askAbout(menu.module, question)} />}</div>
        {menu.module.class === 'Geometry.Assembly.Component' && <button role="menuitem" onClick={() => { moduleTools.setActiveComponent(menu.module.name); setMenu(null); }}>{t('Activate component')}</button>}
        {assembly?.components.some(row => row.module.name === menu.module.name) && <button role="menuitem" title={t('Edit this part with the others faded; picks on them give its inputs')} onClick={() => { startEditInContext(menu.module.name); setMenu(null); }}>{t('Edit in context')}</button>}
        {assembly?.components.some(row => row.module.name === menu.module.name) && <button role="menuitem" aria-checked={lightweight.includes(menu.module.name)} title={lightweight.includes(menu.module.name) ? t('Build it again with the model (it is shown as last built while graphics only)') : t('Keep its last build: it is not built again while other parts are edited or driven')}
          onClick={() => { const name = menu.module.name; setMenu(null); moduleTools.run('component.lightweight', { name, lightweight: !lightweight.includes(name) }).catch(fail); }}>{lightweight.includes(menu.module.name) ? t('Resolve (build again)') : t('Graphics only (lightweight)')}</button>}
        {[...(openablePart(menu.module) ? [{ id: 'openPart', label: t('Open in new tab') }] : []), ...(partFile(menu.module) ? [{ id: 'usedIn', label: 'Used in…' }] : []), ...(convertTarget(menu.module) ? [{ id: 'convertPart', label: 'Convert to editable MT' }] : []), ...moduleMenu(menu.module), ...(!menu.module.suppressed && /HoleAtPoints$/.test(menu.module.class) ? [{ id: 'merge', label: 'Merge identical hole modules into one' }] : []), ...(menu.module.suppressed ? [] : [{ id: 'extract', label: picked.size > 1 && picked.has(menu.module.name) ? `Create MT class from ${picked.size} modules…` : 'Create MT class…' }]), ...rollItems(menu.module), ...(moduleTools ? freezeItems(menu.module, freezeAt) : []), ...stageItems(menu.module, rollPath), ...tabSlotItems(menu.module, modules, partFile)].map(item => <React.Fragment key={item.id}>{item.danger && <hr className="menu-rule" />}<button role="menuitem" className={item.danger ? 'danger' : ''} onClick={() => act(item.id, menu.module)}>{(() => { const Icon = MODULE_MENU_ICONS[item.id]; return Icon ? <Icon size={14} /> : null; })()}{item.label}</button></React.Fragment>)}
      </div>
      {!menu.module.suppressed && moduleTools && <div ref={fitMenu} className="scene-context-menu browser-menu-extra" role="menu" style={{ left: Math.max(4, Math.min(menu.x + 214, window.innerWidth - 200)), top: Math.max(4, Math.min(menu.y, window.innerHeight - 220)) }}>
      <SceneMenu items={[...(menu.module.class === 'Geometry.Assembly.Component' || assembly?.components.some(row => row.module.name === menu.module.name) ? componentRowItems(menu.module, { bodyId: componentBody(menu.module)?.id, fixedParts: moduleTools?.document?.fixed, marks: moduleTools?.document, names: componentRows.map(row => row.module.name).filter(name => picked.has(name)) }) : []),
        ...(partMenu ? partWorkItems(menu.module.name, partMenu) : []),
        ...mateFrameItems(menu.module),   // AS-010: a mate's pick saved as a frame (JointOrigin) on the part
        ...(/JointPosition$/.test(menu.module.class || '') ? [{ id: 'revert', label: 'Revert to this position', icon: 'History', run: { type: 'command', command: 'position.revert', params: { name: menu.module.name } } }, { rule: true }] : []),
        ...(/ContactSet$/.test(menu.module.class || '') ? [{ id: 'contact-on', label: 'Enable contact set', icon: 'Eye', run: { type: 'command', command: 'contact.enable', params: { name: menu.module.name, enabled: true } } },
          { id: 'contact-off', label: 'Disable contact set', icon: 'EyeOff', run: { type: 'command', command: 'contact.enable', params: { name: menu.module.name, enabled: false } } }, { rule: true }] : []),
        ...(/^Geometry\.Sketches\.Sketch(3D)?$/.test(menu.module.class || '') ? [...sketchRowItems(menu.module, menu.module.class === 'Geometry.Sketches.Sketch' ? moduleTools.modules.filter(row => row.class === 'Geometry.Sketches.Sketch' && row.name !== menu.module.name).map(row => row.name) : [],
          displayOf(menu.module.name, moduleTools.modules, sketchChoices(viewKey).get(menu.module.name), moduleTools.source), menu.module.class === 'Geometry.Sketches.Sketch' ? sketchPlaneChoices(moduleTools.modules, menu.module) : [], Boolean(assembly)), ...lockItems(readMark(menu.module, moduleTools.modules, broughtFrom(inPlaceOf(moduleTools.path))))(menu.module.name), { rule: true }] : []),
        ...shareItems(menu.module, moduleTools.source),
        ...(isReference(menu.module) ? [] : featureLinkItems(menu.module, { names: picked.size > 1 && picked.has(menu.module.name) ? modules.map(row => row.name).filter(row => picked.has(row) && !isReference(modules.find(each => each.name === row))) : [menu.module.name], inFolder: folderOf(folders, menu.module.name),
          feeds: relatedTo(menu.module.name, 'feeds', modules).length, reads: relatedTo(menu.module.name, 'reads', modules).length })),
        favouriteItem(favourites, 'module', menu.module.name), ...tagItems(menu.module.name, fileTags), { rule: true },
        { id: 'copy', label: 'Copy', icon: 'Layers2', key: 'Ctrl+C', run: { type: 'module', action: 'copy', name: menu.module.name } },
        { id: 'paste', label: 'Paste after', icon: 'Layers2', key: 'Ctrl+V', disabled: !moduleClipboard.value, run: { type: 'module', action: 'paste', name: menu.module.name } },
        ...(/^Geometry\.Sketches\.Sketch(3D)?$/.test(menu.module.class || '') ? [] : [{ id: 'timeline', label: 'Find in Timeline', icon: 'History', run: { type: 'module', action: 'timeline', name: menu.module.name } }])]}
        onRun={item => runRowItem(item, item.id === 'isolate' ? componentBody(menu.module) : null)} /></div>}</>, document.body)}
    {bodyMenu && createPortal(<><div className="scene-context-shield" onPointerDown={() => setBodyMenu(null)} onContextMenu={event => { event.preventDefault(); setBodyMenu(null); }} />
      <div ref={fitMenu} className="scene-context-menu" role="menu" aria-label={t('{label} actions', { label: bodyMenu.target.label })} style={{ left: Math.max(4, Math.min(bodyMenu.x, window.innerWidth - 230)), top: Math.max(4, Math.min(bodyMenu.y, window.innerHeight - 520)) }}>
        <SceneMenu items={[favouriteItem(favourites, 'body', bodyMenu.target.key), { rule: true }, ...(bodyMenu.target.shape ? shapeRowMenu(bodyMenu.target) : bodyRowMenu(bodyMenu.target, { canPaste: Boolean(moduleClipboard.value), locked: lockedBodies?.has(bodyMenu.target.key), detail: meshDetailFor(viewKey)[bodyMenu.target.output || bodyMenu.target.label] }))]} onRun={item => runRowItem(item, bodyMenu.target)} /></div></>, document.body)}
    {rowMenu && createPortal(<><div className="scene-context-shield" onPointerDown={() => setRowMenu(null)} onContextMenu={event => { event.preventDefault(); setRowMenu(null); }} />
      <div ref={fitMenu} className="scene-context-menu" role="menu" aria-label={t('Browser actions')} style={{ left: Math.max(4, Math.min(rowMenu.x, window.innerWidth - 230)), top: Math.max(4, rowMenu.y) }}>
        <SceneMenu items={rowMenu.items} onRun={runRowMenu} /></div></>, document.body)}
    {panelMenu && createPortal(<><div className="scene-context-shield" onPointerDown={() => setPanelMenu(null)} />
      <div ref={fitMenu} className="scene-context-menu" role="menu" aria-label={t('Browser panel')} style={{ left: Math.max(4, Math.min(panelMenu.x, window.innerWidth - 220)), top: panelMenu.y }}>
        <button role="menuitem" onClick={() => { setPanelMenu(null); if (collapsed) toggleBrowser(); treeRef.current?.querySelector('input[type=search], .browser-title')?.focus(); }}>{t('Focus panel')}</button>
        <button role="menuitem" aria-checked={!free && side === 'left'} onClick={() => dock('left')}>{t('Dock left')}{!free && side === 'left' ? ' ✓' : ''}</button>
        <button role="menuitem" aria-checked={!free && side === 'right'} onClick={() => dock('right')}>{t('Dock right')}{!free && side === 'right' ? ' ✓' : ''}</button>
        <button role="menuitem" aria-checked={free} onClick={() => dock('float')}>{t('Floating')}{free ? ' ✓' : ''}</button>
        <hr className="menu-rule" />
        <button role="menuitem" aria-checked={itemNumbers.on} title={t('The number of each part in the parts list, the cut list and the balloons')} onClick={() => { setPanelMenu(null); itemNumbers.toggle(); }}>{t('Item numbers')}{itemNumbers.on ? ' ✓' : ''}</button>
        <button role="menuitem" onClick={() => { setPanelMenu(null); toggleBrowser(); }}>{collapsed ? t('Open panel') : t('Close panel')}</button></div></>, document.body)}
    {moveNote && createPortal(<div className="browser-move-note" role="alert" style={{ left: Math.max(8, Math.min(moveNote.x, window.innerWidth - 330)), top: Math.max(8, Math.min(moveNote.y + 14, window.innerHeight - 90)) }} onClick={() => setMoveNote(null)}>{moveNote.text}</div>, document.body)}
    {galleryOpen && moduleTools && (() => { const table = tableSource(moduleTools.document, readConfigurations(viewKey), readRules(viewKey)); return createPortal(<VariantGallery key={JSON.stringify(galleryOpen.start || {})} parameters={moduleTools.parameters} configs={table.rows} configsInFile={Boolean(table.inFile)} rules={table.rules} initial={galleryOpen.start} tools={moduleTools} onError={fail} onClose={() => setGalleryOpen(null)} />, document.body); })()}
    {paramsOpen && moduleTools && createPortal(<ParametersDialog path={viewKey} initialTab={paramsTab} parameters={moduleTools.parameters} tools={moduleTools} onClose={() => setParamsOpen(false)} />, document.body)}
    {ask && createPortal(<AskDialog {...ask} onCancel={() => setAsk(null)} />, document.body)}
    {propsOpen && moduleTools && createPortal(<DesignPropertiesDialog properties={fileDocument.properties} onClose={() => setPropsOpen(false)}
      onApply={values => moduleTools.run('document.properties.set', { values })} />, document.body)}
    {viewAsk && createPortal(<AskDialog title={t('Save view')} message={t('Keeps the camera, the section, and what is hidden, faded and coloured now. Saved in this model\'s file.')} value="" confirmLabel={t('Save')}
      onCancel={() => setViewAsk(false)} onSubmit={viewName => { setViewAsk(false); window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:save', name: viewName } })); }} />, document.body)}
    {editing && panelTools && createPortal(<div style={{ display: moduleTools ? 'contents' : 'none' }}><ModuleForm key={`${editing.name}:${editing.class}`} module={editing} onKind={radiusToggleFor(editing.class) ? (cls, values) => setEditing(switchedEdit(editing, cls, values)) : undefined} describe={panelTools.describe} moduleOfObject={panelTools.moduleOfObject} suggestWords={panelTools.pickWords} suggestions={suggestionsFor(panelTools.modules.filter(row => row.name !== editing.name), panelTools.catalog, panelTools.parameters)} onCancel={() => setEditing(null)}
      currentSource={panelTools.currentSource} sourcePath={panelTools.path} onRevert={panelTools.revert}
      onCommand={(command, params, options) => panelTools.run(command, params, options)}
      onPreview={(bindings, name, options, preview) => panelTools.preview('module.edit', { name: editing.name, bindings, ...editClassParam(editing), framePicks: viewKey || '', ...(options?.expose === undefined ? {} : { expose: options.expose }) }, preview)}
      onSubmit={async (bindings, name, options, preview, keep) => { const edited = await panelTools.run('module.edit', { name: editing.name, bindings, ...editClassParam(editing), framePicks: viewKey || '', ...(options?.expose === undefined ? {} : { expose: options.expose }) }, preview); tellNearClash({ path: panelTools.path, source: edited?.source ?? panelTools.currentSource?.(), module: editing.name, cls: editing.class }); if (!keep) setEditing(null); }} /></div>, document.body)}
  </aside>;
}

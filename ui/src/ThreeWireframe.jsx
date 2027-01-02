import SelectionBar from './SelectionBar.jsx';
import { wordOf } from './mtWords.js';
import { escCloses } from './dialogEscape.js';
import { boundsOf, describeSelection, withExactGap } from './selectionMeasure.js';
import useExactGap from './useExactGap.js';
import { lengthMetres } from './moduleCommands.js';
import { handleExpression } from './handleExpression.js';
import { typedSize } from './typedSizes.js';
import { placeScreenHandle } from './handlePlacement.js';
import { controlsCode, effectiveMap, gestureOf, plainLeftBoxes } from './mouseMapping.js';
import { faceTriangleRange, edgeChain, broadFaceNormal } from './pickHighlight.js';
import { lassoSelects } from './lassoSelection.js';
import { rectOf, pointSelected, chainSelected, triangleSetSelected, boxKinds } from './boxPick.js';
import { AXIS_NEAR_RIM_PX, EDGE_NEAR_FACE_PX, featurePanelOpen, nearestSegmentOnScreen } from './featurePicking.js';
import EntityTools, { readEntityMode } from './EntityTools.jsx';
import { faceFacts, faceTopology, tangentFaces, faceOutline, loopSegments, edgeLoop, edgeFacts, entityCursor, pickOptions } from './entityPick.js';
import { facePoints, nearestSnap, originPlaces } from './mateSnaps.js';
import { normalToSide } from './planeFrames.js';
import { tangentEdgeChain, groupEdges, kernelEdgeChain, kernelEdgeCount } from './entityChains.js';
import { stackEntries, showSelectOther } from './selectOther.js';
import { hitThrough } from './pickThrough.js';
import { createPreviewTint } from './previewTintScene.js';
import { keepCamera, keptCamera } from './cameraMemory.js';
import { attachPanelClear, freeSpan, viewCovers } from './viewFreeArea.js';
import EmptyAssembly from './emptyScene.jsx';
import { emptyFile } from './emptyFile.js';
import './viewBars.css';
import { modelKind } from './modelKind.js';
import { t } from './i18n/index.js';
import { forget as forgetPreview } from './previewDifference.js';
import React, { memo, useEffect, useMemo, useRef, useState } from 'react';
import { useSteadyProps } from './keptCallbacks.js';
import ModelLoading from './loading/ModelLoading.jsx';
import HiddenEdgesIcon from './HiddenEdgesIcon.jsx';
import { createPortal, flushSync } from 'react-dom';
import { createRoot } from 'react-dom/client';
import { ValueBox } from './ValueBox.jsx';
import { useActive, useSlots } from './Slots.jsx';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { attachPartTriad } from './partTriad.js';   // AS-017 part triad hook
import { attachDofTriad } from './dofTriad.js';   // AS-013 DOF triad hook
import { partAmong, startPartWork } from './partWork.js';
import { subAssemblyParts } from './assemblyPartsPort.js';
import { isNeighbour, neighboursOf, useInPlace, withNeighbours } from './inPlace.js';   // the other parts behind one edited in its assembly
import { attachAltDragMate } from './altDragMate.js';   // AS-012 Alt-drag mate hook
import { attachContextFade } from './contextFade.js';   // AS-025 edit in context hook
// The ambient occlusion passes are fetched the first time Preferences > Graphics > Ambient occlusion is on, not with the first page.
let aoPasses = null, aoPassesLoading = null;
const loadAoPasses = () => aoPassesLoading ||= Promise.all([
  import('three/examples/jsm/postprocessing/EffectComposer.js'), import('three/examples/jsm/postprocessing/RenderPass.js'),
  import('three/examples/jsm/postprocessing/GTAOPass.js'), import('three/examples/jsm/postprocessing/OutputPass.js'),
]).then(([a, b, c, d]) => { aoPasses = { EffectComposer: a.EffectComposer, RenderPass: b.RenderPass, GTAOPass: c.GTAOPass, OutputPass: d.OutputPass }; return aoPasses; });
import { partOfBody } from './partOfOutput.js';
import { notePick } from './help/recorder.js';
import { convertStepPart, convertible, onePartImport } from './convertPart.js';
import AskFlyout from './AskFlyout.jsx';
import { SeparatorVertical, ChevronUp, Wand2, FileSymlink, MessageCircleQuestion, Eye, EyeOff, Ghost, Axis3d, Bookmark, Box, Camera, Check, ChevronDown, Code2, Contrast, Cuboid, Frame, Orbit, FolderPlus, Grid3x3, Home, Maximize, Move3d, Paintbrush, PanelBottom, PanelLeft, PanelRight, PanelTop, Ruler, SlidersHorizontal, RefreshCw, RotateCcw, Square, SquareDashed, Sun, Trash2, X, ZoomIn, ZoomOut } from 'lucide-react';
import InfoTip from './InfoTip.jsx';

// The visual styles the bottom bar offers; the same choices as Preferences, Graphics.
// The Views menu's icons: the side panels mark the side you look from.
const VIEW_ICONS = { front: Square, back: SquareDashed, left: PanelLeft, right: PanelRight, top: PanelTop, bottom: PanelBottom, iso: Cuboid };
const VISUAL_STYLES = [['shaded-edges', 'Shaded with edges', Box], ['shaded', 'Shaded', Cuboid], ['wireframe', 'Wireframe', Frame], ['hidden-line', 'Hidden line', SquareDashed], ['shaded-hidden', 'Hidden edges', HiddenEdgesIcon], ['zebra', 'Zebra', SeparatorVertical]];   // the icons are the ones the ribbon's Style panel uses
import { api } from './model.js';
import { geometrySelection, reconcileGeneratedSelection } from './geometrySelection.js';
import { highlightedGeometryIds, nextGeometrySelection } from './geometryMultiSelection.js';
import TypedConfiguration from './TypedConfiguration.jsx';
import { sourceItemSummary } from './collectionShape.js';
import { WELD_COLOUR, isWeld, styleWeld } from './weldView.js';
import { reconcileMeshes,sameSegments,updatePositions,scenePoint,boundingPoints } from './sceneGeometry.js';
import { pictureCorners,syncPictures } from './decals.js';
import { askColour, displayNow, registerDisplay, showDisplay, tinted } from './displayStates.js';
import { UNCUT_FROM_START, isUncut, uncutName, withUncut } from './uncutParts.js';
import { SECTION_OFF, createSectionView, flipToFace, sectionForView, sectionFromView } from './sectionView.js';
import SectionPanel from './SectionPanel.jsx';
import './sketch/sketch.css';
import { modulesOfMesh } from './mtBuildStatus.js';
import { spoolsOf } from './spools.js';
import { datumModules,previewOutputGroups,filterPreviewOutputs,sourcePreviewPayload,acceptedSourcePreview,lastBuiltPreview,evaluateUnlessEdited } from './previewOutputs.js';
import { groupsHolding,hideBodies,hideOthers,ghostOthers,effectiveGhost,reminderText } from './bodyVisibility.js';
import { timelineSteps, mergeHiddenOutputs, clampTimelinePosition } from './modelTimeline.js';
import { sourceSnippet } from './sourceSelection.js';
import MtCode from './MtCode.jsx';
import HistoryTimeline from './HistoryTimeline.jsx';
import SceneMenu, { fitMenu } from './SceneMenu.jsx';
import BuildProgress from './BuildProgress.jsx';
import { setMeshDetail } from './meshDetail.js';
import { CONSTRUCTION_KINDS, KIND_IDS, constructionItems, displayOf, shownPictures, withConstruction } from './constructionGeometry.js';
import { pickAllowed } from './selectFilters.js';
import { builtPlanes } from './sketchProfiles.js';
import { Shapes } from 'lucide-react';
import { bodyModules, facePlanar, idsOfModules, pickBarItems, sceneMenu, solidOf } from './sceneContext.js';
import { insertedSelection } from './assemblyInsert.js';
import { emptySceneStats, sceneIsEmpty } from './sceneStats.js';
import { loopCentre } from './loopCentres.js';
import BrowserTree from './BrowserTree.jsx';
import { currentPreview } from './optimize/optimizeSession.js';
import { sketchStatesOf } from './browserColours.js';
import FeatureValues from './FeatureValues.jsx';
import { formatArea, formatLength, formatVolume, fractionLength, lengthShown, lengthValue } from './format.js';
import { notYetTold } from './workspaceMessages.js';
import KernelError from './KernelError.jsx';   // plain-word kernel errors in the 3D message strip (Round 3 PF-012)
import FlyoutTree from './FlyoutTree.jsx';   // the flyout feature tree while a panel covers the Browser (Round 3 PF-030)
import { solidsSize, getModelExtent } from './modelScale.js';
import { axisFaceStops, snapAxisDistance } from './featureGuide.js';
import { rulerPath, snapFaceDistance } from './faceDrag.js';
import { faceAtStop } from './dragRules.js';   // the face a drag ended on (DM-111)
import { attachFeaturePills } from './FeaturePills.jsx';   // Instant3D pills (audit PF-014)
import { rayOnPlane, spacePlane } from './regionPick.js';   // Selected contours clicked on the sketch plane (audit PF-022); a point in space (TG-254)
import { attachViewDimensions } from './viewDimensions.js';   // dimension lines over the view (audit PF-026)
import { attachPickOverlay } from './pickOverlay.js';   // ports, harness nodes and a route to click (tool guide batch D)
import { pickablesOf, PICKABLES } from './routePicks.js';
import { nearestTriangle } from './faceMarks.js';   // faces a failed shell names, lit (audit PF-027)
import { spaced } from './ribbonMenu.js';

const UNIT_METRES = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
// What built a result and how finely it is drawn: kept out of the way, for checking a build rather than for everyday reading.
const KernelDetails = ({ rows }) => (rows.some(Boolean) ? <details className="kernel-details"><summary>Kernel details</summary>{rows.filter(Boolean).map(row => <small key={row}>{row}</small>)}</details> : null);
import GraphicsProblem, { startsAgain } from './graphicsStart.jsx';
import { LOST } from './graphicsProblem.js';
import { sceneColors } from './theme.js';
import { getValues, updateSetting } from './settings.js';
import { resolveLighting, presetSettings } from './lighting.js';
import { useSetting, useSettings } from './useSettings.js';
import Ribbon from './Ribbon.jsx';
import { sourceLinkIndex } from './sourceLinks.js';
import { VIEW_PRESETS, deleteView, onViewsChanged, presetPose, readViews, saveView } from './namedViews.js';
import { GIZMO_DIAGONALS, GIZMO_ENDS, GIZMO_RINGS, gizmoEnds, gizmoRing, isFarEnd } from './viewGizmo.js';
import ViewAngles from './ViewAngles.jsx';
import { anglesOf, atIsometric, positionFor, LENS, lensDistance, standBack } from './viewAngles.js';
import { CELL_PX, cellLabel, frameCornerMarks, frameGridLines, frameHalfTarget, gridForView, groundReach, lengthLabel, niceStepIn, roundedLength, softGridLines } from './gridExtent.js';
import { useDisplayUnits } from './documentSettings.js';
import { createOriginRig } from './originRig.js';
import { attachAnalysisOverlays, zebraMaterial } from './analysisOverlays.js';
import { attachSubDCage } from './subdCageLayer.js';   // SubD > Edit cage: the cage drawn and dragged (surfacing gap 10)   // P5 analysis overlay hook
import { attachMarkSampler } from './markSampler.js';
import { attachAgentMirror } from './agentMirror.js';   // the live window mirror (docs/harness/23)
import { useFeatureReplay, useShownMarker } from './featureReplay.js';   // SC159 feature replay hook
import { attachRenderStudio } from './renderStudio.js';   // SC216 render mode hook
import { attachSketchOverlay } from './sketchOverlay.js';   // CM052 sketches drawn in 3D hook
import { sightLine } from './sightLine.js';   // what a part hides is not snapped to
import { attachSketch3D } from './sketch3d/sketch3dView.js';   // SC289 3D sketch editor hook
import { attachSketchInView } from './sketch/sketchInViewScene.js';   // SK-019 the part shaded behind a sketch, and orbit
import { curveSamples } from './guideHandles.js';   // F-h: the kernel's own guide curve
import ViewerPanels from './ViewerPanels.jsx';   // SC216 / SC289 / CM052 panels over the 3D view
import { attachMotionViewport } from './motionViewport.js';   // P4 motion viewport hook
import { attachRoboticsViewport } from './robotics/roboticsViewport.js';   // Robotics: the scene, targets, reach cloud, floor map and safety ring drawn over the model
import { attachFaceMakers } from './faceMakerScene.js';   // which step made each face: tree rows light their faces, Colour by feature
import { ROUND_WALLS } from './instant3d.js';
import { faceIndexOf, setFaceMakerSource, makersOf, makerOfFace } from './faceMakers.js';
import { lastStep, partStepOf, publishStep } from './selectedStep.js';   // a pick here is the selected step, which the code view in Split marks
import { shapeEdgesGeometry } from './shapeEdges.js';   // the lines between faces, never inside one
import { askedAbout } from './partOfOutput.js';   // what "Ask about this" names
import FaceMakerTag, { FeatureLegend } from './FaceMakerTag.jsx';
import { ARC_SNAP_DEGREES, arcDegrees, snapDegrees } from './arcHandle.js';   // tool guide TG-109: Place's rotate handle
const SteadyBrowserTree = memo(BrowserTree);   // drawn again only when its props change (useSteadyProps in ThreeWireframe)

// The outputs hidden in each model for this session: the 3D view is torn down when the user switches to Code and back.
const NOTICE_TOP_MIN=164;   // the updating note never rises above the view cube and the view button under it (they end ~150px down)
const NOTHING_TOLD = [];
const HIDDEN_OUTPUTS=new Map();
const TINTED_OUTPUTS=new Map();  // colours given in this view only, {body key: '#hex'} per model (AS-146)
const GHOST_OUTPUTS=new Map();   // bodies faded by hand, remembered per model like the hidden ones
function coordinateValue(value) {
  if (Array.isArray(value) && value.length >= 3) {
    return [Number(value[0]) || 0, Number(value[1]) || 0, Number(value[2]) || 0];
  }
  if (value && typeof value === 'object') {
    return [Number(value.x ?? value.X ?? 0) || 0, Number(value.y ?? value.Y ?? 0) || 0, Number(value.z ?? value.Z ?? 0) || 0];
  }
  return null;
}
function collectPoints(geometry) {
  const points = new Map();
  (geometry?.geometry_objects || []).forEach(item => {
    if (item.type !== 'Point') return;
    const coordinates = coordinateValue(item.coordinates);
    if (coordinates) points.set(item.id, {
      id: item.id,
      label: item.label || item.id,
      coordinates
    });
  });
  (geometry?.wireframe?.points || []).forEach(item => {
    const coordinates = coordinateValue(item.coordinates);
    if (coordinates) points.set(item.id, {
      id: item.id,
      label: item.label || item.id,
      coordinates
    });
  });
  return points;
}
function lineRelations(geometry) {
  const endpoints = new Map();
  (geometry?.geometry_relations || []).forEach(relation => {
    if (!['StartPoint', 'EndPoint'].includes(relation.predicate)) return;
    const current = endpoints.get(relation.subject_id) || {};
    endpoints.set(relation.subject_id, {
      ...current,
      [relation.predicate === 'StartPoint' ? 'start' : 'end']: relation.object_id
    });
  });
  return endpoints;
}
function geometrySegments(geometry) {
  const points = collectPoints(geometry);
  const segments = [];
  (geometry?.wireframe?.edges || []).forEach(edge => {
    if (!points.has(edge.source) || !points.has(edge.target)) return;
    segments.push({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      from: points.get(edge.source).coordinates,
      to: points.get(edge.target).coordinates,
      basis: 'Geometry wireframe'
    });
  });
  (geometry?.wireframe?.curves || []).forEach(curve => {
    (curve.points || []).slice(1).forEach((to, index) => {
      const from = curve.points[index];
      if (!coordinateValue(from) || !coordinateValue(to)) return;
      segments.push({
        id: curve.id,
        source: curve.source || curve.id,
        target: curve.target || curve.id,
        from: coordinateValue(from),
        to: coordinateValue(to),
        basis: 'Curve preview'
      });
    });
  });
  if (segments.length) return {
    points,
    segments,
    meshes: geometry?.wireframe?.meshes || []
  };
  const endpoints = lineRelations(geometry);
  (geometry?.geometry_objects || []).forEach(item => {
    if (item.type !== 'Line') return;
    const pair = endpoints.get(item.id);
    if (!pair || !points.has(pair.start) || !points.has(pair.end)) return;
    segments.push({
      id: item.id,
      source: pair.start,
      target: pair.end,
      from: points.get(pair.start).coordinates,
      to: points.get(pair.end).coordinates,
      basis: 'Geometry relations'
    });
  });
  return {
    points,
    segments,
    meshes: geometry?.wireframe?.meshes || []
  };
}
function toThreePoint([x, y, z]) {
  return new THREE.Vector3(x, z, -y);
}
function boundsForSegments(segments) {
  const box = new THREE.Box3();
  segments.forEach(segment => {
    box.expandByPoint(toThreePoint(segment.from));
    box.expandByPoint(toThreePoint(segment.to));
  });
  if (box.isEmpty()) box.expandByPoint(new THREE.Vector3(0, 0, 0));
  return box;
}
const PLAN_COLORS = { keep: 0x2878aa, add: 0x138e85, change: 0xb87920, remove: 0xc44363, verify: 0x2878aa };
const ThreeScene = startsAgain(Scene3D);
function Scene3D({
  onRetry,
  renderData,
  selectionInfo = {},
  selectedObjectId,
  selectedObjectIds = [],
  reviewSelectedObjectIds = [],
  treeHoverIds = [],
  treeFocusIds = [],
  constructionDisplay = null,
  planFocus,
  onObjectSelect,
  onContextMenu,
  sketchable = false,
  partOf = null,      // the part of an assembly a body is, by name, for a double-click on it (inPlace.js)
  stepModules = null,      // the file's modules: whose round walls can be dragged (DM-108)
  onThumbnail,
  viewKey = '',
  uncut = UNCUT_FROM_START,
  active = true
}) {
  const [constructionOpen, setConstructionOpen] = useState(false);   // the view toolbar's construction geometry menu
  const [viewsOpen, setViewsOpen] = useState(false), [styleOpen, setStyleOpen] = useState(false), [optionsOpen, setOptionsOpen] = useState(false), [savedViews, setSavedViews] = useState(() => readViews(viewKey)), [viewName, setViewName] = useState('');
  // The view toolbar's menus close on a click anywhere outside the toolbar (the 3D view, a panel, the ribbon) or on Escape, as menus do
  const toolbarMenuOpen = constructionOpen || viewsOpen || styleOpen || optionsOpen;
  useEffect(() => {
    if (!toolbarMenuOpen) return undefined;
    const closeAll = () => { setConstructionOpen(false); setViewsOpen(false); setStyleOpen(false); setOptionsOpen(false); };
    const onPointer = event => { if (!event.target?.closest?.('.three-bottom-toolbar')) closeAll(); };
    const onKey = event => { if (event.key === 'Escape') closeAll(); };
    document.addEventListener('pointerdown', onPointer, true);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('pointerdown', onPointer, true); document.removeEventListener('keydown', onKey); };
  }, [toolbarMenuOpen]);
  useEffect(() => onViewsChanged(() => setSavedViews(readViews(viewKey))), [viewKey]);   // a view saved in or deleted from the file arrives with the next draft
  const containerRef = useRef(null);
  const weldsShown = useSetting('graphics.welds');
  const notesShown = [useSetting('graphics.holeNotes'), useSetting('graphics.toleranceNotes'), useSetting('graphics.finishNotes')];      // DM-149
  const sizesShown = useSetting('graphics.dimensions');      // DM-103
  const aoOn = useSetting('graphics.ao'), axesOn = useSetting('graphics.axes'), orbitPerspective = useSetting('nav.orbitPerspective'), preset = useSetting('graphics.preset'), gizmoOn = useSetting('graphics.gizmo'), freedomOn = useSetting('graphics.freedom'), gizmoRef = useRef(null), gridOn = useSetting('graphics.grid'), projection = useSetting('graphics.projection'), shadowOn = useSetting('graphics.groundShadow'), fpsOn = useSetting('graphics.fps'), visualStyle = useSetting('graphics.visualStyle'), featureColours = useSetting('graphics.featureColours'), fadeOthers = useSetting('design.ghostOthers') === 'faded';
  const [fps, setFps] = useState(0), [anglesOpen, setAnglesOpen] = useState(false);   // the spin and tilt control that opens from the small view button
  const [orbitPivot, setOrbitPivot] = useState(null);
  const lastStats = useRef(null);
  useEffect(() => { if (active && lastStats.current) window.dispatchEvent(new CustomEvent('mt-scene-stats', { detail: lastStats.current })); }, [active]);
  useEffect(() => {
    const listen = event => setFps(event.detail.fps);
    window.addEventListener('mt-scene-fps', listen);
    return () => window.removeEventListener('mt-scene-fps', listen);
  }, []);
  const [error, setError] = useState('');
  const [hover, setHover] = useState(null);
  const tooltipRef = useRef(null), tooltipAt = useRef({ x: 0, y: 0 });   // the hover tooltip follows the pointer through its style, not a render per move (SPD-033)
  const current = useRef({}),
    repaint = useRef(null),
    view = useRef(null),
    updateScene = useRef(null), fit = useRef(null), pose = useRef(null), sectionControl = useRef(null), wakeRef = useRef(null);
  useEffect(() => { wakeRef.current?.(); });   // any change that re-renders this view may have changed what it draws
  const [sectionState, setSectionState] = useState(SECTION_OFF);
  const coloursByPart = useRef(null);   // whether Colour by feature colours by part here (an assembly)
  const mirrorRef = useRef(null);   // the live window mirror: follow what an agent looks at (agentMirror.js)
  const [follow, setFollow] = useState(() => { try { return localStorage.getItem('mt.followAgent') === '1'; } catch { return false; } });
  const [mirror, setMirror] = useState({ following: false });
  const [chatFollow, setChatFollow] = useState(false);   // the Chat's own looks (view_look, view_move) show here for that answer, Follow agent or not
  useEffect(() => { const on = event => setChatFollow(Boolean(event.detail?.on)); window.addEventListener('mt-chat-follow', on); return () => window.removeEventListener('mt-chat-follow', on); }, []);
  useEffect(() => { try { localStorage.setItem('mt.followAgent', follow ? '1' : '0'); } catch { /* private mode */ } }, [follow]);
  useEffect(() => { mirrorRef.current?.setFollow(follow || chatFollow); }, [follow, chatFollow]);
  useEffect(() => { mirrorRef.current?.selectionChanged(); }, [selectedObjectIds]);
  current.current = {
    selectionInfo,
    selectedObjectId,
    selectedObjectIds,
    reviewSelectedObjectIds,
    treeHoverIds,
    treeFocusIds,
    planFocus,
    onObjectSelect,
    onContextMenu,
    sketchable,
    onThumbnail,
    partOf,
    stepModules,
    active,
    viewKey,
    uncut,
    follow
  };
  useEffect(() => {
    repaint.current?.();
  }, [selectedObjectIds, reviewSelectedObjectIds, selectionInfo, planFocus, treeHoverIds, treeFocusIds]);
  const displayUnit = useRef('mm'), display = useDisplayUnits();   // the grid counts in the document's units (Document Settings > Units)
  displayUnit.current = display.units;
  const displayDecimals = useRef(2); displayDecimals.current = display.decimals;
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-display-units')); }, [display.units]);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    container.innerHTML = '';
    setError('');
    setHover(null);
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: getValues()['graphics.antialias'] === 'on',
        alpha: true,
        stencil: true      // the section view fills its cut using the stencil buffer
      });
    } catch (exc) {
      setError(exc.message || 'WebGL is unavailable.');
      return undefined;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2) * Number(getValues()['graphics.supersampling']));
    renderer.setClearColor(sceneColors(undefined, getValues()['appearance.viewport']).background, 1);
    container.appendChild(renderer.domElement);
    const onLost = () => setError(LOST), onRestored = () => setError('');      // the card was taken away while the view was up; three.js draws on when the browser gives it back
    renderer.domElement.addEventListener('webglcontextlost', onLost); renderer.domElement.addEventListener('webglcontextrestored', onRestored);
    const rendererName = (() => { try { const gl = renderer.getContext(), info = gl.getExtension('WEBGL_debug_renderer_info'); return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); } catch { return ''; } })();
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(sceneColors(undefined, getValues()['appearance.viewport']).background);
    const viewBackground = scene.background;   // the view's own colour: Render swaps scene.background for a room, white or nothing while it is open (LGT-009)
    const startValues = getValues();
    const perspective = new THREE.PerspectiveCamera(startValues['graphics.fov'], 1, 0.01, 10000);
    const orthographic = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 10000);
    let camera = startValues['graphics.projection'] === 'orthographic' ? orthographic : perspective;
    let orthoHalf = 1;   // half the view height of the orthographic camera at zoom 1
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.dampingFactor = 0.08;
    // Render on demand: the loop draws while something is happening (input, camera motion, a scene update, a viewport event, a
    // re-render) and for a moment after, then idles instead of redrawing the same picture 60 times a second.
    let awakeUntil = performance.now() + 2000;
    const wake = () => { awakeUntil = Math.max(awakeUntil, performance.now() + 1000); };
    wakeRef.current = wake;
    const wakeEvents = ['pointerdown', 'pointermove', 'pointerup', 'pointerleave', 'wheel', 'dblclick', 'contextmenu'];
    wakeEvents.forEach(name => container.addEventListener(name, wake, { capture: true, passive: true }));
    const wakeWindowEvents = ['keydown', 'keyup', 'mt-body-pose', 'mt-direction-arrow', 'mt-display-units', 'mt-flight-view', 'mt-origin-select', 'mt-origin-want',
      'mt-pick-count', 'mt-pick-face', 'mt-pick-points', 'mt-plane-choosing', 'mt-refresh-model', 'mt-settings-change', 'mt-theme-change', 'mt-view-command'];
    wakeWindowEvents.forEach(name => window.addEventListener(name, wake, true));
    const applyAspect = () => {
      const aspect = Math.max(container.clientWidth, 1) / Math.max(container.clientHeight, 1);
      perspective.aspect = aspect; perspective.updateProjectionMatrix();
      orthographic.left = -orthoHalf * aspect; orthographic.right = orthoHalf * aspect; orthographic.top = orthoHalf; orthographic.bottom = -orthoHalf; orthographic.updateProjectionMatrix();
    };
    const viewHeight = () => camera.isOrthographicCamera ? (camera.top - camera.bottom) / camera.zoom
      : 2 * camera.position.distanceTo(controls.target) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const fitOrtho = () => { orthoHalf = Math.max(camera.position.distanceTo(controls.target), 0.01) * Math.tan(THREE.MathUtils.degToRad(perspective.fov / 2)); camera.zoom = 1; applyAspect(); camera.updateProjectionMatrix(); };
    const configureControls = () => {   // Navigation preferences: mouse mapping, zoom behaviour, damping
      const v = getValues(), M = THREE.MOUSE;
      const maps = { default: { LEFT: M.ROTATE, MIDDLE: M.DOLLY, RIGHT: M.PAN }, fusion: { LEFT: -1, MIDDLE: M.PAN, RIGHT: M.ROTATE }, blender: { LEFT: -1, MIDDLE: M.ROTATE, RIGHT: -1 }, touchpad: { LEFT: M.ROTATE, MIDDLE: M.PAN, RIGHT: M.PAN } };
      controls.mouseButtons = maps[v['nav.mapping']] || maps.default;
      controls.enableDamping = v['nav.smooth'];
      controls.zoomToCursor = v['nav.zoomToCursor'];
      controls.zoomSpeed = (v['nav.reverseZoom'] ? -1 : 1) * v['nav.wheelSpeed'];
    };
    configureControls();
    // Each mouse press asks the mapping (a preset of another CAD program, with the person's own gestures on top) what this button and key do, and
    // hands the controls the code that makes them do it (mouseMapping.js). It runs before the controls' own handler on the same element.
    const mapGesture = event => {
      const gesture = gestureOf(event);
      if (!gesture) return;
      const v = getValues(), code = controlsCode(effectiveMap(v['nav.mapping'], v['nav.gestures'])[gesture], event);
      controls.mouseButtons = { LEFT: code, MIDDLE: code, RIGHT: code };
    };
    renderer.domElement.addEventListener('pointerdown', mapGesture, true);
    const wheelPad = event => {   // touchpad mapping: two-finger scroll pans, pinch (Ctrl+wheel) zooms
      const v = getValues();
      if (v['nav.mapping'] !== 'touchpad') return;
      event.preventDefault();
      event.stopImmediatePropagation();   // This preset handles the wheel here. Leave drag zoom available in OrbitControls.
      if (event.ctrlKey) {
        const factor = Math.exp(event.deltaY * 0.01 * v['nav.wheelSpeed'] * (v['nav.reverseZoom'] ? -1 : 1));
        if (camera.isOrthographicCamera) camera.zoom = Math.max(0.01, camera.zoom / factor);
        else camera.position.sub(controls.target).multiplyScalar(factor).add(controls.target);
        camera.updateProjectionMatrix();
      } else {
        const unit = viewHeight() / Math.max(renderer.domElement.clientHeight, 1);
        const right = new THREE.Vector3().setFromMatrixColumn(camera.matrix, 0), up = new THREE.Vector3().setFromMatrixColumn(camera.matrix, 1);
        const offset = right.multiplyScalar(event.deltaX * unit).add(up.multiplyScalar(-event.deltaY * unit));
        camera.position.add(offset); controls.target.add(offset);
      }
      controls.update();
    };
    renderer.domElement.addEventListener('wheel', wheelPad, { capture: true, passive: false });
    // How far from `target` the camera stands in the direction `toward` (length 1) when it wants to be `wanted` away: never inside the model only because
    // the angle is wide (standBack). What it wanted is remembered, so going back to a smaller angle gives the size from before.
    let stood = null;
    const stand = (target, toward, wanted) => {
      let clear = 0;
      for (let corner = 0; corner < 8; corner++) clear = Math.max(clear, new THREE.Vector3(corner & 1 ? currentBox.max.x : currentBox.min.x, corner & 2 ? currentBox.max.y : currentBox.min.y, corner & 4 ? currentBox.max.z : currentBox.min.z).sub(target).dot(toward));
      stood = { wanted, at: standBack(wanted, perspective.fov, clear * 1.15) };
      return stood.at;
    };
    const wantedFrom = distance => (stood && Math.abs(stood.at - distance) < 1e-4 * distance ? stood.wanted : distance);
    // Changing between the two cameras keeps what is on screen the same size: an orthographic view is as tall as a perspective one is at some distance.
    const useCamera = next => {
      if (next === camera) return;
      if (next.isPerspectiveCamera && camera.isOrthographicCamera) {
        const height = (camera.top - camera.bottom) / camera.zoom, away = camera.position.clone().sub(controls.target);
        const distance = Math.max(height / (2 * Math.tan(THREE.MathUtils.degToRad(next.fov / 2))), 0.01);
        away.normalize();
        next.position.copy(controls.target).addScaledVector(away, stand(controls.target, away, distance));
      } else next.position.copy(camera.position);
      next.quaternion.copy(camera.quaternion); camera = next; controls.object = camera; fitOrtho();
      if (renderPass) renderPass.camera = camera;
      if (aoPass) aoPass.camera = camera;
    };
    // The perspective angle: the camera steps nearer or further so the model keeps its size on screen, and only the perspective changes.
    const setFov = degrees => {
      if (degrees === perspective.fov) return;
      const away = lensDistance(perspective.fov, degrees);
      perspective.fov = degrees; perspective.updateProjectionMatrix();
      const move = (position, target) => {
        const toward = position.clone().sub(target), distance = toward.length();
        if (distance > 0) position.copy(target).addScaledVector(toward.divideScalar(distance), stand(target, toward, wantedFrom(distance) * away));
      };
      if (tween) { move(...tween.from); move(...tween.to); }   // on its way somewhere: it still gets there
      else move(camera.position, controls.target);
    };
    let restoreTimer = 0;
    const orbitWithPerspective = () => getValues()['nav.orbitPerspective'] && getValues()['graphics.projection'] === 'orthographic';
    controls.addEventListener('start', () => { window.clearTimeout(restoreTimer); if (orbitWithPerspective()) useCamera(perspective); });
    controls.addEventListener('end', () => {   // the view settles back to orthographic a moment after the last movement, once the damping has died away
      window.clearTimeout(restoreTimer);
      if (orbitWithPerspective()) restoreTimer = window.setTimeout(() => { if (orbitWithPerspective()) useCamera(orthographic); }, 600);
    });
    const light = new THREE.HemisphereLight(0xffffff, 0xd7dde1, 1.8);
    scene.add(light);
    let segments = renderData.segments || [];
    const box = boundsForSegments(segments);
    if (!segments.length) box.makeEmpty();
    renderData.points.forEach(point => box.expandByPoint(toThreePoint(point.coordinates)));
    (renderData.meshes || []).forEach(mesh => boundingPoints(mesh).forEach(vertex => box.expandByPoint(toThreePoint(vertex))));
    if (box.isEmpty()) box.expandByPoint(new THREE.Vector3());
    const nativeMeshes = new Map();
    // Rigid poses for named bodies, set by animations: { id: { pivot, axis, angle, move } } in model coordinates.
    // Only the picture moves; the model itself, its exports and its measurements are untouched.
    let poses = null;
    // V10: Graphics > "Show the old place of moved parts": a faint copy stays where a posed body (a move, a motion step, a fold) started. Shares the body's geometry; not pickable.
    const poseGhosts = new Map(), poseGhostMaterial = new THREE.MeshBasicMaterial({ color: 0xa9bccd, transparent: true, opacity: 0.3, depthWrite: false });
    const syncPoseGhosts = () => {
      const on = getValues()['graphics.poseGhost'] === true;
      for (const [id, ghost] of poseGhosts) if (!on || !poses?.[id] || nativeMeshes.get(id)?.geometry !== ghost.geometry) { ghost.removeFromParent(); poseGhosts.delete(id); }
      if (!on) return;
      for (const [id, mesh] of nativeMeshes) {
        if (!poses?.[id] || poseGhosts.has(id)) continue;
        const ghost = new THREE.Mesh(mesh.geometry, poseGhostMaterial);
        ghost.raycast = () => {}; ghost.renderOrder = 3; ghost.userData.poseGhost = true;
        scene.add(ghost); poseGhosts.set(id, ghost);
      }
    };
    // A feature's input drawn faded while its panel is open (Thicken's surface, which the Thicken replaces as a model output): ModuleForm
    // sends it as mt-input-ghost; not pickable, gone when the panel closes.
    let inputGhost = null;
    const inputGhostMaterial = new THREE.MeshStandardMaterial({ color: 0x7fb2e5, transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });   // drawn just in front: it lies on a face of the solid made from it
    const inputGhostLine = new THREE.LineBasicMaterial({ color: 0x7fb2e5, transparent: true, opacity: 0.85, depthTest: false });   // a section or path: seen through the solid made from it
    const dropInputGhost = () => {
      if (!inputGhost) return;
      inputGhost.removeFromParent();
      inputGhost.traverse(item => item.geometry?.dispose());
      inputGhost = null;
    };
    const onInputGhost = event => {
      dropInputGhost();
      const detail = event.detail || {};
      const meshes = detail.meshes || (detail.mesh ? [detail.mesh] : []);
      const group = new THREE.Group();
      for (const mesh of meshes) {
        if (!mesh?.vertices?.length || !mesh?.triangles?.length) continue;
        const geometry = new THREE.BufferGeometry();
        updatePositions(geometry, mesh.vertices.flatMap(scenePoint));
        geometry.setIndex(mesh.triangles.flat()); geometry.computeVertexNormals();
        const item = new THREE.Mesh(geometry, inputGhostMaterial);
        item.raycast = () => {}; item.renderOrder = 3;
        group.add(item);
      }
      for (const curve of detail.curves || []) {
        if (!(curve?.points?.length > 1)) continue;
        const geometry = new THREE.BufferGeometry();
        updatePositions(geometry, curve.points.flatMap(scenePoint));
        const item = new THREE.Line(geometry, inputGhostLine);
        item.raycast = () => {}; item.renderOrder = 4;
        group.add(item);
      }
      if (group.children.length) { group.userData.inputGhost = true; inputGhost = group; scene.add(group); }
      wake();
    };
    window.addEventListener('mt-input-ghost', onInputGhost);
    // Optimise: a design shown in place of the model, not applied (mt-design-preview from the Optimise page). The model's own bodies are hidden while
    // it is shown; with Compare, the starting design is drawn faint and the material removed (red) and added (green) between them. Cleared with detail null.
    let designPreview = null, hiddenForPreview = [];
    const previewMaterials = {
      design: new THREE.MeshStandardMaterial({ color: 0x3fbf9f, roughness: 0.55, metalness: 0.1, side: THREE.DoubleSide }),
      start: new THREE.MeshBasicMaterial({ color: 0xa9bccd, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide }),
      removed: new THREE.MeshBasicMaterial({ color: 0xe24b4a, transparent: true, opacity: 0.5, depthWrite: false, side: THREE.DoubleSide }),
      added: new THREE.MeshBasicMaterial({ color: 0x2fbf71, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide }),
    };
    const previewMesh = (vertices, triangles, material, order) => {
      const geometry = new THREE.BufferGeometry();
      updatePositions(geometry, vertices.flatMap(scenePoint));
      geometry.setIndex(triangles.flat()); geometry.computeVertexNormals();
      const item = new THREE.Mesh(geometry, material);
      item.raycast = () => {}; item.renderOrder = order;
      return item;
    };
    const unpackDifference = packed => {   // the exact difference's compact meshes: whole numbers of a grid step from a first point
      if (!packed?.v?.length || !packed?.t?.length) return null;
      const [ox, oy, oz] = packed.o, step = packed.g, vertices = [], triangles = [];
      for (let at = 0; at < packed.v.length; at += 3) vertices.push([ox + packed.v[at] * step, oy + packed.v[at + 1] * step, oz + packed.v[at + 2] * step]);
      for (let at = 0; at < packed.t.length; at += 3) triangles.push([packed.t[at], packed.t[at + 1], packed.t[at + 2]]);
      return { vertices, triangles };
    };
    const dropDesignPreview = () => {
      if (designPreview) { designPreview.removeFromParent(); designPreview.traverse(item => item.geometry?.dispose()); designPreview = null; }
      hiddenForPreview.forEach(mesh => { mesh.visible = true; });
      hiddenForPreview = [];
    };
    const onDesignPreview = event => {
      const detail = event.detail;
      if (detail?.path && detail.path !== current.current.viewKey) return;   // a design of another model than the one drawn here
      dropDesignPreview();
      if (!detail?.meshes?.length) { wake(); return; }
      const group = new THREE.Group();
      for (const mesh of detail.meshes) if (mesh?.vertices?.length && mesh?.triangles?.length) group.add(previewMesh(mesh.vertices, mesh.triangles, previewMaterials.design, 2));
      for (const mesh of detail.baseline || []) if (mesh?.vertices?.length && mesh?.triangles?.length) group.add(previewMesh(mesh.vertices, mesh.triangles, previewMaterials.start, 5));
      for (const kind of ['removed', 'added']) { const mesh = unpackDifference(detail.difference?.[kind]); if (mesh) group.add(previewMesh(mesh.vertices, mesh.triangles, previewMaterials[kind], 6)); }
      for (const move of detail.moved || []) {   // a part that only moved (or moved and changed): an arrow from its old place to its new one (OPT-017)
        if (!move?.from || !move?.to || !(move.distance > 0)) continue;
        const a = new THREE.Vector3(...scenePoint(move.from)), b = new THREE.Vector3(...scenePoint(move.to)), length = a.distanceTo(b);
        if (!(length > 0)) continue;
        const arrow = new THREE.ArrowHelper(b.clone().sub(a).normalize(), a, length, move.changed ? 0xd98c1f : 0x3a7bd5, Math.min(length * 0.25, viewHeight() * 0.022), Math.min(length * 0.12, viewHeight() * 0.01));   // the head stays small on a long move
        arrow.traverse(item => { item.raycast = () => {}; item.renderOrder = 7; if (item.material) { item.material.depthTest = false; item.material.transparent = true; } });
        group.add(arrow);
      }
      for (const mesh of nativeMeshes.values()) if (mesh.visible) { mesh.visible = false; hiddenForPreview.push(mesh); }
      group.userData.designPreview = true; designPreview = group; scene.add(group);
      wake();
    };
    window.addEventListener('mt-design-preview', onDesignPreview);
    if (currentPreview()) onDesignPreview({ detail: currentPreview() });   // shown before this view was made (Optimise left and opened again)
    const applyPoses = () => {
      applyPosesNow();
      syncPoseGhosts();
    };
    const applyPosesNow = () => {
      for (const [id, mesh] of nativeMeshes) {
        const pose = poses?.[id];
        if (!pose) { if (!mesh.matrixAutoUpdate) { mesh.matrixAutoUpdate = true; mesh.position.set(0, 0, 0); mesh.rotation.set(0, 0, 0); mesh.updateMatrix(); } continue; }
        const [px, py, pz] = scenePoint(pose.pivot || [0, 0, 0]), [mx, my, mz] = scenePoint(pose.move || [0, 0, 0]);
        const axis = new THREE.Vector3(...scenePoint(pose.axis || [0, 0, 1])).normalize();
        mesh.matrixAutoUpdate = false;
        mesh.matrix.makeTranslation(mx + px, my + py, mz + pz).multiply(new THREE.Matrix4().makeRotationAxis(axis, pose.angle || 0)).multiply(new THREE.Matrix4().makeTranslation(-px, -py, -pz));
        mesh.matrixWorldNeedsUpdate = true;
      }
    };
    let awayForPose = [], onlyBox = null, viewBeforeOnly = null;   // `only`: a panel shows these bodies alone and close by; the model's own hidden bodies stay as they are, and the view comes back after
    const onPose = event => {
      poses = event.detail?.poses || null;
      awayForPose.forEach(mesh => { mesh.visible = true; }); awayForPose = [];
      const only = event.detail?.only;
      if (only) for (const [id, mesh] of nativeMeshes) if (mesh.visible && !only.includes(id)) { mesh.visible = false; awayForPose.push(mesh); }
      applyPoses();
      if (only) {
        viewBeforeOnly = viewBeforeOnly || pose.current?.get();
        onlyBox = new THREE.Box3();
        for (const id of only) { const mesh = nativeMeshes.get(id); if (mesh) { mesh.updateMatrixWorld(true); onlyBox.expandByObject(mesh); } }
        if (onlyBox.isEmpty()) onlyBox = null; else fit.current?.();
      } else if (viewBeforeOnly) { pose.current?.set({ position: viewBeforeOnly.position, target: viewBeforeOnly.target }); onlyBox = viewBeforeOnly = null; }
      wake();
    };
    window.addEventListener('mt-body-pose', onPose);
    // A flight drawn in the scene (Simulation > Flight): { path, ground, at } in model coordinates. The path and the ground under it are lines.
    // With `at` (where the plane is now) the camera travels with the plane; without it the whole flight is framed once. null clears it and frames the model again.
    let flightLines = [], flightKey = '', flightAt = null;
    const flightLine = (points, color, opacity) => { const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(toThreePoint)), new THREE.LineBasicMaterial({ color, transparent: opacity < 1, opacity })); scene.add(line); return line; };
    const clearFlight = () => { flightLines.forEach(line => { scene.remove(line); line.geometry.dispose(); line.material.dispose(); }); flightLines = []; };
    const onFlight = event => {
      const { path, ground, at } = event.detail || {};
      if (!path?.length) { if (flightKey) { clearFlight(); flightKey = ''; flightAt = null; fitView(true); } return; }
      const key = JSON.stringify([path.length, path[0], path[path.length - 1], path[path.length >> 1]]), fresh = key !== flightKey;
      if (fresh) { clearFlight(); flightKey = key; flightLines = [flightLine(ground || [], 0x8a9199, 0.7), flightLine(path, 0xe8710a, 1)]; }
      if (at) {
        if (!flightAt) { fitView(true); flightAt = toThreePoint(path[0]); }   // start close to the plane, then keep the same distance from it
        const next = toThreePoint(at), shift = next.clone().sub(flightAt);
        camera.position.add(shift); controls.target.add(shift); flightAt = next;
      } else if (fresh || flightAt) {
        flightAt = null;
        const all = currentBox.clone(); path.forEach(point => all.expandByPoint(toThreePoint(point))); (ground || []).forEach(point => all.expandByPoint(toThreePoint(point)));
        const center = all.getCenter(new THREE.Vector3()), size = all.getSize(new THREE.Vector3()), radius = Math.max(size.x, size.y, size.z, 0.05) * 0.8;
        center.x -= size.x * 0.22;   // the Flight panel covers the left of the view: look a little before the throw, so the whole path is clear of it
        animateTo([center.x - radius * 0.35, center.y + radius * 0.45, center.z + radius * 1.5], center.toArray());
      }
    };
    window.addEventListener('mt-flight-view', onFlight);
    let surfaceMeshes = [];
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(size.x, size.y, size.z, 1);
    const keyLight = new THREE.DirectionalLight(0xffffff, 1);   // the key light of Review > View > Light, aimed at the model from a chosen direction and height
    scene.add(keyLight); scene.add(keyLight.target);
    const applyLighting = () => {
      const lit = resolveLighting(getValues());
      light.color.setHex(lit.sky); light.groundColor.setHex(lit.ground); light.intensity = lit.ambient * (light.userData.renderDim ?? 1);   // Render dims the view's own lights (LGT-002)
      keyLight.color.setHex(lit.keyColour); keyLight.intensity = lit.key * (keyLight.userData.renderDim ?? 1);
      const [dx, dy, dz] = lit.direction;   // model axes (z up) to the viewer's (y up)
      keyLight.position.set(center.x + dx * radius * 4, center.y + dz * radius * 4, center.z - dy * radius * 4);
      keyLight.target.position.copy(center);
    };
    applyLighting();
    // The ground grid is the XY plane around the origin (never centred on the model). Its lines fade out from the origin and its cell steps
    // through 1, 2 and 5 with the zoom, so a cell stays about 64 px wide; the cell size is shown at the bottom left.
    let gridBox = box, gridKey = '';
    if (getComputedStyle(container).position === 'static') container.style.position = 'relative';
    const scaleLabel = document.createElement('div'); scaleLabel.className = 'grid-scale-label'; container.appendChild(scaleLabel);
    const unitsPerPixel = () => (camera.isOrthographicCamera ? viewHeight() : 2 * camera.position.length() * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) / Math.max(container.clientHeight, 1);
    const mixColour = (colour, background, amount) => new THREE.Color(background).lerp(new THREE.Color(colour), amount).toArray();
    // Four grid styles (Preferences > Viewport > Grid style): frame (the default), soft, plate and frame-corners. All sit on the ground plane
    // around the origin; soft keeps its zoom-sized area, the others a frame that follows the model.
    const GRID_STYLES = ['frame', 'soft', 'plate', 'frame-corners'];
    const lighter = (colour, amount) => new THREE.Color(colour).lerp(new THREE.Color(0xffffff), amount).getHex();
    const buildGrid = spec => {
      const colors = sceneColors(undefined, getValues()['appearance.viewport']), shared = { half: spec.half, step: spec.step, base: colors.gridB, major: colors.gridA, background: colors.background };
      const lines = spec.style === 'soft' ? softGridLines({ ...shared, cells: spec.cells, tick: lighter(colors.gridA, 0.2) }, mixColour) : frameGridLines({ ...shared, border: lighter(colors.gridA, 0.25) }, mixColour);
      if (spec.style === 'frame-corners') { const marks = frameCornerMarks({ half: spec.half, step: spec.step, tick: lighter(colors.gridA, 0.6), background: colors.background }, mixColour); lines.positions.push(...marks.positions); lines.colours.push(...marks.colours); }
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(lines.positions, 3)); geometry.setAttribute('color', new THREE.Float32BufferAttribute(lines.colours, 3));
      // The grid is the ground reference, so it is drawn first and never over the work: it neither tests nor writes depth, and every solid,
      // even a part below the ground plane, paints over it.
      const made = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false, depthWrite: false })); made.renderOrder = -10; made.raycast = () => {};
      if (spec.style === 'plate') {   // a faint floor inside the frame, so things read as standing on something
        const floor = new THREE.Mesh(new THREE.PlaneGeometry(spec.half * 2, spec.half * 2), new THREE.MeshBasicMaterial({ color: lighter(colors.gridA, 0.1), transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthTest: false, depthWrite: false }));
        floor.rotation.x = -Math.PI / 2; floor.renderOrder = -11; floor.raycast = () => {}; made.add(floor);
      }
      return made;
    };
    let grid = null;
    const gridLabels = [], pixelAt = point => (camera.isOrthographicCamera ? viewHeight() : 2 * camera.position.distanceTo(point) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) / Math.max(container.clientHeight, 1);
    const rig = createOriginRig(THREE);
    // The frame follows the model (not the zoom) and eases to its new size instead of jumping; the cell steps through 1, 2, 5 with the zoom.
    let gridHalf = 0, gridBuilt = { half: 0, step: 0, style: '', unit: '' }, gridLabelText = '';
    const onUnits = () => { gridLabelText = ''; refreshGrid(true); };   // the document's units changed: new cell size and labels
    window.addEventListener('mt-display-units', onUnits);
    const makeGridLabels = text => {   // the edge labels: how far the frame reaches from the origin, in the colours of the X and Y axes
      gridLabels.splice(0).forEach(label => { rig.group.remove(label.sprite); label.sprite.material.map.dispose(); label.sprite.material.dispose(); });
      [[new THREE.Vector3(), 0xe5604f], [new THREE.Vector3(), 0x43b36f]].forEach(([world, colour]) => {
        const canvas = document.createElement('canvas'); canvas.width = 128; canvas.height = 40;
        const g = canvas.getContext('2d'); g.font = '600 24px system-ui, -apple-system, "Segoe UI", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = `#${colour.toString(16).padStart(6, '0')}`; g.fillText(text, 64, 21);
        const texture = new THREE.CanvasTexture(canvas); texture.colorSpace = THREE.SRGBColorSpace;
        const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true, opacity: 0.8, depthWrite: false })); sprite.renderOrder = 5; sprite.raycast = () => {};
        sprite.visible = grid ? grid.visible : true; rig.group.add(sprite); gridLabels.push({ sprite, world });
      });
    };
    const refreshGrid = (force = false) => {
      const wanted = getValues()['graphics.gridStyle'], style = GRID_STYLES.includes(wanted) ? wanted : 'frame', soft = style === 'soft';
      const unit = displayUnit.current, upp = Math.max(unitsPerPixel(), 1e-9), reach = groundReach(gridBox), view = gridForView(upp, reach, CELL_PX, unit);   // cells count in the unit the file shows lengths in
      const step = soft ? view.step : niceStepIn(upp * CELL_PX, unit), target = soft ? view.half : frameHalfTarget(reach);
      gridHalf = soft || !gridHalf || force && !grid ? target : Math.abs(target - gridHalf) < target * 0.002 ? target : gridHalf + (target - gridHalf) * 0.18;
      const text = lengthLabel(soft ? view.half : roundedLength(target, unit), unit);
      if (text !== gridLabelText || !gridLabels.length) { gridLabelText = text; makeGridLabels(text); }
      const out = soft ? gridHalf + step * 0.9 : gridHalf * 1.07;
      gridLabels[0].world.set(out, 0, 0); gridLabels[1].world.set(0, 0, -out);
      if (!force && grid && step === gridBuilt.step && style === gridBuilt.style && unit === gridBuilt.unit && Math.abs(gridHalf - gridBuilt.half) < gridBuilt.half * 0.002) return;
      gridBuilt = { half: gridHalf, step, style, unit };
      const old = grid; grid = buildGrid({ half: gridHalf, step, cells: view.cells, style });
      if (old) { grid.visible = old.visible; scene.remove(old); old.traverse(item => { item.geometry?.dispose(); item.material?.dispose(); }); }   // a new grid keeps the on/off choice
      scene.add(grid); scaleLabel.textContent = cellLabel(step, unit);
    };
    const placeGridLabels = upp => gridLabels.forEach(({ sprite, world }) => {   // constant size on screen, drawn with the origin so ambient occlusion leaves them alone
      const ratio = pixelAt(world) / Math.max(upp, 1e-12);
      sprite.position.copy(world).divideScalar(Math.max(upp, 1e-12)); sprite.scale.set(52 * ratio, 16.25 * ratio, 1);
    });
    refreshGrid(true);
    const retheme = () => {   // light/dark switch: new background and a grid in the new colours
      const colors = sceneColors(undefined, getValues()['appearance.viewport']);
      viewBackground.set(colors.background); if (scene.background === viewBackground) renderer.setClearColor(colors.background, 1);   // a setting changed while Render is open threw here (LGT-009)
      refreshGrid(true);
    };
    window.addEventListener('mt-theme-change', retheme);
    const edgeMaterial = new THREE.LineBasicMaterial({ color: 0x24313a });
    const hiddenEdgesMaterial = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.48, depthFunc: THREE.GreaterDepth, depthWrite: false });
    const stripesMaterial = zebraMaterial({ stripes: 12, axis: [0, 0, 1] });   // Visual style Zebra: drawn on the model's own meshes, so it follows every edit (surfacing gap 15)
    let faceScene = null;   // face makers (attachFaceMakers, below): Browser rows light their own faces, Colour by feature
    const applyStyle = () => {   // Graphics > Visual style: shaded with edges, shaded, wireframe, hidden line
      const v = getValues(), style = v['graphics.visualStyle'], bg = sceneColors(undefined, v['appearance.viewport']).background;
      const light = ((bg >> 16 & 255) * 0.3 + (bg >> 8 & 255) * 0.59 + (bg & 255) * 0.11) > 140;
      edgeMaterial.color.setHex(light ? 0x24313a : 0xd0d8da);
      hiddenEdgesMaterial.color.copy(edgeMaterial.color);
      for (const mesh of nativeMeshes.values()) {
        let edges = mesh.userData.edges;
        if (!edges || mesh.userData.edgesFor !== mesh.userData.shapeVersion) {   // only when the shape changed, not on every new reply
          if (edges) { mesh.remove(edges); edges.geometry.dispose(); }
          edges = new THREE.LineSegments(shapeEdgesGeometry(mesh.geometry, mesh.userData.preview?.face_ends), edgeMaterial);
          edges.raycast = () => {};   // edges are never picked: selection stays on the solid
          mesh.add(edges); mesh.userData.edges = edges; mesh.userData.edgesFor = mesh.userData.shapeVersion;
        }
        if (style === 'shaded-hidden' && !edges.userData.hiddenLines) {
          const hiddenLines = new THREE.LineSegments(edges.geometry, hiddenEdgesMaterial);
          hiddenLines.renderOrder = 1;
          hiddenLines.raycast = () => {};
          edges.add(hiddenLines);
          edges.userData.hiddenLines = hiddenLines;
        }
        if (edges.userData.hiddenLines) edges.userData.hiddenLines.visible = style === 'shaded-hidden';
        let stripes = mesh.userData.stripes;
        if (style === 'zebra' && (!stripes || mesh.userData.stripesFor !== mesh.userData.shapeVersion || stripes.geometry !== mesh.geometry)) {
          if (stripes) mesh.remove(stripes);
          stripes = new THREE.Mesh(mesh.geometry, stripesMaterial);
          stripes.raycast = () => {}; stripes.renderOrder = 2; stripes.userData.sharedGeometry = true;
          mesh.add(stripes); mesh.userData.stripes = stripes; mesh.userData.stripesFor = mesh.userData.shapeVersion;
        }
        if (stripes) stripes.visible = style === 'zebra' && !mesh.material.transparent;
        edges.visible = style !== 'shaded' && style !== 'zebra';
        mesh.material.visible = style !== 'wireframe';   // faces hidden, the mesh can still be picked
        const hidden = style === 'hidden-line';
        mesh.userData.styleColor = hidden ? 0x000000 : undefined;
        mesh.material.emissive.setHex(hidden ? bg : 0x000000);
        styleWeld(mesh, v['graphics.welds']);
        mesh.material.needsUpdate = true;
      }
      faceScene?.refresh();
    };
    let applied = getValues(), syncPlanesRef = () => {};
    const onSettings = () => {   // live preferences: projection, field of view, grid, shadow, points, style, navigation, colours
      const v = getValues();
      syncPlanesRef(v);
      if (v['graphics.fov'] !== applied['graphics.fov']) setFov(v['graphics.fov']);
      if (v['graphics.projection'] !== applied['graphics.projection']) useCamera(v['graphics.projection'] === 'orthographic' ? orthographic : perspective);
      grid.visible = v['graphics.grid']; shadow.visible = v['graphics.groundShadow']; rig.setValues(v); scaleLabel.style.display = grid.visible ? '' : 'none'; gridLabels.forEach(label => { label.sprite.visible = grid.visible; });
      markers.forEach(marker => { marker.visible = v['graphics.points']; });
      nativeMeshes.forEach(mesh => { if (mesh.userData.preview?.ghost) mesh.material.opacity = v['graphics.ghostOpacity'] ?? 0.14; });   // faded bodies follow the slider at once
      applyLighting(); configureControls(); retheme(); applyStyle(); syncPoseGhosts();
      container.dataset.grid = grid.visible ? 'on' : 'off';
      applied = v;
    };
    window.addEventListener('mt-settings-change', onSettings);
    // The origin (corner tiles, axes with letters, ring marker) is drawn at one size on screen whatever the zoom: see originRig.js.
    scene.add(rig.group); rig.setValues(startValues);
    const onOriginWant = event => { rig.setWant(event.detail?.type); wake(); };   // a dialog field wants a Point, Line or Plane: the origin lights up for it
    window.addEventListener('mt-origin-want', onOriginWant);
    // A click on a tile selects it (like SolidCraft); a double click turns the view to look straight at it; it starts a sketch only while a
    // sketch is asking for a plane (New sketch with nothing selected). New sketch with a tile selected starts on that plane.
    let choosingPlane = false;
    const LOOK = { XY: 'top', XZ: 'front', YZ: 'right' };
    const selectPlane = plane => { rig.setSelected(plane); window.dispatchEvent(new CustomEvent('mt-origin-selected', { detail: { plane: plane || null } })); };
    const onPlaneSelect = event => selectPlane(event.detail?.plane);
    const onPlaneChoosing = event => { choosingPlane = !!event.detail?.active; rig.setChoosing(choosingPlane); wake(); };   // wake: the view draws on demand, and the lit tiles are the change (SK-044)
    window.addEventListener('mt-origin-select', onPlaneSelect); window.addEventListener('mt-plane-choosing', onPlaneChoosing);
    if (window.mtPlaneChoosing) onPlaneChoosing({ detail: { active: true } });   // audit SK-044: a sketch already asking for a plane when this view mounted
    const planeAt = event => {   // the visible origin tile under the pointer, if any
      const rect = renderer.domElement.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) return null;
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.setFromCamera(pointer, camera);
      return raycaster.intersectObjects(rig.planes.filter(mesh => mesh.parent.visible), false)[0]?.object || null;
    };
    let hoverPlane = null;
    const setHoverPlane = mesh => { if (mesh === hoverPlane) return; hoverPlane = mesh; rig.setHover(mesh); renderer.domElement.style.cursor = mesh ? 'pointer' : 'grab'; };
    syncPlanesRef = values => rig.setValues(values);
    const shadowTexture = (() => { const canvas = document.createElement('canvas'); canvas.width = canvas.height = 128; const g = canvas.getContext('2d'); const ramp = g.createRadialGradient(64, 64, 0, 64, 64, 64);
      ramp.addColorStop(0, 'rgba(0,0,0,.5)'); ramp.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = ramp; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(canvas); })();
    const shadow = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: shadowTexture, transparent: true, depthWrite: false }));
    shadow.rotation.x = -Math.PI / 2; shadow.renderOrder = -1; shadow.raycast = () => {};
    shadow.visible = startValues['graphics.groundShadow'] === true;
    grid.visible = startValues['graphics.grid'] === true; scaleLabel.style.display = grid.visible ? '' : 'none'; gridLabels.forEach(label => { label.sprite.visible = grid.visible; });
    container.dataset.grid = grid.visible ? 'on' : 'off';
    scene.add(shadow);
    const linePositions = [];
    segments.forEach(segment => {
      const from = toThreePoint(segment.from);
      const to = toThreePoint(segment.to);
      linePositions.push(from.x, from.y, from.z, to.x, to.y, to.z);
    });
    const lineGeometry = new THREE.BufferGeometry();
    lineGeometry.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3));
    const lines = new THREE.LineSegments(lineGeometry, new THREE.LineBasicMaterial({
      color: 0x18765c,
      linewidth: 2
    }));
    scene.add(lines);
    // The same curves again, faint and drawn through solids: a finished sketch that sits inside (or behind) a solid stays visible, as SolidWorks shows sketches over the model.
    const seenThrough = new THREE.LineSegments(lineGeometry, new THREE.LineBasicMaterial({ color: 0x18765c, transparent: true, opacity: 0.4, depthTest: false, depthWrite: false }));
    seenThrough.renderOrder = 1; seenThrough.raycast = () => {};
    scene.add(seenThrough);
    const pointMaterial = new THREE.MeshBasicMaterial({
      color: 0x18765c
    });
    const pointGeometry = new THREE.SphereGeometry(1, 10, 8);   // unit sphere: scaleMarkers() sizes it every frame to a constant on-screen size
    const markers = new Map();
    const guideRing = new THREE.SphereGeometry(1, 12, 8), guideMaterial = new THREE.MeshBasicMaterial({ color: 0x38b6ff, depthTest: false, transparent: true, opacity: 0.85 }), guideChosenMaterial = new THREE.MeshBasicMaterial({ color: 0xffb020, depthTest: false, transparent: true }), guideHollowMaterial = new THREE.MeshBasicMaterial({ color: 0x38b6ff, wireframe: true, depthTest: false, transparent: true, opacity: 0.9 });
    const guideDots = new THREE.Group();   // F-h: the points of the guide curves of an open Sweep or Guided loft, drawn as dots the same size on screen at any zoom
    scene.add(guideDots);
    const MARKER_PX = 3, MARKER_PICK_PX = 6;   // radius on screen: a 6 px dot, and a more generous 12 px target for the pointer
    const scaleMarkers = (pixels = MARKER_PX) => {
      const perPixel = (point) => (camera.isOrthographicCamera ? viewHeight() : 2 * camera.position.distanceTo(point) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) / Math.max(container.clientHeight, 1);
      markers.forEach(marker => marker.scale.setScalar(perPixel(marker.position) * pixels));
      guideDots.children.forEach(dot => dot.scale.setScalar(perPixel(dot.position) * 6));
    };
    renderData.points.forEach(point => {
      const marker = new THREE.Mesh(pointGeometry, pointMaterial);
      marker.position.copy(toThreePoint(point.coordinates));
      marker.userData.objectId = point.id;
      markers.set(point.id, marker);
      scene.add(marker);
    });
    const hoverMaterial = new THREE.MeshBasicMaterial({
      color: 0xb87920
    });
    const selectedMaterial = new THREE.MeshBasicMaterial({
      color: 0x2878aa
    });
    const reviewMaterial = new THREE.MeshBasicMaterial({ color: 0xc44363 });
    const planMaterial = new THREE.MeshBasicMaterial({ color: PLAN_COLORS.keep });
    const treeLineLayer = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0x38b6ff, depthTest: false, depthWrite: false, transparent: true }));
    treeLineLayer.renderOrder = 40; treeLineLayer.frustumCulled = false; treeLineLayer.raycast = () => {}; treeLineLayer.visible = false; scene.add(treeLineLayer);
    const overlays = [0xb87920, 0x2878aa, 0xc44363, PLAN_COLORS.keep].map(color => {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(Math.max(6, segments.length * 6)), 3));
      geometry.setDrawRange(0, 0);
      const overlay = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({
        color,
        depthTest: false,
        transparent: true,   // drawn with the bodies' see-through pass, after them: a picked profile lying on a loft's end face shows on top of it
        depthWrite: false
      }));
      overlay.renderOrder = 2;
      overlay.frustumCulled = false;
      scene.add(overlay);
      return overlay;
    });
    const planTubeGeometry = new THREE.CylinderGeometry(1, 1, 1, 7);
    const planTubeMaterial = new THREE.MeshBasicMaterial({ color: PLAN_COLORS.keep, depthTest: false });
    let planTubes = segments.map(segment => {
      const from = toThreePoint(segment.from), to = toThreePoint(segment.to);
      const direction = new THREE.Vector3().subVectors(to, from);
      const length = direction.length();
      const tube = new THREE.Mesh(planTubeGeometry, planTubeMaterial);
      tube.position.copy(from).add(to).multiplyScalar(0.5);
      if (length > 0) tube.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize());
      tube.scale.set(Math.max(radius * 0.018, 0.035), length, Math.max(radius * 0.018, 0.035));
      tube.renderOrder = 3;
      tube.visible = false;
      scene.add(tube);
      return tube;
    });
    let hoveredId = null,
      pointerStart = null;
    let codeHover = new Set();   // modules named by mt-code-hover (below)
    const highlight = () => {
      const planIds = new Set(current.current.planFocus?.geometry_ids || []);
      const planSegments = segments.filter(segment => planIds.has(segment.id));
      planSegments.forEach(segment => { planIds.add(segment.source); planIds.add(segment.target); });
      const groups = [highlightedGeometryIds(hoveredId ? [hoveredId] : [], current.current.selectionInfo, segments),
        highlightedGeometryIds(current.current.selectedObjectIds, current.current.selectionInfo, segments),
        highlightedGeometryIds(current.current.reviewSelectedObjectIds, current.current.selectionInfo, segments),
        { ids: planIds, highlighted: planSegments }];
      // construction lines and points picked (or hovered) in the Browser: lit in their own layer, drawn last, so a profile lying on a loft's
      // end face shows on top of it
      const treeLines = [];
      const treeLit = (ids, group) => {
        const set = new Set(ids || []); if (!set.size) return;
        segments.forEach(segment => { if (set.has(segment.id) && String(segment.id).startsWith('construction:')) treeLines.push(segment); });
        set.forEach(id => { if (!faceScene?.lightsId(id)) groups[group].ids.add(id); });   // a body whose own faces are lit for the row is not lit whole
      };
      if (!(current.current.selectedObjectIds || []).length) treeLit(current.current.treeFocusIds, 1);
      treeLit(current.current.treeHoverIds, 0);
      updatePositions(treeLineLayer.geometry, treeLines.flatMap(row => [...scenePoint(row.from), ...scenePoint(row.to)]));
      treeLineLayer.visible = treeLines.length > 0;
      const color = PLAN_COLORS[current.current.planFocus?.effect] || PLAN_COLORS.keep;
      planMaterial.color.setHex(color);
      planTubeMaterial.color.setHex(color);
      overlays[3].material.color.setHex(color);
      const planLineIds = new Set(planSegments.map(segment => segment.id));
      planTubes.forEach((tube, index) => { tube.visible = planLineIds.has(segments[index].id); });
      surfaceMeshes.forEach(mesh => {
        const id = mesh.userData.objectId;
        const fromCode = codeHover.size && modulesOfMesh(mesh.userData.preview).some(name => codeHover.has(name));   // the module line under the pointer in the Code view
        // the Browser: a feature row under the pointer lights its body in the hover colour, the rows selected there in the selection colour
        // (until a body is selected in the 3D view, which then shows that selection instead)
        const fromTree = (current.current.treeHoverIds || []).includes(id) && !faceScene?.lights(mesh), treeFocus = !(current.current.selectedObjectIds || []).length && (current.current.treeFocusIds || []).includes(id) && !faceScene?.lights(mesh);
        mesh.material.color.setHex(groups[1].ids.has(id) || treeFocus ? 0x2878aa : groups[0].ids.has(id) || fromCode || fromTree ? 0xb87920 : (mesh.userData.styleColor ?? mesh.userData.partColour ?? mesh.userData.weldColour ?? mesh.userData.baseColor ?? 0x60a99c));
        mesh.userData.weldLine?.material.color.setHex(mesh.userData.styleColor === undefined ? mesh.material.color.getHex() : WELD_COLOUR);
      });
      markers.forEach((marker, id) => {
        marker.material = groups[3].ids.has(id) ? planMaterial : groups[2].ids.has(id) ? reviewMaterial : groups[1].ids.has(id) ? selectedMaterial : groups[0].ids.has(id) ? hoverMaterial : pointMaterial;
      });
      groups.forEach(({
        highlighted
      }, index) => {
        const geometry = overlays[index].geometry,
          positions = geometry.attributes.position;
        geometry.setDrawRange(0, highlighted.length * 2);
        highlighted.forEach((segment, edge) => {
          [segment.from, segment.to].forEach((point, vertex) => {
            const value = toThreePoint(point);
            positions.setXYZ(edge * 2 + vertex, value.x, value.y, value.z);
          });
        });
        positions.needsUpdate = true;
      });
    };
    repaint.current = () => { wake(); highlight(); };
    highlight();
    const raycaster = new THREE.Raycaster(), sightRay = new THREE.Raycaster(),
      pointer = new THREE.Vector2();
    const pick = event => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) return null;
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.params.Line.threshold = viewHeight() * 8 / rect.height;
      raycaster.setFromCamera(pointer, camera);
      scaleMarkers(MARKER_PICK_PX);
      const hits = raycaster.intersectObjects([...(getValues()['graphics.points'] ? markers.values() : []), lines, ...surfaceMeshes], false).filter(hit => section.keeps(hit.point,hit.object));
      scaleMarkers();
      const marker = hits.find(hit => markers.has(hit.object.userData.objectId));
      const solid = hits.find(hit => hit.object.userData.isNativeSolid || hit.object.userData.standIn);      // a simplified part hides what is behind it (AS-150)
      if(solid && (!marker || solid.distance <= marker.distance))return solid.object.userData.objectId;
      if (marker) return marker.object.userData.objectId;
      const line = hits.find(hit => hit.object === lines);
      if (line) return segments[Math.floor(line.index / 2)]?.id;
      return hits.find(hit => hit.object.userData.objectId)?.object.userData.objectId || null;
    };
    // Pointer moves arrive faster than the screen redraws: pick once per frame, with the latest position.
    let pendingMove = null, moveFrame = 0;
    const move = event => {
      pendingMove = event;
      if (!moveFrame) moveFrame = window.requestAnimationFrame(() => { moveFrame = 0; const latest = pendingMove; pendingMove = null; if (latest) hoverAt(latest); });
    };
    const hoverAt = event => {
      if (pointPick && !event.buttons) { previewPoint(event); return; }
      if (event.buttons) {   // V7: the highlight under the pointer when the button went down stays while the view orbits or pans
        setHover(null); renderer.domElement.style.cursor = 'grabbing';
        return;
      }
      if (choosingPlane) { const tile = planeAt(event); setHoverPlane(tile); if (tile) return; }   // a lit tile over a body lights, as a click takes it (SK-044)
      if (entityMode !== 'body' && !facePick && !featurePanelOpen()) { entityHover(event); return; }   // with a feature panel open the pointer lights bodies, as a click takes them (PF-016)
      const before = hoveredId;
      hoveredId = pick(event);
      setHoverPlane(!hoveredId ? planeAt(event) : null);
      const rect = renderer.domElement.getBoundingClientRect(),
        hit = current.current.selectionInfo[hoveredId];
      const info = current.current.selectionInfo[hit?.hoverInstanceId] || hit;
      tooltipAt.current = { x: Math.max(8, Math.min(event.clientX - rect.left + 14, rect.width - 250)), y: Math.max(8, Math.min(event.clientY - rect.top + 14, rect.height - 160)) };
      if (tooltipRef.current) { tooltipRef.current.style.left = `${tooltipAt.current.x}px`; tooltipRef.current.style.top = `${tooltipAt.current.y}px`; }
      setHover(old => !info ? null : old && old.hit === hit && old.id === info.id ? old : { ...info, hit });   // a new state only when another object is under the pointer
      // the pointer says what a click does: a body (add to the selection with Shift/Ctrl: the plus pointer), a plane, or nothing (Shift: a box can be dragged)
      const adding = event.shiftKey || event.ctrlKey || event.metaKey;
      renderer.domElement.style.cursor = event.buttons ? 'grabbing' : hoveredId ? (adding ? 'copy' : 'pointer') : hoverPlane ? 'cell' : event.shiftKey ? 'crosshair' : 'grab';
      if (hoveredId !== before) highlight();
    };
    let facePick = false;
    const startFacePick = event => { facePick = event.detail?.active !== false; container.closest('.three-viewport')?.classList.toggle('picking-face', facePick); };
    window.addEventListener('mt-pick-face', startFacePick);
    // Code -> 3D: the Code view says which modules the pointer is over (mt-code-hover); their bodies take the hover colour
    const onCodeHover = event => { const next = new Set(event.detail?.modules || []); if ([...next].join() === [...codeHover].join()) return; codeHover = next; highlight(); };
    window.addEventListener('mt-code-hover', onCodeHover);
    const cancelFacePick = event => { if (event.key === 'Escape' && facePick) { facePick = false; container.closest('.three-viewport')?.classList.remove('picking-face'); window.dispatchEvent(new CustomEvent('mt-face-pick-cancelled')); } };
    window.addEventListener('keydown', cancelFacePick);
    // Point picking: an Insert or Edit dialog has a point field open (it sends `mt-pick-points`). The nearest edge or face under the cursor shows a dot;
    // a click sends that point (model coordinates, metres) as `mt-point-picked`, and the dialog writes it as Pick(x, y, z). Edges win over a face only when
    // they are in front of it.
    const EDGE_PICK_PX = 4, VERTEX_SNAP_PX = 10;   // how near (on screen) the cursor must be to an edge for it to win over the face under it, and to a corner to snap there
    let pickAny = false;
    let pointPick = false, pickOnly = null, pointSnap = null, lastHover = '', pickReach = false, pickSkipNew = false;   // pickReach: a fillet with its tangent chain on (a picked edge lights its smooth run)   // pickOnly: 'face' or 'edge' when the dialog's field names only that kind; pointSnap: 'vertex' when a click near a corner lands on it
    // the pick marker: a small ring that always faces the camera, with a tiny dot at its centre (a ball hid the very spot being picked)
    const snapMaterial = new THREE.MeshBasicMaterial({ color: 0xffb020, depthTest: false, side: THREE.DoubleSide });
    const snapDot = new THREE.Group();
    snapDot.add(new THREE.Mesh(new THREE.RingGeometry(0.68, 1, 40), snapMaterial), new THREE.Mesh(new THREE.CircleGeometry(0.14, 14), snapMaterial));
    snapDot.children.forEach(part => { part.renderOrder = 30; part.raycast = () => {}; });
    snapDot.visible = false; snapDot.renderOrder = 30; snapDot.raycast = () => {}; scene.add(snapDot);
    // Small dots on the places of the face under the cursor a mate's click lands on: its middle, hole middles, corners, side middles (mateSnaps.js, AS-066)
    const placeDots = new THREE.Group(), placeShape = new THREE.CircleGeometry(1, 16), PLACE_DOTS_MOST = 60;
    scene.add(placeDots);
    const showPlaces = marks => {
      const shown = (marks || []).slice(0, PLACE_DOTS_MOST);
      while (placeDots.children.length < shown.length) { const dot = new THREE.Mesh(placeShape, snapMaterial); dot.renderOrder = 29; dot.raycast = () => {}; placeDots.add(dot); }
      placeDots.children.forEach((dot, index) => {
        dot.visible = index < shown.length;
        if (!dot.visible) return;
        dot.position.set(...shown[index].at); dot.quaternion.copy(camera.quaternion); dot.scale.setScalar(viewHeight() * (shown[index].kind === 'origin' ? 0.006 : shown[index].kind === 'centre' || shown[index].kind === 'hole' ? 0.0042 : 0.003));
      });
    };
    // For picks that name a sheet edge to flange: an arrow at the snapped edge for the way the flange will bend (the broad face's outward normal).
    let pickArrow = null;   // 'flange' while such a field is open
    let pickPlane = null;   // { origin, normal } (model axes): the open row takes the click where it meets this plane (Selected contours, regionPick.js)
    let pickSpace = null;   // TG-254: { at } while a row of measured points is open: a click that misses the model lands on the plane facing the view through `at`
    const flangeArrow = new THREE.ArrowHelper(new THREE.Vector3(0, 1, 0), new THREE.Vector3(), 1, 0xffb020, 0.3, 0.16);
    flangeArrow.visible = false;
    for (const part of [flangeArrow.line, flangeArrow.cone]) { part.material.depthTest = false; part.renderOrder = 31; part.raycast = () => {}; }
    scene.add(flangeArrow);
    // Audit SM-003 (2026-12-08): the arrow is left at the last flange edge clicked, and a click on it turns the open Edge flange's flip over (ModuleForm
    // listens for `mt-flange-flip-click` and says the flip back with `mt-flange-flip-state`). It is found on screen, not by raycast: it is drawn over the model.
    const flipArrow = new THREE.ArrowHelper(new THREE.Vector3(0, 1, 0), new THREE.Vector3(), 1, 0x3b82f6, 0.3, 0.16);
    flipArrow.visible = false;
    for (const part of [flipArrow.line, flipArrow.cone]) { part.material.depthTest = false; part.renderOrder = 31; part.raycast = () => {}; }
    scene.add(flipArrow);
    let flipState = null, flipAt = null;   // flipState: { flip } while an Edge flange panel is open; flipAt: { position, direction (unflipped), length } of the last flange pick
    const showFlipArrow = () => {
      flipArrow.visible = Boolean(flipState && flipAt);
      if (!flipArrow.visible) return;
      flipArrow.position.copy(flipAt.position);
      flipArrow.setDirection(flipAt.direction.clone().multiplyScalar(flipState.flip ? -1 : 1));
      flipArrow.setLength(flipAt.length, flipAt.length * 0.2, flipAt.length * 0.09);
    };
    const onFlipState = event => {
      flipState = event.detail || null;
      if (!flipState) flipAt = null;
      else if (flipState.at) {   // TG-246: the panel says where the arrow stands (Trim: on the cutting plane, toward the kept side), in model metres
        const [x, y, z] = flipState.at.position, [dx, dy, dz] = flipState.at.direction;
        flipAt = { position: new THREE.Vector3(x, z, -y), direction: new THREE.Vector3(dx, dz, -dy).normalize(), length: viewHeight() * 0.12 };
      }
      showFlipArrow(); highlight();
      if (wake) wake();
    };
    window.addEventListener('mt-flange-flip-state', onFlipState);
    // whether a pointer event lies on the flip arrow on screen: within 12 px of its shaft, from its foot to its tip
    const onFlipArrow = event => {
      if (!flipArrow.visible) return false;
      const rect = renderer.domElement.getBoundingClientRect(), x = event.clientX - rect.left, y = event.clientY - rect.top;
      const tip = flipArrow.position.clone().add(new THREE.Vector3(0, 1, 0).applyQuaternion(flipArrow.quaternion).multiplyScalar(flipAt.length));
      const [ax, ay] = toPixels(flipArrow.position), [bx, by] = toPixels(tip), dx = bx - ax, dy = by - ay, span = dx * dx + dy * dy;
      const t = span > 0 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / span)) : 0;
      if (flipState?.mate && t < 0.6) return false;      // a mate's arrow stands on the spot just clicked: a click there is another pick; only its head turns the part over
      return Math.hypot(x - (ax + t * dx), y - (ay + t * dy)) <= 12;
    };
    // The handle: what an Extrude, Rib, Base flange or Emboss will grow by (LibraryWorkspace resolves the plane and sends `mt-direction-arrow`, model coordinates in metres), or
    // the size of a Fillet, Chamfer or Shell (the panel sends `mt-value-handle`). It is drawn over the view as a thin dotted line, a small open arrow head and a ring with a dot,
    // in the accent colour; the ring grows with a halo under the pointer and fills while it is dragged, and the value shows in a pill then. Dragging reports `mt-direction-drag`
    // (metres along the plane normal) or `mt-value-drag` (metres), and the panel's field follows.
    const handleLayer = document.createElement('div');
    handleLayer.className = 'view-handle'; handleLayer.style.display = 'none';
    handleLayer.innerHTML = '<svg width="100%" height="100%" aria-hidden="true"><line class="vh-line"/><circle class="vh-origin" r="2.2"/><path class="vh-head"/><path class="vh-ruler"/><g class="vh-ring"><circle class="vh-halo" r="13"/><circle class="vh-outer" r="6"/><circle class="vh-core" r="1.9"/></g><g class="vh-pill"><rect height="19" rx="9.5"/><text/></g></svg>';
    container.appendChild(handleLayer);
    // Audit PF-032 (2026-12-08): a second arrow for Direction 2 or a mid plane (the other way from the plane), dragged like the first
    handleLayer.querySelector('svg').insertAdjacentHTML('afterbegin', '<g class="vh-second" style="display:none"><line class="vh-line"/><path class="vh-head"/><circle class="vh-outer2" r="5.5"/></g>');
    const vh2 = { group: handleLayer.querySelector('.vh-second'), line: handleLayer.querySelector('.vh-second .vh-line'), head: handleLayer.querySelector('.vh-second .vh-head'), ring: handleLayer.querySelector('.vh-outer2') };
    const vh = { line: handleLayer.querySelector('.vh-line'), origin: handleLayer.querySelector('.vh-origin'), head: handleLayer.querySelector('.vh-head'), ruler: handleLayer.querySelector('.vh-ruler'), ring: handleLayer.querySelector('.vh-ring'),
      outer: handleLayer.querySelector('.vh-outer'), halo: handleLayer.querySelector('.vh-halo'), core: handleLayer.querySelector('.vh-core'), pill: handleLayer.querySelector('.vh-pill'),
      pillRect: handleLayer.querySelector('.vh-pill rect'), pillText: handleLayer.querySelector('.vh-pill text') };
    // TG-109 (2026-12-09): the arc of a rotate handle (Place's angle about its hinge): the circle round the hinge axis, about 70 pixels across the
    // view from its centre, drawn dashed; the ring sits on it at the angle (0 where the circle starts, turning right-handed about the axis)
    handleLayer.querySelector('svg').insertAdjacentHTML('afterbegin', '<path class="vh-arc"/>');
    const vhArc = handleLayer.querySelector('.vh-arc');
    const arcRing = () => {
      const axis = handle.arc.axis, centre = handle.anchor, radius = 70 / pixelsPerMetre(centre);
      const seed = Math.abs(axis.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0);
      const u = seed.clone().sub(axis.clone().multiplyScalar(seed.dot(axis))).normalize(), v = axis.clone().cross(u);
      const at = degrees => { const t = THREE.MathUtils.degToRad(degrees); return toPixels(centre.clone().addScaledVector(u, radius * Math.cos(t)).addScaledVector(v, radius * Math.sin(t))); };
      const points = Array.from({ length: 49 }, (_, k) => at(k * 7.5));
      return { path: points.map(([x, y], k) => `${k ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join(''), ring: at(Number.isFinite(handle.value) ? handle.value : 0) };
    };
    let handle = null, handleDrag = null, handleHot = false, pillEdit = null;   // pillEdit: the box typed into over the value pill   // handle: { kind: 'axis' | 'screen', ... } while one is shown
    const UNIT_M = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254, ft: 0.3048 };
    const showLength = metres => lengthShown(metres, { units: displayUnit.current, decimals: displayDecimals.current, dual: getValues()['design.dualUnits'], fractions: Number(getValues()['design.inchFractions']) || 0, feetInches: getValues()['design.feetInches'] });   // PF-062: dual units, fractions      // the one formatter, at the document's decimals (audit X-002)
    const pixelsPerMetre = point => Math.max(container.clientHeight, 1) / (camera.isOrthographicCamera ? viewHeight() : 2 * camera.position.distanceTo(point) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
    const toPixels = point => { const p = point.clone().project(camera); return [(p.x + 1) / 2 * container.clientWidth, (1 - p.y) / 2 * container.clientHeight]; };
    const onGrowthArrow = event => {
      const detail = event.detail;
      if (!detail?.origin || !detail?.direction) { if (handle?.kind === 'axis') handle = null; drawHandle(); return; }
      const [ox, oy, oz] = detail.origin, [dx, dy, dz] = detail.direction, [nx, ny, nz] = detail.normal || detail.direction;
      const typed = Number.isFinite(detail.length) && detail.length > 1e-6 ? detail.length : null, length = typed ?? viewHeight() * 0.16;
      const direction = new THREE.Vector3(dx, dz, -dy).normalize(), origin = new THREE.Vector3(ox, oz, -oy);
      handle = { kind: 'axis', origin, axis: new THREE.Vector3(nx, nz, -ny).normalize(), tip: origin.clone().addScaledVector(direction, length), length };
      if (Number.isFinite(detail.length2)) { const back = Math.max(detail.length2, 1e-6); handle.length2 = detail.length2; handle.tip2 = origin.clone().addScaledVector(direction, -back); handle.sign2 = -Math.sign(direction.dot(handle.axis)) || -1; }   // PF-032
      drawHandle();
    };
    const onValueHandle = event => {
      const detail = event.detail;
      // gone: whichever kind the panel sent (a size along a direction is a 'normal' handle: a pattern's spacing stayed at the origin after OK, sketch
      // pass 6), but not Press pull's own face arrow
      if (!detail?.anchor || !Number.isFinite(detail.value)) { if (handle?.kind === 'screen' || (handle?.kind === 'normal' && !handle.face)) handle = null; drawHandle(); return; }
      const [x, y, z] = detail.anchor;
      const anchor = new THREE.Vector3(x, z, -y);
      if (detail.direction) {   // a size along a face's normal (Press pull): the arrow lies on that line in the model, so it turns with the model; the value is the signed distance along it
        const [nx, ny, nz] = detail.direction;
        handle = { kind: 'normal', origin: anchor, anchor, axis: new THREE.Vector3(nx, nz, -ny).normalize(), value: detail.value, name: detail.name };
        drawHandle(); return;
      }
      handle = { kind: 'screen', anchor, value: detail.value, name: detail.name, min: detail.min ?? 1e-6, max: detail.max, unit: detail.unit };   // unit 'deg': an angle, dragged half a degree a pixel
      // TG-109 (2026-12-09): an angle about a hinge (Place, Place many) is an arc round the hinge axis; the ring sits on it at the angle and is dragged round it
      if (detail.unit === 'deg' && Array.isArray(detail.arc?.axis)) { const [ax, ay, az] = detail.arc.axis; handle.arc = { axis: new THREE.Vector3(ax, az, -ay).normalize() }; }
      drawHandle();
    };
    const openPanelRect = () => {   // the open module panel in view pixels: a ring under it cannot be reached by the mouse
      const panel = document.querySelector('.module-form'), view = container.getBoundingClientRect();
      if (!panel || panel.offsetParent === null) return null;
      const box = panel.getBoundingClientRect();
      return box.width && box.height ? { left: box.left - view.left, top: box.top - view.top, right: box.right - view.left, bottom: box.bottom - view.top } : null;
    };
    const drawHandle = () => {
      if (!handle) { handleLayer.style.display = 'none'; return; }
      if (handle.kind === 'normal') {   // the tip sits at the value along the axis, at least a visible length, and follows the pointer while it is dragged
        const shown = Math.max(Math.abs(handle.value), viewHeight() * 0.09) * (handle.value < 0 ? -1 : 1);
        handle.tip = handle.origin.clone().addScaledVector(handle.axis, handleDrag ? (handle.dragLength ?? handle.value) + (handleDrag.lead || 0) : shown);
      }
      const along = handle.kind === 'axis' || handle.kind === 'normal';
      const from = along ? toPixels(handle.origin) : toPixels(handle.anchor);
      const arc = handle.arc ? arcRing() : null;   // TG-109: the ring on the arc round the hinge, at the angle
      vhArc.setAttribute('d', arc ? arc.path : '');
      const to = along ? toPixels(handle.tip) : arc ? arc.ring : placeScreenHandle(from, [container.clientWidth, container.clientHeight], openPanelRect());
      handle.tipPixels = to;
      const hot = handleHot || handleDrag, radius = handleDrag ? 7.5 : handleHot ? 7 : 6;
      const dx = to[0] - from[0], dy = to[1] - from[1], size = Math.hypot(dx, dy) || 1, ux = dx / size, uy = dy / size;
      handleLayer.style.display = '';
      handleLayer.classList.toggle('hot', Boolean(handleHot)); handleLayer.classList.toggle('dragging', Boolean(handleDrag));
      vh.line.setAttribute('x1', from[0]); vh.line.setAttribute('y1', from[1]); vh.line.setAttribute('x2', to[0] - ux * (radius + 1)); vh.line.setAttribute('y2', to[1] - uy * (radius + 1));
      vh.origin.setAttribute('cx', from[0]); vh.origin.setAttribute('cy', from[1]);
      const tipX = to[0] - ux * (radius + 2.5), tipY = to[1] - uy * (radius + 2.5), back = 5.5, wing = 3.4;   // a small open head, just short of the ring
      vh.head.setAttribute('d', size > 26 ? `M${tipX - ux * back - uy * wing} ${tipY - uy * back + ux * wing}L${tipX} ${tipY}L${tipX - ux * back + uy * wing} ${tipY - uy * back - ux * wing}` : '');
      // PF-015: a face being dragged (or typed for) shows a ruler from the face to the distance: ticks every 0.5, 1, 2, 5 mm ... as the zoom allows
      if (handle.face && handle.kind === 'normal') { const step = toPixels(handle.origin.clone().addScaledVector(handle.axis, 0.001)); vh.ruler.setAttribute('d', rulerPath(from, [(step[0] - from[0]) * 1000, (step[1] - from[1]) * 1000], handle.dragLength ?? handle.value ?? 0)); }
      else vh.ruler.setAttribute('d', '');
      vh.ring.setAttribute('transform', `translate(${to[0]} ${to[1]})`);
      vh.outer.setAttribute('r', radius);
      handle.tip2Pixels = handle.kind === 'axis' && handle.tip2 ? toPixels(handle.tip2) : null;   // PF-032: the second arrow, the other way
      vh2.group.style.display = handle.tip2Pixels ? '' : 'none';
      if (handle.tip2Pixels) { const [bx, by] = handle.tip2Pixels, ex = bx - from[0], ey = by - from[1], span = Math.hypot(ex, ey) || 1, vx = ex / span, vy = ey / span, hx = bx - vx * 8, hy = by - vy * 8;
        vh2.line.setAttribute('x1', from[0]); vh2.line.setAttribute('y1', from[1]); vh2.line.setAttribute('x2', bx - vx * 6.5); vh2.line.setAttribute('y2', by - vy * 6.5);
        vh2.head.setAttribute('d', span > 26 ? `M${hx - vx * 5.5 - vy * 3.4} ${hy - vy * 5.5 + vx * 3.4}L${hx} ${hy}L${hx - vx * 5.5 + vy * 3.4} ${hy - vy * 5.5 - vx * 3.4}` : '');
        vh2.ring.setAttribute('cx', bx); vh2.ring.setAttribute('cy', by); }
      const metres = handleDrag ? (handle.kind === 'axis' ? handle.dragLength : handle.kind === 'normal' ? handle.dragLength ?? handle.value : handle.value) : handle.kind === 'axis' ? handle.length : handle.value;
      const text = !Number.isFinite(metres) ? '' : handle.unit === 'count' ? `×${Math.round(metres)}` : handle.unit === 'scale' ? `${Number(metres.toFixed(2))}×` : handle.unit === 'deg' ? `${Math.round(metres)}°` : showLength(Math.abs(metres));
      vh.pill.style.display = text && !pillEdit ? '' : 'none';      // the value always shows beside the handle; a click on it, or a number typed, edits it
      handle.pillBox = text && !pillEdit ? { x: to[0] + 14, y: to[1] - 9.5, w: text.length * 6.6 + 18, h: 19 } : (pillEdit ? handle.pillBox : null);
      if (text && !pillEdit) {
        const width = text.length * 6.6 + 18;
        vh.pillText.textContent = text; vh.pillText.setAttribute('x', to[0] + 14 + width / 2); vh.pillText.setAttribute('y', to[1] + 4); vh.pillText.setAttribute('text-anchor', 'middle');
        vh.pillRect.setAttribute('x', to[0] + 14); vh.pillRect.setAttribute('y', to[1] - 9.5); vh.pillRect.setAttribute('width', width);
      }
    };
    // F-m: the orbs of a feature pattern (the panel sends `mt-pattern-orbs`, model coordinates in metres): one small orb per instance over the view; a click on one sends
    // `mt-pattern-orb-click` and the panel toggles that instance in its skip list. A skipped instance is a dashed hollow orb with a cross; the original is a filled dot that does nothing.
    const orbLayer = document.createElement('div');
    orbLayer.className = 'pattern-orbs'; orbLayer.style.display = 'none'; orbLayer.setAttribute('aria-label', 'Pattern instances: click one to skip it');
    container.appendChild(orbLayer);
    let orbItems = [];
    const onPatternOrbs = event => {
      const detail = event.detail;
      orbLayer.replaceChildren(); orbItems = [];
      if (!detail?.orbs?.length) { orbLayer.style.display = 'none'; return; }
      for (const orb of detail.orbs) {
        const el = document.createElement('button');
        el.type = 'button'; el.className = `pattern-orb${orb.skipped ? ' skipped' : ''}${orb.seed ? ' seed' : ''}`; el.dataset.orb = String(orb.index);
        el.title = orb.seed ? 'The original: it stays' : `Instance ${orb.index}: click to ${orb.skipped ? 'bring it back' : 'skip it'}`;
        el.setAttribute('aria-label', orb.seed ? 'Original instance' : `${orb.skipped ? 'Skipped' : 'Instance'} ${orb.index}`); el.setAttribute('aria-pressed', String(Boolean(orb.skipped)));
        el.innerHTML = orb.skipped ? '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M6.5 6.5L13.5 13.5M6.5 13.5L13.5 6.5"/></svg>' : '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8"/></svg>';
        if (!orb.seed && detail.editable !== false) el.addEventListener('pointerdown', down => { down.stopPropagation(); down.preventDefault(); window.dispatchEvent(new CustomEvent('mt-pattern-orb-click', { detail: { index: orb.index } })); });
        else el.disabled = true;
        orbLayer.appendChild(el); orbItems.push({ el, point: new THREE.Vector3(orb.at[0], orb.at[2], -orb.at[1]) });
      }
      orbLayer.style.display = '';
      drawOrbs();
    };
    const drawOrbs = () => {
      if (!orbItems.length) return;
      for (const item of orbItems) { const [x, y] = toPixels(item.point); item.el.style.transform = `translate(${x - 10}px, ${y - 10}px)`; }
    };
    window.addEventListener('mt-pattern-orbs', onPatternOrbs);
    // The Chat's question cards (chat/QuestionCard.jsx): amber markers for an option's places while it is hovered or chosen, and numbered
    // pins for the places the person pointed at. Points come in model coordinates, metres; the markers follow the camera like the orbs.
    const questionLayer = document.createElement('div');
    questionLayer.className = 'question-marks'; questionLayer.setAttribute('aria-hidden', 'true');
    container.appendChild(questionLayer);
    let questionItems = [];
    const drawQuestionMarks = () => {
      for (const item of questionItems) { const [x, y] = toPixels(item.point); item.el.style.transform = `translate(${x - 9}px, ${y - 9}px)`; }
    };
    const onQuestionMarks = event => {
      questionLayer.replaceChildren(); questionItems = [];
      for (const mark of event.detail?.marks || []) {
        if (!Array.isArray(mark.at) || mark.at.length !== 3) continue;
        const el = document.createElement('span');
        el.className = `question-mark ${mark.kind === 'pick' ? 'pick' : 'preview'}`; el.textContent = mark.label || '';
        questionLayer.appendChild(el); questionItems.push({ el, point: toThreePoint(mark.at) });
      }
      drawQuestionMarks(); wake?.();
    };
    window.addEventListener('mt-question-marks', onQuestionMarks);
    // A fillet's radius per edge (Audit PF-007, 2026-12-08): a box beside each picked edge, as SolidWorks' Multiple radius callouts. The panel sends
    // `mt-pick-callouts` ({ items: [{ index, at (model axes, metres), label, value }] }); Enter in a box, or leaving it, sends `mt-pick-callout-value`
    // ({ index, text }) and the panel writes that edge's radius. A box being typed in keeps its text when the list comes again.
    const calloutLayer = document.createElement('div');
    calloutLayer.className = 'pick-callouts'; calloutLayer.setAttribute('role', 'group'); calloutLayer.setAttribute('aria-label', 'Radius of each picked edge');
    container.appendChild(calloutLayer);
    let calloutItems = [];
    const drawCallouts = () => { for (const item of calloutItems) { const [x, y] = toPixels(item.point); item.el.style.transform = `translate(${x + 12}px, ${y - 30}px)`; } };
    const onCallouts = event => {
      const items = (event.detail?.items || []).filter(item => Array.isArray(item.at) && item.at.length === 3);
      while (calloutItems.length > items.length) calloutItems.pop().el.remove();
      items.forEach((item, index) => {
        let row = calloutItems[index];
        if (!row) {
          const el = document.createElement('label'), name = document.createElement('span'), box = document.createElement('input');
          el.className = 'pick-callout'; box.spellcheck = false;
          el.append(name, box); calloutLayer.appendChild(el);
          const send = () => { if (box.dataset.edited) { delete box.dataset.edited; window.dispatchEvent(new CustomEvent('mt-pick-callout-value', { detail: { index: Number(el.dataset.index), text: box.value } })); } };
          box.addEventListener('input', () => { box.dataset.edited = '1'; });
          box.addEventListener('keydown', key => { key.stopPropagation(); if (key.key === 'Enter') { key.preventDefault(); send(); box.blur(); } else if (key.key === 'Escape') { delete box.dataset.edited; box.blur(); } });
          box.addEventListener('blur', send);
          el.addEventListener('pointerdown', down => down.stopPropagation());   // a click in the box is not a pick in the view
          row = { el, name, box }; calloutItems[index] = row;
        }
        row.el.dataset.index = String(item.index); row.name.textContent = item.label || `Edge ${item.index + 1}`;
        row.box.setAttribute('aria-label', `${item.label || `Edge ${item.index + 1}`} radius`);
        if (document.activeElement !== row.box) row.box.value = item.value || '';
        row.point = toThreePoint(item.at);
      });
      drawCallouts(); wake?.();
    };
    window.addEventListener('mt-pick-callouts', onCallouts);
    const featurePills = attachFeaturePills({ container, place: at => toPixels(toThreePoint(at)) });   // Instant3D pills (audit PF-014)
    const viewDimensions = attachViewDimensions({ container, place: at => toPixels(toThreePoint(at)), wake });   // a hole's edge distances (audit PF-026)
    const pickOverlay = attachPickOverlay({ container, place: at => toPixels(toThreePoint(at)), wake });   // tool guide batch D
    const sizeGrowthArrow = () => { drawHandle(); drawOrbs(); drawQuestionMarks(); featurePills.draw(); viewDimensions.draw(); pickOverlay.draw(); drawCallouts(); };   // called every frame, so the handle, the orbs and the question marks follow the camera
    // The guide drawn as a smooth line through its dots (a Catmull-Rom curve, close to how the kernel interpolates the points); it follows a dot while that is dragged,
    // and the real curve and the body rebuild when the dot is let go.
    const guideLines = new THREE.Group(); scene.add(guideLines);
    const guideLineMaterial = new THREE.LineBasicMaterial({ color: 0x38b6ff, depthTest: false, transparent: true, opacity: 0.7 });
    const drawGuideLine = (standIn = false) => {
      guideLines.children.slice().forEach(line => { line.geometry.dispose(); guideLines.remove(line); });
      const byCurve = new Map();
      for (const row of guideRows) {
        const dot = row.at && guideDots.children.find(item => item.userData.guidePoint === row.name);
        if (dot) byCurve.set(row.curve, [...(byCurve.get(row.curve) || []), dot.position.clone()]);
      }
      for (const [curve, points] of byCurve) {
        if (points.length < 2) continue;
        const real = standIn ? null : curveSamples(window.mtGuideTrace, curve, points.map(point => [point.x, -point.z, point.y]));      // the kernel's curve when it matches the points; a stand-in line while a dot is dragged
        const samples = real ? real.map(toThreePoint) : points.length === 2 ? points : new THREE.CatmullRomCurve3(points, false, 'centripetal').getPoints(points.length * 24);
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(samples), guideLineMaterial); line.renderOrder = 9; guideLines.add(line);
      }
    };
    let guideRows = [], guideChosen = null;   // every point of every guide in list order (a point that is not plain numbers has no spot); the dot picked, if any
    const paintGuide = () => { guideDots.children.forEach(dot => { dot.material = dot.userData.guidePoint === guideChosen ? guideChosenMaterial : dot.userData.guideFree ? guideMaterial : guideHollowMaterial; }); };
    const onGuidePoints = event => {
      guideDots.clear(); guideRows = event.detail?.points || []; if (!guideRows.some(row => row.name === guideChosen)) guideChosen = null;
      for (const row of guideRows) {
        if (!row.at) continue;
        const dot = new THREE.Mesh(guideRing, guideMaterial); dot.position.copy(toThreePoint(row.at)); dot.userData.guidePoint = row.name; dot.userData.guideCurve = row.curve; dot.userData.guideFree = row.free !== false; dot.renderOrder = 10; guideDots.add(dot);
      }
      paintGuide(); drawGuideLine(); scaleMarkers(); wake?.();
    };
    const onGuideTrace = () => { if (guideRows.length) { drawGuideLine(); wake?.(); } };
    window.addEventListener('mt-guide-trace', onGuideTrace);
    window.addEventListener('mt-guide-points', onGuidePoints);
    // Dragging a guide dot (F-h step 2): a press on a dot takes the pointer, the dot follows it on the plane through itself that faces the camera, and letting go reports the new spot
    // (model coordinates, metres) as `mt-guide-move`; the dialog writes it into the point module. The curve and the body rebuild after that, not during the drag.
    let guideDrag = null;
    const guideRay = new THREE.Raycaster(), guidePlane = new THREE.Plane(), guideHit = new THREE.Vector3(), guideNdc = new THREE.Vector2();
    const guideAim = event => { const box = renderer.domElement.getBoundingClientRect(); guideNdc.set(((event.clientX - box.left) / box.width) * 2 - 1, -((event.clientY - box.top) / box.height) * 2 + 1); guideRay.setFromCamera(guideNdc, camera); };
    const guideDown = event => {
      if (event.button !== 0 || !guideDots.children.length) return;
      guideAim(event);
      const radius = dot => (camera.isOrthographicCamera ? viewHeight() : 2 * camera.position.distanceTo(dot.position) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) / Math.max(container.clientHeight, 1) * 10;   // a 10 px target
      let best = null;
      for (const dot of guideDots.children) { const gap = guideRay.ray.distanceToPoint(dot.position); if (gap <= radius(dot) && (!best || gap < best.gap)) best = { dot, gap }; }
      if (!best) return;
      guidePlane.setFromNormalAndCoplanarPoint(camera.getWorldDirection(new THREE.Vector3()).negate(), best.dot.position);
      if (!best.dot.userData.guideFree) {      // a point written as an expression is not moved by dragging (that would replace the expression): it can be picked and removed
        guideChosen = best.dot.userData.guidePoint; if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) document.activeElement.blur(); paintGuide(); wake(); event.stopPropagation(); event.preventDefault(); return;
      }
      guideDrag = { dot: best.dot, moved: false, start: best.dot.position.clone() };
      controls.enabled = false; event.stopPropagation(); event.preventDefault();
      try { renderer.domElement.setPointerCapture(event.pointerId); } catch { /* no active pointer: a scripted event */ }
    };
    const guideMove = event => {
      if (!guideDrag) return;
      guideAim(event);
      if (guideRay.ray.intersectPlane(guidePlane, guideHit)) { guideDrag.dot.position.copy(guideHit); guideDrag.moved = true; drawGuideLine(true); wake(); }
    };
    const guideUp = () => {
      if (!guideDrag) return;
      const { dot, moved } = guideDrag; guideDrag = null; controls.enabled = true;
      if (!moved) { guideChosen = dot.userData.guidePoint; if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) document.activeElement.blur(); paintGuide(); wake(); }      // a press without a drag picks the dot: Delete then takes the point out of its guide
      if (moved) window.dispatchEvent(new CustomEvent('mt-guide-move', { detail: { name: dot.userData.guidePoint, at: [dot.position.x, -dot.position.z, dot.position.y] } }));
    };
    const guideKey = event => {
      if (event.key !== 'Delete' || !guideChosen || /^(INPUT|TEXTAREA|SELECT)$/.test(event.target?.tagName || '')) return;
      const dot = guideDots.children.find(row => row.userData.guidePoint === guideChosen);
      if (!dot) return;
      event.preventDefault(); event.stopPropagation();
      window.dispatchEvent(new CustomEvent('mt-guide-remove', { detail: { curve: dot.userData.guideCurve, name: guideChosen } }));
      guideChosen = null;
    };
    const guideDouble = event => {      // a double click on the line between two neighbouring dots of a guide adds a point there
      if (!guideDots.children.length) return;
      const box = renderer.domElement.getBoundingClientRect(), mouse = [event.clientX - box.left, event.clientY - box.top], spot = new THREE.Vector3();
      const px = v => { spot.copy(v).project(camera); return [(spot.x + 1) / 2 * box.width, (1 - spot.y) / 2 * box.height]; };
      for (const dot of guideDots.children) {      // a double click on a hollow dot (a point written as an expression) writes its computed spot as plain numbers, so it can be dragged
        if (dot.userData.guideFree) continue;
        const [dx, dy] = px(dot.position);
        if (Math.hypot(mouse[0] - dx, mouse[1] - dy) <= 10) {
          event.preventDefault(); event.stopPropagation();
          window.dispatchEvent(new CustomEvent('mt-guide-move', { detail: { name: dot.userData.guidePoint, at: [dot.position.x, -dot.position.z, dot.position.y] } }));
          return;
        }
      }
      let best = null;
      guideRows.forEach((row, index) => {
        const next = guideRows[index + 1];
        if (!next || !row.at || !next.at || next.curve !== row.curve) return;
        const a = toThreePoint(row.at), b = toThreePoint(next.at), [ax, ay] = px(a), [bx, by] = px(b), dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
        if (len2 < 1) return;
        const t = Math.max(0, Math.min(1, ((mouse[0] - ax) * dx + (mouse[1] - ay) * dy) / len2)), gap = Math.hypot(mouse[0] - ax - t * dx, mouse[1] - ay - t * dy);
        if (gap <= 10 && (!best || gap < best.gap)) best = { gap, row, t };
      });
      if (!best) return;
      const next = guideRows[guideRows.indexOf(best.row) + 1], at = best.row.at.map((value, axis) => value + (next.at[axis] - value) * best.t);
      event.preventDefault(); event.stopPropagation();
      window.dispatchEvent(new CustomEvent('mt-guide-insert', { detail: { curve: best.row.curve, after: best.row.name, at } }));
    };
    renderer.domElement.addEventListener('dblclick', guideDouble, true); window.addEventListener('keydown', guideKey, true);
    renderer.domElement.addEventListener('pointerdown', guideDown, true);
    window.addEventListener('pointermove', guideMove); window.addEventListener('pointerup', guideUp);
    window.addEventListener('mt-direction-arrow', onGrowthArrow); window.addEventListener('mt-value-handle', onValueHandle);
    const rayAt = event => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.setFromCamera(pointer, camera);
      return raycaster.ray;
    };
    const overHandle = event => {
      if (!handle?.tipPixels) return false;
      const rect = container.getBoundingClientRect();
      return Math.hypot(event.clientX - rect.left - handle.tipPixels[0], event.clientY - rect.top - handle.tipPixels[1]) < 14 || overSecond(event);
    };
    const overSecond = event => {   // PF-032: the second arrow's ring
      if (!handle?.tip2Pixels) return false;
      const rect = container.getBoundingClientRect();
      return Math.hypot(event.clientX - rect.left - handle.tip2Pixels[0], event.clientY - rect.top - handle.tip2Pixels[1]) < 12;
    };
    // The point on the axis line nearest the mouse ray, as a signed distance from the plane.
    const axisDistance = event => {
      const ray = rayAt(event), w = handle.origin.clone().sub(ray.origin), a = handle.axis, d = ray.direction;
      const b = a.dot(d), denom = 1 - b * b;
      if (denom < 1e-4) return null;   // looking straight along the axis: no way to tell
      return (b * d.dot(w) - a.dot(w)) / denom;
    };
    // The extrude arrow's tip sticks to a face of the model (its bounding box, in model coordinates: three's (x, y, z) is the model's (x, -z, y)); Alt frees it.
    const snapToFaces = (distance, event) => {
      if (distance === null || event.altKey || !handle?.origin) return distance;
      const box = getModelExtent(), o = handle.origin, a = handle.axis;
      return snapAxisDistance(box ? [o.x, -o.z, o.y] : [0, 0, 0], box ? [a.x, -a.z, a.y] : [0, 0, 1], distance, box, 10 / pixelsPerMetre(handle.tip || handle.origin), false, handle.stops || []);
    };
    // The flat faces of the visible bodies that stand square to the arrow, as distances along it (found once, when the drag starts).
    const faceStopsOf = own => {   // own: the mesh whose face is being dragged: only the places ahead of its face count (inwards the opposite face would collapse it)
      const o = handle.origin, a = handle.axis, flat = [], ownFlat = [], point = new THREE.Vector3(); let total = 0;
      for (const mesh of nativeMeshes.values()) {
        if (!mesh.visible || !mesh.userData.objectId) continue;
        const pos = mesh.geometry.getAttribute('position'); total += pos.count;
        if (total > 1500000) return [];   // a model this big keeps the box stops only: a drag must not wait
        const index = mesh.geometry.index, corners = index ? index.count : pos.count, list = new Array(corners * 3);      // triangles in order, whether or not the mesh is indexed
        for (let i = 0; i < corners; i++) { point.fromBufferAttribute(pos, index ? index.getX(i) : i).applyMatrix4(mesh.matrixWorld); list[i * 3] = point.x; list[i * 3 + 1] = point.y; list[i * 3 + 2] = point.z; }
        (mesh === own ? ownFlat : flat).push(list);
      }
      const stops = axisFaceStops(flat, [o.x, o.y, o.z], [a.x, a.y, a.z]);
      if (ownFlat.length) stops.push(...axisFaceStops(ownFlat, [o.x, o.y, o.z], [a.x, a.y, a.z]).filter(stop => stop > 2e-4));
      // the arrow's own preview body ends where the arrow is: that face is not a place to stop at
      return stops.filter(stop => !Number.isFinite(handle.value) || Math.abs(stop - handle.value) > 2e-4);
    };
    // DM-111: the face of a body the drag ended on, when it ended on one of the stops: { meshId, face, point, direction } (metres, model axes).
    const stopFace = (done, metres) => {
      if (!(handle?.stops || []).some(stop => Math.abs(stop - metres) < 6e-5)) return null;
      const bodies = [...nativeMeshes.values()].filter(mesh => mesh.visible && mesh.userData.objectId), corner = new THREE.Vector3();
      const lists = bodies.map(mesh => { const pos = mesh.geometry.getAttribute('position'), index = mesh.geometry.index, list = []; for (let i = 0; i < (index ? index.count : pos.count); i++) { corner.fromBufferAttribute(pos, index ? index.getX(i) : i).applyMatrix4(mesh.matrixWorld); list.push(corner.x, -corner.z, corner.y); } return list; });
      const found = faceAtStop(lists, done.point, done.direction, metres), mesh = found && bodies[found.mesh], face = mesh ? faceIndexOf(mesh.userData.preview?.face_ends, found.triangle) : -1;
      return face >= 0 ? { meshId: mesh.userData.objectId, face, point: found.point, direction: done.direction } : null;
    };
    // F10: the picked face slides with the drag (its blue glow moves along the normal) so the move can be seen before it is written.
    const faceGhost = metres => {
      const item = picks[0]?.item, parent = item?.parent;
      if (!item?.object || !parent) return;
      if (!metres || !handle?.axis) item.object.position.set(0, 0, 0);
      else { parent.updateWorldMatrix(true, false); item.object.position.copy(handle.axis).transformDirection(parent.matrixWorld.clone().invert()).multiplyScalar(metres / (parent.getWorldScale(new THREE.Vector3()).x || 1)); }
      item.object.updateMatrix?.(); wake();
    };
    const growthDown = event => {
      if (event.button !== 0 || handleDrag || orbLayer.contains(event.target) || !overHandle(event)) return;   // an orb on the handle's ring is the orb's
      event.stopPropagation(); event.preventDefault();
      handleDrag = { pointerId: event.pointerId, startX: event.clientX, startY: event.clientY, startValue: handle.value, second: overSecond(event) && !(Math.hypot(event.clientX - container.getBoundingClientRect().left - handle.tipPixels[0], event.clientY - container.getBoundingClientRect().top - handle.tipPixels[1]) < 14), ...(handle.face?.solid ? { face: handle.face } : {}) }; controls.enabled = false;   // PF-015: a face's own arrow
      if (handle.kind === 'normal') handleDrag.lead = handle.tip.clone().sub(handle.origin).dot(handle.axis) - handle.value;      // an arrow drawn longer than its value is moved from where it is: a 7 mm pull gave 21 mm (2026-12-14)
      handle.stops = handle.kind === 'axis' && !event.altKey ? faceStopsOf() : handle.face?.solid && !handle.face.round ? faceStopsOf(nativeMeshes.get(handle.face.id)) : [];
      renderer.domElement.setPointerCapture?.(event.pointerId); renderer.domElement.style.cursor = handle.kind === 'axis' || handle.kind === 'normal' ? 'ns-resize' : 'ew-resize'; drawHandle();
    };
    const growthMove = event => {
      if (handleDrag && !handleDrag.moved && Math.hypot(event.clientX - handleDrag.startX, event.clientY - handleDrag.startY) < 4) { event.stopPropagation(); return; }   // PF-033: a click is not a drag
      if (handleDrag) handleDrag.moved = true;
      if (!handleDrag) { if (handle) { const over = overHandle(event); if (over !== handleHot) { handleHot = over; drawHandle(); } renderer.domElement.style.cursor = over ? (handle.kind === 'axis' || handle.kind === 'normal' ? 'ns-resize' : 'ew-resize') : pointPick ? 'crosshair' : 'grab'; } return; }
      event.stopPropagation();
      if (handle.kind === 'axis' && handleDrag.second) {   // PF-032: Direction 2 (or the other half of a mid plane): how far it goes the other way
        const distance = axisDistance(event);
        if (distance !== null) window.dispatchEvent(new CustomEvent('mt-direction-drag', { detail: { length: Math.max(0, distance * handle.sign2), second: true } }));
      } else if (handle.kind === 'axis') {
        const distance = snapToFaces(axisDistance(event), event);   // sticks to a face of the model; Alt frees it
        if (distance !== null) { handle.dragLength = distance; window.dispatchEvent(new CustomEvent('mt-direction-drag', { detail: { length: distance } })); drawHandle(); }
      } else if (handle.kind === 'normal') {
        let distance = axisDistance(event);
        if (distance !== null) distance -= handleDrag.lead || 0;
        if (handle.face && distance !== null) {   // F10: a face being dragged: it steps and sticks to other faces (Alt frees it); no dialog field is involved
          distance = snapFaceDistance(distance - (handleDrag.offset || 0), { stops: handle.stops || [], reach: 10 / pixelsPerMetre(handle.origin), free: event.altKey });
          handle.dragLength = distance; handle.value = distance; faceGhost(distance); drawHandle(); return;
        }
        if (distance !== null) { handle.dragLength = distance; handle.value = distance; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, metres: distance } })); drawHandle(); }
      } else {
        if (handle.unit === 'count') {   // a pattern's count: one more every 28 pixels
          const count = Math.min(handle.max ?? 512, Math.max(handle.min ?? 1, Math.round(handleDrag.startValue + (event.clientX - handleDrag.startX) / 28)));
          handle.value = count; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, count } })); drawHandle(); return;
        }
        if (handle.unit === 'scale') {   // a ratio (a sweep's end scale): every 100 pixels doubles or halves it
          const scale = Math.min(handle.max ?? 100, Math.max(handle.min ?? 0.01, handleDrag.startValue * 2 ** ((event.clientX - handleDrag.startX) / 100)));
          handle.value = scale; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, scale } })); drawHandle(); return;
        }
        if (handle.unit === 'deg' && handle.arc) {   // TG-109: round the hinge, the turn the pointer makes about the arc's centre, in steps of 5 deg (Alt frees it)
          const rect = container.getBoundingClientRect(), now = [event.clientX - rect.left, event.clientY - rect.top];
          const last = handleDrag.last || [handleDrag.startX - rect.left, handleDrag.startY - rect.top];
          const facing = handle.arc.axis.dot(camera.position.clone().sub(handle.anchor)) >= 0 ? 1 : -1;
          handleDrag.turned = (handleDrag.turned || 0) + arcDegrees(toPixels(handle.anchor), last, now, facing); handleDrag.last = now;
          const degrees = Math.min(handle.max ?? 360, Math.max(handle.min ?? -360, snapDegrees(handleDrag.startValue + handleDrag.turned, ARC_SNAP_DEGREES, event.altKey)));
          handle.value = degrees; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, degrees } })); drawHandle(); return;
        }
        if (handle.unit === 'deg') {
          const degrees = Math.min(handle.max ?? 360, Math.max(handle.min, handleDrag.startValue + (event.clientX - handleDrag.startX) * 0.5));
          handle.value = degrees; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, degrees } })); drawHandle(); return;
        }
        const metres = Math.max(handle.min, handleDrag.startValue + (event.clientX - handleDrag.startX) / pixelsPerMetre(handle.anchor));
        handle.value = metres; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, metres } })); drawHandle();
      }
    };
    const growthUp = event => {
      if (!handleDrag) return;
      event.stopPropagation(); renderer.domElement.releasePointerCapture?.(handleDrag.pointerId);
      if (handleDrag.face) {   // F10: let go of a dragged face: one line of MT is written or edited (LibraryWorkspace listens); the model is rebuilt from it
        const done = handleDrag.face, metres = handle?.dragLength ?? 0, stop = stopFace(done, metres);
        faceGhost(0); handle = null;
        if (Math.abs(metres) > 1e-9) window.dispatchEvent(new CustomEvent('mt-face-drag', { detail: { ...done, metres, ...(stop ? { stop } : {}) } }));
      }
      if (!handleDrag.moved && !handleDrag.second && handle?.kind === 'axis') window.dispatchEvent(new CustomEvent('mt-direction-flip'));   // audit PF-033: a click on the growth arrow turns it, as SolidWorks' arrow does
      handleDrag = null; controls.enabled = true; renderer.domElement.style.cursor = 'grab'; pointerStart = null; drawHandle();
    };
    container.addEventListener('pointerdown', growthDown, true); container.addEventListener('pointermove', growthMove, true); container.addEventListener('pointerup', growthUp, true);
    // The value pill is editable: click it, or type a number while nothing else has the keyboard, and a box opens on it (where SolidWorks' Instant3D and SolidCraft's
    // manipulator put the number). Enter, Tab or leaving the box sets the value as a drag would (so the panel and its live preview follow); the arrow keys step it; Esc cancels.
    // The box is the one value box (ValueBox.jsx, audit X-001 / SK-008): ✓ and ✗ beside the value, ▲ ▼ to step, as in the sketch.
    const pillHost = document.createElement('div');
    pillHost.className = 'vh-box-host';
    handleLayer.appendChild(pillHost);
    const pillRoot = createRoot(pillHost), pillInput = { current: null };
    const handleMetres = () => (handle.kind === 'axis' ? handle.dragLength ?? handle.length : handle.kind === 'normal' ? handle.dragLength ?? handle.value : handle.value);
    const handleText = () => { const m = handleMetres(); return !Number.isFinite(m) ? '' : handle.unit === 'count' ? `${Math.round(m)}` : handle.unit === 'deg' ? `${Math.round(m)}` : handle.unit === 'scale' ? `${Number(m.toFixed(3))}` : lengthValue(m, { units: displayUnit.current, decimals: displayDecimals.current }); };   // the box opens on a plain decimal MT reads (not a fraction or a dual unit, PF-062)
    const applyHandleText = (text, final = false) => {      // returns false when the text is not a value; `final`: Enter, Tab or leaving the box (not a step)
      if (!handle) return false;
      text = (!handle.unit && fractionLength(text, displayUnit.current)) || typedSize(text);      // 60,5 and 1 3/8 in and 5' 6" (typedSizes.js, DM-053)
      const typed = handle.face ? null : handleExpression(text, handle.unit, displayUnit.current);   // audit PF-034: an equation goes to the field as typed (handleExpression.js)
      if (typed?.error) return false;
      if (typed) {
        const value = typed.value;
        if (Number.isFinite(value)) { if (handle.kind === 'axis' || handle.kind === 'normal') handle.dragLength = value; if (handle.kind !== 'axis') handle.value = value; }
        window.dispatchEvent(new CustomEvent(handle.kind === 'axis' ? 'mt-direction-drag' : 'mt-value-drag', { detail: { name: handle.name, text: typed.text, length: Number.isFinite(value) ? value : handleMetres() } }));
        drawHandle(); return true;
      }
      if (handle.unit === 'count') {
        const found = /^\s*×?\s*(\d+)\s*$/.exec(text);
        if (!found) return false;
        const count = Math.min(handle.max ?? 512, Math.max(handle.min ?? 1, parseInt(found[1], 10)));
        handle.value = count; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, count } })); drawHandle(); return true;
      }
      if (handle.unit === 'scale') {
        const found = /^\s*(\d+(?:\.\d+)?)\s*×?\s*$/.exec(text);
        if (!found) return false;
        const scale = Math.min(handle.max ?? 100, Math.max(handle.min ?? 0.01, parseFloat(found[1])));
        handle.value = scale; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, scale } })); drawHandle(); return true;
      }
      if (handle.unit === 'deg') {
        const found = /^\s*(-?\d+(?:\.\d+)?)\s*(deg|°|rad)?\s*$/i.exec(text);
        if (!found) return false;
        const degrees = Math.min(handle.max ?? 360, Math.max(handle.min ?? 0, /rad/i.test(found[2] || '') ? parseFloat(found[1]) * 180 / Math.PI : parseFloat(found[1])));
        handle.value = degrees; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, degrees } })); drawHandle(); return true;
      }
      const metres = lengthMetres(text, [], displayUnit.current);
      if (metres === null || !Number.isFinite(metres)) return false;
      if (handle.kind === 'axis') { handle.dragLength = metres; window.dispatchEvent(new CustomEvent('mt-direction-drag', { detail: { length: metres } })); }
      else if (handle.kind === 'normal' && handle.face?.solid) {   // PF-015: a distance typed for a picked face: shown on the face, written once accepted (as a drag let go)
        handle.dragLength = handle.value = metres; faceGhost(metres);
        if (final) { const done = handle.face; faceGhost(0); handle = null; if (Math.abs(metres) > 1e-9) window.dispatchEvent(new CustomEvent('mt-face-drag', { detail: { ...done, metres } })); }
      }
      else if (handle.kind === 'normal') { handle.dragLength = handle.value = metres; window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, metres } })); }
      else { handle.value = Math.max(handle.min ?? 1e-6, metres); window.dispatchEvent(new CustomEvent('mt-value-drag', { detail: { name: handle.name, metres: handle.value } })); }
      drawHandle(); return true;
    };
    const renderPill = (now = false) => { const draw = () => pillRoot.render(!pillEdit ? null : <ValueBox compact className={pillEdit.bad ? 'vh-value-box bad' : 'vh-value-box'} label="Handle value" inputRef={pillInput}
      style={{ left: `${pillEdit.box.x}px`, top: `${pillEdit.box.y - 4}px` }} value={pillEdit.text} autoFocus={false}
      onChange={text => { if (!pillEdit) return; pillEdit.text = text; renderPill(); }} onStep={text => applyHandleText(text)}
      onAccept={() => commitPillEdit()} onCancel={() => closePillEdit()}
      onKeyDown={event => {
        event.stopPropagation();      // the keys typed here are not the 3D view's shortcuts
        if (event.key === 'Tab') { event.preventDefault(); commitPillEdit(); }
        else if (event.key === 'Escape') { event.preventDefault(); closePillEdit(); }
      }}
      onBlur={() => { if (pillEdit) commitPillEdit(); window.setTimeout(() => { if (pillEdit) closePillEdit(); }, 0); }} />);      // leaving the box sets the value
      if (now) flushSync(draw); else draw(); };      // opened: drawn at once, so its field can take the focus
    const closePillEdit = () => { if (!pillEdit) return; pillEdit = null; if (handle?.face?.solid && !handleDrag) { faceGhost(0); handle.dragLength = handle.value = 0; } renderPill(); drawHandle(); };   // a face's typed distance not accepted: the face goes back
    const openPillEdit = first => {
      if (!handle || pillEdit || !handle.pillBox) return false;
      const box = handle.pillBox;
      pillEdit = { box, text: first ?? handleText(), bad: false };
      renderPill(true);
      drawHandle();
      const input = pillInput.current;
      input?.focus();
      if (first === undefined) input?.select(); else input?.setSelectionRange(input.value.length, input.value.length);
      return true;
    };
    const commitPillEdit = () => {
      if (!pillEdit) return;
      const text = pillEdit.text;
      if (text.trim() === '' || applyHandleText(text, true)) closePillEdit();
      else { pillEdit.bad = true; renderPill(); window.setTimeout(() => { if (pillEdit) { pillEdit.bad = false; renderPill(); } }, 600); }
    };
    const pillPress = event => {      // a click on the pill opens the box
      if (event.button !== 0 || !handle?.pillBox || pillEdit || handleDrag || orbLayer.contains(event.target)) return;
      const rect = container.getBoundingClientRect(), x = event.clientX - rect.left, y = event.clientY - rect.top, b = handle.pillBox;
      if (x < b.x || x > b.x + b.w || y < b.y || y > b.y + b.h) return;
      event.stopPropagation(); event.preventDefault(); openPillEdit();
    };
    container.addEventListener('pointerdown', pillPress, true);
    const pillKey = event => {      // a number typed with nothing else taking keys edits the value
      if (pillEdit || event.ctrlKey || event.metaKey || event.altKey || !/^[0-9.\-]$/.test(event.key) || !container.offsetWidth) return;      // a view that is not on screen does not answer
      const target = document.activeElement;
      if (target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable)) return;
      if (document.querySelector('.modal-backdrop, .sketch-editor')) return;
      if (!handle && !showFaceArrow()) return;      // PF-015: one flat face picked takes a typed distance
      if (openPillEdit(event.key)) { event.preventDefault(); event.stopPropagation(); }
    };
    window.addEventListener('keydown', pillKey, true);
    const flangeCache = new Map();   // `${mesh}:${segment}` -> the bend direction there, or null
    const flangeDirection = found => {
      if (found?.kind !== 'edge') return null;
      const lines = found.hit.object, mesh = lines.parent, solid = mesh?.geometry;
      if (!solid?.attributes?.position) return null;
      const segment = Math.floor(found.hit.index / 2), key = `${mesh.uuid}:${segment}:${solid.attributes.position.count}`;
      if (!flangeCache.has(key)) {
        const edge = lines.geometry.attributes.position.array;
        if (!solid.boundingBox) solid.computeBoundingBox();
        const middle = solid.boundingBox.getCenter(new THREE.Vector3()).toArray();
        const span = edgeChain(edge, segment).reduce((sum, piece) => sum + Math.hypot(edge[piece * 6 + 3] - edge[piece * 6], edge[piece * 6 + 4] - edge[piece * 6 + 1], edge[piece * 6 + 5] - edge[piece * 6 + 2]), 0);   // a curved edge is many short pieces: judge the end face against the whole edge
        const normal = broadFaceNormal(solid.attributes.position.array, solid.index ? solid.index.array : null, [edge[segment * 6], edge[segment * 6 + 1], edge[segment * 6 + 2]],
          [edge[segment * 6 + 3], edge[segment * 6 + 4], edge[segment * 6 + 5]], middle, span);
        if (flangeCache.size > 500) flangeCache.clear();
        flangeCache.set(key, normal);
      }
      const normal = flangeCache.get(key);
      return normal ? new THREE.Vector3(...normal).transformDirection(mesh.matrixWorld) : null;
    };
    // GAP-105: an axis is a rim, a round face or a straight edge. A click on a flat face takes the rim beside it, else nothing (and the panel says what to click).
    const flatFace = found => facePlanar(found.hit.object.geometry.attributes.position.array, found.hit.object.geometry.index?.array, faceTriangleRange(found.hit.object.userData.preview?.face_ends, found.hit.faceIndex));
    const pickAxis = (event, options) => {
      const found = pickPointOf(event, options), want = pickOnly;
      const rim = found?.kind === 'edge' && roundSegment(found.hit.object.geometry, Math.floor(found.hit.index / 2));
      if (!found || rim || (found.kind === 'face' ? !flatFace(found) : want === 'axis')) return found;
      pickOnly = 'edge'; edgeReach = AXIS_NEAR_RIM_PX; rimsOnly = true;
      try {      // the rim beside the click first, then for an axis a straight edge there (HA-004)
        const beside = pickPointOf(event, options);
        rimsOnly = false;
        return beside || (want === 'axis' ? pickPointOf(event, options) : null);
      } finally { pickOnly = want; edgeReach = EDGE_NEAR_FACE_PX; rimsOnly = false; }
    };
    const roundCache = new WeakMap();      // edge lines -> { segment: whether its edge is curved }
    const roundSegment = (geometry, segment) => {
      const known = roundCache.get(geometry) || roundCache.set(geometry, new Map()).get(geometry);
      if (!known.has(segment)) { const positions = geometry.attributes.position.array, chain = edgeChain(positions, segment), round = edgeFacts(positions, chain)?.shape !== 'line'; for (const piece of [segment, ...chain]) known.set(piece, round); }
      return known.get(segment);
    };
    // GAP-079: a click of an open field that named nothing, though a part is under it, is answered in the panel (featurePicking.missedPick)
    const sayMissed = event => {
      const want = pickOnly || (pickAny && entityMode === 'edge' ? 'edge' : null), was = [pickOnly, pickAny];
      if (!want) return;
      pickOnly = null; pickAny = false;
      let under = null;
      try { under = pickPointOf(event); } finally { [pickOnly, pickAny] = was; }
      if (under) window.dispatchEvent(new CustomEvent('mt-pick-missed', { detail: { want, mode: Boolean(pickAny) } }));
    };
    let edgeReach = EDGE_NEAR_FACE_PX, rimsOnly = false;
    const pickPoint = (event, options = {}) => {
      if (pickOnly === 'axis' || pickOnly === 'round') return pickAxis(event, options);      // a field that takes any of them follows the pick mode: Edges names an edge (hand-built stand: it took the face)
      if (!pickAny || entityMode !== 'edge' || pickOnly) return pickPointOf(event, options);
      pickOnly = 'edge';
      try { return pickPointOf(event, options); } finally { pickOnly = null; }
    };
    const pickPointOf = (event, { space = false } = {}) => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) return null;
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.params.Line.threshold = viewHeight() * 7 / rect.height;
      raycaster.setFromCamera(pointer, camera);
      if (pickPlane) {   // a region of the sketch, empty or not: the point where the ray meets the sketch plane (scene (x, y, z) is the model's (x, -z, y))
        const o = raycaster.ray.origin, d = raycaster.ray.direction, at = rayOnPlane([o.x, -o.z, o.y], [d.x, -d.z, d.y], pickPlane);
        return at ? { kind: 'region', hit: null, scene: toThreePoint(at), point: at, direction: pickPlane.normal } : null;
      }
      // pickSkipNew (an axis to click): the body the open panel is making is looked through, so a Cylinder's preview does not hide the hole it goes in
      const base = pickSkipNew && tintBase ? new Set(tintBase.map(row => row.id)) : null, fresh = object => Boolean(base) && !base.has(object.userData.objectId ?? object.parent?.userData.objectId);
      const faceHits = raycaster.intersectObjects(surfaceMeshes, false).filter(hit => hit.object.userData.isNativeSolid && section.keeps(hit.point,hit.object) && !fresh(hit.object));
      const through = Boolean(event.altKey);   // HS-15: Alt picks through the walls in front to the face behind (pickThrough.js)
      const face = through ? hitThrough(faceHits.filter(hit => hit.face), hit => sceneNormal(hit, raycaster.ray)) : faceHits[0];
      const found = [];
      for (const mesh of nativeMeshes.values()) { const lines = mesh.userData.edges; if (lines) THREE.LineSegments.prototype.raycast.call(lines, raycaster, found); }
      // only an edge in sight: one behind a face (the far side of a body, the inner corner of a tube) is skipped, or its glow, drawn over everything, showed
      // off the edge the user meant and shorter (further away)
      const inSight = hit => {
        if (!hit) return false;
        const target = hit.point, dir = camera.isOrthographicCamera ? raycaster.ray.direction.clone() : target.clone().sub(camera.position).normalize();
        const origin = camera.isOrthographicCamera ? target.clone().addScaledVector(dir, -target.clone().sub(raycaster.ray.origin).dot(dir)) : camera.position.clone();
        sightRay.set(origin, dir);
        const block = sightRay.intersectObjects(surfaceMeshes, false).find(h => h.object.userData.isNativeSolid && h.object.material.visible !== false && !h.object.userData.preview?.ghost && section.keeps(h.point,h.object) && !fresh(h.object));
        return !block || block.distance >= origin.distanceTo(target) - viewHeight() * 0.002;
      };
      let edge = found.filter(hit => section.keeps(hit.point,hit.object) && !fresh(hit.object) && (!rimsOnly || roundSegment(hit.object.geometry, Math.floor(hit.index / 2)))).sort((a, b) => a.distance - b.distance).find(inSight) || null;
      if (pickOnly === 'edge' && face && (!edge || edge.distance > face.distance + viewHeight() * 0.01)) { const near = edgeNearFace(face, event); if (inSight(near)) edge = near; }   // a click just inside a bore's opening names its rim
      // With a face under the cursor an edge wins only when the cursor is really on it (a few pixels) and it is not hidden behind the face: a click on a face
      // near its edge names the face, at the point clicked on it, not a point snapped onto the edge.
      const screenGap = point => { const [px, py] = toPixels(point), box = container.getBoundingClientRect(); return Math.hypot(event.clientX - box.left - px, event.clientY - box.top - py); };
      const onEdge = edge && (!face || (!through && screenGap(edge.point) <= EDGE_PICK_PX && edge.distance <= face.distance + viewHeight() * 0.01));
      const hit = pickOnly === 'face' ? face : pickOnly === 'edge' ? edge : onEdge ? edge : face;
      if (!hit) {   // TG-254: nothing of the model under the cursor: a row of measured points takes the point in space (regionPick.js spacePlane)
        if (!space || !pickSpace) return null;
        const o = raycaster.ray.origin, d = raycaster.ray.direction, look = camera.getWorldDirection(new THREE.Vector3());
        const at = rayOnPlane([o.x, -o.z, o.y], [d.x, -d.z, d.y], spacePlane(pickSpace.at, [look.x, -look.z, look.y]));
        return at ? { kind: 'space', hit: null, scene: toThreePoint(at), point: at, direction: null } : null;
      }
      // the way it points there: a face's outward normal, or the tangent of the edge segment (scene axes are (x, z, -y) of the model's)
      let way = null;
      if (hit === edge) {
        const positions = edge.object.geometry.attributes.position, segment = Math.floor(edge.index / 2) * 2;
        const a = new THREE.Vector3().fromBufferAttribute(positions, segment), b = new THREE.Vector3().fromBufferAttribute(positions, segment + 1), d = b.sub(a).transformDirection(edge.object.matrixWorld);
        way = [d.x, -d.z, d.y];
      } else if (face?.face) { const n = sceneNormal(face, raycaster.ray); way = [n.x, -n.z, n.y]; }
      let kind = hit === edge ? 'edge' : 'face', scene = hit.point.clone();
      if (pointSnap === 'vertex') {   // a plain point field: a click near a corner of the model lands on the corner
        const corner = nearestCorner(hit === edge ? edge.object : hit.object.userData.edges, scene, screenGap, through);
        if (corner) { kind = 'vertex'; scene = corner; }
      }
      if (pointSnap === 'centre' && kind === 'face') {   // a hole goes on the middle of the bore, boss or polygon the click is in
        const lines = hit.object.userData.edges, positions = lines?.geometry?.attributes?.position;
        if (positions) {
          const segments = [], a = new THREE.Vector3(), b = new THREE.Vector3();
          for (let index = 0; index + 1 < positions.count; index += 2) { a.fromBufferAttribute(positions, index).applyMatrix4(lines.matrixWorld); b.fromBufferAttribute(positions, index + 1).applyMatrix4(lines.matrixWorld); segments.push([a.toArray(), b.toArray()]); }
          const middle = loopCentre(segments, scene.toArray(), viewHeight() * 0.06);
          if (middle) scene = new THREE.Vector3(...middle);
        }
      }
      let marks = null, origin = null;
      if (pointSnap === 'mate') {   // a joint origin of the part first: the mate then goes on the origin, by its name
        const body = hit === edge ? edge.object.parent : hit.object, place = at => new THREE.Vector3(...at);
        const origins = originPlaces(body?.userData?.preview?.ports, at => toThreePoint(at).toArray()).filter(row => through || !sight.hidesOwn(place(row.at), body));      // one behind a part, or on the far side of its own, is not snapped to
        origin = nearestSnap(origins, at => screenGap(place(at)), 12, at => sight.distance(place(at)));
        if (origins.length) marks = origins;
        if (origin) { kind = 'face'; scene = new THREE.Vector3(...origin.at); way = origin.way; }
      }
      if (pointSnap === 'mate' && !origin && kind === 'face' && face?.face) {   // a mate's click near the middle of a face, a hole's middle, a corner or a side's middle lands there
        marks = [...(marks || []), ...snapMarks(face)];
        const taken = nearestSnap(marks, at => screenGap(new THREE.Vector3(...at)));
        if (taken) scene = new THREE.Vector3(...taken.at);
      }
      const filter = getValues();   // View > Select filter: faces, edges and corners can each be switched off
      if ((kind === 'face' && filter['select.faces'] === false) || (kind === 'edge' && filter['select.edges'] === false)) return null;
      if (kind === 'vertex' && filter['select.vertices'] === false) { kind = hit === edge ? 'edge' : 'face'; scene = hit.point.clone(); }
      if (pickOnly === 'vertex' && kind !== 'vertex') return null;   // Corners mode: a corner or nothing
      return { kind, hit, scene, point: [scene.x, -scene.z, scene.y], direction: way, ...(marks ? { marks } : {}) };
    };
    // The places on the flat face under the cursor a mate can land on (mateSnaps.js), in scene coordinates, worked out once per face.
    const facePlaces = new WeakMap();
    const snapMarks = faceHit => {
      const mesh = faceHit.object, topology = topologyOf(mesh);
      const number = topology?.faces.findIndex(row => faceHit.faceIndex >= row.start && faceHit.faceIndex < row.end) ?? -1;
      if (number < 0) return [];
      let known = facePlaces.get(mesh.geometry);
      if (!known) facePlaces.set(mesh.geometry, known = new Map());
      if (!known.has(number)) {
        const row = topology.faces[number], flat = [...row.boundary.values()].every((edge, _, all) => Math.abs(edge.normal[0] * all[0].normal[0] + edge.normal[1] * all[0].normal[1] + edge.normal[2] * all[0].normal[2]) > 0.9998);
        known.set(number, flat ? facePoints(row.boundary) : []);
      }
      return known.get(number).map(place => ({ ...place, at: new THREE.Vector3(...place.at).applyMatrix4(mesh.matrixWorld).toArray() }));
    };
    // For an edge pick that landed on a face: the face's own drawn edge nearest the cursor on screen (within EDGE_NEAR_FACE_PX), as a line hit, or null. Only the edges
    // near the point clicked count, so an edge elsewhere on the solid that happens to line up on screen (behind the face) is not taken.
    const edgeNearFace = (faceHit, event) => {
      const lines = faceHit.object.userData.edges, positions = lines?.geometry?.attributes?.position;
      if (!positions) return null;
      const box = container.getBoundingClientRect(), cursor = [event.clientX - box.left, event.clientY - box.top], reach = viewHeight() * 0.06;
      const a = new THREE.Vector3(), b = new THREE.Vector3(), close = new THREE.Vector3(), line = new THREE.Line3(a, b), segments = [], ends = [];
      for (let index = 0; index + 1 < positions.count; index += 2) {
        a.fromBufferAttribute(positions, index).applyMatrix4(lines.matrixWorld); b.fromBufferAttribute(positions, index + 1).applyMatrix4(lines.matrixWorld);
        line.closestPointToPoint(faceHit.point, true, close);
        const keep = close.distanceTo(faceHit.point) <= reach && section.keeps(close) && (!rimsOnly || roundSegment(lines.geometry, index / 2));
        segments.push(keep ? [toPixels(a), toPixels(b)] : null); ends.push(keep ? [a.clone(), b.clone()] : null);
      }
      const best = nearestSegmentOnScreen(segments, cursor, edgeReach);
      if (!best) return null;
      const [start, end] = ends[best.index], point = start.clone().lerp(end, best.t);
      return { object: lines, index: best.index * 2, point, distance: raycaster.ray.origin.distanceTo(point) };
    };
    // The face's normal in scene axes, turned to face the viewer: the side of the face that was clicked is the outside (the triangle normal is in the mesh's own axes).
    const sceneNormal = (faceHit, ray) => {
      const n = faceHit.face.normal.clone().transformDirection(faceHit.object.matrixWorld);
      return n.dot(ray.direction) > 0 ? n.negate() : n;
    };
    // The end of a drawn edge segment nearest the cursor, within a few pixels, in scene coordinates; null when none is that close.
    const sight = sightLine({ getCamera: () => camera, meshes: () => surfaceMeshes.filter(mesh => mesh.userData.isNativeSolid), keeps: hit => section.keeps(hit.point, hit.object), height: () => renderer.domElement.clientHeight });
    const nearestCorner = (lines, near, screenGap, through = false) => {
      const positions = lines?.geometry?.attributes?.position;
      if (!positions) return null;
      let best = null, bestGap = VERTEX_SNAP_PX;
      const point = new THREE.Vector3(), reach = viewHeight() * 0.05;
      for (let index = 0; index < positions.count; index++) {
        point.fromBufferAttribute(positions, index).applyMatrix4(lines.matrixWorld);
        if (point.distanceTo(near) > reach || !section.keeps(point)) continue;
        const gap = screenGap(point);
        if (gap < bestGap && (through || !sight.hides(point))) { bestGap = gap; best = point.clone(); }
      }
      return best;
    };
    // The glow: the whole face (its triangles, from the kernel's face ranges) or the whole edge (its chain of drawn segments) under the cursor.
    // No polygon offset on the face glows: the body is already drawn a little behind its true depth (its own offset, sceneGeometry.js), so the glow, drawn at
    // the true depth, passes the depth test there on every driver.
    const glowFaceMaterial = new THREE.MeshBasicMaterial({ color: 0xffb020, transparent: true, opacity: 0.4, depthWrite: false, side: THREE.DoubleSide });
    const glowEdgeMaterial = new THREE.MeshBasicMaterial({ color: 0xffb020, depthTest: false });   // an edge is drawn as thin tubes: a 1 px line is easy to miss
    const pinnedFaceMaterial = new THREE.MeshBasicMaterial({ color: 0x38b6ff, transparent: true, opacity: 0.45, depthWrite: false, side: THREE.DoubleSide });
    const pinnedEdgeMaterial = new THREE.MeshBasicMaterial({ color: 0x38b6ff, depthTest: false });
    const glowHaloMaterial = new THREE.MeshBasicMaterial({ color: 0xffb020, transparent: true, opacity: 0.28, depthTest: false, depthWrite: false });   // a soft wide halo round the edge about to be picked
    const pinnedHaloMaterial = new THREE.MeshBasicMaterial({ color: 0x38b6ff, transparent: true, opacity: 0.22, depthTest: false, depthWrite: false });
    const tube = new THREE.CylinderGeometry(1, 1, 1, 6);
    // The kernel's own edges (entityChains.kernelEdgeChain): the faces either side of every drawn segment, from the mesh's face ranges, worked out once per geometry. The
    // edge lines are the mesh's child and share its frame, so local positions match.
    const topologies = new WeakMap();
    const topologyOf = mesh => {
      const ends = mesh?.userData?.preview?.face_ends, index = mesh?.geometry?.index;
      if (!ends?.length || !index) return null;
      const known = topologies.get(mesh.geometry);
      if (known && known.ends === ends) return known.value;
      const value = faceTopology(mesh.geometry.attributes.position.array, index.array, ends);
      topologies.set(mesh.geometry, { ends, value });
      return value;
    };
    // The segments of the one edge of the solid under a pick (a straight edge stops where a tangent arc starts); the old smooth-turn guess when the faces are not known.
    const edgeOf = (lines, seed) => {
      const positions = lines.geometry.attributes.position.array, topology = topologyOf(lines.parent);
      const chain = topology ? kernelEdgeChain(positions, seed, topology.byEdge) : [];
      return chain.length ? chain : edgeChain(positions, seed);
    };
    // What a fillet with its tangent chain on rounds from a picked edge: the smooth run through it (Open CASCADE carries a fillet along every edge that continues
    // tangentially), and how many of the solid's edges that run holds.
    const reachOf = (lines, seed) => {
      const positions = lines.geometry.attributes.position.array, topology = topologyOf(lines.parent);
      const chain = tangentEdgeChain(positions, seed);
      if (!chain.length || !topology) return null;
      return { chain, edges: kernelEdgeCount(positions, chain, topology.byEdge) };
    };
    // What a found hit lights up: { key, parent, object } with the object not yet added to its parent (the face triangles, or the edge as tubes).
    const buildGlow = (found, faceMaterial, edgeMaterial) => {
      const { hit } = found;
      if (found.kind === 'vertex' || found.kind === 'region' || found.kind === 'space') return null;   // a corner, a sketch region or a point in space: the dot shows it, there is no face or edge to light
      if (found.kind === 'face') {
        const mesh = hit.object, range = faceTriangleRange(mesh.userData.preview?.face_ends, hit.faceIndex), index = mesh.geometry.index;
        if (!range || !index) return null;
        // The face's own copy of its corners, not the body's buffer: the glow is made and thrown away at every hover, and disposing a geometry that shared the
        // body's position buffer freed that buffer on the GPU under the body. Some drivers (Edge on Windows) then drew the face black.
        const source = mesh.geometry.attributes.position.array, corners = index.array, count = (range[1] - range[0]) * 3, copy = new Float32Array(count * 3);
        for (let i = 0; i < count; i++) { const at = corners[range[0] * 3 + i] * 3; copy[i * 3] = source[at]; copy[i * 3 + 1] = source[at + 1]; copy[i * 3 + 2] = source[at + 2]; }
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute('position', new THREE.BufferAttribute(copy, 3));
        const object = new THREE.Mesh(geometry, faceMaterial);
        object.renderOrder = 28; object.raycast = () => {}; object.frustumCulled = false;
        return { key: `f${mesh.uuid}:${range[0]}:${index.count}`, parent: mesh, object };
      }
      const lines = hit.object, mesh = lines.parent, positions = lines.geometry.attributes.position.array, seed = Math.floor(hit.index / 2);
      const chain = found.chain || edgeOf(lines, seed), object = new THREE.Group();
      const radius = viewHeight() * 0.0018, up = new THREE.Vector3(0, 1, 0);   // a thin line: it marks the edge without hiding the faces beside it
      chain.forEach(segment => {
        const from = new THREE.Vector3().fromArray(positions, segment * 6), to = new THREE.Vector3().fromArray(positions, segment * 6 + 3), direction = to.clone().sub(from), length = direction.length();
        if (!(length > 0)) return;
        const piece = new THREE.Mesh(tube, edgeMaterial);
        piece.position.copy(from).add(to).multiplyScalar(0.5); piece.quaternion.setFromUnitVectors(up, direction.normalize()); piece.scale.set(radius, length, radius);
        piece.renderOrder = 29; piece.raycast = () => {};
        object.add(piece);
        const halo = new THREE.Mesh(tube, edgeMaterial === glowEdgeMaterial ? glowHaloMaterial : pinnedHaloMaterial);
        halo.position.copy(piece.position); halo.quaternion.copy(piece.quaternion); halo.scale.set(radius * 2.2, length, radius * 2.2); halo.renderOrder = 28; halo.raycast = () => {};
        object.add(halo);
      });
      return { key: `e${mesh?.uuid}:${Math.min(...chain)}`, parent: mesh, object };
    };
    let glow = null;   // the glow under the cursor: { key, parent, object }
    const dropGlow = item => { item?.object.removeFromParent(); if (item?.object.geometry && item.object.isMesh && item.object.geometry !== tube) item.object.geometry.dispose(); };
    const clearGlow = () => { dropGlow(glow); glow = null; };
    const showGlow = found => {
      if (!found) { clearGlow(); return; }
      const next = buildGlow(found, glowFaceMaterial, glowEdgeMaterial);
      if (!next) { clearGlow(); return; }
      if (glow?.key === next.key) { dropGlow(next); return; }   // already lit
      clearGlow(); glow = next; next.parent.add(next.object);
    };
    // Picked faces and edges stay lit (blue) while the dialog is open, one per point the field holds; the dialog says how many it holds.
    const pinned = [];
    const pin = found => {
      const item = buildGlow(found, pinnedFaceMaterial, pinnedEdgeMaterial);
      if (!item) return;
      item.parent.add(item.object); pinned.push(item);
    };
    const trimPins = count => { while (pinned.length > Math.max(0, count)) dropGlow(pinned.pop()); };
    // Faces a failed feature names (a shell's faces curved tighter than the wall, audit PF-027): lit red while its panel shows the error
    const warnFaceMaterial = new THREE.MeshBasicMaterial({ color: 0xe5484d, transparent: true, opacity: 0.5, depthWrite: false, side: THREE.DoubleSide });
    let warned = [];
    const onWarnFaces = event => {
      warned.forEach(dropGlow); warned = [];
      const triangle = new THREE.Triangle(), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), p = new THREE.Vector3(), out = new THREE.Vector3();
      const closest = (pa, pb, pc, pp) => triangle.set(a.fromArray(pa), b.fromArray(pb), c.fromArray(pc)).closestPointToPoint(p.fromArray(pp), out).toArray();
      for (const at of event.detail?.points || []) {
        let best = null;
        for (const mesh of nativeMeshes.values()) {
          if (!mesh.visible || !mesh.geometry?.index) continue;
          const local = mesh.worldToLocal(toThreePoint(at)).toArray(), near = nearestTriangle(mesh.geometry.attributes.position.array, mesh.geometry.index.array, local, closest);
          if (near && (!best || near.distance < best.distance)) best = { ...near, object: mesh };
        }
        const item = best && best.distance < viewHeight() * 0.02 ? buildGlow({ kind: 'face', hit: best }, warnFaceMaterial, null) : null;
        if (item) { item.parent.add(item.object); warned.push(item); }
      }
      wake?.();
    };
    window.addEventListener('mt-warn-faces', onWarnFaces);
    const onPickCount = event => trimPins(Number(event.detail?.count) || 0);
    window.addEventListener('mt-pick-count', onPickCount);
    const previewPoint = event => {
      if (onFlipArrow(event)) { snapDot.visible = false; showPlaces(null); flangeArrow.visible = false; renderer.domElement.style.cursor = 'pointer'; highlight(); return; }   // a click here flips the flange
      const found = pickPoint(event, { space: true });
      snapDot.visible = Boolean(found);
      if (found) snapDot.position.copy(found.scene);
      showPlaces(found?.marks);
      showGlow(found);
      const bend = pickArrow === 'flange' ? flangeDirection(found) : null;
      flangeArrow.visible = Boolean(bend);
      if (bend) { const length = viewHeight() * 0.12; flangeArrow.position.copy(found.scene); flangeArrow.setDirection(bend); flangeArrow.setLength(length, length * 0.2, length * 0.09); }
      snapDot.scale.setScalar(viewHeight() * 0.0085); snapDot.quaternion.copy(camera.quaternion);
      renderer.domElement.style.cursor = found ? 'crosshair' : 'default';
      const label = found ? `${found.kind} ${found.point.map(c => c.toFixed(4)).join(' ')}` : '';
      if (label !== lastHover) { lastHover = label; window.dispatchEvent(new CustomEvent('mt-point-hover', { detail: found ? { kind: found.kind, point: found.point } : null })); }
      highlight();
    };
    const setPointPick = event => {
      pointPick = event.detail?.active === true;
      pickAny = Boolean(pointPick && !event.detail?.only);
      pickOnly = pointPick ? event.detail?.only || null : null;
      pickArrow = pointPick ? event.detail?.arrow || null : null;
      pointSnap = pointPick ? event.detail?.snap || null : null;
      pickReach = pointPick && event.detail?.reach === true;
      pickSkipNew = pointPick && event.detail?.skipNew === true;
      pickPlane = pointPick ? event.detail?.plane || null : null;   // Audit PF-022: a sketch region is clicked on the sketch's plane
      pickSpace = pointPick && event.detail?.space ? { at: event.detail.space.at || null } : null;   // TG-254: a point in space for a row of measured points
      container.closest('.three-viewport')?.classList.toggle('picking-point', pointPick);
      if (!pointPick) { snapDot.visible = false; showPlaces(null); flangeArrow.visible = false; clearGlow(); if (event.detail?.close) trimPins(0); lastHover = ''; renderer.domElement.style.cursor = 'grab'; highlight(); }
    };
    const pickAt = event => {      // a part dropped from the library: the click of the open pick, where it was let go (AS-022)
      const found = pointPick && pickPoint({ clientX: event.detail.x, clientY: event.detail.y }, { space: true });
      if (found) window.dispatchEvent(new CustomEvent('mt-point-picked', { detail: { kind: found.kind, point: found.point, direction: found.direction, objectId: found.hit?.object?.userData?.objectId || found.hit?.object?.parent?.userData?.objectId || null } }));
    };
    window.addEventListener('mt-pick-at', pickAt);
    window.addEventListener('mt-pick-points', setPointPick);
    const setPickSpace = event => { if (pickSpace) pickSpace.at = event.detail?.at || null; };   // TG-254: the row's last point moved (a click, Remove last, typed)
    window.addEventListener('mt-pick-space', setPickSpace);
    // ---- Faces, edges and corners as things to pick (View pick mode: Bodies, Faces, Edges, All; EntityTools.jsx), and Select Other (Alt + click, a click held still, or the
    // right-click item). The maths is in entityPick.js, entityChains.js and selectOther.js. A face is exact (the kernel's face ranges); an edge is the chain of drawn segments that
    // join smoothly. Picks stay lit blue; facts are in model axes (scene (x, y, z) is the model's (x, -z, y)).
    let entityMode = readEntityMode();
    const picks = [];   // { key, kind, facts, item, mesh, range, lines, seed }
    const modelPoints = (attribute, matrix) => {
      const out = new Float32Array(attribute.count * 3), v = new THREE.Vector3();
      for (let i = 0; i < attribute.count; i++) { v.fromBufferAttribute(attribute, i).applyMatrix4(matrix); out[i * 3] = v.x; out[i * 3 + 1] = -v.z; out[i * 3 + 2] = v.y; }
      return out;
    };
    let modelCache = null;   // mesh/lines object -> its points in model axes, for one pick or one Select Other list
    const modelOf = object => { if (!modelCache) modelCache = new Map(); if (!modelCache.has(object)) modelCache.set(object, modelPoints(object.geometry.attributes.position, object.matrixWorld)); return modelCache.get(object); };
    const faceEntity = (mesh, triangle) => {
      const range = faceTriangleRange(mesh.userData.preview?.face_ends, triangle), index = mesh.geometry.index;
      if (!range || !index) return null;
      const facts = faceFacts(modelOf(mesh), index.array, range);
      return facts && { key: `f${mesh.uuid}:${range[0]}`, kind: 'face', facts, mesh, range, found: { kind: 'face', hit: { object: mesh, faceIndex: range[0] } } };
    };
    const edgeEntity = (lines, seed, chain) => {
      const mesh = lines.parent, positions = modelOf(lines), segments = chain || edgeOf(lines, seed), facts = edgeFacts(positions, segments);
      return facts && { key: `e${mesh?.uuid}:${Math.min(...segments)}`, kind: 'edge', facts, mesh, lines, seed, found: { kind: 'edge', chain: segments, hit: { object: lines, index: seed * 2 } } };
    };
    const vertexEntity = point => ({ key: `v${point.x.toFixed(5)},${point.y.toFixed(5)},${point.z.toFixed(5)}`, kind: 'vertex', facts: { point: [point.x, -point.z, point.y] }, point: point.clone() });
    const entityOf = found => {
      modelCache = null;
      const entity = found.kind === 'face' ? faceEntity(found.hit.object, found.hit.faceIndex)
        : found.kind === 'edge' ? edgeEntity(found.hit.object, Math.floor(found.hit.index / 2)) : found.kind === 'vertex' ? vertexEntity(found.scene) : null;
      if (entity && found.point) { entity.at = found.point; entity.way = found.direction || null; }   // where it was clicked, for Quick mates (audit AS-001)
      return entity;
    };
    const lightPick = entity => {
      if (entity.kind === 'vertex') {
        const dotMesh = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), pinnedEdgeMaterial);
        dotMesh.position.copy(entity.point); dotMesh.scale.setScalar(viewHeight() * 0.007); dotMesh.renderOrder = 29; dotMesh.raycast = () => {};
        scene.add(dotMesh);
        return { key: entity.key, parent: scene, object: dotMesh };
      }
      const item = buildGlow(entity.found, pinnedFaceMaterial, pinnedEdgeMaterial);
      if (item) item.parent.add(item.object);
      return item;
    };
    // bodies: the bodies the picked faces and edges are on, so Fade other bodies treats a face pick like a selected body
    // the face under the pointer, for the tag that names the step that made it (FaceMakerTag)
    const faceOfHit = found => {
      const mesh = found?.kind === 'face' ? found.hit?.object : null, face = mesh ? faceIndexOf(mesh.userData.preview?.face_ends, found.hit.faceIndex) : -1;
      return face >= 0 && mesh.userData.objectId ? { meshId: mesh.userData.objectId, face } : null;
    };
    const faceHover = (found, event) => { const at = faceOfHit(found); window.dispatchEvent(new CustomEvent('mt-face-hover', { detail: at && { ...at, x: event.clientX, y: event.clientY } })); };
    // What a click landed on, as the right-click menu sees it (sceneContext.js): the pick bar's mini toolbar offers that menu's top commands (Audit PF-017)
    const sceneTargetOf = found => {
      const mesh = found.kind === 'face' ? found.hit.object : found.hit.object?.parent;
      const planar = found.kind === 'face' && mesh?.geometry ? facePlanar(mesh.geometry.attributes.position.array, mesh.geometry.index?.array, faceTriangleRange(mesh.userData.preview?.face_ends, found.hit.faceIndex)) : false;
      return { kind: found.kind, planar, id: mesh?.userData?.objectId || hoveredId, point: found.point, direction: found.direction };
    };
    // at, way, objectId and solid (the part's output, as the model names it): what Quick mates writes into the Mate panel (audit AS-001)
    const partOf = mesh => { const id = mesh?.userData?.objectId; return id ? { objectId: id, solid: solidOf(current.current.selectionInfo?.[id]?.callChain || [], current.current.libraryPreviewPath || '') } : {}; };
    const publishPicks = () => { syncFaceArrow(); publishPicked(); };   // PF-015: the face arrow follows the picks
    const publishPicked = () => window.dispatchEvent(new CustomEvent('mt-entities-picked', { detail: { entities: picks.map(({ kind, facts, found, at, way, mesh, target }) => ({ kind, facts, ...(kind === 'face' ? faceOfHit(found) : {}), ...(at ? { at, way } : {}), ...partOf(mesh), ...(target ? { target } : {}) })),
      bodies: [...new Set(picks.map(row => row.mesh?.userData?.objectId).filter(Boolean))] } }));
    const clearPicks = quiet => { while (picks.length) dropGlow(picks.pop().item); if (!quiet) publishPicks(); };
    const addPick = entity => { if (picks.some(row => row.key === entity.key)) return; entity.item = lightPick(entity); picks.push(entity); };
    const togglePick = (entity, additive) => {
      const where = picks.findIndex(row => row.key === entity.key);
      if (!additive) { clearPicks(true); addPick(entity); }
      else if (where >= 0) { dropGlow(picks[where].item); picks.splice(where, 1); }
      else addPick(entity);
      if (picks.length && (current.current.selectedObjectIds || []).length) current.current.onObjectSelect?.(null, false);   // a body and faces are not selected together
      publishPicks();
    };
    const pickWith = event => {
      const options = pickOptions(entityMode), saved = [pickOnly, pointSnap];
      pickOnly = options.only; pointSnap = options.snap;
      try { return pickPoint(event); } finally { pickOnly = saved[0]; pointSnap = saved[1]; }
    };
    const entityHover = event => {
      const found = pickWith(event), before = hoveredId;
      hoveredId = null; setHover(null); showGlow(found);
      faceHover(found, event);
      setHoverPlane(!found ? planeAt(event) : null);
      renderer.domElement.style.cursor = found ? entityCursor(found.kind, event.shiftKey || event.ctrlKey || event.metaKey) : hoverPlane ? 'cell' : 'grab';
      if (before) highlight();
    };
    // Returns true when the click was taken as a pick; a click on nothing (without Shift or Ctrl) lets go of the picks and falls through to the plain click.
    const entityClick = event => {
      const found = pickWith(event), entity = found && entityOf(found), additive = event.shiftKey || event.ctrlKey || event.metaKey;
      if (entity && found.point) { try { entity.target = sceneTargetOf(found); } catch { /* the bar then shows no mini toolbar */ } }
      if (entity) { togglePick(entity, additive); clearGlow(); return true; }
      if (!additive && picks.length) clearPicks();
      return false;
    };
    const onEntityMode = event => { entityMode = event.detail?.mode || 'body'; clearPicks(); clearGlow(); renderer.domElement.style.cursor = 'grab'; };
    const onEntityCommand = event => {
      const action = event.detail?.action;
      if (action === 'clear') { clearPicks(); clearGlow(); return; }
      if (event.detail?.at === 'context') {   // from the right-click menu (PF-008): the face or edge right-clicked becomes the pick, then grows
        const entity = lastContextFound && entityOf(lastContextFound);
        if (!entity) return;
        clearPicks(true); addPick(entity);
        if (picks.length && (current.current.selectedObjectIds || []).length) current.current.onObjectSelect?.(null, false);   // a body and faces are not selected together
      }
      const last = picks[picks.length - 1];
      if (!last) return;
      modelCache = null;
      if (last.kind === 'face') {
        const mesh = last.mesh, ends = mesh.userData.preview?.face_ends, index = mesh.geometry.index;
        const number = ends.findIndex(end => end >= last.range[1]);   // the face whose triangles end where this one's do
        const topology = faceTopology(modelOf(mesh), index.array, ends);
        if (action === 'tangent') {
          for (const face of tangentFaces(topology, number)) { const entity = faceEntity(mesh, face === 0 ? 0 : ends[face - 1]); if (entity) addPick(entity); }
        } else if (action === 'loop') {
          const lines = mesh.userData.edges;
          if (lines) {
            const edgePositions = modelOf(lines), segments = loopSegments(edgePositions, faceOutline(topology, number), 1e-6);
            const edges = groupEdges(edgePositions, segments).map(group => edgeEntity(lines, group[0], group)).filter(Boolean);
            if (edges.length) { clearPicks(true); edges.forEach(addPick); }
          }
        }
      } else if (last.kind === 'edge' && action === 'loop') {   // Select Loop from an edge: the edges round a face this edge bounds (Audit PF-008)
        const mesh = last.mesh, ends = mesh?.userData.preview?.face_ends, index = mesh?.geometry?.index;
        if (ends && index) {
          const edgePositions = modelOf(last.lines), segments = edgeLoop(faceTopology(modelOf(mesh), index.array, ends), edgePositions, last.seed, 1e-6);
          const edges = groupEdges(edgePositions, segments).map(group => edgeEntity(last.lines, group[0], group)).filter(Boolean);
          if (edges.length) { clearPicks(true); edges.forEach(addPick); }
        }
      } else if (last.kind === 'edge' && action === 'tangent') {
        const chain = tangentEdgeChain(modelOf(last.lines), last.seed), entity = chain.length ? edgeEntity(last.lines, last.seed, chain) : null;
        if (entity) { dropGlow(picks.pop().item); addPick(entity); }
      }
      publishPicks(); wake();
    };
    const onEntityKey = event => { if (event.key === 'Escape' && picks.length && !document.querySelector('.modal-backdrop, .sketch-editor')) { clearPicks(); clearGlow(); } };
    window.addEventListener('mt-entity-mode', onEntityMode); window.addEventListener('mt-entity-command', onEntityCommand); window.addEventListener('keydown', onEntityKey);
    // Select Other: everything the ray through (x, y) meets, nearest first. A pick in the list selects that thing; the pointer over a row lights it.
    let closeOther = null, lastContext = null, lastContextFound = null, holdTimer = 0, holdFrom = null;
    const openSelectOther = event => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.params.Line.threshold = viewHeight() * 7 / rect.height;
      raycaster.setFromCamera(pointer, camera);
      modelCache = null;
      const label = id => current.current.selectionInfo[id]?.label || id, hits = [];
      const solids = raycaster.intersectObjects(surfaceMeshes, false).filter(hit => hit.object.userData.isNativeSolid && section.keeps(hit.point,hit.object)).slice(0, 24);
      const front = solids.length ? solids[0].distance : Infinity, behind = distance => distance > front + viewHeight() * 0.002;
      for (const hit of solids) {
        const id = hit.object.userData.objectId, entity = faceEntity(hit.object, hit.faceIndex), hidden = behind(hit.distance);
        hits.push({ kind: 'body', key: `b:${id}`, label: label(id), distance: hit.distance, hidden, id });
        if (entity) hits.push({ kind: 'face', key: entity.key, label: `${label(id)}, ${Number((entity.facts.area * 1e6).toFixed(1))} mm²`, distance: hit.distance, hidden, entity });
      }
      const near = [];
      for (const mesh of nativeMeshes.values()) { const lines = mesh.userData.edges; if (lines && mesh.visible) THREE.LineSegments.prototype.raycast.call(lines, raycaster, near); }
      for (const hit of near.filter(row => section.keeps(row.point)).sort((a, b) => a.distance - b.distance).slice(0, 12)) {
        const entity = edgeEntity(hit.object, Math.floor(hit.index / 2));
        if (entity) hits.push({ kind: 'edge', key: entity.key, label: `${label(hit.object.parent?.userData.objectId)}, ${Number((entity.facts.length * 1000).toFixed(1))} mm`, distance: hit.distance, hidden: behind(hit.distance), entity });
      }
      for (const hit of raycaster.intersectObjects([...(getValues()['graphics.points'] ? markers.values() : []), lines], false).filter(row => section.keeps(row.point))) {
        const id = markers.has(hit.object.userData.objectId) ? hit.object.userData.objectId : hit.object === lines ? segments[Math.floor(hit.index / 2)]?.id : null;
        if (id) hits.push({ kind: 'sketch', key: `s:${id}`, label: label(id), distance: hit.distance, hidden: behind(hit.distance), id });
      }
      const entries = stackEntries(hits);
      closeOther?.();
      closeOther = showSelectOther(container, event.clientX, event.clientY, entries, {
        onHover: entry => {
          if (!entry) { hoveredId = null; clearGlow(); highlight(); wake(); return; }
          if (entry.entity) { hoveredId = null; showGlow(entry.entity.found); } else { clearGlow(); hoveredId = entry.id; }
          highlight(); wake();
        },
        onPick: entry => {
          clearGlow(); hoveredId = null;
          if (entry.entity) togglePick(entry.entity, false);
          else { clearPicks(); current.current.onObjectSelect?.(entry.id, false); }
          highlight(); wake();
        }
      });
    };
    const holdMove = event => { if (holdFrom && Math.hypot(event.clientX - holdFrom[0], event.clientY - holdFrom[1]) > 4) { window.clearTimeout(holdTimer); holdFrom = null; } };
    const holdEnd = () => { window.clearTimeout(holdTimer); holdFrom = null; };
    window.addEventListener('pointermove', holdMove); window.addEventListener('pointerup', holdEnd);
    // Preview tint (F-c): while a feature panel is open the meshes from before it opened are kept; each new preview is compared with them (previewDiff.js): material taken away in red,
    // new or changed surfaces tinted. `tintBase` is null while no panel is open.
    const tint = createPreviewTint({ THREE, scene, container, meshes: () => nativeMeshes, units: () => displayUnit.current });   // the note's volumes in the document's units
    let tintBase = null, lastRows = [], rowsSeen = false;   // rowsSeen: a build has been drawn, so an empty lastRows is a model with no bodies, not one not drawn yet
    const panelOpen = () => Boolean(document.querySelector('.module-form.step-panel'));
    let closedTimer = 0;
    const onPreviewBusy = event => {   // only a change under way (busy) fixes the base: the rows before its preview arrives
      if (panelOpen()) { window.clearTimeout(closedTimer); if (event.detail?.busy && !tintBase && rowsSeen) tintBase = lastRows; return; }   // a first feature's base is the empty model: else its first preview (Extrude's 100 mm) became the base and 10 mm showed red (sketch pass 3)
      window.clearTimeout(closedTimer);   // a panel that is re-made while it previews looks closed for a moment: only a panel still gone half a second later is closed
      closedTimer = window.setTimeout(() => { if (!panelOpen()) { tintBase = null; tint.clear(); forgetPreview(); wake(); } }, 500);
    };
    window.addEventListener('mt-preview-busy', onPreviewBusy);
    const onPreviewDifference = event => { if (tintBase && panelOpen()) { tint.applyDifference(event.detail); wake(); } };   // F-c: the exact removed and added material replaces the estimate
    window.addEventListener('mt-preview-difference', onPreviewDifference);
    const onSelectOtherCommand = event => { if (event.detail?.action === 'view:select-other' && lastContext) openSelectOther(lastContext); };
    window.addEventListener('mt-view-command', onSelectOtherCommand);
    let lasso = null;   // View > Lasso: the loop being drawn (screen points), until the button is let go
    const lassoPath = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    lassoPath.setAttribute('class', 'lasso-overlay'); lassoPath.innerHTML = '<polyline fill="rgba(56,182,255,.12)" stroke="#38b6ff" stroke-width="1.5" stroke-dasharray="4 3" points="" />';
    const down = event => {
      if (lasso && event.button === 0) { lasso.points = [[event.clientX, event.clientY]]; lasso.additive = event.shiftKey || event.ctrlKey || event.metaKey; controls.enabled = false; container.appendChild(lassoPath); event.stopPropagation(); return; }
      boxPlain = false;
      if (event.button === 0 && event.shiftKey && !pointPick && !facePick) { boxStart = [event.clientX, event.clientY]; boxInvert = event.ctrlKey || event.metaKey; }      // Shift: the box adds; Shift + Ctrl: it inverts what is inside
      else if (event.button === 0 && plainBoxStarts(event) && !pointPick && !facePick && !handleDrag && !pick(event)) { boxStart = [event.clientX, event.clientY]; boxInvert = false; boxPlain = true; }   // a plain drag on empty space, where the mouse mapping leaves the left button free (SolidWorks and Fusion presets): the box replaces the selection
      if (event.button === 0) pointerStart = [event.clientX, event.clientY];
      window.clearTimeout(holdTimer); holdFrom = null;
      if (event.button === 0 && !event.shiftKey && !event.altKey && !pointPick && !facePick && !lasso && !handleDrag) {   // a click held still (0.7 s) opens Select Other
        holdFrom = [event.clientX, event.clientY];
        const at = { clientX: event.clientX, clientY: event.clientY };
        holdTimer = window.setTimeout(() => { if (holdFrom && pointerStart) { pointerStart = null; holdFrom = null; openSelectOther(at); } }, 700);
      }
    };
    // Shift + drag draws a box (as in SolidWorks): left to right takes what is inside it, right to left everything it touches
    let boxStart = null, boxInvert = false, boxPlain = false;
    const plainBoxStarts = event => {   // no modifier held, and the mapping gives the plain left button no camera job
      if (event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return false;
      const v = getValues();
      return plainLeftBoxes(v['nav.mapping'], v['nav.gestures']);
    };
    const boxMove = event => {
      if (!boxStart || lasso) return;
      if (Math.hypot(event.clientX - boxStart[0], event.clientY - boxStart[1]) < 6) return;
      const [x0, y0] = boxStart;
      lasso = { points: [[x0, y0]], additive: !boxPlain, crossing: event.clientX < x0, rect: true, invert: boxInvert };
      controls.enabled = false; container.appendChild(lassoPath); pointerStart = null;
    };
    const lassoMove = event => {
      boxMove(event);
      if (!lasso?.points.length) return;
      if (lasso.rect) {
        const [x0, y0] = lasso.start || (lasso.start = lasso.points[0]), x1 = event.clientX, y1 = event.clientY;
        lasso.crossing = x1 < x0; lasso.points = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]];
        const box = container.getBoundingClientRect();
        lassoPath.firstChild.setAttribute('points', lasso.points.map(([x, y]) => `${x - box.left},${y - box.top}`).join(' '));
        return;
      }
      lasso.points.push([event.clientX, event.clientY]);
      const box = container.getBoundingClientRect();
      lassoPath.firstChild.setAttribute('points', lasso.points.map(([x, y]) => `${x - box.left},${y - box.top}`).join(' '));
    };
    // Box select with a pick mode on (Faces, Edges, Corners, All): the faces, edges or corners inside the box (window, left to right) or touched by it (crossing, right to left).
    // Things behind another face are left out: a ray from the camera to the thing's own point has to reach it.
    const boxEntities = (boxRect, crossing, kinds) => {
      modelCache = null;
      const out = [], seenCorners = new Set(), tolerance = viewHeight() * 0.01, ndc = new THREE.Vector2();
      const hidden = p => {
        const ndcPoint = p.clone().project(camera); ndc.set(ndcPoint.x, ndcPoint.y);
        raycaster.setFromCamera(ndc, camera);
        const hit = raycaster.intersectObjects(surfaceMeshes, false).find(h => h.object.userData.isNativeSolid && section.keeps(h.point,h.object));
        return !!hit && hit.distance < p.clone().sub(raycaster.ray.origin).dot(raycaster.ray.direction) - tolerance;
      };
      for (const mesh of nativeMeshes.values()) {
        if (!mesh.visible || !mesh.userData.objectId) continue;
        const lines = mesh.userData.edges;
        if (lines && (kinds.includes('edge') || kinds.includes('vertex'))) {
          const positions = lines.geometry.attributes.position, scenePoints = [];
          for (let i = 0; i < positions.count; i++) scenePoints.push(new THREE.Vector3().fromBufferAttribute(positions, i).applyMatrix4(lines.matrixWorld));
          const pixels = scenePoints.map(toPixels);
          if (kinds.includes('vertex')) pixels.forEach((pixel, i) => {
            const point = scenePoints[i], name = `${point.x.toFixed(5)},${point.y.toFixed(5)},${point.z.toFixed(5)}`;
            if (seenCorners.has(name) || !pointSelected(pixel, boxRect)) return;
            seenCorners.add(name);
            if (section.keeps(point) && !hidden(point)) out.push(vertexEntity(point));
          });
          if (kinds.includes('edge')) {
            const count = Math.floor(positions.count / 2);
            for (const group of groupEdges(modelOf(lines), Array.from({ length: count }, (_, i) => i))) {
              if (!chainSelected(group.map(s => [pixels[s * 2], pixels[s * 2 + 1]]), boxRect, crossing)) continue;
              const middle = scenePoints[group[0] * 2].clone().lerp(scenePoints[group[0] * 2 + 1], 0.5);
              if (!section.keeps(middle) || hidden(middle)) continue;
              const entity = edgeEntity(lines, group[0], group);
              if (entity) out.push(entity);
            }
          }
        }
        const ends = mesh.userData.preview?.face_ends, index = mesh.geometry.index;
        if (kinds.includes('face') && Array.isArray(ends) && index) {
          const positions = mesh.geometry.attributes.position, pixels = new Map();
          const pixelOf = vertex => { if (!pixels.has(vertex)) pixels.set(vertex, toPixels(new THREE.Vector3().fromBufferAttribute(positions, vertex).applyMatrix4(mesh.matrixWorld))); return pixels.get(vertex); };
          ends.forEach((end, face) => {
            const start = face === 0 ? 0 : ends[face - 1], triangles = [];
            for (let t = start; t < end; t++) triangles.push([0, 1, 2].map(k => pixelOf(index.array[t * 3 + k])));
            if (!triangleSetSelected(triangles, boxRect, crossing)) return;
            const centre = new THREE.Vector3();
            [0, 1, 2].forEach(k => centre.add(new THREE.Vector3().fromBufferAttribute(positions, index.array[start * 3 + k]).applyMatrix4(mesh.matrixWorld)));
            centre.divideScalar(3);
            if (hidden(centre)) return;
            const entity = faceEntity(mesh, start);
            if (entity) out.push(entity);
          });
        }
      }
      return out;
    };
    const lassoUp = () => {
      boxStart = null;
      if (!lasso?.points.length) return;
      const { points: loop, additive, crossing, invert, rect } = lasso;
      lasso = null; controls.enabled = true; lassoPath.remove(); container.closest('.three-viewport')?.classList.remove('lasso-mode');
      const box = container.getBoundingClientRect(), chosen = [];
      const localLoop = loop.map(([x, y]) => [x - box.left, y - box.top]);
      if (rect && entityMode !== 'body' && boxKinds(entityMode).length && !pointPick && !facePick) {   // a pick mode is on: the box picks faces, edges or corners, not bodies
        const boxRect = rectOf(localLoop[0], localLoop[2]), found = boxEntities(boxRect, crossing, boxKinds(entityMode));
        if (invert) found.forEach(entity => togglePick(entity, true));
        else {
          if (!additive) clearPicks(true);
          found.forEach(addPick);
          if (picks.length && (current.current.selectedObjectIds || []).length) current.current.onObjectSelect?.(null, false);
          publishPicks();
        }
        clearGlow(); wake();
        return;
      }
      for (const mesh of nativeMeshes.values()) {
        if (!mesh.visible || !mesh.userData.objectId) continue;
        const pos = mesh.geometry.getAttribute('position'), point = new THREE.Vector3();
        const vertices = Array.from({ length: pos.count }, (_, i) => toPixels(point.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld)));
        if (lassoSelects(localLoop, vertices, mesh.geometry.index?.array, crossing)) chosen.push(mesh.userData.objectId);
      }
      if (invert) { chosen.forEach(id => current.current.onObjectSelect?.(id, true)); return; }      // Shift + Ctrl + box (SolidWorks: Ctrl inverts inside the box): what was selected goes, what was not comes; the rest is left alone
      if (additive && rect) { const have = new Set(current.current.selectedObjectIds || []); chosen.filter(id => !have.has(id)).forEach(id => current.current.onObjectSelect?.(id, true)); return; }      // Shift + box: everything inside is selected, whether it was or not (a body already selected stays)
      if (!chosen.length && !additive) current.current.onObjectSelect?.(null, false);
      chosen.forEach((id, index) => current.current.onObjectSelect?.(id, additive || index > 0));
    };
    renderer.domElement.addEventListener('pointermove', lassoMove);
    window.addEventListener('pointerup', lassoUp);
    const up = event => {
      if (event.button === 0 && pointerStart && Math.hypot(event.clientX - pointerStart[0], event.clientY - pointerStart[1]) < 5) {
        if (facePick) {   // Plane on face: the click belongs to the pick
          const rect = renderer.domElement.getBoundingClientRect();
          pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
          raycaster.setFromCamera(pointer, camera);
          const hit = raycaster.intersectObjects(surfaceMeshes, false).find(row => row.object.userData.isNativeSolid && row.face);
          if (hit) {
            facePick = false; container.closest('.three-viewport')?.classList.remove('picking-face');
            const n = sceneNormal(hit, raycaster.ray), p = hit.point;   // the scene's axes are (x, z, -y) of the model's
            window.dispatchEvent(new CustomEvent('mt-face-picked', { detail: { point: [p.x, -p.z, p.y], normal: [n.x, -n.z, n.y], objectId: hit.object.userData.objectId || null, triangle: hit.faceIndex,
              planar: facePlanar(hit.object.geometry.attributes.position.array, hit.object.geometry.index?.array, faceTriangleRange(hit.object.userData.preview?.face_ends, hit.faceIndex)) } }));
          }
          pointerStart = null;
          return;
        }
        if (onFlipArrow(event)) {   // the bend arrow of the last flange edge clicked: the flange bends the other way
          window.dispatchEvent(new CustomEvent('mt-flange-flip-click'));
          pointerStart = null;
          return;
        }
        if (pointPick) {   // a point field is open: the click is a pick, not a selection
          const found = pickPoint(event, { space: true });
          if (!found) sayMissed(event);
          if (found) {
            const bend = pickArrow === 'flange' ? flangeDirection(found) : null;
            if (bend) { flipAt = { position: found.scene.clone(), direction: bend.clone(), length: viewHeight() * 0.12 }; showFlipArrow(); }
            else if (flipState?.mate && found.kind === 'edge') { flipAt = null; showFlipArrow(); }   // an edge's own direction is not the way the part faces: no arrow rather than a wrong one
            else if (flipState?.mate && found.direction) { const d = found.direction; flipAt = { position: found.scene.clone(), direction: new THREE.Vector3(d[0], d[2], -d[1]).normalize(), length: viewHeight() * 0.12 }; showFlipArrow(); }   // a mate's flip arrow at the face clicked (AS-011)
            const reach = pickReach && found.kind === 'edge' ? reachOf(found.hit.object, Math.floor(found.hit.index / 2)) : null;   // a fillet: light everything it will round
            pin(reach ? { ...found, chain: reach.chain } : found);
            window.dispatchEvent(new CustomEvent('mt-point-picked', { detail: { kind: found.kind, point: found.point, direction: found.direction, objectId: found.hit?.object?.userData?.objectId || found.hit?.object?.parent?.userData?.objectId || null, ...(reach ? { reach: reach.edges } : {}) } }));
          }
          pointerStart = null;
          return;
        }
        if (rig.want) {   // a dialog field wants an origin item: a click on one fills the field
          const rect = renderer.domElement.getBoundingClientRect();
          pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
          raycaster.setFromCamera(pointer, camera);
          const name = rig.pick(raycaster);
          if (name) { window.dispatchEvent(new CustomEvent('mt-origin-picked', { detail: { name } })); pointerStart = null; return; }
        }
        if (event.altKey) { openSelectOther(event); pointerStart = null; return; }   // Alt + click: Select Other
        // SK-044 live check (2026-12-09): while a sketch asks for a plane the lit tiles are drawn over the bodies, so a click on one takes the tile,
        // not the face behind it (the click selected the box's face and no sketch began)
        if (choosingPlane && current.current.sketchable !== false) { const tile = planeAt(event); if (tile) { window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { orientation: tile.userData.sketchPlane } } })); pointerStart = null; return; } }
        // and a face of a part takes the sketch at once, as in SolidWorks, Fusion and Onshape: the click selected the part, and 'Pick a face' had to be pressed first
        if (choosingPlane && current.current.sketchable !== false && pick(event)) { window.dispatchEvent(new CustomEvent('mt-sketch-face-click')); if (facePick) { up(event); return; } }
        // An open feature panel takes bodies and sketches from a click (its Solid and Profile rows; its face and edge rows are point picks, above), so with a panel
        // open a click selects as Bodies does in every pick mode. All is the start mode now (Audit PF-016, 2026-12-08), and it must not stop a click filling the panel.
        const bodyClick = entityMode === 'body' || featurePanelOpen();
        if (!bodyClick && entityClick(event)) { pointerStart = null; return; }   // a face, edge or corner pick
        if (bodyClick && picks.length) clearPicks();
        const selectComponents = getValues()['select.components'];
        const id = (getValues()['select.bodies'] || selectComponents) && bodyClick ? pick(event) : null, clicked = id || getValues()['select.planes'] === false ? null : planeAt(event);   // audit PF-055: Planes off goes through the origin planes
        if (clicked) {
          const plane = clicked.userData.sketchPlane;
          if (choosingPlane && current.current.sketchable !== false) window.dispatchEvent(new CustomEvent('mt-sketch-command', { detail: { command: 'begin', choice: { orientation: plane } } }));
          else selectPlane(plane);
          pointerStart = null; return;
        }
        if (rig.selected) selectPlane(null);   // a click anywhere else lets go of the plane
        const shiftOnly = getValues()['select.shiftAddsOnly'], toggles = event.ctrlKey || event.metaKey;
        if (selectComponents && nativeMeshes.has(id)) {
          const componentOf = mesh => {
            const row = mesh.userData.preview;
            return row?.properties?.Component || row?.instance_path?.split('.')[0] || (row?.output_port || row?.label || mesh.userData.objectId).split('[')[0];
          };
          const key = componentOf(nativeMeshes.get(id));
          const members = [...nativeMeshes.values()].filter(mesh => mesh.visible && componentOf(mesh) === key).map(mesh => mesh.userData.objectId);
          const additive = event.shiftKey || toggles;
          const selected = new Set(current.current.selectedObjectIds);
          const remove = additive && (!shiftOnly || toggles) && members.every(member => selected.has(member));
          members.forEach((member, i) => {
            if (!additive || remove || !selected.has(member)) current.current.onObjectSelect?.(member, additive || i > 0);
          });
          pointerStart = null;
          return;
        }
        if (shiftOnly && event.shiftKey && !toggles) { if (id && !(current.current.selectedObjectIds || []).includes(id)) current.current.onObjectSelect?.(id, true); }
        else current.current.onObjectSelect?.(id, toggles || (!shiftOnly && event.shiftKey));
      }
      pointerStart = null;
    };
    // What was right-clicked: a flat or curved face, an edge or a corner of a body (with the point and the way it faces), or empty space; and every
    // body under the cursor, for Select Other. The menu that opens fits it (sceneContext.js).
    let spinning = false;   // continuous orbit
    // F10: direct modelling. In a face pick mode, press on the one flat face that is already picked (blue) and drag along its normal: on release the move is written as a
    // Press pull line of the model (or the distance of the Press pull that already moved this face; since PF-015 first the size of the feature that made the face, useInstant3D.js).
    // Anything else (another face, a shift or Alt press, an open dialog field)
    // is the usual click, orbit or pick.
    // The arrow of one flat face (F10; PF-015 Instant3D): drag it, or type a distance, and the face moves. `face` is what the drag reports when let go
    // (useInstant3D.js): the body's output, the point and outward normal, and the body and face index, so the feature that made the face gets the edit.
    // DM-108: a round wall that a cylinder or a hole sizes can be dragged too; its maker is known once its body's makers have been asked for.
    const roundWall = at => { const step = at && makerOfFace(at.meshId, at.face), made = step && (current.current.stepModules || []).find(row => row.name === step.module); return ROUND_WALLS.has(String(made?.class || '').split('.').pop()); };
    const faceArrow = (mesh, point, direction, at, round = false) => {
      const id = mesh?.userData?.objectId, chain = current.current.selectionInfo?.[id]?.callChain || [];
      const solid = solidOf(chain, current.current.libraryPreviewPath || '');
      if (!solid || !point || !direction) return null;
      if (at) makersOf(at.meshId);      // asked for now, so the maker is known by the time the face is let go
      const [x, y, z] = point, [nx, ny, nz] = direction, origin = new THREE.Vector3(x, z, -y);
      return { kind: 'normal', origin, anchor: origin, axis: new THREE.Vector3(nx, nz, -ny).normalize(), value: 0, name: 'distance', face: { solid, point, direction, id, ...(round ? { round } : {}), ...(at || {}) } };
    };
    // PF-015: one flat face picked (Faces or All) shows its arrow, so it can be dragged by the arrow, or a distance typed, without pressing on the face itself;
    // any other pick takes it away. Another handle (an open panel's) is left alone.
    const showFaceArrow = () => {
      if (handleDrag || pointPick || facePick || entityMode === 'body' || current.current.active === false) return false;
      const only = picks.length === 1 && picks[0].kind === 'face' && picks[0].at && picks[0].way && (picks[0].facts?.planar || roundWall(faceOfHit(picks[0].found))) ? picks[0] : null;
      const arrow = only && faceArrow(only.mesh, only.at, only.way, faceOfHit(only.found), !only.facts?.planar);
      if (!arrow) return false;
      handle = arrow; drawHandle(); return true;
    };
    const syncFaceArrow = () => {
      if (handle?.face?.solid && !handleDrag) { if (pillEdit) closePillEdit(); faceGhost(0); handle = null; drawHandle(); }
      if (!handle) showFaceArrow();
    };
    const onMakersKnown = () => { if (!handle && picks.length === 1 && picks[0].kind === 'face' && !picks[0].facts?.planar) showFaceArrow(); };      // a round wall's maker came in after the pick
    window.addEventListener('mt-face-makers', onMakersKnown);
    const faceDown = event => {
      if (event.button !== 0 || handleDrag || event.altKey || event.shiftKey || event.ctrlKey || event.metaKey || pointPick || facePick || entityMode === 'body') return;
      if (picks.length !== 1 || picks[0].kind !== 'face' || !(picks[0].facts?.planar || roundWall(faceOfHit(picks[0].found))) || current.current.active === false) return;
      if (handle && overHandle(event)) return;
      let found = null;
      try { found = pickWith(event); } catch { return; }
      if (!found || found.kind !== 'face' || entityOf(found)?.key !== picks[0].key) return;
      const mesh = found.hit.object, arrow = faceArrow(mesh, found.point, found.direction, faceOfHit(found), !picks[0].facts?.planar);
      if (!arrow) return;
      event.stopPropagation(); event.preventDefault();
      if (pillEdit) closePillEdit();
      handle = arrow;
      handle.stops = arrow.face.round ? [] : faceStopsOf(mesh);      // a round wall moves by its own size, not to a flat face
      handleDrag = { pointerId: event.pointerId, startX: event.clientX, startValue: 0, face: arrow.face, offset: axisDistance(event) || 0 };
      controls.enabled = false;
      renderer.domElement.setPointerCapture?.(event.pointerId); renderer.domElement.style.cursor = 'ns-resize'; drawHandle();
    };
    container.addEventListener('pointerdown', faceDown, true);
    const context = event => {
      event.preventDefault();
      setHover(null);
      lastContext = { clientX: event.clientX, clientY: event.clientY }; lastContextFound = null;
      let target = { kind: 'empty' }, hits = [];
      try {
        const found = pickPoint(event);
        lastContextFound = found && (found.kind === 'face' || found.kind === 'edge') ? found : null;   // for the menu's Select Loop and Tangent rows (PF-008)
        if (found) target = sceneTargetOf(found);
        hits = [...new Set(raycaster.intersectObjects(surfaceMeshes, false).filter(hit => hit.object.userData.isNativeSolid && section.keeps(hit.point,hit.object)).map(hit => hit.object.userData.objectId).filter(Boolean))];
      } catch { /* a failed pick leaves the plain menu */ }
      current.current.onContextMenu?.({ x: event.clientX, y: event.clientY, id: target.id || hoveredId, target, hits });
    };
    const leave = () => {
      pendingMove = null;   // a move still waiting for its frame must not bring the hover back
      hoveredId = null; if (entityMode !== 'body') clearGlow();
      setHover(null);
      window.dispatchEvent(new CustomEvent('mt-face-hover', { detail: null }));
      highlight();
    };
    renderer.domElement.addEventListener('pointermove', move);
    renderer.domElement.addEventListener('pointerdown', down);
    renderer.domElement.addEventListener('pointerup', up);
    renderer.domElement.addEventListener('contextmenu', context);
    renderer.domElement.addEventListener('pointerdown', () => { spinning = false; });   // any click stops a continuous orbit
    const doubleClick = event => {
      const tile = planeAt(event); if (tile) { window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:${LOOK[tile.userData.sketchPlane]}` } })); return; }
      // Instant3D (audit PF-014): a face double-clicked, in any pick mode, shows the sizes of the step that made it as pills on the model (FeaturePills.jsx, useInstant3D.js);
      // their Edit opens the step's panel, as this double-click did before
      const saved = pickOnly; pickOnly = 'face';
      let found = null;
      try { found = pickPoint(event); } catch { found = null; } finally { pickOnly = saved; }
      const at = faceOfHit(found), part = found && current.current.partOf?.(found.hit?.object?.userData?.objectId);
      if (part) { startPartWork({ mode: 'edit-here', name: part }); return; }      // in an assembly: that part, in its place
      if (at && !isNeighbour(at.meshId)) makersOf(at.meshId).then(() => { const step = makerOfFace(at.meshId, at.face); if (step) window.dispatchEvent(new CustomEvent('mt-feature-dimensions', { detail: { module: step.module, path: step.path, at: found.point } })); });
    };
    renderer.domElement.addEventListener('dblclick', doubleClick);
    renderer.domElement.addEventListener('pointerleave', leave);
    let currentBox=box;
    let solidBox=null;   // the solids' bounds at the last update (null before the first): a part that grows past them is fitted
    const section=createSectionView({renderer,meshes:()=>surfaceMeshes,lineMaterials:[edgeMaterial,hiddenEdgesMaterial,lines.material],box:()=>currentBox,
      uncut:mesh=>isUncut(current.current.selectionInfo?.[mesh.userData.objectId]?.callChain,current.current.uncut)});
    const analysisOverlays=attachAnalysisOverlays({scene,getCamera:()=>camera,renderer,wake,meshes:()=>surfaceMeshes,keeps:point=>section.keeps(point),solidOfMesh:mesh=>partOf(mesh).solid||''});   // P5 analysis overlay hook
    const dropSubDCage=attachSubDCage({scene,getCamera:()=>camera,renderer,container,wake});
    let agentMirror=null;   // attached below, once animateTo exists
    const sketchOverlay=attachSketchOverlay({scene,getCamera:()=>camera,renderer,wake,path:()=>viewKey});   // CM052 sketches drawn in 3D hook
    const sketch3d=attachSketch3D({scene,getCamera:()=>camera,renderer,controls,container,wake,meshes:()=>surfaceMeshes,keeps:hit=>section.keeps(hit.point,hit.object),active:()=>current.current.active!==false});   // SC289 3D sketch editor hook
    const sketchInView=attachSketchInView({scene,getCamera:()=>camera,controls,container,wake,ortho:half=>{useCamera(orthographic);orthoHalf=half;camera.zoom=1;applyAspect();},ownCamera:()=>useCamera(getValues()['graphics.projection']==='orthographic'?orthographic:perspective),hidden:()=>[grid,...gridLabels.map(label=>label.sprite)],box:()=>currentBox,animateTo:(...args)=>animateTo(...args),stopTween:()=>{tween=null;},active:()=>current.current.active!==false});   // SK-019 sketch in the 3D view hook
    const renderStudio=attachRenderStudio({scene,getCamera:()=>camera,renderer,wake,meshes:()=>surfaceMeshes,active:()=>current.current.active!==false,controls,selected:()=>current.current.selectedObjectIds||[],hide:()=>[grid,rig.group,shadow,...gridLabels.map(label=>label.sprite)]});   // SC216 render mode hook
    const motionViewport=attachMotionViewport({scene,getCamera:()=>camera,renderer,controls,wake,meshes:()=>nativeMeshes});   // P4 motion viewport hook
    const roboticsViewport=attachRoboticsViewport({scene,wake,meshes:()=>nativeMeshes});   // Robotics overlay hook
    const partTriad=attachPartTriad({scene,getCamera:()=>camera,renderer,controls,container,wake,meshes:()=>nativeMeshes});   // AS-017 part triad hook
    const dofTriad=attachDofTriad({scene,meshes:()=>nativeMeshes,chainOf:id=>current.current.selectionInfo?.[id]?.callChain,viewKey:()=>current.current.viewKey,wake});   // AS-013 DOF triad hook
    const altMate=attachAltDragMate({dom:renderer.domElement,controls,pick:event=>{const saved=entityMode;entityMode='mate';try{const found=pickWith(event),entity=found&&entityOf(found);return entity&&entity.kind!=='vertex'&&entity.at?{kind:entity.kind,facts:entity.facts,at:entity.at,way:entity.way,...partOf(entity.mesh||entity.lines?.parent)}:null;}finally{entityMode=saved;}}});   // AS-012 Alt-drag mate hook
    const contextFade=attachContextFade({meshes:()=>nativeMeshes,wake});   // AS-025 edit in context hook
    faceScene=attachFaceMakers({THREE,meshes:()=>nativeMeshes,wake:()=>{highlight();wake();},getValues,chainOf:id=>current.current.selectionInfo?.[id]?.callChain});
    coloursByPart.current=()=>Boolean(faceScene?.byPart());
    const panelClear=attachPanelClear({THREE,container,getCamera:()=>camera,meshes:()=>nativeMeshes,makeRoom:(room,again)=>slideModel(room,again)});   // HA-16: the command panel moves off a part just picked under it
    let tween = null, captureBox = null;
    const animateTo = (position, target, immediate = false) => {   // Navigation: animate view changes
      const v = getValues();
      wake();
      if (immediate || !v['nav.animate']) { camera.position.fromArray(position); controls.target.fromArray(target); controls.update(); if (camera.isOrthographicCamera) fitOrtho(); return; }
      tween = { from: [camera.position.clone(), controls.target.clone()], to: [new THREE.Vector3().fromArray(position), new THREE.Vector3().fromArray(target)], duration: 380 / v['nav.animationSpeed'], began: performance.now() };
    };
    const stepTween = now => {
      if (!tween) return;
      const k = Math.min(1, (now - tween.began) / tween.duration), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      camera.position.lerpVectors(tween.from[0], tween.to[0], e); controls.target.lerpVectors(tween.from[1], tween.to[1], e);
      if (k >= 1) { camera.position.copy(tween.to[0]); controls.target.copy(tween.to[1]); tween = null; if (camera.isOrthographicCamera) fitOrtho(); }   // land exactly: lerp rounding would turn a top view
    };
    // GAP-055: a command panel opened over a part: the model slides into the part of the view left free, seen from the same side and no larger
    const slideModel = (room, again) => {
      const was = [camera.position.clone(), controls.target.clone(), orthoHalf, camera.zoom], first = was[0].distanceTo(was[1]);
      const put = (position, target, half, zoom) => { camera.position.copy(position); controls.target.copy(target); orthoHalf = half; camera.zoom = zoom; applyAspect(); camera.updateProjectionMatrix(); camera.updateMatrixWorld(true); };
      let goal = null, next = room;
      for (let turn = 0; next && turn < 4; turn++) {   // tried out of sight, until the parts stand in the free part
        if (turn && Math.abs(next.shift) < 3 && Math.abs(next.scale - 1) < 0.02) break;
        goal = slideTo(next);
        if (goal[0].distanceTo(goal[1]) < first) goal[0].sub(goal[1]).setLength(first).add(goal[1]);   // never closer than it was
        put(goal[0], goal[1], camera.isOrthographicCamera ? goal[0].distanceTo(goal[1]) * Math.tan(THREE.MathUtils.degToRad(perspective.fov / 2)) : orthoHalf, camera.isOrthographicCamera ? 1 : camera.zoom);
        next = again?.();
      }
      put(...was);
      if (goal) animateTo(goal[0].toArray(), goal[1].toArray());
    };
    const slideTo = ({ shift, scale }) => {
      const tan = Math.tan(THREE.MathUtils.degToRad(perspective.fov / 2)), toward = camera.position.clone().sub(controls.target);
      const distance = (camera.isOrthographicCamera ? orthoHalf / camera.zoom / tan : toward.length()) * scale, perPixel = 2 * distance * tan / Math.max(container.clientHeight, 1);
      const move = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).multiplyScalar(-shift * perPixel), target = controls.target.clone().add(move);
      return [target.clone().add(toward.setLength(distance)), target];
    };
    const fitScale = () => 100 / getValues()['nav.fitSize'];
    const fitView=(immediate=false)=>{
      const shown=onlyBox||currentBox,center=shown.getCenter(new THREE.Vector3()),size=shown.getSize(new THREE.Vector3());
      // nothing built yet (a new file: one point at the origin): frame the ground plane's outline, so all of it is on screen (2026-12-11)
      const empty=Math.max(size.x,size.y,size.z)<1e-6,ground=empty?frameHalfTarget(0)*1.15:0;
      const box=container.getBoundingClientRect(),span=container.clientWidth>0?freeSpan(box,viewCovers(container.closest('.three-viewport'))):null;
      const narrow=span&&span.shift?Math.max(1,0.56*container.clientHeight/span.width):1;   // a tall, narrow stretch beside the panels: further away, so the model fits across it too
      const radius=Math.max(size.x,size.y,size.z,0.05,ground)*narrow,s=fitScale();
      const toward=new THREE.Vector3(1.4,.9,1.65),far=toward.length()*radius*s*lensDistance(LENS.usual,perspective.fov);toward.normalize();   // the same size on screen at every perspective angle
      const position=center.clone().addScaledVector(toward,stand(center,toward,far)),target=center.clone();
      // The Browser (left) and a command panel (right, or left) cover part of the view: slide the camera sideways so the model sits in the part that is left (viewFreeArea.js, HA-16).
      if(span&&span.shift){
        const toward=target.clone().sub(position),right=new THREE.Vector3().crossVectors(toward,camera.up).normalize();
        const perPixel=2*toward.length()*Math.tan(THREE.MathUtils.degToRad((camera.fov||perspective.fov)/2))/Math.max(container.clientHeight,1);
        const shift=right.multiplyScalar(-span.shift*perPixel);
        position.add(shift);target.add(shift);
      }
      animateTo(position.toArray(),target.toArray(),immediate);
    };
    fit.current=fitView;
    let remembered=null;   // the camera from before a sketch opened (When a sketch ends > Back to the view from before)
    pose.current={
      get:()=>({position:camera.position.toArray(),target:controls.target.toArray(),section:sectionForView(section.get()),display:displayNow(current.current.viewKey)}),   // PF-060: a saved view keeps its cuts; and what is hidden, faded and coloured (AS-146)
      set:next=>{animateTo(next.position,next.target);showDisplay(current.current.viewKey,next.display);if(next.section!==undefined){section.set(sectionFromView(next.section));setSectionState(section.get());}},
      orbitAround:(pivotMm, axis, degrees)=>{
        const pivot = toThreePoint(pivotMm.map(n => n / 1000));
        const direction = toThreePoint(['X','Y','Z'].map(name => Number(name === axis)));
        const offset = camera.position.clone().sub(pivot);
        if (offset.lengthSq() < 1e-16) return false;
        offset.applyAxisAngle(direction, THREE.MathUtils.degToRad(degrees));
        animateTo(offset.add(pivot).toArray(), pivot.toArray());
        return true;
      },
      orient:(spin,tilt,immediate=false)=>{const target=controls.target.clone(),distance=Math.max(camera.position.distanceTo(target),1e-3);animateTo(positionFor(spin,tilt,target.toArray(),distance),target.toArray(),immediate);},   // turn about the target to a spin and tilt (viewAngles.js), keeping the distance
      lens:()=>camera.isOrthographicCamera?0:perspective.fov,   // the perspective angle, 0 for flat (ViewAngles.jsx)
      setLens:(value,keep)=>{   // `keep` writes it to the preferences; while the number is dragged only the view changes
        if(sketchInView.drawing())return camera.isOrthographicCamera?0:perspective.fov;   // a sketch is drawn flat
        if(value){setFov(value);useCamera(perspective);}else useCamera(orthographic);
        wake();
        if(keep)for(const [id,next] of [['graphics.projection',value?'perspective':'orthographic'],...(value?[['graphics.fov',value]]:[])])if(getValues()[id]!==next)updateSetting(id,next);
        return value;
      },
      preset:id=>{
        const c=currentBox.getCenter(new THREE.Vector3()),sz=currentBox.getSize(new THREE.Vector3());
        const far=Math.max(sz.x,sz.y,sz.z,0.05)*2.4*fitScale()*lensDistance(LENS.usual,perspective.fov),side=presetPose(id,c.toArray(),1);
        const next=side&&presetPose(id,c.toArray(),stand(c,new THREE.Vector3().fromArray(side.position).sub(c).normalize(),far));
        if(next)animateTo(next.position,next.target);
      },
    };
    agentMirror=attachAgentMirror({THREE,scene,getCamera:()=>camera,controls,perspective,animateTo,section,onSection:()=>setSectionState(section.get()),wake,
      meshes:()=>nativeMeshes,viewHeight,isActive:()=>current.current.active!==false,sourcePath:()=>/\.mt$/i.test(current.current.viewKey||'')?current.current.viewKey:'',
      selected:()=>current.current.selectedObjectIds||[],onStatus:setMirror,
      onLight:light=>{for(const [id,value] of Object.entries(light||presetSettings('studio')))updateSetting(id,value);}});
    mirrorRef.current=agentMirror;
    const answerEye=event=>{const to=camera.position.clone().sub(controls.target);event.detail?.reply?.([to.x,-to.z,to.y]);};   // Aim at face: where the eye is, in the model's frame
    window.addEventListener('mt-view-eye',answerEye);
    const markSampler=attachMarkSampler({THREE,scene,canvas:renderer.domElement,getCamera:()=>camera,meshes:()=>surfaceMeshes,section,box:()=>currentBox,wake,
      display:()=>displayNow(current.current.viewKey),path:()=>current.current.viewKey||'',isActive:()=>current.current.active!==false});   // what the Chat's message says of this view, and the marks drawn on it
    if(current.current.follow)agentMirror.setFollow(true);   // Follow was on before this view was made (a reload, another file)
    let lastMiddle = 0;
    const middleClick = event => {   // Navigation: middle double-click
      if (event.button !== 1) return;
      const now = performance.now();
      if (now - lastMiddle < 350) { const action = getValues()['nav.middleDouble']; if (action === 'fit') fitView(); else if (action === 'home') pose.current?.preset('iso'); lastMiddle = 0; } else lastMiddle = now;
    };
    renderer.domElement.addEventListener('mouseup', middleClick);
    // Look face-on at a plane (model axes: center, normal; half the size to frame, 0 for the model's). `again` (Normal To): a face is seen from its front, and a
    // view that already looks straight along the normal turns to the other side (planeFrames.normalToSide).
    const lookStraight=(frame,again)=>{
      const {center,normal}=frame,half=frame.half||(currentBox&&!currentBox.isEmpty()?currentBox.getSize(new THREE.Vector3()).length()/2:0.1),target=new THREE.Vector3(center[0],center[2],-center[1]),n=new THREE.Vector3(normal[0],normal[2],-normal[1]).normalize();
      const view=camera.position.clone().sub(controls.target).normalize();
      const side=again?normalToSide(view.toArray(),n.toArray(),Boolean(frame.front)):Math.sign(camera.position.clone().sub(target).dot(n))||1,fov=THREE.MathUtils.degToRad(camera.fov||perspective.fov),aspect=Math.max(container.clientWidth/Math.max(container.clientHeight,1),0.2);
      const reach=Math.max(half,0.02)*1.15/Math.tan(fov/2)/Math.min(1,aspect);   // far enough that the grid square fits the shorter side
      const position=target.clone().addScaledVector(n,side*reach);
      if(Math.abs(n.dot(camera.up))>0.999)position.z+=reach*1e-3;   // straight above or below: a hair off, so the view keeps an up direction
      animateTo(position.toArray(),target.toArray());
    };
    const onCommand=event=>{
      if(current.current.active===false)return;   // every open file keeps its 3D view mounted: only the file on screen turns its camera (and answers a snapshot)
      const action=event.detail?.action||'';
      if(sketchInView.command(action))return;   // SK-019: Normal To while orbiting a sketch goes back to drawing it
      if(action==='fit')fitView();
      else if(action==='zoom:in'||action==='zoom:out'){const factor=action==='zoom:in'?0.8:1.25;if(camera.isOrthographicCamera)camera.zoom=Math.max(0.01,camera.zoom/factor);else camera.position.sub(controls.target).multiplyScalar(factor).add(controls.target);camera.updateProjectionMatrix();controls.update();}
      else if(action.startsWith('view:section:')){   // Review > Section: cut the view; the panel on the viewport moves the plane
        const axis=action.slice(13),next=axis==='off'?{active:false,plane:null}:{active:true,plane:null,axis,position:section.get().active&&section.get().axis===axis?section.get().position:.5,flip:flipToFace(axis,camera.position,controls.target)};
        section.set(next);setSectionState(section.get());
      }
      else if(action==='view:move-triad'&&event.detail?.id)partTriad.start(event.detail);   // AS-017: Move (drag) moves or turns the part through its mates, stopping at contact (partTriad.js)
      else if(action==='view:lasso' || action==='view:lasso-crossing'){lasso={points:[],additive:false,crossing:action==='view:lasso-crossing'};container.closest('.three-viewport')?.classList.add('lasso-mode');}
      else if(action==='view:bodies'&&event.detail?.reply&&current.current.active!==false){   // the bodies with their call chain and their box as built, in model metres (exploded views)
        event.detail.reply([...nativeMeshes].map(([id,mesh])=>{if(!mesh.geometry.boundingBox)mesh.geometry.computeBoundingBox();const b=mesh.geometry.boundingBox;return {id,chain:current.current.selectionInfo?.[id]?.callChain||[],box:b&&!b.isEmpty()?[b.min.x,-b.max.z,b.min.y,b.max.x,-b.min.z,b.max.y]:null};}));
      }
      else if(action==='view:move-triad-stop')partTriad.stop();
      else if(action==='view:motion-frame' && current.current.active!==false){
        renderer.render(scene,camera);
        event.detail.capture(renderer.domElement);
      }
      else if(action==='view:render'&&current.current.active!==false){   // View > Render: the view as it is, at the canvas's full resolution, as a PNG
        try{renderer.render(scene,camera);const link=document.createElement('a');link.href=renderer.domElement.toDataURL('image/png');link.download=`${(current.current.libraryPreviewPath||'model').split('/').pop().replace(/\.mt$/,'')}_render.png`;document.body.appendChild(link);link.click();link.remove();}catch(exc){console.warn('render failed',exc);}
      }
      else if(action.startsWith('view:nav:')||action.startsWith('nav:')){   // right-click Navigate: the left button orbits, pans or zooms until the next choice; spin turns the view round and round
        const M=THREE.MOUSE,mode=action.replace(/^(view:)?nav:/,'');
        if(mode==='spin'){spinning=!spinning;if(spinning){const turn=()=>{if(!spinning)return;const offset=camera.position.clone().sub(controls.target).applyAxisAngle(camera.up,0.004);camera.position.copy(controls.target).add(offset);controls.update();wake();requestAnimationFrame(turn);};requestAnimationFrame(turn);}}
        else{configureControls();controls.mouseButtons={...controls.mouseButtons,LEFT:mode==='pan'?M.PAN:mode==='zoom'?M.DOLLY:M.ROTATE};}
      }
      else if(action==='section:plane'&&event.detail?.origin&&event.detail?.normal){   // a cut through a picked face (right-click Section View) or any plane
        const o=event.detail.origin,n=event.detail.normal;
        section.set({active:true,position:.5,plane:{origin:[o[0],o[2],-o[1]],normal:[-n[0],-n[2],n[1]]}});setSectionState(section.get());
      }
      else if(action==='section:clear'){section.set({active:false,plane:null});setSectionState(section.get());}
      else if(action==='view:frame'&&event.detail?.frame)lookStraight(event.detail.frame,false);   // a sketch ended: look face-on at the plane it sits on, so the sketch and its grid fill the view
      else if(action==='view:normal-to'){   // Normal To (Ctrl+8, Audit PF-019): straight at the face right-clicked (its frame comes with the command) or the flat face picked last;
        // with neither, the Browser answers with the sketch or plane selected there (mt-normal-to); pressed again, the view turns to the other side
        const face=[...picks].reverse().find(row=>row.kind==='face'&&row.facts?.planar&&row.facts.normal);
        const frame=event.detail?.frame||(face?{center:face.facts.centroid,normal:face.facts.normal,half:0,front:true}:null);
        if(frame)lookStraight(frame,true);
        else if(!event.detail?.asked)window.dispatchEvent(new CustomEvent('mt-normal-to'));
      }
      else if(action==='view:zoomSelection'){     // Zoom to Selection: the camera keeps its direction and comes in on the selected bodies (nothing selected: the whole model)
        const ids=event.detail?.ids||(event.detail?.sketch?[]:current.current.selectedObjectIds)||[],box=new THREE.Box3();let any=false;
        for(const mesh of nativeMeshes.values())if(mesh.visible&&ids.includes(mesh.userData.objectId)){box.expandByObject(mesh);any=true;}
        if(event.detail?.sketch)scene.traverse(item=>{if(item.userData.sketch===event.detail.sketch&&item.visible&&!item.userData.dimension){box.expandByObject(item);any=true;}});   // a sketch's curves (its dimension labels are left out)
        if(!any||box.isEmpty())fitView();
        else{const middle=box.getCenter(new THREE.Vector3()),span=box.getSize(new THREE.Vector3()),radius=Math.max(span.x,span.y,span.z,0.005),aim=camera.position.clone().sub(controls.target).normalize();
          animateTo(middle.clone().addScaledVector(aim,radius*2.4).toArray(),middle.toArray());}
      }
      else if(action==='view:zoomPoint'&&event.detail?.at){   // a finding of a check (a clash, a hole out of line): the camera keeps its direction and comes close to the place
        const [x,y,z]=event.detail.at,away=Math.max((Number(event.detail.radius)||0)*8,0.05),aim=camera.position.clone().sub(controls.target).normalize(),middle=new THREE.Vector3(x,z,-y);
        animateTo(middle.clone().addScaledVector(aim,away).toArray(),middle.toArray());
      }
      else if(action==='view:remember'){const now=pose.current?.get();remembered=now?{position:now.position,target:now.target}:null;}   // the camera only: leaving a sketch keeps the cuts   // a sketch opens: keep the view it was opened from
      else if(action==='view:restore'){if(remembered&&pose.current)pose.current.set(remembered);remembered=null;}
      else if(action==='view:forget'){remembered=null;}
      else if(action==='view:save'){if(event.detail?.name){saveView(viewKey,event.detail.name,pose.current.get());setSavedViews(readViews(viewKey));}}
      else if(action==='view:precise-orbit'){
        const target = controls.target;
        setOrbitPivot([target.x, -target.z, target.y].map(n => Number((n * 1000).toFixed(4))));
      }
      else if(action.startsWith('view:'))pose.current?.preset(action.slice(5));
      else if(action==='pose'&&event.detail?.pose)pose.current?.set(event.detail.pose);
      else if(action==='capture'&&typeof event.detail?.done==='function'&&current.current.active!==false){   // a clean picture of the model (no grid, axes or shadow), framed tightly; the view is put back afterwards
        const live=new THREE.Box3();scene.traverse(item=>{if(item.isMesh&&item.userData.objectId)live.expandByObject(item);});
        captureBox=(captureBox||currentBox.clone()).union(live.isEmpty()?currentBox:live);const frameBox=captureBox;   // kept between captures, so every step of a build is framed the same
        const props=[grid,rig.group,shadow,...gridLabels.map(label=>label.sprite)].filter(Boolean),was=props.map(item=>item.visible),saved={position:camera.position.clone(),target:controls.target.clone(),zoom:camera.zoom,orthoHalf};   // orthoHalf too: the capture refits it
        props.forEach(item=>{item.visible=false;});
        const c=frameBox.getCenter(new THREE.Vector3()),sz=frameBox.getSize(new THREE.Vector3()),r=Math.max(sz.x,sz.y,sz.z,0.05),k=(event.detail.zoom||0.72)*Math.max(1,lensDistance(LENS.usual,perspective.fov));
        controls.target.copy(c);camera.position.set(c.x+r*1.4*k,c.y+r*.9*k,c.z+r*1.65*k);controls.update();if(camera.isOrthographicCamera)fitOrtho();
        let url=null;
        try{
          const ratio=renderer.getPixelRatio(),crop=event.detail.aspect;
          if(crop){   // back the camera off until the whole model is inside the picture, so a crop to its outline never cuts a part off
            for(let tries=0;tries<12;tries++){
              camera.updateMatrixWorld();camera.updateProjectionMatrix();
              const reach=Math.max(...[frameBox.min.x,frameBox.max.x].flatMap(x=>[frameBox.min.y,frameBox.max.y].flatMap(y=>[frameBox.min.z,frameBox.max.z].map(z=>{const point=new THREE.Vector3(x,y,z).project(camera);return Math.max(Math.abs(point.x),Math.abs(point.y));}))));
              if(reach<=0.74)break;
              if(camera.isOrthographicCamera)camera.zoom/=1.12;else camera.position.sub(controls.target).multiplyScalar(1.12).add(controls.target);
              controls.update();
            }
          }   // with an aspect, the picture is cropped to the model's outline at that shape, drawn at twice the resolution
          if(crop&&ratio<2)renderer.setPixelRatio(2);
          renderer.render(scene,camera);
          const source=renderer.domElement;let sx=0,sy=0,sw=source.width,sh=source.height;
          if(crop){
            camera.updateMatrixWorld();
            const corners=[];for(const x of [frameBox.min.x,frameBox.max.x])for(const y of [frameBox.min.y,frameBox.max.y])for(const z of [frameBox.min.z,frameBox.max.z])corners.push(new THREE.Vector3(x,y,z).project(camera));
            const xs=corners.map(point=>(point.x+1)/2*source.width),ys=corners.map(point=>(1-point.y)/2*source.height),minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
            let w=(maxX-minX)*(event.detail.margin||1.2),h=(maxY-minY)*(event.detail.margin||1.2);
            if(w/h<crop)w=h*crop;else h=w/crop;
            const fit=Math.min(1,source.width/w,source.height/h);w*=fit;h*=fit;
            sw=w;sh=h;sx=Math.min(Math.max(0,(minX+maxX)/2-w/2),source.width-w);sy=Math.min(Math.max(0,(minY+maxY)/2-h/2),source.height-h);
          }
          const width=Math.min(event.detail.width||1280,Math.round(sw)),height=Math.max(1,Math.round(width*sh/Math.max(sw,1))),copy=document.createElement('canvas');
          copy.width=width;copy.height=height;copy.getContext('2d').drawImage(source,sx,sy,sw,sh,0,0,width,height);url=copy.toDataURL('image/jpeg',0.88);
          if(crop&&ratio<2)renderer.setPixelRatio(ratio);
        }catch(exc){console.warn('capture failed',exc);}
        camera.position.copy(saved.position);controls.target.copy(saved.target);camera.zoom=saved.zoom;orthoHalf=saved.orthoHalf;applyAspect();camera.updateProjectionMatrix();controls.update();props.forEach((item,index)=>{item.visible=was[index];});
        event.detail.done(url);
      }
      else if(action==='snapshot'&&typeof event.detail?.done==='function'&&current.current.active!==false){   // the view exactly as it is right now (nothing moved, nothing hidden), for a bug report
        let url=null;
        try{
          renderer.render(scene,camera);
          const source=renderer.domElement,width=Math.min(event.detail.width||640,source.width),height=Math.max(1,Math.round(width*source.height/Math.max(source.width,1))),copy=document.createElement('canvas');
          copy.width=width;copy.height=height;copy.getContext('2d').drawImage(source,0,0,width,height);
          url=copy.toDataURL('image/jpeg',0.82);
        }catch(exc){console.warn('snapshot failed',exc);}
        event.detail.done(url);
      }
      else if(action==='export'&&typeof event.detail?.done==='function'&&current.current.active!==false){   // the solids in the scene (ids and colours, with their triangles when asked), for the Start screen's film
        const rows=[];
        scene.traverse(item=>{
          if(!item.isMesh||!item.userData.objectId||!item.geometry?.getAttribute('position'))return;
          const row={id:item.userData.objectId,color:'#'+new THREE.Color(item.userData.baseColor??item.material.color.getHex()).getHexString()};
          if(event.detail.geometry){row.positions=Array.from(item.geometry.getAttribute('position').array,value=>Math.round(value*1e4)/1e4);row.indices=item.geometry.index?Array.from(item.geometry.index.array):[];}
          rows.push(row);
        });
        event.detail.done(rows);
      }
    };
    window.addEventListener('mt-view-command',onCommand);
    const kept=keptCamera(viewKey);   // HS-11, HS-02: a view made again for the same open file keeps its camera (cameraMemory.js); only a file just opened is fitted
    if(view.current){controls.target.copy(view.current.target);camera.position.copy(view.current.position);}
    else if(kept){controls.target.fromArray(kept.target);camera.position.fromArray(kept.position);}
    else fitView(true);
    if (camera.isOrthographicCamera) fitOrtho();
    if(kept&&!view.current&&camera.isOrthographicCamera&&kept.orthoHalf){orthoHalf=kept.orthoHalf;camera.zoom=kept.zoom||1;applyAspect();camera.updateProjectionMatrix();}
    const inspectCamera=()=>{
      container.dataset.cameraPosition=JSON.stringify(camera.position.toArray());
      container.dataset.cameraTarget=JSON.stringify(controls.target.toArray());
    };
    controls.addEventListener('change',inspectCamera);
    const update=data=>{
      const nextSegments=data.segments || [];
      const changed=!sameSegments(segments,nextSegments);
      tint.clear();
      const pickedShapes=picks.map(row=>row.mesh?.userData?.shapeVersion);
      const counts=reconcileMeshes(scene,nativeMeshes,data.meshes || []);
      if(designPreview)for(const mesh of nativeMeshes.values())if(mesh.visible){mesh.visible=false;hiddenForPreview.push(mesh);}   // the model came in after the design: the design stays in its place
      syncPictures(scene,data.pictures);
      // picked faces and edges belong to the meshes that were drawn: a pick stays while its body is the same mesh with the same shape (fading the other
      // bodies, or a colour change, keeps it), and is dropped when its body changed or went
      if(picks.length){const stale=picks.some((row,i)=>!row.mesh||nativeMeshes.get(row.mesh.userData.objectId)!==row.mesh||row.mesh.userData.shapeVersion!==pickedShapes[i]||(row.lines&&row.lines.parent!==row.mesh));if(stale)clearPicks();}
      surfaceMeshes=[...nativeMeshes.values()];
      agentMirror?.redraw();   // the live window mirror's highlights belong to the meshes just drawn
      lastRows=data.meshes || []; rowsSeen=true;
      if(tintBase&&panelOpen()&&tintBase!==lastRows)tint.apply(tintBase,lastRows);   // F-c preview tint
      applyPoses();
      section.refresh();
      if(changed){
        segments=nextSegments;
        updatePositions(lineGeometry,segments.flatMap(row=>[...scenePoint(row.from),...scenePoint(row.to)]));
        for(const tube of planTubes)scene.remove(tube);
        planTubes=segments.map(segment=>{
          const from=toThreePoint(segment.from),to=toThreePoint(segment.to),direction=new THREE.Vector3().subVectors(to,from);
          const length=direction.length(),tube=new THREE.Mesh(planTubeGeometry,planTubeMaterial);
          tube.position.copy(from).add(to).multiplyScalar(.5);
          if(length>0)tube.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),direction.normalize());
          tube.scale.set(Math.max(radius*.018,.035),length,Math.max(radius*.018,.035));
          tube.renderOrder=3;tube.visible=false;scene.add(tube);return tube;
        });
        for(const overlay of overlays)if(overlay.geometry.attributes.position.count<segments.length*2){
          overlay.geometry.dispose();overlay.geometry=new THREE.BufferGeometry();
          overlay.geometry.setAttribute('position',new THREE.Float32BufferAttribute(new Float32Array(Math.max(6,segments.length*6)),3));
        }
      }
      for(const [id,marker] of markers)if(!data.points.has(id)){scene.remove(marker);markers.delete(id);}
      data.points.forEach(point=>{
        let marker=markers.get(point.id);
        if(!marker){marker=new THREE.Mesh(pointGeometry,pointMaterial);marker.userData.objectId=point.id;markers.set(point.id,marker);scene.add(marker);}
        marker.position.copy(toThreePoint(point.coordinates));
      });
      currentBox=new THREE.Box3();
      segments.forEach(row=>{currentBox.expandByPoint(toThreePoint(row.from));currentBox.expandByPoint(toThreePoint(row.to));});
      data.points.forEach(point=>currentBox.expandByPoint(toThreePoint(point.coordinates)));
      (data.meshes || []).forEach(mesh=>boundingPoints(mesh).forEach(point=>currentBox.expandByPoint(toThreePoint(point))));
      if(currentBox.isEmpty())for(const picture of data.pictures||[])pictureCorners(picture).forEach(point=>currentBox.expandByPoint(toThreePoint(point)));   // only pictures so far: fit them
      if(currentBox.isEmpty())currentBox.expandByPoint(new THREE.Vector3());
      const solids=new THREE.Box3();(data.meshes || []).forEach(mesh=>boundingPoints(mesh).forEach(point=>solids.expandByPoint(toThreePoint(point))));
      // the user, 2026-12-11: "after building a part, it should fit to screen". A part built or grown past its last bounds (a first feature in an
      // empty file, each step of a live build, a part applied from the Chat) is fitted; an edit inside the part keeps the person's view, and a
      // sketch being drawn (lines, not solids) never moves it. The first update of a view is left to the kept camera below.
      const grew=solidBox!==null&&!solids.isEmpty()&&(solidBox.isEmpty()||!solidBox.clone().expandByScalar(Math.max(solidBox.getSize(new THREE.Vector3()).length()*0.01,1e-6)).containsBox(solids));
      if(solidBox===null||!solids.isEmpty())solidBox=solids;   // a failed or empty preview build keeps the last bounds: the part coming back is not "grown" (HS-11)
      rig.setQuiet((data.meshes||[]).length>0||segments.length>0);   // a part is there: the origin is drawn faint (originRig.js)
      const newRadius=Math.max(...currentBox.getSize(new THREE.Vector3()).toArray(),1);
      for(const cam of [perspective,orthographic]){cam.near=Math.max(newRadius/1000,.01);cam.far=Math.max(newRadius*20,camera.position.distanceTo(controls.target)*4,100);cam.updateProjectionMatrix();}
      gridBox=currentBox;refreshGrid();
      markers.forEach(marker=>{marker.visible=getValues()['graphics.points'];});
      const cc=currentBox.getCenter(new THREE.Vector3()),cs=currentBox.getSize(new THREE.Vector3());
      shadow.position.set(cc.x,Math.min(0,currentBox.min.y)+0.0005*newRadius,cc.z);shadow.scale.setScalar(Math.max(cs.x,cs.z,0.05)*2.4);
      applyStyle();
      // the size in the status bar is the solids': a reference plane's display square or a loose point must not stretch it. It is read from each
      // solid's exact bounds (the kernel's), not the display mesh, whose vertices fall short of curved faces (80 mm read 79.95 mm)
      const own=(data.meshes||[]).filter(mesh=>!isNeighbour(mesh.id));      // the parts drawn around one edited in its place are not counted
      const solidSize=solidsSize(own);
      lastStats.current={bodies:own.length,volume:own.reduce((sum,mesh)=>sum+(mesh.volume||0),0),size:solidSize||[cs.x,cs.z,cs.y],renderer:rendererName};if(current.current.active!==false)window.dispatchEvent(new CustomEvent('mt-scene-stats',{detail:lastStats.current}));
      container.dataset.meshUpdates=JSON.stringify(counts);
      container.dataset.lineBufferUpdated=String(changed);
      container.dataset.sceneUpdates=String(Number(container.dataset.sceneUpdates || 0)+1);
      hoveredId=null;setHover(null);highlight();
      if(grew)fitView();
      inspectCamera();
    };
    sectionControl.current=section;
    // a model changes underneath the view (a feature deleted in the tree, an undo): draw again a moment after the new meshes are in, so a frame drawn just before them cannot stay on screen
    updateScene.current=data=>{wake();const result=update(data);window.requestAnimationFrame(wake);window.setTimeout(wake,150);window.setTimeout(wake,700);return result;};
    update(renderData);
    controls.update();inspectCamera();
    let composer = null, renderPass = null, aoPass = null, aoBroken = false, aoRadius = 0;
    const ensureComposer = () => {
      if (composer || aoBroken) return composer;
      if (!aoPasses) { loadAoPasses().then(wake, error => { aoBroken = true; console.warn('Ambient occlusion is not available here', error); }); return null; }   // plain frames until the passes land
      const { EffectComposer, RenderPass, GTAOPass, OutputPass } = aoPasses;
      try {
        const width = Math.max(container.clientWidth, 1), height = Math.max(container.clientHeight, 1), ratio = renderer.getPixelRatio();
        const target = new THREE.WebGLRenderTarget(width * ratio, height * ratio, { type: THREE.HalfFloatType, samples: 4, stencilBuffer: true });   // multisampled, so edges stay smooth
        composer = new EffectComposer(renderer, target);
        composer.setSize(width, height);
        renderPass = new RenderPass(scene, camera);
        aoPass = new GTAOPass(scene, camera, width, height);
        aoPass.blendIntensity = 1;
        composer.addPass(renderPass); composer.addPass(aoPass); composer.addPass(new OutputPass());
      } catch (error) { aoBroken = true; composer = null; console.warn('Ambient occlusion is not available here', error); }
      return composer;
    };
    const overlay = new THREE.Scene();   // drawn after the AO composer: the origin
    // Does a solid stand in front of the origin? One ray at the meshes takes about 20 ms on a million triangles, so a slow answer is asked for less often
    // (a tenth of the time, at most 0.4 s apart: the view keeps drawing for a second after the last change, so the last answer is always right).
    const ORIGIN = new THREE.Vector3(); let originDue = 0;
    const checkOrigin = () => {
      const start = performance.now();
      if (start < originDue) return;
      rig.setCovered(sight.hides(ORIGIN));
      const end = performance.now(); originDue = end + Math.min(400, (end - start) * 9);
    };
    // The composer leaves no depth on the canvas. This draws the scene once more into the depth buffer only, so solids (and the faces of a cut) hide the origin.
    const drawDepthOnly = () => {
      const colour = renderer.state.buffers.color;
      colour.setMask(false); colour.setLocked(true);
      try { renderer.render(scene, camera); } finally { colour.setLocked(false); colour.setMask(true); }
    };
    const renderFrame = () => {
      scaleMarkers(); { const upp = unitsPerPixel(); rig.scaleTo(upp); refreshGrid(); placeGridLabels(upp); }
      checkOrigin();
      sizeGrowthArrow();
      if (getValues()['graphics.ao'] && ensureComposer()) {
        try {
          const size = currentBox.getSize(new THREE.Vector3()), radius = Math.max(size.x, size.y, size.z, 0.05) * 0.09;
          if (Math.abs(radius - aoRadius) > 1e-6) { aoRadius = radius; aoPass.updateGtaoMaterial({ radius, distanceExponent: 1, thickness: 1.5, scale: 1.8, samples: 16 }); }
          renderPass.camera = camera; aoPass.camera = camera;
          // The origin's flat tiles and sprite labels would be darkened to black squares by the AO pass (it reads them as solid geometry),
          // so they leave the scene while it runs and are drawn afterwards.
          overlay.add(rig.group);
          composer.render();
          drawDepthOnly();
          renderer.autoClear = false; renderer.render(overlay, camera); renderer.autoClear = true;
          scene.add(rig.group);
          return;
        } catch (error) { renderer.autoClear = true; scene.add(rig.group); aoBroken = true; console.warn('Ambient occlusion stopped', error); }
      }
      renderer.render(scene, camera);
    };
    const resize = () => {
      wake();
      const width = Math.max(container.clientWidth, 1);
      const height = Math.max(container.clientHeight, 1);
      renderer.setSize(width, height, false);
      composer?.setSize(width, height);
      applyAspect();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(container);
    resize();
    const lookNow = new Float64Array(24), lookWas = new Float64Array(24); let lastCamera = null;
    let idleTimer = 0, frame = 0, framesDrawn = 0, framesCounted = 0, fpsAt = performance.now(), lastLook = '';
    // The corner gizmo is plain SVG moved each frame: no second canvas, and it can be clicked like any button.
    let gizmoKey = '', gizmoOrder = '';
    const GIZMO_RADIUS = 40;
    const paintGizmo = () => {
      const svg = gizmoRef.current;
      if (!svg) { gizmoKey = ''; return; }
      const q = camera.quaternion, key = `${q.x.toFixed(4)},${q.y.toFixed(4)},${q.z.toFixed(4)},${q.w.toFixed(4)}`;
      if (key === gizmoKey) return;
      gizmoKey = key;
      const turn = [q.x, q.y, q.z, q.w], ends = gizmoEnds(turn, GIZMO_RADIUS);
      for (const end of ends) {
        const group = svg.querySelector(`[data-end="${end.id}"]`);
        if (!group) continue;
        group.setAttribute('transform', `translate(${end.x.toFixed(1)} ${end.y.toFixed(1)})`);
        group.classList.toggle('far', isFarEnd(end));
      }
      for (const ring of GIZMO_RINGS) {   // the globe's circles: the near half strong, the far half faint
        const halves = gizmoRing(turn, ring.model, GIZMO_RADIUS);
        for (const side of ['front', 'back']) svg.querySelector(`[data-ring="${ring.id}-${side}"]`)?.setAttribute('d', halves[side]);
      }
      for (const dot of gizmoEnds(turn, GIZMO_RADIUS, GIZMO_DIAGONALS)) {   // the edge and corner views (audit PF-059): on the side facing you, and not against an axis end
        const node = svg.querySelector(`[data-end="${dot.id}"]`);
        if (node) { node.setAttribute('transform', `translate(${dot.x.toFixed(1)} ${dot.y.toFixed(1)})`); node.style.display = dot.depth > 0.1 && ends.every(end => Math.hypot(end.x - dot.x, end.y - dot.y) > (end.positive ? 11 : 8)) ? '' : 'none'; }
      }
      const order = ends.map(end => end.id).join();
      if (order !== gizmoOrder) { gizmoOrder = order; ends.forEach(end => { const group = svg.querySelector(`[data-end="${end.id}"]`); if (group) svg.appendChild(group); }); }   // near ends drawn last, on top
    };
    const animate = () => {
      if (current.current.active === false) { idleTimer = window.setTimeout(() => { frame = window.requestAnimationFrame(animate); }, 120); return; }   // a hidden tab does not draw, and looks again ten times a second instead of at every frame
      stepTween(performance.now());
      controls.update();
      if (tween) wake();
      // did the camera move (damping, a tween, anything else)? Compared number by number in two small buffers: no string is built at every frame
      camera.position.toArray(lookNow, 0); camera.quaternion.toArray(lookNow, 3); lookNow[7] = camera.zoom;
      const elements = camera.projectionMatrix.elements; for (let i = 0; i < 16; i++) lookNow[8 + i] = elements[i];
      let moved = camera !== lastCamera;
      for (let i = 0; i < 24 && !moved; i++) if (lookNow[i] !== lookWas[i]) moved = true;
      if (moved) { lookWas.set(lookNow); lastCamera = camera; wake(); sketchInView.moved(); }   // SK-019: turned off a sketch's normal: the sketch goes to orbit
      if (performance.now() > awakeUntil) { framesCounted = 0; fpsAt = performance.now(); frame = window.requestAnimationFrame(animate); return; }
      paintGizmo();
      renderFrame();
      framesCounted++;
      const clock = performance.now();
      if (clock - fpsAt > 500) { const value = Math.round(framesCounted * 1000 / (clock - fpsAt)); framesCounted = 0; fpsAt = clock; container.dataset.fps = String(value); if (getValues()['graphics.fps'] && current.current.active !== false) window.dispatchEvent(new CustomEvent('mt-scene-fps', { detail: { fps: value } })); }
      // Start-screen thumbnail: read the canvas in the same task as the render (no
      // preserveDrawingBuffer needed), once the first frames have settled.
      if (current.current.onThumbnail && ++framesDrawn === 24) {
        try {
          const source = renderer.domElement, width = 640, height = Math.max(1, Math.round(width * source.height / Math.max(source.width, 1)));
          const copy = document.createElement('canvas');
          copy.width = width; copy.height = height;
          const context = copy.getContext('2d');
          context.fillStyle = '#f7f9f9'; context.fillRect(0, 0, width, height);
          context.drawImage(source, 0, 0, width, height);
          current.current.onThumbnail(copy.toDataURL('image/jpeg', 0.8));
        } catch (exc) { console.warn("thumbnail capture failed", exc); }
      }
      frame = window.requestAnimationFrame(animate);
    };
    animate();
    return () => {
      view.current = { position: camera.position.clone(), target: controls.target.clone() };
      keepCamera(viewKey, { position: camera.position.toArray(), target: controls.target.toArray(), zoom: camera.zoom, orthoHalf });   // HS-11: for the view made next for this file
      panelClear.dispose();   // HA-16
      featurePills.dispose();   // PF-014
      viewDimensions.dispose();   // PF-026
      pickOverlay.dispose();   // tool guide batch D
      window.removeEventListener('mt-warn-faces', onWarnFaces);   // PF-027
      dropSubDCage();
      analysisOverlays.dispose();   // P5 analysis overlay hook
      agentMirror?.dispose(); mirrorRef.current=null; window.removeEventListener('mt-view-eye',answerEye); markSampler.dispose();
      renderStudio.dispose();   // SC216 render mode hook
      sketchOverlay.dispose();   // CM052 sketches drawn in 3D hook
      sketch3d.dispose();   // SC289 3D sketch editor hook
      sketchInView.dispose();   // SK-019
      motionViewport.dispose();   // P4 motion viewport hook
      roboticsViewport.dispose();   // Robotics overlay hook
      partTriad.dispose();   // AS-017 part triad hook
      dofTriad.dispose();   // AS-013 DOF triad hook
      altMate.dispose();   // AS-012 Alt-drag mate hook
      contextFade.dispose();   // AS-025 edit in context hook
      faceScene.dispose(); faceScene = null;
      renderer.domElement.removeEventListener('pointermove', move);
      window.removeEventListener('mt-entity-mode', onEntityMode); window.removeEventListener('mt-entity-command', onEntityCommand); window.removeEventListener('keydown', onEntityKey);
      window.removeEventListener('pointermove', holdMove); window.removeEventListener('pointerup', holdEnd); window.removeEventListener('mt-view-command', onSelectOtherCommand);
      window.clearTimeout(holdTimer); closeOther?.(); clearPicks(true); publishPicks();
      window.removeEventListener("mt-preview-busy", onPreviewBusy); window.removeEventListener('mt-preview-difference', onPreviewDifference); window.clearTimeout(closedTimer); tint.dispose();
      renderer.domElement.removeEventListener('pointermove', lassoMove);
      window.removeEventListener('pointerup', lassoUp);
      renderer.domElement.removeEventListener('pointerdown', down);
      renderer.domElement.removeEventListener('pointerdown', mapGesture, true);
      renderer.domElement.removeEventListener('pointerup', up);
      window.removeEventListener('mt-pick-face', startFacePick); window.removeEventListener('mt-code-hover', onCodeHover);
      window.removeEventListener('mt-pick-points', setPointPick); window.removeEventListener('mt-pick-at', pickAt); window.removeEventListener('mt-pick-space', setPickSpace);
      scene.remove(snapDot); scene.remove(placeDots); placeShape.dispose(); snapDot.children.forEach(part => part.geometry.dispose()); snapMaterial.dispose();
      scene.remove(flangeArrow); flangeArrow.dispose();
      scene.remove(flipArrow); flipArrow.dispose(); window.removeEventListener('mt-flange-flip-state', onFlipState);
      window.removeEventListener('mt-pattern-orbs', onPatternOrbs); orbLayer.remove();
      window.removeEventListener('mt-question-marks', onQuestionMarks); questionLayer.remove();
      window.removeEventListener('mt-pick-callouts', onCallouts); calloutLayer.remove();
      window.removeEventListener('mt-input-ghost', onInputGhost); dropInputGhost();
      window.removeEventListener('mt-design-preview', onDesignPreview); dropDesignPreview(); Object.values(previewMaterials).forEach(material => material.dispose());
      window.removeEventListener('mt-face-makers', onMakersKnown); window.removeEventListener('mt-direction-arrow', onGrowthArrow); window.removeEventListener('mt-value-handle', onValueHandle); window.removeEventListener('mt-guide-points', onGuidePoints); window.removeEventListener('mt-guide-trace', onGuideTrace); renderer.domElement.removeEventListener('pointerdown', guideDown, true); renderer.domElement.removeEventListener('dblclick', guideDouble, true); window.removeEventListener('keydown', guideKey, true); window.removeEventListener('pointermove', guideMove); window.removeEventListener('pointerup', guideUp); handleLayer.remove(); window.setTimeout(() => pillRoot.unmount(), 0); window.removeEventListener('keydown', pillKey, true); container.removeEventListener('pointerdown', pillPress, true);
      container.removeEventListener('pointerdown', growthDown, true); container.removeEventListener('pointermove', growthMove, true); container.removeEventListener('pointerup', growthUp, true);
      clearGlow(); trimPins(0); window.removeEventListener('mt-pick-count', onPickCount);
      glowFaceMaterial.dispose(); glowEdgeMaterial.dispose(); glowHaloMaterial.dispose(); pinnedHaloMaterial.dispose(); pinnedFaceMaterial.dispose(); pinnedEdgeMaterial.dispose(); tube.dispose();
      window.removeEventListener('keydown', cancelFacePick);
      renderer.domElement.removeEventListener('contextmenu', context);
      renderer.domElement.removeEventListener('pointerleave', leave);
      repaint.current = null; wakeRef.current = null;
      wakeEvents.forEach(name => container.removeEventListener(name, wake, { capture: true }));
      wakeWindowEvents.forEach(name => window.removeEventListener(name, wake, true));
      window.removeEventListener('mt-view-command',onCommand);
      window.removeEventListener('mt-body-pose', onPose);
      window.removeEventListener('mt-flight-view', onFlight);
      window.removeEventListener('mt-theme-change',retheme);window.removeEventListener('mt-display-units',onUnits);
      window.removeEventListener('mt-origin-want',onOriginWant);window.removeEventListener('mt-origin-select',onPlaneSelect);window.removeEventListener('mt-plane-choosing',onPlaneChoosing);renderer.domElement.removeEventListener('dblclick',doubleClick);scaleLabel.remove();scene.remove(rig.group);rig.dispose();
      window.removeEventListener('mt-settings-change',onSettings);
      renderer.domElement.removeEventListener('wheel',wheelPad,true);
      renderer.domElement.removeEventListener('mouseup',middleClick);
      shadowTexture.dispose();shadow.geometry.dispose();shadow.material.dispose();
      updateScene.current=null;fit.current=null;pose.current=null;
      controls.removeEventListener('change',inspectCamera);
      window.cancelAnimationFrame(frame); window.clearTimeout(idleTimer); window.cancelAnimationFrame(moveFrame);
      observer.disconnect();
      controls.dispose();
      const resources = new Set([pointGeometry,pointMaterial, hoverMaterial, selectedMaterial, reviewMaterial, planMaterial,planTubeGeometry,planTubeMaterial]);
      scene.traverse(object => {
        if (object.geometry) resources.add(object.geometry);
        (Array.isArray(object.material) ? object.material : [object.material]).filter(Boolean).forEach(material => {
          resources.add(material);
          for (const texture of [material.map, material.roughnessMap, material.metalnessMap, material.normalMap]) {
            if (texture?.userData.path) resources.add(texture);
          }
        });
      });
      resources.forEach(resource => resource.dispose());
      window.clearTimeout(restoreTimer);
      composer?.dispose(); aoPass?.dispose();
      renderer.domElement.removeEventListener('webglcontextlost', onLost); renderer.domElement.removeEventListener('webglcontextrestored', onRestored);
      renderer.dispose();
      renderer.forceContextLoss();
      container.innerHTML = '';
    };
  }, []);
  useEffect(()=>{updateScene.current?.(renderData);},[renderData]);
  useEffect(()=>{sectionControl.current?.refresh?.();},[uncut]);
  const moveSection = change => { sectionControl.current?.set(change); setSectionState(sectionControl.current?.get() || SECTION_OFF); };
  return <div className="three-scene-shell" data-selected-output-port={selectionInfo[selectedObjectId]?.outputPort || ''} data-producing-method-id={selectionInfo[selectedObjectId]?.methodInstanceId || ''}>
      <div className="three-scene" ref={containerRef} data-point-count={renderData.points.size} data-curve-count={new Set(renderData.segments.filter(row=>row.basis==='Curve preview').map(row=>row.id)).size} data-mesh-count={(renderData.meshes || []).length} data-triangle-count={(renderData.meshes || []).reduce((count, mesh) => count + mesh.triangles.length, 0)} data-selected-object-id={selectedObjectId || ''} data-selected-object-ids={selectedObjectIds.join(',')} data-review-object-ids={reviewSelectedObjectIds.join(',')} data-selected-instance-id={selectionInfo[selectedObjectId]?.hoverInstanceId || selectedObjectId || ''} data-plan-step={planFocus?.id || ''} data-plan-geometry-ids={planFocus?.geometry_ids?.join(',') || ''} data-plan-line-count={renderData.segments.filter(segment => planFocus?.geometry_ids?.includes(segment.id)).length} />
      {orbitPivot && <div className="modal-backdrop"><form className="modal p6-dialog" role="dialog" aria-label="Orbit around a point" onKeyDown={event => {
        if (event.key === 'Escape') setOrbitPivot(null);
      }} onSubmit={event => {
        event.preventDefault();
        const fields = event.currentTarget.elements;
        const pivot = ['X','Y','Z'].map(key => fields.namedItem(key).valueAsNumber);
        if (pose.current?.orbitAround(pivot, fields.axis.value, fields.angle.valueAsNumber)) setOrbitPivot(null);
        else { fields.X.setCustomValidity('Choose a pivot away from the camera.'); fields.X.reportValidity(); }
      }} onInput={event => event.currentTarget.elements.X.setCustomValidity('')}>
        <div className="modal-heading"><h2>Orbit around a point</h2></div>
        <div className="modal-body"><fieldset><legend>Pivot (mm)</legend>{['X','Y','Z'].map((axis,i) =>
          <label key={axis}>{axis}<input type="number" step="any" required name={axis} defaultValue={orbitPivot[i]} /></label>)}</fieldset>
          <label>Model axis<select name="axis" defaultValue="Z">{['X','Y','Z'].map(axis => <option key={axis}>{axis}</option>)}</select></label>
          <label>Angle (degrees)<input type="number" name="angle" step="any" required defaultValue="45" /></label>
          <div className="p6-buttons"><button type="button" className="button" onClick={() => setOrbitPivot(null)}>Cancel</button><button className="button primary">Apply orbit</button></div>
        </div></form></div>}
      {sectionState.active && <SectionPanel state={sectionState} box={sectionControl.current?.box?.()} onChange={moveSection} uncut={uncut} selected={[...new Set(selectedObjectIds.map(id=>uncutName(selectionInfo[id]?.callChain)).filter(Boolean))]} onUncut={list=>window.dispatchEvent(new CustomEvent('mt-run-command',{detail:{command:'section.uncut',params:list,quiet:true}}))} />}
      {gizmoOn && <svg ref={gizmoRef} className="view-gizmo" viewBox="-50 -50 100 100" role="group" aria-label="Orientation. Click an axis, or a dot between two or three axes, to look along it."
        onClick={event => { const id = event.target.closest?.('[data-end]')?.dataset.end; if (id) pose.current?.preset(id); }}>
        <circle className="gizmo-disc" r="40" />
        {['back', 'front'].map(side => GIZMO_RINGS.map(ring => <path key={`${ring.id}-${side}`} data-ring={`${ring.id}-${side}`} className={`gizmo-ring ${side}`} />))}
        {GIZMO_DIAGONALS.map(dot => <g key={dot.id} data-end={dot.id} className={`gizmo-end gizmo-diagonal ${dot.kind}`}><title>{`Look from ${dot.label}`}</title><circle r={dot.kind === 'corner' ? 4 : 3} /></g>)}
        {GIZMO_ENDS.map(end => <g key={end.id} data-end={end.id} className={`gizmo-end axis-${end.axis} ${end.positive ? 'pos' : 'neg'}`}>
          <title>{`Look from ${VIEW_PRESETS.find(row => row.id === end.id)?.label || end.id}`}</title>
          <circle r={end.positive ? 8.5 : 4.2} />{end.positive && <text textAnchor="middle" dy=".35em">{end.axis}</text>}
        </g>)}
      </svg>}
      {follow && <div className="three-visibility-bar agent-mirror-bar" role="status"><Eye size={13} /><span>{mirror.elsewhere ? `${mirror.who || 'An agent'} is looking at ${mirror.elsewhere.split('/').pop()}` : mirror.note ? `${mirror.who || 'An agent'}: ${mirror.note}` : 'Following: waiting for an agent to look'}</span><button type="button" onClick={()=>setFollow(false)}>Stop following</button></div>}
      <div className="three-bottom-toolbar" role="toolbar" aria-label="View tools">
        <button type="button" className="three-fit-view nav-fit" aria-label="Fit geometry in view" title="Fit view (F6)" onClick={()=>fit.current?.()}><Maximize size={15}/><span className="nav-label">Fit view</span></button>
        <span className="nav-sep" aria-hidden="true"/>
        <button type="button" className="three-fit-view nav-zoom-in" aria-label="Zoom in" title="Zoom in" onClick={()=>window.dispatchEvent(new CustomEvent('mt-view-command',{detail:{action:'zoom:in'}}))}><ZoomIn size={15}/></button>
        <button type="button" className="three-fit-view nav-zoom-out" aria-label="Zoom out" title="Zoom out" onClick={()=>window.dispatchEvent(new CustomEvent('mt-view-command',{detail:{action:'zoom:out'}}))}><ZoomOut size={15}/></button>
        <span className="nav-sep" aria-hidden="true"/>
        <button type="button" className="three-fit-view nav-views" aria-label="Views" title="Standard and saved views" aria-expanded={viewsOpen} onClick={()=>{setSavedViews(readViews(viewKey));setConstructionOpen(false);setStyleOpen(false);setOptionsOpen(false);setViewsOpen(open=>!open);}}><Camera size={15}/><span className="nav-label">Views</span></button>
        <span className="nav-sep" aria-hidden="true"/>
        <button type="button" className={`three-fit-view nav-grid ${gridOn?'on':''}`} aria-label="Grid" aria-pressed={gridOn} title="Show or hide the grid" onClick={()=>updateSetting('graphics.grid',!gridOn)}><Grid3x3 size={15}/></button>
        <button type="button" className="three-fit-view nav-projection" aria-label={projection==='perspective'?'Perspective view (switch to orthographic)':'Orthographic view (switch to perspective)'} title={projection==='perspective'?'Perspective: click for orthographic':'Orthographic: click for perspective'} onClick={()=>updateSetting('graphics.projection',projection==='perspective'?'orthographic':'perspective')}>{projection==='perspective'?<Box size={15}/>:<Square size={15}/>}</button>
        <button type="button" className={`three-fit-view nav-shadow ${shadowOn?'on':''}`} aria-label="Ground shadow" aria-pressed={shadowOn} title="Show or hide the ground shadow" onClick={()=>updateSetting('graphics.groundShadow',!shadowOn)}><Sun size={15}/></button>
        <button type="button" className={`three-fit-view nav-follow-agent ${follow?'on':''}`} aria-label="Follow agent" aria-pressed={follow} title={follow?'Following: this view shows what an agent looks at, and shares your view with it. Click to stop.':'Follow agent: show what an agent looks at here, and share this view with it'} onClick={()=>setFollow(on=>!on)}><Eye size={15}/></button>
        {constructionDisplay && (() => {   // construction geometry: sketches, profiles, curves, lines, planes, points (constructionGeometry.js), kept in the file
          const off = new Set(constructionDisplay.hide_construction || []), allOn = !off.size;
          const change = kinds => { const next = KIND_IDS.filter(kind => kinds.has(kind));
            window.dispatchEvent(new CustomEvent('mt-construction-display', { detail: { hide_construction: next, explicit: true } }));
            window.dispatchEvent(new CustomEvent('mt-run-command', { detail: { command: 'document.display.set', params: { hide_construction: next }, quiet: true } })); };
          return <>
            <button type="button" className={`three-fit-view nav-construction ${allOn ? 'on' : ''}`} aria-label="Construction geometry" aria-pressed={allOn} aria-expanded={constructionOpen}
              title="Construction geometry: show or hide sketches, profiles, curves, lines, planes and points (kept in the file, as CATIA's Hide/Show)"
              onClick={() => { setViewsOpen(false); setStyleOpen(false); setOptionsOpen(false); setConstructionOpen(open => !open); }}><Shapes size={15} /></button>
            {constructionOpen && <div className="three-views-menu three-construction-menu" role="menu" aria-label="Construction geometry">
              <div className="menu-head">Construction geometry <InfoTip about="construction geometry">Hidden until you switch a kind on: only the origin shows. What a feature used stays hidden; the eye on its Browser row shows any one. Kept in the file.</InfoTip></div>
              <button role="menuitemcheckbox" aria-checked={allOn} type="button" className={allOn ? 'chosen' : ''} onClick={() => change(allOn ? new Set(KIND_IDS) : new Set())}>   {/* change() takes the kinds to hide: Hide all hides every kind, Show all none */}
                <Shapes size={15} />{allOn ? 'Hide all' : 'Show all'}<span className="menu-check">{allOn && <Check size={13} />}</span></button>
              <hr />
              {CONSTRUCTION_KINDS.map(([id, label]) => { const on = !off.has(id); return <button key={id} role="menuitemcheckbox" aria-checked={on} type="button" className={on ? 'chosen' : ''}
                onClick={() => { const shown = new Set(KIND_IDS.filter(kind => !off.has(kind))); if (on) shown.delete(id); else shown.add(id); change(new Set(KIND_IDS.filter(kind => !shown.has(kind)))); }}>
                {label}<span className="menu-check">{on && <Check size={13} />}</span></button>; })}
              <hr />
              <button role="menuitemcheckbox" aria-checked={getValues()['graphics.origin'] !== false} type="button" className={getValues()['graphics.origin'] !== false ? 'chosen' : ''}
                onClick={() => updateSetting('graphics.origin', getValues()['graphics.origin'] === false)}>Origin<span className="menu-check">{getValues()['graphics.origin'] !== false && <Check size={13} />}</span></button>
            </div>}
          </>;
        })()}
        <span className="nav-sep" aria-hidden="true"/>
        <button type="button" className={`three-fit-view nav-options ${optionsOpen?'on':''}`} aria-label="View options" aria-expanded={optionsOpen} title="View options: grid, shadow, occlusion, projection" onClick={()=>{setConstructionOpen(false);setViewsOpen(false);setStyleOpen(false);setOptionsOpen(open=>!open);}}><SlidersHorizontal size={15}/></button>
        {optionsOpen && <div className="three-views-menu three-options-menu" role="menu" aria-label="View options">
          <div className="menu-head">Graphics</div>
          <label className="menu-select"><span>Preset</span><select value={preset} onChange={event=>updateSetting('graphics.preset',event.target.value)}><option value="performance">Performance</option><option value="quality">Quality</option><option value="custom">Custom</option></select></label>
          <div className="menu-head">Show</div>
          {[['graphics.grid','Grid',gridOn,Grid3x3],['graphics.groundShadow','Ground shadow',shadowOn,Sun],['graphics.ao','Ambient occlusion',aoOn,Contrast],['graphics.axes','Axis lines',axesOn,Axis3d],['graphics.gizmo','Orientation gizmo',gizmoOn,Move3d],['graphics.freedom','How a part can move',freedomOn,Orbit]].map(([id,label,on,Icon])=><button key={id} role="menuitemcheckbox" aria-checked={on} type="button" className={on?'chosen':''} onClick={()=>updateSetting(id,!on)}><Icon size={15}/>{label}<span className="menu-check">{on && <Check size={14}/>}</span></button>)}
          {(renderData.meshes || []).some(isWeld) && <label className="menu-select"><span>Welds</span><select value={weldsShown} onChange={event=>updateSetting('graphics.welds',event.target.value)}><option value="full">Full beads</option><option value="line">Lines</option><option value="hidden">Hidden</option></select></label>}
          <div className="menu-head">Sizes on the model</div>
          {[['none','None'],['feature','Selected feature'],['all','All'],['drawing','What a drawing needs']].map(([id,label])=><button key={id} role="menuitemradio" aria-checked={sizesShown===id} type="button" className={sizesShown===id?'chosen':''} onClick={()=>updateSetting('graphics.dimensions',id)}><Ruler size={15}/>{label}<span className="menu-check">{sizesShown===id && <Check size={14}/>}</span></button>)}
          <div className="menu-head">Notes on the model</div>
          {[['graphics.holeNotes','Holes',notesShown[0]],['graphics.toleranceNotes','Datums and tolerances',notesShown[1]],['graphics.finishNotes','Surface finish',notesShown[2]]].map(([id,label,on])=><button key={id} role="menuitemcheckbox" aria-checked={on} type="button" className={on?'chosen':''} onClick={()=>updateSetting(id,!on)}><Ruler size={15}/>{label}<span className="menu-check">{on && <Check size={14}/>}</span></button>)}
          <div className="menu-head">Projection</div>
          {[['orthographic','Orthographic',Square],['perspective','Perspective',Box]].map(([id,label,Icon])=><button key={id} role="menuitemradio" aria-checked={projection===id} type="button" className={projection===id?'chosen':''} onClick={()=>updateSetting('graphics.projection',id)}><Icon size={15}/>{label}<span className="menu-check">{projection===id && <Check size={14}/>}</span></button>)}
          <button role="menuitemcheckbox" aria-checked={orbitPerspective} type="button" className={orbitPerspective?'chosen':''} title="Perspective while you orbit, orthographic when you stop (used with the Orthographic projection)" onClick={()=>updateSetting('nav.orbitPerspective',!orbitPerspective)}><Orbit size={15}/>Perspective while orbiting<span className="menu-check">{orbitPerspective && <Check size={14}/>}</span></button>
        </div>}
        <button type="button" className={`three-fit-view nav-style ${styleOpen?'on':''}`} aria-label="Visual style" aria-expanded={styleOpen} title="Visual style: shaded, edges, wireframe" onClick={()=>{setConstructionOpen(false);setViewsOpen(false);setOptionsOpen(false);setStyleOpen(open=>!open);}}><Paintbrush size={15}/><span className="nav-label">Style</span></button>
        {styleOpen && <div className="three-views-menu" role="menu" aria-label="Visual style">
          {VISUAL_STYLES.map(([id,label,Icon])=><button key={id} role="menuitemradio" aria-checked={visualStyle===id} type="button" className={visualStyle===id?'chosen':''} onClick={()=>{updateSetting('graphics.visualStyle',id);setStyleOpen(false);}}><Icon size={15}/>{label}<span className="menu-check">{visualStyle===id && <Check size={14}/>}</span></button>)}
          <hr/>
          <button role="menuitemcheckbox" aria-checked={fadeOthers} type="button" className={fadeOthers?'chosen':''} title="Fade the other bodies while one is selected, so it stands out (Alt+G fades them by hand)" onClick={()=>updateSetting('design.ghostOthers',fadeOthers?'normal':'faded')}><Ghost size={15}/>Fade other bodies<span className="menu-check">{fadeOthers && <Check size={14}/>}</span></button>
          <button role="menuitemcheckbox" aria-checked={featureColours} type="button" className={featureColours?'chosen':''} title={coloursByPart.current?.()?'Draw every part in a colour of its own, with a legend (click a name to select that part)':'Draw every face in the colour of the step that made it, with a legend (click a name to select that step)'} onClick={()=>updateSetting('graphics.featureColours',!featureColours)}><Paintbrush size={15}/>{coloursByPart.current?.()?'Colour by part':'Colour by feature'}<span className="menu-check">{featureColours && <Check size={14}/>}</span></button>
        </div>}
        {viewsOpen && <div className="three-views-menu" role="menu" aria-label="Views">
          {VIEW_PRESETS.map(row=>{const Icon=VIEW_ICONS[row.id]||Square;return <button key={row.id} role="menuitem" type="button" onClick={()=>pose.current?.preset(row.id)}><Icon size={15}/>{row.label}</button>;})}
          {savedViews.length>0 && <hr/>}
          {savedViews.map(row=><div className="three-saved-view" key={row.name}><button role="menuitem" type="button" onClick={()=>pose.current?.set(row)}><Bookmark size={15}/>{row.name}</button>
            <button type="button" className="icon-button" title={`Delete view ${row.name}`} aria-label={`Delete view ${row.name}`} onClick={()=>setSavedViews(deleteView(viewKey,row.name))}><Trash2 size={13}/></button></div>)}
          <hr/>
          <form onSubmit={event=>{event.preventDefault();const current=pose.current?.get();if(current&&viewName.trim()){setSavedViews(saveView(viewKey,viewName,current));setViewName('');}}}>
            <input aria-label="Name for the current view" placeholder="Save current view as…" maxLength={40} value={viewName} onChange={event=>setViewName(event.target.value)}/>
            <button type="submit" disabled={!viewName.trim()}>Save</button></form>
        </div>}
      </div>
      {fpsOn && <div className="three-fps" role="status">{fps} fps</div>}
      <div className="three-gizmo" role="group" aria-label="View angles">
        {anglesOpen && <ViewAngles pose={pose} onClose={() => setAnglesOpen(false)} />}
        <button type="button" className="gizmo-home" title="Isometric view (4). Opens the spin and tilt control; press again at isometric to close it" aria-label="Isometric view" aria-expanded={anglesOpen} onClick={() => { const now = pose.current?.get(), seen = now && anglesOf(now.position, now.target); if (anglesOpen && seen && atIsometric(seen)) setAnglesOpen(false); else { pose.current?.preset('iso'); setAnglesOpen(true); } }}><Orbit size={16}/></button>
      </div>
      {hover && <div ref={tooltipRef} className="three-object-tooltip" data-object-id={hover.hit.id} data-instance-id={hover.id} data-highlighted-object-ids={hover.hit.hoverObjectIds.join(',')} style={{
      left: tooltipAt.current.x,
      top: tooltipAt.current.y
    }}>
        <strong>{hover.label}</strong><code>{hover.id}</code><small>{hover.method || hover.type}</small>
        {hover.id !== hover.hit.id && <small className="three-tooltip-member">{hover.hit.label}<br />{hover.hit.method || hover.hit.type}</small>}
      </div>}
      {error && <GraphicsProblem reason={error} onRetry={onRetry} />}
    </div>;
}
export function WireframePreview({
  wireframe
}) {
  const renderData = useMemo(() => geometrySegments({
    wireframe
  }), [wireframe]);
  return renderData.points.size || renderData.segments.length || renderData.meshes?.length ? <ThreeScene renderData={renderData} /> : <div className="three-empty"><Box size={24} /><strong>No point-line realization</strong></div>;
}
export default function ThreeWireframe({
  designId,
  geometryScope,
  componentId,
  geometry,
  geometryRevision,
  recipePreview,
  onParameterChange,
  onParameterEdit,
  configurationParameters = [],
  moduleTools = null,
  ribbonTools = null,   // the tools of a tab that is not in front: moduleTools is null then (the view answers nothing), but the ribbon stays mounted with its open panel
  viewportOverlay = null,
  bottomRow = null,
  onWireframe = null,
  showRibbon = true,   // false where the page around the 3D view has the ribbon (Optimise, Nodes)
  workspace = null,   // the workspace this view is made for, when it is a page of its own (Optimise); null: the one chosen last
  active = true,
  onModuleError = null,
  onModuleNotice = null,
  onReset,
  onSave,
  saving,
  dockHeader,
  rightPanelContent,
  dockTarget,
  libraryPreviewPath = '',
  librarySource = '',
  sourceWorkspace = null,
  catalog,
  selectedObjectId,
  reviewSelectedObjectIds = [],
  onObjectSelect,
  onCreateGroup,
  onShowSource,
  onOpenMTDefinition,
  previewGeometry = false,
  editingLocked: lockedByEdit = false,
  parameterBusy = false,      // a parameter edit is being applied: the parameter fields stay open, the other tools wait
  planFocus = null,
  locationFor = null,
  onThumbnail = null,
  onEvaluated = null,         // the latest build, for the code view's per-module status
  told = NOTHING_TOLD         // the messages the notice line and the Problems list already say (the code's error, the model's warnings): not again in the view's corner
}) {
  const [evaluated, setEvaluated] = useState(null), [evaluatedFrom, setEvaluatedFrom] = useState(null);   // the build on screen and the text it was built from
  useEffect(() => { onEvaluated?.(evaluated); }, [evaluated, onEvaluated]);
  useEffect(() => { onWireframe?.(evaluated?.wireframe || null); }, [evaluated, onWireframe]);   // the workspace needs its planes and solids for sketch mode
  const [loadingRecipe, setLoadingRecipe] = useState(false);
  const [messages, setMessages] = useState([]), message = messages.join('; '), untold = notYetTold(messages, told);
  const slots = useSlots(), workspaceActive = useActive();
  // the kernel's own curves, for the guide line and the panels' drag arrows. Only the model on screen writes it: a model kept open in a hidden
  // tab used to overwrite it with its own build, so the open panel read another document's trace and lost its arrow (2026-11-24)
  useEffect(() => {
    if (!workspaceActive) return;
    window.mtGuideTrace = evaluated?.wireframe?.program_trace || null;
    window.dispatchEvent(new CustomEvent('mt-guide-trace'));
    window.mtPickables = pickablesOf(evaluated?.wireframe); window.dispatchEvent(new CustomEvent(PICKABLES));   // ports and routes a panel's rows take a click on (tool guide batch D)
    // the extent of the bodies on screen (metres), for a component inserted into an assembly to land beside them instead of on top
    const boxes = (evaluated?.wireframe?.meshes || []).map(mesh => mesh.bounds).filter(box => Array.isArray(box) && box.length === 6);
    window.mtModelBox = boxes.length ? [0, 1, 2].map(i => Math.min(...boxes.map(box => box[i]))).concat([3, 4, 5].map(i => Math.max(...boxes.map(box => box[i])))) : null;
  }, [evaluated, workspaceActive]);
  const [selectedObjectIds, setSelectedObjectIds] = useState([]);
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-scene-selection', { detail: { ids: selectedObjectIds } })); }, [selectedObjectIds]);   // Exchange > Export: the selected parts only (exchangeModel.js)
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-scene-selection', { detail: { ids: [] } })), []);   // a closed 3D view has nothing selected
  const [contextMenu, setContextMenu] = useState(null), [askIn, setAskIn] = useState(null);
  useEffect(() => { if (!contextMenu) setAskIn(null); }, [contextMenu]);
  const [groupOpen, setGroupOpen] = useState(false), [paramsOpen, setParamsOpen] = useState(true);
  const [groupName, setGroupName] = useState('');
  const [groupError, setGroupError] = useState('');
  const [groupBusy, setGroupBusy] = useState(false);
  const prefs=useSettings();
  // The "Updating the model…" note floats at the right edge of the 3D view, level with the field being edited in the Inspector beside it, but below the view cube and view button.
  const [noticeTop, setNoticeTop] = useState(null);
  useEffect(() => {
    const onFocus = event => {
      const field = event.target, view = document.querySelector('.three-viewport')?.getBoundingClientRect();
      if (!view || !field?.matches?.('input, select, textarea') || field.closest('.three-viewport')) return;
      setNoticeTop(Math.round(Math.max(NOTICE_TOP_MIN, Math.min(view.height - 76, field.getBoundingClientRect().top - view.top - 6))));
    };
    document.addEventListener('focusin', onFocus);
    return () => document.removeEventListener('focusin', onFocus);
  }, []);
  const [hiddenOutputs,setHiddenOutputs]=useState(()=>new Set(HIDDEN_OUTPUTS.get(libraryPreviewPath||'')||[]));   // what was hidden in this model is hidden again when the view comes back (3D, Code, 3D)
  const [ghostOutputs,setGhostOutputs]=useState(()=>new Set(GHOST_OUTPUTS.get(libraryPreviewPath||'')||[]));
  const [tints,setTints]=useState(()=>TINTED_OUTPUTS.get(libraryPreviewPath||'')||{});
  const [timelinePosition,setTimelinePosition]=useState(null);
  const [lockedBodies,setLockedBodies]=useState(()=>new Set());   // Browser > body > Lock: these bodies cannot be picked in the view
  useEffect(()=>{setHiddenOutputs(new Set(HIDDEN_OUTPUTS.get(libraryPreviewPath||'')||[]));setGhostOutputs(new Set(GHOST_OUTPUTS.get(libraryPreviewPath||'')||[]));setTints(TINTED_OUTPUTS.get(libraryPreviewPath||'')||{});setTimelinePosition(null);},[libraryPreviewPath]);
  // Hidden bodies are kept in the file (descriptor hidden_bodies, document.display.set), so a model opens with them hidden as it was left, as a CAD
  // part keeps hide/show. The file seeds the view once per model per session; after that the view's own set is the truth and is written back.
  const bodiesFromFile=moduleTools?.document?.display?.hidden_bodies;
  useEffect(()=>{
    const path=libraryPreviewPath||'';
    if(!path||!bodiesFromFile||HIDDEN_OUTPUTS.has(path))return;
    const next=new Set(bodiesFromFile);HIDDEN_OUTPUTS.set(path,next);setHiddenOutputs(next);
  },[libraryPreviewPath,bodiesFromFile]);   // eslint-disable-line react-hooks/exhaustive-deps
  const saveTimer=useRef(null);
  useEffect(()=>()=>window.clearTimeout(saveTimer.current),[]);
  const saveHiddenBodies=next=>{   // one write for a burst of changes (Hide all toggles each body): the last set wins
    if(!moduleTools||!libraryPreviewPath)return;
    const keys=[...next].sort(),before=[...(bodiesFromFile||[])].sort();
    window.clearTimeout(saveTimer.current);
    saveTimer.current=window.setTimeout(()=>{
      if(keys.join('\n')===before.join('\n'))return;
      window.dispatchEvent(new CustomEvent('mt-run-command',{detail:{command:'document.display.set',params:{hidden_bodies:keys},quiet:true}}));
    },250);
  };
  const selectedIdsRef = useRef([]);
  const [treeSelection, setTreeSelection] = useState([]);
  const previousWireframe=useRef(null);
  const emittedSelection = useRef(undefined), pickedHere = useRef(false);
  useEffect(() => {
    selectedIdsRef.current = [];
    setTreeSelection([]);
    previousWireframe.current=null;
    setSelectedObjectIds([]);
    setContextMenu(null);
    setGroupOpen(false);
    setGroupName('');
  }, [designId]);
  useEffect(() => {
    if (!contextMenu && !groupOpen) return undefined;
    const closeOnEscape = event => {
      if (event.key !== 'Escape') return;
      setContextMenu(null);
      if (!groupBusy) setGroupOpen(false);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [contextMenu, groupOpen, groupBusy]);
  useEffect(() => {
    if (emittedSelection.current === selectedObjectId) {
      emittedSelection.current = undefined;
      return;
    }
    const next = selectedObjectId ? [selectedObjectId] : [];
    pickedHere.current = false;
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
  }, [selectedObjectId]);
  const route = '/api/library/evaluate';
  const historyMarkerName=useShownMarker(libraryPreviewPath),replay=useFeatureReplay({modules:moduleTools?.modules,source:librarySource,path:libraryPreviewPath,loading:loadingRecipe,marker:historyMarkerName}),builtSource=replay.source??librarySource;   // SC159 feature replay hook: while it runs, the view builds the model up to one feature
  const parameterValues = useMemo(() => Object.fromEntries((geometry?.parameters || []).map(item => [item.id, item.default_value])), [geometry?.parameters]);
  const preview = recipePreview?.designId === designId && recipePreview?.recipe?.owner_id === (geometryScope === 'product' ? designId : componentId) && recipePreview.recipe.goal_revision_id === geometryRevision ? recipePreview.recipe : null;
  const acceptedPreview=useMemo(()=>acceptedSourcePreview({workspace:sourceWorkspace,sourcePath:libraryPreviewPath,
    source:builtSource,geometry,recipe:preview || sourceWorkspace?.recipe}),[sourceWorkspace,libraryPreviewPath,builtSource,geometry,preview]);
  useEffect(() => {
    let cancelled = false;
    setMessages([]);
    if(acceptedPreview){
      setEvaluated(acceptedPreview);setEvaluatedFrom(builtSource);setMessages(acceptedPreview.warnings);setLoadingRecipe(false);
      return ()=>{cancelled=true;};
    }
    if (!route || !geometryRevision && !libraryPreviewPath) return () => {
      cancelled = true;
    };
    const lastBuilt = lastBuiltPreview({ workspace: sourceWorkspace, sourcePath: libraryPreviewPath });
    if (!evaluated && lastBuilt) { setEvaluated(lastBuilt); setEvaluatedFrom(sourceWorkspace.source); }   // the view opened on a text not built yet
    setLoadingRecipe(true);
    // A changed parameter: the editor's /edit of this text is on its way and its reply becomes the view's model (acceptedPreview above),
    // so the /evaluate is not sent unless that reply is not given to the view (evaluateUnlessEdited).
    const timer = window.setTimeout(() => evaluateUnlessEdited({sourcePath:libraryPreviewPath,source:builtSource,stillWanted:()=>!cancelled,
      ask:()=>api(route, {
      method: 'POST',
      body: JSON.stringify(sourcePreviewPayload({sourcePath:libraryPreviewPath,source:builtSource,
        parameterValues,geometry:previewGeometry?geometry:null,recipe:preview}))
    })}).then(result => {
      if (cancelled || result === null) return;
      setEvaluated(result);setEvaluatedFrom(builtSource);
      setMessages(result.warnings || []);
    }).catch(error => {
      if (cancelled) return;
      // the last good model stays on screen: only a file that never built has nothing to show
      setMessages([error.message]);
    }).finally(() => {
      if (!cancelled) setLoadingRecipe(false);
    }), 150);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [route, geometryRevision, parameterValues, preview, libraryPreviewPath, builtSource, previewGeometry, previewGeometry ? geometry : null,acceptedPreview]);
  // Browser -> 3D: the features under the pointer (mt-tree-hover) and selected (mt-tree-focus) in the Browser light their bodies
  const [treeHover, setTreeHover] = useState([]), [treeFocus, setTreeFocus] = useState([]);
  useEffect(() => {
    // a new state only when the names changed: moving within one row, or between rows of nothing, draws nothing again (SPD-033)
    const same = (a, b) => a.length === b.length && a.every((name, at) => name === b[at]);
    const hover = event => { const next = event.detail?.modules || []; setTreeHover(old => same(old, next) ? old : next); };
    const focus = event => { const next = event.detail?.modules || []; setTreeFocus(old => same(old, next) ? old : next); };
    window.addEventListener('mt-tree-hover', hover); window.addEventListener('mt-tree-focus', focus);
    return () => { window.removeEventListener('mt-tree-hover', hover); window.removeEventListener('mt-tree-focus', focus); };
  }, []);
  // Construction geometry (constructionGeometry.js): unused sketches, profiles, curves, lines, planes and points, drawn from the build's trace
  // and the file's display settings; a feature picked in the Browser is drawn while it is picked, even after a feature used it
  const [displayNow, setDisplayNow] = useState(null);   // the toolbar's choice, shown at once; the file's own once it comes back
  useEffect(() => { setDisplayNow(null); }, [moduleTools?.document]);
  useEffect(() => { const set = event => setDisplayNow(previous => ({ ...displayOf(moduleTools?.document), ...(previous || {}), ...event.detail })); window.addEventListener('mt-construction-display', set); return () => window.removeEventListener('mt-construction-display', set); }, [moduleTools?.document]);
  const constructionDisplay = useMemo(() => displayNow || displayOf(moduleTools?.document), [displayNow, moduleTools?.document]);
  const construction = useMemo(() => constructionItems(evaluated?.wireframe?.program_trace, moduleTools?.modules || [],
    new Set((moduleTools?.modules || []).filter(row => row.exposed).map(row => row.name)), datumModules(evaluated?.wireframe), { fresh: Boolean(librarySource) && librarySource !== sourceWorkspace?.saved_source }), [evaluated, moduleTools?.modules, librarySource, sourceWorkspace?.saved_source]);
  const place = useInPlace();
  // only the picked rows that are construction geometry change what is drawn (withConstruction's `also`): a pick of any other row keeps the render data (SPD-033)
  const constructionModules = useMemo(() => new Set(construction.map(item => item.module)), [construction]);
  const constructionFocusKey = treeFocus.filter(name => constructionModules.has(name)).join('\n');
  const constructionFocus = useMemo(() => constructionFocusKey ? constructionFocusKey.split('\n') : [], [constructionFocusKey]);
  const completeRenderData = useMemo(() => geometrySegments({
    wireframe: withNeighbours(withConstruction(evaluated?.wireframe, construction, constructionDisplay, constructionFocus), place, libraryPreviewPath)
  }), [evaluated, construction, constructionDisplay, constructionFocus, place, libraryPreviewPath]);
  const outputGroups=useMemo(()=>previewOutputGroups(evaluated?.wireframe),[evaluated]),spools=useMemo(()=>spoolsOf(evaluated?.wireframe),[evaluated]);
  const selectIds=ids=>{selectedIdsRef.current=ids;setSelectedObjectIds(ids);emittedSelection.current=ids.at(-1)||null;onObjectSelect?.(emittedSelection.current);};   // Browser > Spools
  const steps=useMemo(()=>timelineSteps(evaluated?.wireframe),[evaluated]);
  const timelineAt=timelinePosition===null?steps.length:clampTimelinePosition(timelinePosition,steps.length);
  const timelineCut=timelineAt<steps.length;
  const effectiveHidden=useMemo(()=>mergeHiddenOutputs(hiddenOutputs,steps,timelineAt),[hiddenOutputs,steps,timelineAt]);
  const [pickedBodies,setPickedBodies]=useState([]);   // the bodies under the picked faces and edges (Faces, Edges or All pick mode)
  useEffect(()=>{const heard=event=>{const next=event.detail?.bodies||[];setPickedBodies(old=>old.length===next.length&&old.every((id,i)=>id===next[i])?old:next);};window.addEventListener('mt-entities-picked',heard);return()=>window.removeEventListener('mt-entities-picked',heard);},[]);
  const fadeFocus=selectedObjectIds.length?selectedObjectIds:pickedBodies;   // Fade other bodies: a picked face or edge holds its body up like a selected body
  const shownGhost=useMemo(()=>effectiveGhost(ghostOutputs,outputGroups,fadeFocus,effectiveHidden,prefs['design.ghostOthers']==='faded'),[ghostOutputs,outputGroups,fadeFocus,effectiveHidden,prefs['design.ghostOthers']]);
  const pictures=useMemo(()=>shownPictures(construction,constructionDisplay),[construction,constructionDisplay]);   // photos to model over (Geometry.Decals.PicturePlane)
  const renderData=useMemo(()=>({...filterPreviewOutputs(completeRenderData,evaluated?.wireframe,effectiveHidden,shownGhost,tints),pictures}),[completeRenderData,evaluated,effectiveHidden,shownGhost,tints,pictures]);
  // No scene, no `mt-scene-stats` from it: the status bar is told so here, or it keeps the counts of the model shown before (hands-on HA-02)
  const nothingDrawn = sceneIsEmpty(renderData);
  const emptyStart = emptyFile({ drawn: !nothingDrawn, loading: loadingRecipe, evaluated, modules: moduleTools?.modules, hidden: hiddenOutputs.size > 0, failed: Boolean(untold) });   // GAP-042: the grid and the origin, not a blank view
  useEffect(() => { if (workspaceActive && nothingDrawn) window.dispatchEvent(new CustomEvent('mt-scene-stats', { detail: emptySceneStats(loadingRecipe) })); }, [workspaceActive, nothingDrawn, loadingRecipe, libraryPreviewPath]);
  // the text the bodies on screen were built from (the saved file, the draft, or a rolled-back copy): the server names their faces' makers from
  // that build (faceMakers.js). Not the text just asked for: until its build is in, the bodies on screen are the previous build's, and asking
  // about them with the new text was refused (400 "No body ... in this build", seen on every move of the roll-back bar).
  // Only the file on screen: every open file keeps its 3D view mounted, and each one setting the one source in turn wiped the answers and pointed
  // them at another file (the face drag of a model just opened fell back to a Press pull; some 2,000 face-maker requests; live check 2026-12-08).
  useEffect(()=>{if(active!==false&&libraryPreviewPath&&typeof evaluatedFrom==='string')setFaceMakerSource(libraryPreviewPath,evaluatedFrom);},[active,completeRenderData,libraryPreviewPath,evaluatedFrom]);
  const basis = evaluated?.basis || (loadingRecipe ? 'Evaluating' : 'No line geometry');
  const selectionInfo = useMemo(() => geometrySelection({ ...geometry, wireframe: evaluated?.wireframe }, preview, catalog), [geometry, preview, catalog, evaluated]);
  const partOfId = id => (id && /\brole\s+Assembly\b/.test(librarySource || '') ? partAmong(bodyModules(selectionInfo[id]?.callChain || [], libraryPreviewPath), moduleTools?.modules) : '');
  const selectInScene = (hit, additive = false) => {
    if (typeof hit === 'string' && !pickAllowed(hit, construction, getValues())) hit = null;   // View > Select: planes, axes, sketches, points off (audit PF-055)
    setTreeSelection([]);
    pickedHere.current = true;   // the selected step follows this pick (selectedStep.js), not a selection made in the code or kept over a rebuild
    if (typeof hit === 'string' && hit.startsWith('construction:')) window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: hit.split(':')[1] } }));
    if (hit && lockedGroups.some(group => group.ids.has(hit))) return;   // a locked body cannot be picked (Browser > body > Lock)
    const id = selectionInfo[hit]?.hoverInstanceId || hit;
    const next = nextGeometrySelection(selectedIdsRef.current, id, additive);
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
    setContextMenu(null);
    const focused = next.at(-1) || null;
    emittedSelection.current = focused;
    onObjectSelect?.(focused);
  };
  const clearSelection = () => selectInScene(null, false);
  const toggleOutput=(group,visible)=>{
    // from the latest set, not this render's: Hide all toggles every body in one go, and each must build on the one before
    const next=new Set(HIDDEN_OUTPUTS.get(libraryPreviewPath||'')||hiddenOutputs);visible?next.delete(group.key):next.add(group.key);
    HIDDEN_OUTPUTS.set(libraryPreviewPath||'',next);setHiddenOutputs(next);saveHiddenBodies(next);
    if(!visible && selectedIdsRef.current.some(id=>group.ids.has(id)))clearSelection();
  };
  // Hide, hide others, fade others, show all: from the right-click menu, the keys (mt-visibility) and the reminder bar. The target is the body that was
  // right-clicked, else the selected bodies.
  const applyVisibility=(kind,pointedId=null)=>{
    const ids=Array.isArray(pointedId)?pointedId:pointedId&&!selectedIdsRef.current.includes(pointedId)?[pointedId]:selectedIdsRef.current;   // a list: every body of a part (AS-005)
    const targets=groupsHolding(outputGroups,ids);
    const keepHidden=(next)=>{HIDDEN_OUTPUTS.set(libraryPreviewPath||'',next);saveHiddenBodies(next);return next;};   // and into the file, so it opens the same
    const keepGhost=(next)=>{GHOST_OUTPUTS.set(libraryPreviewPath||'',next);return next;};
    if(kind==='all'){setHiddenOutputs(keepHidden(new Set()));setGhostOutputs(keepGhost(new Set()));return;}
    if(kind==='toggle'){if(targets.length)kind='hide';else{setHiddenOutputs(keepHidden(new Set()));setGhostOutputs(keepGhost(new Set()));return;}}   // V: hide the selection, or show all
    if(!targets.length)return;
    if(kind==='hide'){setHiddenOutputs(keepHidden(hideBodies(hiddenOutputs,targets)));if(selectedIdsRef.current.some(id=>targets.some(group=>group.ids.has(id))))clearSelection();}
    else if(kind==='others'){setHiddenOutputs(keepHidden(hideOthers(hiddenOutputs,outputGroups,targets)));}
    else if(kind==='ghost'){setGhostOutputs(keepGhost(ghostOthers(outputGroups,targets,effectiveHidden)));}
  };
  // Display states (AS-146): a named view keeps what is hidden, faded and coloured, and puts it back; the colour menu of a body; Do not cut
  const keepTints=next=>{TINTED_OUTPUTS.set(libraryPreviewPath||'',next);setTints(next);};
  const displayStore=useRef(null);
  displayStore.current={get:()=>({hidden:[...hiddenOutputs],ghost:[...ghostOutputs],colours:tints}),
    set:state=>{const hidden=new Set(state.hidden||[]),ghost=new Set(state.ghost||[]);HIDDEN_OUTPUTS.set(libraryPreviewPath||'',hidden);setHiddenOutputs(hidden);saveHiddenBodies(hidden);GHOST_OUTPUTS.set(libraryPreviewPath||'',ghost);setGhostOutputs(ghost);keepTints(state.colours||{});},
    tint:(ids,colour)=>keepTints(tinted(tints,groupsHolding(outputGroups,ids).map(group=>group.key),colour)),
    uncut:ids=>window.dispatchEvent(new CustomEvent('mt-run-command',{detail:{command:'section.uncut',params:withUncut(moduleTools?.document?.doNotCut||UNCUT_FROM_START,ids.map(id=>uncutName(selectionInfo[id]?.callChain)))}}))};
  useEffect(()=>registerDisplay(libraryPreviewPath||designId||'',{get:()=>displayStore.current.get(),set:state=>displayStore.current.set(state)}),[libraryPreviewPath,designId]);
  useEffect(()=>{
    if(active===false)return undefined;
    const on=event=>{const row=event.detail;if(row?.action==='view:tint')row.ask?askColour(colour=>displayStore.current.tint(row.ids||[],colour)):displayStore.current.tint(row.ids||[],row.colour);else if(row?.action==='section:uncut')displayStore.current.uncut(row.ids||[]);};
    window.addEventListener('mt-view-command',on);
    return ()=>window.removeEventListener('mt-view-command',on);
  },[active]);
  const visibilityRef=useRef(applyVisibility);visibilityRef.current=applyVisibility;
  const lockedGroups=outputGroups.filter(group=>lockedBodies.has(group.key));
  // A Browser body row as a menu target: its first item, the modules of this file that made it, the solid a new feature on it reads
  const bodyTarget=key=>{
    const group=outputGroups.find(row=>row.key===key),id=group?[...group.ids][0]:null,chain=selectionInfo[id]?.callChain||[];
    return {kind:'body',key,id,label:group?.label||key,output:group?.port||null,modules:bodyModules(chain,libraryPreviewPath),solid:solidOf(chain,libraryPreviewPath)};
  };
  useEffect(()=>{   // Find in Timeline: roll the History strip to the step that first shows a body made by the module
    const find=event=>{
      if(event.detail?.action!=='timeline'||!event.detail.name)return;
      const index=steps.findIndex(step=>[...(step.ids||[])].some(id=>bodyModules(selectionInfo[id]?.callChain||[],libraryPreviewPath).includes(event.detail.name)));
      if(index>=0)setTimelinePosition(index+1);
    };
    window.addEventListener('mt-module-act',find);
    return ()=>window.removeEventListener('mt-module-act',find);
  });
  // Runs an item of the right-click menu (see the record types in sceneContext.js).
  const runSceneItem=(item,target={})=>{
    const run=item.run||{},fire=(name,detail)=>window.dispatchEvent(new CustomEvent(name,{detail}));
    setContextMenu(null);
    if(run.type==='insert')fire('mt-insert-module',{class:run.class,bindings:run.bindings||{}});
    else if(run.type==='action'){if(target.id&&/^(inspect|manage):/.test(run.action))selectInScene(target.id,false);fire('mt-action',{action:run.action,target:run.target});}
    else if(run.type==='module')fire('mt-module-act',{action:run.action,name:run.name,names:run.names});
    else if(run.type==='view')fire('mt-view-command',run.detail);
    else if(run.type==='part-work')startPartWork(run.detail);
    else if(run.type==='command')fire('mt-run-command',{command:run.command,params:run.params});
    else if(run.type==='entity')fire('mt-entity-command',{action:run.action,at:'context'});   // Select Loop, Tangent Chain / Faces on what was right-clicked (PF-008)
    else if(run.type==='face'){   // the sketcher's face-pick path, answered at once with the face that was right-clicked
      fire('mt-sketch-command',run.purpose==='sketch'?{command:'begin',choice:{}}:{command:'plane-on-face'});
      fire('mt-pick-face',{active:false});
      fire('mt-face-picked',{point:target.point,normal:target.direction,objectId:target.id});
    }
    else if(run.type==='local'){
      if(run.name==='hide')applyVisibility('hide',target.id);
      else if(run.name==='show-all')applyVisibility('all');
      else if(run.name==='select')selectInScene(run.id,false);
      else if(run.name==='origin')updateSetting('graphics.origin',getValues()['graphics.origin']===false);
      else if(run.name==='save-mesh')fire('mt-action',{action:'export:stl',only:[target.id,target.label,target.output].filter(Boolean)});
      else if(run.name==='export')fire('mt-action',{action:`export:${run.format}`,only:[target.id,target.label,target.output].filter(Boolean)});
      else if(run.name==='show'){const group=outputGroups.find(row=>row.key===target.key);if(group)toggleOutput(group,true);}
      else if(run.name==='isolate')applyVisibility('others',target.ids||target.id);
      else if(run.name==='detail'&&libraryPreviewPath){setMeshDetail(libraryPreviewPath,target.output||target.label,run.detail);window.dispatchEvent(new CustomEvent('mt-refresh-model'));}
      else if(run.name==='lock'&&target.key)setLockedBodies(previous=>{const next=new Set(previous);next.has(target.key)?next.delete(target.key):next.add(target.key);return next;});
    }
  };
  useEffect(()=>{
    const run=event=>{if(event.detail?.kind)visibilityRef.current(event.detail.kind);};
    window.addEventListener('mt-visibility',run);
    return ()=>window.removeEventListener('mt-visibility',run);
  },[]);
  const createGroup = async event => {
    event.preventDefault();
    if (!onCreateGroup || selectedIdsRef.current.length < 2) return;
    setGroupBusy(true);
    setGroupError('');
    try {
      const id = await onCreateGroup(selectedIdsRef.current, groupName.trim());
      setGroupOpen(false);
      setGroupName('');
      if (id) selectInScene(id, false);
    } catch (error) {
      setGroupError(error.message);
    } finally {
      setGroupBusy(false);
    }
  };
  const selectedInfo = selectionInfo[selectedObjectId];
  // The feature whose values the Inspector shows: the one picked last in the Browser's Features, or the one that made the object picked in 3D.
  const [featureFocus, setFeatureFocus] = useState('');
  const shownUnits = useDisplayUnits(), volumeDecimals = shownUnits.units === 'mm' ? 0 : shownUnits.decimals;   // measurements in the document's units
  // the symbol is `fluteColumn.solid` inside the model and `geometry_mt_outputs.glass` for a model output: the part that names a module is the one
  const producingModule = selectedInfo ? String(selectedInfo.symbol || '').split('.').reverse().find(part => moduleTools?.modules.some(row => row.name === part)) || '' : '';
  useEffect(() => { if (producingModule) setFeatureFocus(producingModule); }, [producingModule]);
  useEffect(() => {
    const pick = event => setFeatureFocus(event.detail?.name || '');
    window.addEventListener('mt-feature-selected', pick);
    return () => window.removeEventListener('mt-feature-selected', pick);
  }, []);
  // Esc takes the highlight off: the bodies selected in 3D and the features selected in the Browser (their bodies are lit too). Not while a
  // dialog, a feature panel, a menu or a text field has the key (Esc means cancel there), nor while a face or edge pick is open.
  useEffect(() => {
    const clear = event => {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      if (event.target?.closest?.('input, textarea, select, [contenteditable="true"], .cm-editor')) return;
      if (document.querySelector('.modal-backdrop, .sketch-editor, .module-form, [role="menu"], .picking-face')) return;
      if (!selectedObjectIds.length && !treeSelection.length && !featureFocus) return;
      clearSelection();
      setFeatureFocus('');
      window.dispatchEvent(new CustomEvent('mt-clear-selection'));
      if (workspaceActive && libraryPreviewPath) publishStep({ path: libraryPreviewPath, from: '3d', module: '' });   // and the code view's mark (selectedStep.js)
    };
    window.addEventListener('keydown', clear);
    return () => window.removeEventListener('keydown', clear);
  }, [selectedObjectIds, treeSelection, featureFocus]);   // eslint-disable-line react-hooks/exhaustive-deps
  // the modules whose bodies are selected (Browser or 3D view), as the workspace finds the module of a clicked face: a command that takes
  // several solids (Union) fills its inputs from them
  const bodyLinks = useMemo(() => sourceLinkIndex(geometry?.wireframe, libraryPreviewPath), [geometry?.wireframe, libraryPreviewPath]);
  // a sketch, profile, curve, plane or point lights its own lines (constructionIds); anything else lights the bodies it made (idsOfModules)
  const constructionIds = names => { const own = new Set(construction.filter(item => names.includes(item.module)).map(item => item.module));
    return { own, ids: renderData.segments.filter(row => own.has(String(row.id).split(':')[1]) && String(row.id).startsWith('construction:')).map(row => row.id)
      .concat([...renderData.points.keys()].filter(id => String(id).startsWith('construction:') && own.has(String(id).split(':')[1]))) }; };
  const treeHoverIds = useMemo(() => { const wire = constructionIds(treeHover); return [...wire.ids, ...idsOfModules(treeHover.filter(name => !wire.own.has(name)), renderData.meshes || [], bodyLinks.keysById, selectionInfo, libraryPreviewPath, moduleTools?.modules || [])]; }, [treeHover, renderData, construction, bodyLinks, selectionInfo, libraryPreviewPath, moduleTools?.modules]);   // eslint-disable-line react-hooks/exhaustive-deps
  const treeFocusIds = useMemo(() => { const wire = constructionIds(treeFocus); return [...wire.ids, ...idsOfModules(treeFocus.filter(name => !wire.own.has(name)), renderData.meshes || [], bodyLinks.keysById, selectionInfo, libraryPreviewPath, moduleTools?.modules || [])]; }, [treeFocus, renderData, construction, bodyLinks, selectionInfo, libraryPreviewPath, moduleTools?.modules]);   // eslint-disable-line react-hooks/exhaustive-deps
  // The Browser's props, steady across renders: a hover or a pick in the 3D view does not draw the whole tree again (SPD-032/033)
  const treeSketchStates = useMemo(() => sketchStatesOf(evaluated?.wireframe), [evaluated?.wireframe]);
  const treeProps = useSteadyProps({ home: workspace, spools, onSelectIds: selectIds, construction: { items: construction, display: constructionDisplay }, onFeatureSelection: setTreeSelection, name: libraryPreviewPath ? libraryPreviewPath.split('/').pop().replace(/\.mt$/, '') : '', groups: outputGroups, hidden: hiddenOutputs, steps, position: timelineAt,
    parameters: configurationParameters, viewKey: libraryPreviewPath || designId || '', moduleTools, warnings: evaluated?.warnings, moduleStates: evaluated?.module_states, sketchStates: treeSketchStates, moduleBlockedBy: evaluated?.module_blocked_by, source: librarySource, onError: onModuleError, onNotice: onModuleNotice,
    onToggleBody: (key, visible) => { const group = outputGroups.find(row => row.key === key); if (group) toggleOutput(group, visible); },
    onFeature: setTimelinePosition, bodyTarget, onSceneRun: runSceneItem, lockedBodies,
    onView: id => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: `view:${id}` } })),
    onSavedView: view => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'pose', pose: view } })) });
  // A part just inserted is the one selected (Ribbon's mt-select-feature with `part`): the old selection goes at once, and the new part's bodies
  // are selected when its build has drawn them, so the selection bar names it, not the part picked before (hands-on HA-10, 2026-12-08)
  const [insertedPart, setInsertedPart] = useState('');
  useEffect(() => {
    const on = event => { if (!workspaceActive || !event.detail?.part || !event.detail?.name) return; setInsertedPart(event.detail.name); selectedIdsRef.current = []; setSelectedObjectIds([]); };
    window.addEventListener('mt-select-feature', on);
    return () => window.removeEventListener('mt-select-feature', on);
  }, [workspaceActive]);
  useEffect(() => {
    const ids = insertedSelection(insertedPart, names => idsOfModules(names, renderData.meshes || [], bodyLinks.keysById, selectionInfo, libraryPreviewPath, moduleTools?.modules || []));
    if (!ids) return;
    setInsertedPart(''); selectedIdsRef.current = ids; setSelectedObjectIds(ids); emittedSelection.current = ids.at(-1); onObjectSelect?.(ids.at(-1));
  }, [insertedPart, renderData, bodyLinks]);   // eslint-disable-line react-hooks/exhaustive-deps
  const selectedModules = useMemo(() => selectedObjectIds.map(id => (bodyLinks.keysById.get(id) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean)).filter(Boolean), [selectedObjectIds, bodyLinks]);
  const ribbonSelection = useMemo(() => treeSelection.length ? treeSelection : featureFocus ? [featureFocus] : selectedModules, [treeSelection, featureFocus, selectedModules]);
  const sceneKey = selectedModules.join('\n'), sceneSent = useRef(null);
  // 2026-12-09: the face clicked on a body ({ meshId, face }, from the pick bar's entities). Once its maker is known, the Browser selects the step
  // that made that face (block), not only the step that makes the body's output (plastic, an Assign material that made no face).
  const [clickedFace, setClickedFace] = useState(''), [entityPick, setEntityPick] = useState(null);
  useEffect(() => {
    const heard = event => {
      const face = [...(event.detail?.entities || [])].reverse().find(row => row.kind === 'face' && row.meshId && row.face >= 0); setClickedFace(face ? `${face.meshId}\n${face.face}` : '');
      const last = (event.detail?.entities || []).at(-1), body = last?.objectId || last?.meshId;   // the selected step follows a face or edge pick too
      if (body) setEntityPick({ body, face: last.kind === 'face' && last.meshId && last.face >= 0 ? { meshId: last.meshId, face: last.face } : null, n: Date.now() });
      else if (!event.detail?.entities?.length && lastStep()?.from === '3d' && lastStep()?.module) setEntityPick({ body: '', face: null, n: Date.now() });   // the picks cleared (Esc, a click on nothing): so is the mark
    };
    window.addEventListener('mt-entities-picked', heard);
    return () => window.removeEventListener('mt-entities-picked', heard);
  }, []);
  const faceSent = useRef('');
  // the selected step of a pick here: the module of this file that made the body picked last and, for a body made inside a part of an
  // assembly, the part's file and its step (selectedStep.js). An empty module clears the code view's mark.
  const publishPick = (module = '', focused = selectedIdsRef.current.at(-1), picked = pickedHere.current) => {
    if (!picked || !workspaceActive || !libraryPreviewPath) return;
    const row = focused ? ['meshes', 'curves', 'edges', 'points'].map(kind => (evaluated?.wireframe?.[kind] || []).find(item => item.id === focused)).find(Boolean) : null;
    const chain = row?.provenance?.mt_call_chain || selectionInfo[focused]?.callChain;
    publishStep({ path: libraryPreviewPath, from: '3d', module, part: chain ? partStepOf(chain, libraryPreviewPath) : null });
  };
  useEffect(() => {   // 3D -> Browser: tell the tree which features the picked bodies came from (not on first render, so a fresh load keeps the tree's own selection)
    if (sceneSent.current !== null && sceneSent.current !== sceneKey) {
      window.dispatchEvent(new CustomEvent('mt-scene-select', { detail: { modules: sceneKey ? sceneKey.split('\n') : [] } }));
      publishPick(selectedModules.at(-1) || '');
    }
    sceneSent.current = sceneKey;
    const [meshId, face] = clickedFace.split('\n');
    if (selectedModules.length !== 1 || !meshId || !selectedObjectIds.includes(meshId) || faceSent.current === `${sceneKey}\n${clickedFace}`) return;
    faceSent.current = `${sceneKey}\n${clickedFace}`;
    const asked = faceSent.current;
    makersOf(meshId).then(() => {   // the face's maker (faceMakers.js); sent only if nothing else was picked meanwhile
      const maker = makerOfFace(meshId, Number(face))?.module;
      if (maker && faceSent.current === asked && (moduleTools?.modules || []).some(row => row.name === maker)) {
        window.dispatchEvent(new CustomEvent('mt-scene-select', { detail: { modules: [maker] } }));
        publishPick(maker);   // the face's own maker (the step that cut it), not only the body's last step
      }
    });
  }, [sceneKey, clickedFace]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // for a bug report: what is picked, and the features its body went through (help/recorder.js)
    if (!workspaceActive || moduleTools === undefined) return;
    const id = selectedObjectId || selectedObjectIds[0], info = id && selectionInfo[id];
    const classOf = name => (moduleTools?.modules || []).find(row => row.name === name)?.class?.split('.').pop();
    notePick(info ? { label: String(info.label || id), made: bodyModules(info.callChain || [], libraryPreviewPath).slice(0, 8).map(name => classOf(name) ? `${name} (${classOf(name)})` : name) } : null);
  }, [selectedObjectId, selectedObjectIds, workspaceActive]);   // eslint-disable-line react-hooks/exhaustive-deps
  const entityAsked = useRef(0);
  useEffect(() => {   // a face, edge or corner picked (the selection filter's All, Faces, Edges): its body's step, then the face's own maker once known
    if (!entityPick || !workspaceActive) return;
    // the Browser selects the feature's row too (`face`: without lighting the whole body or handing it to the ribbon, BrowserTree)
    const toTree = modules => window.dispatchEvent(new CustomEvent('mt-scene-select', { detail: { modules, face: true } }));
    if (!entityPick.body) { entityAsked.current = entityPick.n; toTree([]); if (libraryPreviewPath) publishStep({ path: libraryPreviewPath, from: '3d', module: '' }); return; }
    const module = (bodyLinks.keysById.get(entityPick.body) || []).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || '';
    toTree(module ? [module] : []);
    publishPick(module, entityPick.body, true);
    const face = entityPick.face, asked = entityAsked.current = entityPick.n;
    if (face) makersOf(face.meshId).then(() => {
      const maker = makerOfFace(face.meshId, Number(face.face))?.module;
      if (maker && maker !== module && entityAsked.current === asked && (moduleTools?.modules || []).some(row => row.name === maker)) { toTree([maker]); publishPick(maker, entityPick.body, true); }
    });
  }, [entityPick]);   // eslint-disable-line react-hooks/exhaustive-deps
  const focusedModule = featureFocus ? moduleTools?.modules.find(row => row.name === featureFocus && !row.suppressed) : null;
  const peek = useMemo(()=>sourceSnippet(librarySource,locationFor?.(selectedObjectId),1),[selectedObjectId,locationFor,librarySource]);
  const selectedCurve=(evaluated?.wireframe?.curves || []).find(row=>row.id===selectedObjectId);
  const inspectedMeshes=(renderData.meshes || []).filter(mesh=>mesh.id===selectedObjectId || renderData.meshes.length===1);
  const selectionSummary = useMemo(() => describeSelection(selectedObjectIds.map(id => { const mesh = (renderData.meshes || []).find(row => row.id === id); const modules = bodyModules(selectionInfo[id]?.callChain || [], libraryPreviewPath); return { label: modules[modules.length - 1] || selectionInfo[id]?.label || id, bounds: mesh ? boundsOf(mesh.vertices) : null }; })), [selectedObjectIds, renderData, selectionInfo]);      // what the selection bar says
  const exactGap = useExactGap(libraryPreviewPath, selectedObjectIds);   // audit PF-056: the kernel's exact distance of two bodies
  const renderedIds = [...new Set([...renderData.points.keys(), ...renderData.segments.map(row => row.id), ...(renderData.meshes || []).map(row => row.id),
    ...(geometry?.geometry_objects || []).filter(row => row.type === 'GeometricAssembly').map(row => row.id)])];
  useEffect(() => {
    if (!evaluated) return;
    const next = reconcileGeneratedSelection(selectedIdsRef.current,previousWireframe.current,evaluated.wireframe,renderedIds);
    previousWireframe.current=evaluated.wireframe;
    if (next.length === selectedIdsRef.current.length && next.every((id,i)=>id===selectedIdsRef.current[i])) return;
    pickedHere.current = false;
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
    emittedSelection.current = next.at(-1) || null;
    onObjectSelect?.(emittedSelection.current);
  }, [evaluated]);
  const visibleParameters = selectedObjectIds.length > 1 ? [] : selectedInfo ? (geometry?.parameters || []).filter(row => selectedInfo.parameterIds.includes(row.id)) : geometry?.parameters || [];
  const visibleConfiguration=selectedObjectIds.length>1?[]:selectedInfo?configurationParameters.filter(p=>
    selectedInfo.configurationDependencies?.includes(p.name) || visibleParameters.some(n=>n.source_symbol===p.name || n.label===p.name)):configurationParameters;
  const origin=selectedInfo?.parameterOrigin;
  const shownParameterCount=visibleConfiguration.length+visibleParameters.filter(parameter=>!configurationParameters.some(p=>p.name===parameter.source_symbol || p.name===parameter.label)).length;
  const visibleCurveCount=new Set(renderData.segments.filter(row=>row.basis==='Curve preview').map(row=>row.id)).size;
  const editingLocked = lockedByEdit || parameterBusy;
  const canGroup = Boolean(onCreateGroup && selectedObjectIds.length >= 2 && !editingLocked && !saving && !groupBusy);
  return <section className="three-workspace">
      {showRibbon && (moduleTools || ribbonTools) && (moduleTools || ribbonTools).catalog.length > 0 && <Ribbon tools={moduleTools || ribbonTools} inFront={Boolean(moduleTools)} selectedModules={ribbonSelection} />}
      {workspaceActive && slots.status
        ? createPortal(<span className="three-stats status-stats">
          {loadingRecipe && <span><RefreshCw className="spin" size={13} />Loading node model</span>}
          <span>{renderData.points.size} points</span>
          <span>{renderData.segments.filter(segment => segment.basis !== 'Curve preview').length} lines</span>
          {!!visibleCurveCount && <span>{visibleCurveCount} curves</span>}
          {!!renderData.meshes?.length && <span>{renderData.meshes.filter(mesh => !isNeighbour(mesh.id)).length} kernel result · {renderData.meshes[0].kind}</span>}
          {selectedObjectIds.length > 1 && <span>{selectedObjectIds.length} selected</span>}
        </span>, slots.status)
        : null}
      <div className="three-layout">
        <div className="three-viewport">
          {viewportOverlay}
          <SelectionBar summary={withExactGap(selectionSummary, exactGap)} canEdit={selectedModules.length === 1} onHide={() => applyVisibility('hide')} onIsolate={() => applyVisibility('others')} onClear={clearSelection}
            onEdit={() => window.dispatchEvent(new CustomEvent('mt-edit-module', { detail: { name: selectedModules[0] } }))} />
          <EntityTools quickFor={pick => { const info = selectionInfo[pick.id] || {}, chain = info.callChain || [];   // the mini toolbar of the pick bar (Audit PF-017)
            const target = { ...pick, label: info.label || pick.id || '', modules: bodyModules(chain, libraryPreviewPath), solid: solidOf(chain, libraryPreviewPath) };
            return { target, items: pickBarItems(target) }; }} onQuick={runSceneItem} />
          <FaceMakerTag />
          <FeatureLegend />
          <div className="feature-slot" />
          {moduleTools && <FlyoutTree modules={moduleTools.modules} name={libraryPreviewPath ? libraryPreviewPath.split('/').pop().replace(/\.mt$/, '') : ''} />}
          {emptyStart && modelKind({ source: librarySource, classes: [] }).kind === 'Assembly' && <EmptyAssembly />}
          {renderData.points.size || renderData.segments.length || renderData.meshes?.length || emptyStart ? <ThreeScene partOf={partOfId} key={`${libraryPreviewPath || designId}|${prefs['graphics.antialias']}|${prefs['graphics.supersampling']}`} stepModules={moduleTools?.modules} uncut={moduleTools?.document?.doNotCut||UNCUT_FROM_START} renderData={renderData} selectionInfo={selectionInfo} selectedObjectId={selectedObjectId} selectedObjectIds={selectedObjectIds} reviewSelectedObjectIds={reviewSelectedObjectIds} treeHoverIds={treeHoverIds} treeFocusIds={treeFocusIds} constructionDisplay={moduleTools && libraryPreviewPath ? constructionDisplay : null} planFocus={planFocus} onObjectSelect={selectInScene} onContextMenu={setContextMenu} sketchable={Boolean(moduleTools)} onThumbnail={timelineCut || emptyStart || neighboursOf(place, libraryPreviewPath).length ? null : onThumbnail} viewKey={libraryPreviewPath || designId || ''} active={active} /> : loadingRecipe ? <ModelLoading compact progress={{ stage: 'build' }} /> : <div className="three-empty">
              <Box size={26} />
              <strong>{hiddenOutputs.size ? 'All outputs are hidden' : 'No geometry available'}</strong>
              {untold ? <KernelError as="span" joined text={untold} /> : message && <span>The reason is under Problems.</span>}
            </div>}
          {untold && (renderData.points.size > 0 || renderData.meshes?.length > 0) && <KernelError className="three-message" joined text={untold} />}
          {planFocus && <div className={`three-plan-status plan-${planFocus.effect}`} role="status">{planFocus.title}</div>}
          <SteadyBrowserTree {...treeProps} />
          <ViewerPanels active={active} moduleTools={moduleTools} path={libraryPreviewPath || designId || ''} wireframe={evaluated?.wireframe} />
          {workspace !== 'optimise' && <HistoryTimeline steps={steps} position={timelineAt} onChange={setTimelinePosition} path={libraryPreviewPath} replay={moduleTools ? replay : null} evaluation={evaluated} source={librarySource} modules={(moduleTools?.modules || []).filter(module => !/^Geometry\.(Points|Planes)\./.test(module.class || ''))} />}
          {parameterBusy && !lockedByEdit && <div className="three-edit-status" role="status" style={noticeTop === null ? undefined : { top: noticeTop }}>Updating the model…<BuildProgress path={libraryPreviewPath} /></div>}
          {prefs['design.hiddenBar']!==false && (hiddenOutputs.size>0||ghostOutputs.size>0) && <div className="three-visibility-bar" role="status"><EyeOff size={13} /><span>{reminderText(hiddenOutputs.size,ghostOutputs.size)}</span><button type="button" onClick={() => applyVisibility('all')}>Show all</button></div>}
          {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => { event.preventDefault(); setContextMenu(null); }} /><div ref={fitMenu} className="scene-context-menu" role="menu" style={{ left: Math.max(4, Math.min(contextMenu.x, window.innerWidth - 220)), top: Math.max(4, Math.min(contextMenu.y, window.innerHeight - 250)) }}>
            {(() => {   // the parts (classes of this project) that the clicked or selected bodies come from
              const ids = [...new Set([contextMenu.id, ...selectedObjectIds].filter(Boolean))];
              const part = id => { const chain = selectionInfo[id]?.callChain || [], outer = chain[chain.length - 2]; return partOfBody({ chain, source: librarySource, label: selectionInfo[id]?.label || id, libraryPath: libraryPreviewPath }) || (/^User Library\/.+\.mt$/.test(outer?.source_path || '') ? outer.source_path : ''); };   // the call chain first: exact for parts placed in loops
              const paths = [...new Set(ids.map(part).filter(Boolean))], first = ids[0], name = selectionInfo[first]?.label || first || 'this body';
              const ask = question => { const text = String(question || '').trim(); if (!text) return; setContextMenu(null); window.dispatchEvent(new CustomEvent('mt-chat-command', { detail: { mode: 'ask', text: `About ${askedAbout(ids.map(id => ({ label: selectionInfo[id]?.label || id, file: part(id) })))}: ${text}`, at: Date.now() } })); };
              return <>{ids.length > 0 && <div className="menu-sub"><button role="menuitem" aria-expanded={askIn !== null} className={askIn !== null ? 'open' : ''} onClick={() => setAskIn(askIn === null ? '' : null)}><MessageCircleQuestion size={15} />{t('Ask about this')}<ChevronUp size={13} style={{ marginLeft: 'auto' }} /></button>
                  {askIn !== null && <AskFlyout name={name} onClose={() => setAskIn(null)} onAsk={question => ask(question)} />}</div>}
                {(paths.some(convertible) || onePartImport(libraryPreviewPath, librarySource)) && <button role="menuitem" onClick={() => { setContextMenu(null); (paths.some(convertible) ? paths.filter(convertible) : [libraryPreviewPath]).forEach(path => convertStepPart(path)); }}><Wand2 size={15} />Convert to editable MT</button>}
                {paths.length > 0 && <button role="menuitem" onClick={() => { setContextMenu(null); paths.forEach(path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path } }))); }}><FileSymlink size={15} />{paths.length > 1 ? t('Open {count} in new tabs', { count: paths.length }) : t('Open in new tab')}</button>}</>;
            })()}
            {(() => {   // the commands that fit what was right-clicked (sceneContext.js)
              const info = selectionInfo[contextMenu.id] || {}, chain = info.callChain || [];
              const target = { ...(contextMenu.target || { kind: contextMenu.id ? 'face' : 'empty' }), id: contextMenu.id || null, label: info.label || contextMenu.id || '',
                modules: bodyModules(chain, libraryPreviewPath), solid: solidOf(chain, libraryPreviewPath) };
              const part = /\brole\s+Assembly\b/.test(librarySource || '') ? partAmong(target.modules, moduleTools?.modules) : '';
              const items = sceneMenu(target, { part: part ? { name: part, kind: subAssemblyParts(moduleTools?.modules?.find(row => row.name === part) || {}) ? 'assembly' : 'part', layout: (moduleTools?.document?.layout_parts || []).includes(part) } : null, hidden: hiddenOutputs.size > 0, ghosted: ghostOutputs.size > 0, originShown: prefs['graphics.origin'] !== false,
                hits: (contextMenu.hits || []).map(id => ({ id, label: selectionInfo[id]?.label || id })) });
              return items.length ? <><hr className="menu-rule" /><SceneMenu items={items} onRun={item => runSceneItem(item, target)} /></> : null;
            })()}
            <hr className="menu-rule" />
            <button role="menuitem" disabled={!canGroup} title={!onCreateGroup ? 'Open a User Library project MT file' : ''} onClick={() => { setContextMenu(null); setGroupError(''); setGroupOpen(true); }}><FolderPlus size={15} />Create MT group{selectedObjectIds.length > 1 ? ` (${selectedObjectIds.length})` : ''}</button>
            <button role="menuitem" disabled={!selectedObjectIds.length && !contextMenu.id} onClick={() => { const id = contextMenu.id; setContextMenu(null); applyVisibility('others', id); }}><EyeOff size={15} />Hide others<kbd>Alt+Shift+H</kbd></button>
            <button role="menuitem" disabled={!selectedObjectIds.length && !contextMenu.id} onClick={() => { const id = contextMenu.id; setContextMenu(null); applyVisibility('ghost', id); }}><Ghost size={15} />Isolate (fade others)<kbd>Alt+G</kbd></button>
            <button role="menuitem" disabled={!selectedObjectIds.length} onClick={clearSelection}><X size={15} />Clear selection<kbd>Esc</kbd></button>
          </div></>}
        </div>
        {bottomRow}
        {((panel) => dockTarget ? createPortal(panel, dockTarget) : panel)(<aside className="three-parameters">
          {dockHeader}
          <div className="sketch-slot" />
          {rightPanelContent || <>
          <div className="pane-summary" aria-label="Selection summary"><span className="pane-summary-icon"><Box size={16} /></span><div><strong>{selectedObjectIds.length > 1 ? `${selectedObjectIds.length} objects` : selectedInfo?.label || (libraryPreviewPath ? libraryPreviewPath.split('/').pop().replace(/\.mt$/, '') : 'Whole model')}</strong><small>{selectedObjectIds.length > 1 ? 'Multiple selection' : selectedInfo ? (selectedInfo.method || selectedInfo.type) : `${shownParameterCount} parameter${shownParameterCount === 1 ? '' : 's'}`}</small>{!selectedObjectIds.length && !selectedInfo && sourceWorkspace?.entry?.summary && <p className="pane-summary-text" title={sourceWorkspace.entry.source_path}>{sourceWorkspace.entry.summary}</p>}</div></div>
          {onObjectSelect && <div className="three-object-selection"><label><span>Object</span><select aria-label="Selected geometry object" value={selectedObjectIds.length > 1 ? '' : renderedIds.includes(selectedObjectId) ? selectedObjectId : ''} onChange={event => selectInScene(event.target.value || null, false)}>
            <option value="">All geometry</option>{renderedIds.filter(id => !String(id).startsWith('construction:')).map(id => <option key={id} value={id}>{selectionInfo[id]?.label || id}</option>)}</select></label>
            {selectedObjectIds.length > 1 ? <div className="three-multi-selection"><div className="selected-geometry-heading"><strong>{selectedObjectIds.length} objects selected</strong><button className="icon-button" title="Clear geometry selection" onClick={clearSelection}><X size={14} /></button></div>
              <ul>{selectedObjectIds.map(id => <li key={id}>{selectionInfo[id]?.label || id}</li>)}</ul>
              <button className="tool-button" disabled={!canGroup} onClick={() => { setGroupError(''); setGroupOpen(true); }}><FolderPlus size={14} />Create MT group</button></div> : selectedInfo && <><div className="selected-geometry-heading"><strong>{selectedInfo.label}</strong><button className="icon-button" title="Clear geometry selection" onClick={clearSelection}><X size={14} /></button></div>
              <code>{wordOf(selectedInfo.symbol)}</code><small>{selectedInfo.method || selectedInfo.type}</small>
              {selectedInfo.generatedIndex !== undefined && <small>{selectedInfo.station?.position!==undefined ? <>Station {selectedInfo.generatedIndex} · position {selectedInfo.station.position} m · radius {selectedInfo.station.radius?.toFixed(4)} m</> : <>Generated item {selectedInfo.generatedIndex}{selectedInfo.station?.coordinates ? ` · source point (${selectedInfo.station.coordinates.join(', ')}) m` : selectedInfo.station!==undefined && ` · input ${sourceItemSummary(selectedInfo.station)}`}</>}</small>}
              {selectedInfo.outputPort && <small>Output {selectedInfo.outputPort} · {selectedInfo.methodInstanceId}</small>}
              {selectedInfo.collectionPath && <small>Collection path {selectedInfo.collectionPath.map(i=>'['+i+']').join('')}</small>}
              {selectedInfo.callChain?.length>0 && <details><summary>MT instance provenance</summary><ol>{selectedInfo.callChain.map((call,i)=><li key={i}><code>{call.instance_path}.{call.output_port}</code><small>{call.source_path}</small></li>)}</ol></details>}
              {selectedInfo.sourcePoints?.length>0 && <details><summary>Ordered source points · {selectedInfo.sourcePoints.length}</summary><ol>{selectedInfo.sourcePoints.map((point,i)=><li key={i}><code>{point.geometry_id || point.id || i}</code><small>({point.coordinates.join(', ')}) m</small></li>)}</ol></details>}
              {peek && <MtCode className="three-source-peek" label="MT declaration" text={peek.lines.join(String.fromCharCode(10))} firstLine={peek.first} activeLine={peek.active} />}
              {onShowSource && <button className="tool-button" onClick={onShowSource}><Code2 size={14} />MT declaration</button>}</>}
          {selectedInfo?.authoredAt?.source_path && onOpenMTDefinition && <button className="tool-button" onClick={()=>onOpenMTDefinition(selectedInfo.authoredAt.source_path)}><Code2 size={14}/>Open producing MT · line {selectedInfo.authoredAt.line}</button>}
          </div>}
          <div className="three-parameter-heading">
            <button type="button" className="section-toggle" aria-expanded={paramsOpen} title={paramsOpen ? 'Collapse' : 'Expand'} onClick={() => setParamsOpen(open => !open)}><ChevronDown size={14} aria-hidden="true" />
              <strong>{selectedObjectIds.length > 1 ? 'Selection' : selectedInfo ? 'Driving parameters' : 'Dimensions'}</strong>
              {!paramsOpen && <small className="section-count">{shownParameterCount}</small>}</button>
            <button className="icon-button" title="Reset dimensions to the source baseline" onClick={onReset} disabled={saving || editingLocked}>
              <RotateCcw size={15} />
            </button>
          </div>
          {paramsOpen && <>
          {geometry?.baseline_kind && <small className="three-baseline">{geometry.baseline_kind}</small>}
          {selectedObjectIds.length === 1 && selectedInfo && !visibleParameters.length && !visibleConfiguration.length && <p className="three-fixed-object">No driving parameters</p>}
          {!!visibleConfiguration.length && <TypedConfiguration parameters={visibleConfiguration} onEdit={onParameterEdit} locked={saving||lockedByEdit} focusRows={origin?{[origin.parameter]:origin.row}:{}}/>}
          {visibleParameters.filter(parameter=>!configurationParameters.some(p=>p.name===parameter.source_symbol || p.name===parameter.label)).map(parameter => <label className="three-parameter" key={parameter.id}>
              <span>{parameter.label}</span>
              <div>
                <input type={typeof parameter.default_value === 'number' ? 'number' : 'text'} aria-label={parameter.label} value={parameter.default_value ?? ''} min={parameter.minimum} max={parameter.maximum} step="any" disabled={saving || editingLocked || parameter.editable === false || parameter.parameter_role === 'Derived'} onChange={event => onParameterChange(parameter.id, event.target.value === '' ? '' : Number(event.target.value))} />
                <small>{parameter.unit}</small>
              </div>
            </label>)}
          </>}
          {focusedModule && <FeatureValues module={focusedModule} modules={moduleTools.modules} planes={builtPlanes(evaluated?.wireframe)} path={libraryPreviewPath || ''} describe={moduleTools.describe} run={moduleTools.run} locked={saving || editingLocked}
            onFocusModule={setFeatureFocus} onClose={() => setFeatureFocus('')} onError={onModuleError} />}
          {selectedCurve?.length!==undefined && <div className="kernel-surface-info"><strong>Curve · length {formatLength(selectedCurve.length, shownUnits.units, shownUnits.decimals)}</strong>
            <KernelDetails rows={[spaced(String(selectedCurve.representation || '')), `${selectedCurve.segment_count} segments`, selectedCurve.backend]} /></div>}
          {renderData.meshes?.length>1 && <div className="kernel-surface-info"><strong>{renderData.meshes.length} bodies{renderData.meshes.some(m=>m.volume!==undefined) && <> · {formatVolume(renderData.meshes.reduce((sum,m)=>sum+(m.volume || 0),0), shownUnits.units, volumeDecimals)} in all</>}</strong><small>Select a body to see its measurements.</small></div>}
          {inspectedMeshes.map(mesh => { const ok = !mesh.status || mesh.status === 'valid', solid = mesh.volume !== undefined, L = metres => formatLength(metres, shownUnits.units, shownUnits.decimals), at = point => `(${point.map(value => Number((value / UNIT_METRES[shownUnits.units]).toFixed(shownUnits.decimals))).join(', ')}) ${shownUnits.units}`;
            return <div className={`kernel-surface-info${ok ? '' : ' is-problem'}`} key={mesh.id}>
              <strong>{solid ? (mesh.closed ? 'Closed solid' : 'Open solid') : 'Surface'}{!ok && <> · {mesh.status}</>}</strong>
              <small>{solid && <>{formatVolume(mesh.volume, shownUnits.units, volumeDecimals)} · </>}area {formatArea(mesh.area, shownUnits.units, volumeDecimals)} · {mesh.face_count} faces</small>
              {mesh.radius!==undefined && <small>radius {L(mesh.radius)} · centre {at(mesh.center)}</small>}
              {mesh.axis_length!==undefined && <small>axis {L(mesh.axis_length)}, from {at(mesh.axis_start)} to {at(mesh.axis_end)}</small>}
              {!ok && mesh.backend && <small>Built by {mesh.backend}</small>}
              {mesh.profile_order && <details><summary>Loft input order</summary><ol>{mesh.profile_order.map(id => <li key={id}><button onClick={() => selectInScene(id)}>{selectionInfo[id]?.label || id}</button></li>)}</ol></details>}
              <KernelDetails rows={[spaced(String(mesh.representation || mesh.kind || '')), `${mesh.triangles.length.toLocaleString('en-US')} triangles`, ok ? mesh.backend : null]} />
            </div>; })}
          {(evaluated?.measurements || []).map(item => <div className="three-measurement" key={item.id}>
              <span>{item.label}</span><strong>{Number(item.value.toFixed(4))} {item.unit}</strong>
            </div>)}
          {geometry?.fixed_topology?.station_count && <div className="three-measurement"><span>Ribs</span><strong>{geometry.fixed_topology.station_count}</strong></div>}
          </>}
        </aside>)}
      </div>
      {groupOpen && <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal" role="dialog" aria-modal="true" aria-labelledby="geometry-group-title" onSubmit={createGroup}>
        <div className="modal-heading"><h2 id="geometry-group-title">Create MT group</h2><button type="button" className="icon-button" title="Close" disabled={groupBusy} onClick={() => setGroupOpen(false)}><X size={16} /></button></div>
        <div className="modal-body"><label className="field"><span>Group name</span><input autoFocus aria-label="Group name" required maxLength={80} pattern="[A-Za-z_][A-Za-z0-9_]*" value={groupName} onChange={event => setGroupName(event.target.value)} /></label>
          <div className="library-path" aria-label="New MT group file">{libraryPreviewPath.split('/').slice(0, 2).join('/')}/Parts/Made/{groupName || 'GroupName'}.mt</div>
          <p>{selectedObjectIds.length} geometry objects</p>{groupError && <p className="three-group-error" role="alert">{groupError}</p>}</div>
        <div className="modal-actions"><button type="button" className="button" disabled={groupBusy} onClick={() => setGroupOpen(false)}>Cancel</button><button className="button primary" disabled={groupBusy || !canGroup}>{groupBusy ? 'Creating...' : 'Create MT group'}</button></div>
      </form></div>}
    </section>;
}

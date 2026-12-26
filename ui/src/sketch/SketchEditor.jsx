import { DiscardAsk, OutlineAsk, useSketchDraft } from './SketchConfirms.jsx'; import { finishQuestion, openedWords, outlineOf, outlineTitle, outlineWord, profileReaders } from './outlineCheck.js'; import { noteOpenWork } from '../openWork.js'; import { lastGoodShape } from './solveOnce.js'; import { liveReadout } from './sketchTyped.js';
import { editPattern } from './sketchPatternItem.js';
import { filledRows, textAt } from './sketchText.js'; import { editShape } from './sketchShapeEdit.js'; import { alongEquations, equationOf } from './sketchEquation.js'; import { filletPlace } from './sketchCurveFillet.js';
import { SketchMoveHandles } from './SketchMoveHandles.jsx';
import { typedTarget, typedValues } from './sketchTypedPreview.js';
import { sketchCombs } from './sketchComb.js';
import SketchToolPanel from './SketchToolPanel.jsx';
import { CONSTRUCTION_TOOLS, DEFAULT_VARIANT, POLYGON_MODES, VARIANTS, asConstruction, constructionNote, showsPanel } from './sketchToolPanel.js';
import { useDisplayUnits } from '../documentSettings.js';
import { angleShown, angleValue, displayUnit, lengthNumber, lengthValue } from '../format.js';
import { arcPath, cornerArc, cornerPoints, lastValue, rememberValue, sharedCorner } from './sketchCorners.js';
import SceneMenu, { fitMenu } from '../SceneMenu.jsx';
import { pushRecent } from './sketchMenus.js';
import { angleArc, radialDimension } from './sketchDimDraw.js';
import { featureChecks } from './sketchFeatureChecks.js';
import { addedDimensionLines, addedRelationLines, datumLines, fullDefineFields, fullDefineOptions, fullyDefine, placeOutside } from './sketchFullDefine.js';
import { EXTRA_RELATIONS, applyExtraRelation, arcEndsDimension, arcReadout, arcReadoutText, dimensionBack, liveAngleText, newOutlines, pathLength, signedLabel, wholeOfHalf } from './sketchDimKinds.js';
import { directionSnap, edgeSnap, pointerKind, touchingEdges } from './sketchInput.js';
import { conflictNames, rememberSelection } from './sketchSelect.js';
import SketchImportDialog from './SketchImportDialog.jsx';
import { copyHeld } from './blockText.js';
import { mechanismNote } from './sketchBlocks.js';
import { blockMenu, useBlocks } from './SketchBlocks.jsx';      // blocks, the Insert shape list (SK-114, SK-030)
import { PointerBadge } from './PointerBadge.jsx';
import { pointerBadge } from './sketchPointerBadge.js';
import { INFERENCE_RADIUS_ID, legacySketchPrefs, snapChanges, snapsOffFrom } from './sketchSnaps.js';
import { SnapStrip } from './SnapStrip.jsx';
import { lineArcCue, lineArcGlyph, tangentSource } from './sketchLineArc.js';
import { PatternArrows } from './PatternFields.jsx';
import { previousDirection, readLineAngle } from './sketchRelAngle.js';
import { segmentUnder, wake, wakeOf, wokenUnder } from './sketchWake.js';
import { HoverDot, HoverPath, PointerAttributes, PointerLayer, pointerStore, sketchRenders } from './pointerStore.jsx';
import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { sketchKeyHandler } from './sketchKeyHandler.js';
import { runOnDown, runOnMove, runOnUp, runOnContext, runMenuItem } from './sketchPointer.js';      // audit SK-046
import { runFinishTyped } from './sketchFinishTyped.js';      // audit SK-046
import { runSubmitPrompt } from './sketchSubmitPrompt.js';      // audit SK-046
import { runClick } from './sketchClick.js';      // audit SK-046
import SplineHandles from './SplineHandles.jsx';
import { runP3Command } from './sketchP3Commands.js';      // audit SK-046      // the keyboard (audit SK-046)
import { SketchContextBar, contextBarOf } from './SketchContextBar.jsx';      // the context toolbar (audit SK-046)
import { DimPromptBox } from './DimPromptBox.jsx';      // the dimension box (audit SK-046)
import { TypedHud } from './TypedHud.jsx';      // the typed values while drawing (audit SK-046)
import { DimLockBadge, SketchCorner, SketchStatusChip, SketchStatusLine } from './SketchStatusBar.jsx';      // the status chip, corner bar and status line (audit SK-046)
import { createPortal, flushSync } from 'react-dom';
import { Crosshair, Maximize, Orbit, ScanSearch, Undo2 as ViewBack, ZoomIn } from 'lucide-react';
import { api } from '../model.js';
import { bringIn } from '../InPlaceBar.jsx';
import { clickOn, lineSegments, modelEdgeUnder, takesModelEdge, unusedSteps } from './sketchModelPick.js';      // DM-032
import { isNeighbour } from '../inPlace.js';
import { getValues, setValues, subscribe as settingsChanged, withChange } from '../settings.js';
import './sketch.css';
import { DimNoteBox } from './DimNoteBox.jsx';      // DM-095
import { dressed } from '../toleranceText.js';
import SketchProperties from './SketchProperties.jsx';
import { solidNameOf } from '../solidName.js';
import { faceBoundarySegments, otherSketchLines, outlineCorners, pathSegments, silhouettePath, underlayPath, underlaySnap } from './sketchUnderlay.js';
import { isCentreLine, derivedPointsOf, EDGE_RULES, ORIGIN, ANGLE_DIMS, angleEditText, addDriven, arcGeometry, lineGap, pointLine, angleLabel, evalAngle, evalCount, POINT_LINE_RULES, addConverted, addDimension, addEdge, addMidpoint, addPoint, addRule, applySolved, arcThrough, dimensionLabel, dimensionText, dimsOf, edgesOf, evalDimension, mergePoints, mirrorEdges, offsetRef, chamferRef, pointAt, pointsOf, readPattern, readSketch, writeSketch, cornerEdges, filletPoint, isConstruction, ellipseFrom, ellipsePoints, polygonCorners, slotOutline, heldTargets } from './sketchModel.js';
import { MOST_PROJECTED, heldByCurve, namedRegions, openLabel } from './sketchModel.js';
import { LIST_NAMES, isLink, linkItems, linkRequest, listsOf, newLink, referenceFor, usedReferences, writeLinked } from './linkedEdges.js';
import { brokenLink, heldToPart, linkable, madeFrom, pickForLost, pickOnPart, snapSpot, snappedPoints, solidBefore, solidOfMesh, withNewEdge, withPicked } from './sketchLinkTool.js';
import { CLICK_TOOLS, aerofoilStatements, addStatements, applySuggestions, canvasStatement, chainFrom, clickToolOf, constraintRows, dynamicMirror, freshName, meshSection, offsetDistance, offsetStatement, pickFits } from './sketchTools.js';
import { AskBox, ConstrainerPanel, InspectPanel } from './SketchPanels.jsx';
import { planeAxes } from './sketchUnderlay.js';
import { draftLines, orbitLines, planePointerEvent, useSketchDraftInView, useSketchInView } from './sketchInView.js';   // SK-019: the part shaded behind the drawing, and orbit
import { chippedShapes, chipText } from './sketchChips.js';
import { CHIP_GAP, CHIP_ICON, chipPartWidth, chipParts, chipWidth, hasRelationIcon } from './sketchRelationIcons.js';
import { RelationIcon, RelationShape } from './RelationIcon.jsx';
import { readableStatement, relationRows } from './sketchRelationList.js';
import { CONFLICT, repairChoices, tryRepairs } from './sketchRepair.js';
import { selectionCentre, radialSign, suspendDims, patternWithSkip, linearOrbs, toggleSkip, loupeZoom, patternRule, loupeToSketch, pickedDimension } from './sketchGaps.js';      // the SolidWorks gap round (docs/sketching/SOLIDWORKS_HELP_PAGES_2026-11-21.md)
import { PatternOrbs, SketchLoupe } from './SketchGapUi.jsx';
import { conditionedDistance, conditionedEnds, gapStart } from './sketchArcCondition.js';
import { applyCursorTokens } from './sketchCursors.js';
import { gridStep } from './sketchGrid.js';
import { MIRROR_DYNAMIC, TOOL_HINTS, toolHint, FACE_EDGES_ADDED, LEFT_DRAWING, PLACE_HINTS, REFERENCE_MORE, REFERENCE_OFFER, UNDO_ASK, firstSketch, statusHint, undoAtStart } from './sketchHints.js';      // audit SK-043/045/050
import { danglingCount, filterBadge, openPart, sketchCounts, sketchState, unreadValue } from './sketchStatus.js';      // audit SK-037/040/076-079/082 (2026-12-08)
import { fromField, shownValue, useDimPreview, useFixedSize } from './DimensionBox.jsx';      // the dimension box, design tools audit batch 7
import { FLIP_KINDS, boundName, dimFields, dimensionReference, editedIndex, editedPair, insertAtCaret, isAngleBox, plainLength, sketchParameters, splitName } from './sketchDimBox.js';
import { areaOffer, closeGaps, freeArrow, holdsPoint, middleOf, toggleArea, useAllAreas } from './sketchAreas.js';
import { readSizes, sizesToKeep, withSizeNames, writeSizes } from './sketchSizes.js';
import { bracketDimension as drawBracket, gapDimension as drawGap } from './sketchDimDraw.js';

import { removeRule, writeItem, placedTarget, atOfAnchor, dimBase, PLACED_KINDS, placedLabelSpots, jointOf, profileEdges, centredGroups } from './sketchModel.js';
import { EDGE_PX, SNAP_PX, promptAvoidBoxes, obliquePair, nextPairKind, pairMeasure, constraintFromSelection, edgeBeatsPoint, roundBeatsPoint, sizePoint, fitView, clearInsets, selectionSpots, rememberView, placementKind, quadrantSnap, ellipseQuadrantSnap, autoLevel, angleSnap, lengthSnap, parallelSnap, tangentAtEnd, tangentArcFrom, arcPoints, nearestEdgeOf, nearestPointOf, refitAfterDimension, placeLabels, clearOfCovers, underCover, alignsPointer, pointToLineKind, toggleSelection, wheelFactor, promptSpot, overEdge } from './sketchInput.js';

// Sketch mode: a flat drawing surface laid over the 3D view, looking straight at the sketch plane. The ribbon's Sketch tab drives it through
// `mt-sketch-command`; every change goes to the same solver the model uses (POST /api/sketch/solve), so what you see is what MT will build.
// The tool keys (L Line, D Dimension ...) are in sketchKeys.js: one key map with the 3D view's, edited on the Shortcuts page (audit SK-030).

// tools of P3 that act on the selection, or open a box, instead of taking clicks
const SELECTION_TOOLS = ['move', 'copy-move', 'rotate', 'scale', 'pattern-circular'];
// A slot's half width: how far the width click is from the line through the two end centres.
const slotHalf = (a, b, p) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return Math.abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / l; };
const CLOSE_PX = 20;   // how near the line tool's first point a click closes the outline
const START_SNAP_PX = 4;      // how close the pointer must be to the point a line starts from to snap back to it
const FILLET_KEY = 'mt-sketch-fillet', CHAMFER_KEY = 'mt-sketch-chamfer-';      // the last radius and chamfer distances, offered again for the next corner
// Audit SK-013 (2026-12-08): a rule mark's box and what is in it: an icon for a relation (sketchRelationIcons.js), the icons of a small shape's chip each with its count, or the text of a mark that carries a value (R 5 mm, ∠ 30°). Its width is the chip's, or from its text.
const glyphWidth = glyph => glyph.width ?? Math.max(18, glyph.mark.length * 7.2 + 8);
function glyphBody(glyph) {
  const w = glyphWidth(glyph), left = -Math.max(9, (w - 8) / 2 + 4);
  let body;
  if (glyph.parts) {
    let x = left + 4;
    body = glyph.parts.map((part, index) => {
      const at = x; x += chipPartWidth(part) + CHIP_GAP;
      return <g key={index}>{part.icon && hasRelationIcon(part.icon) ? <RelationShape name={part.icon} x={at} y={-6} size={CHIP_ICON} /> : <text x={at + CHIP_ICON / 2} y={4}>{part.mark}</text>}
        {part.n > 1 && <text className="sk-glyph-count" x={at + CHIP_ICON + 1} y={4}>{part.n}</text>}</g>;
    });
  } else if (glyph.icon && hasRelationIcon(glyph.icon)) body = <RelationShape name={glyph.icon} x={left + (w - CHIP_ICON) / 2} y={-6} size={CHIP_ICON} />;
  else body = <text y={4}>{glyph.mark}</text>;
  return <><rect x={left} y={-8} width={w} height={16} rx={4} />{body}</>;
}
const draftlessTool = name => ['select', 'dimension', 'trim', 'extend', 'fillet', 'mirror'].includes(name);   // these use the pointer as it is: the cursor shape says what is under it, there is no badge
const NO_GUIDES = ['dimension', 'trim', 'extend', 'fillet', 'mirror', 'horizontal', 'vertical', 'coincident', 'midpoint', 'parallel', 'perpendicular', 'equal', 'tangent'];
const CONSTRAINT_TOOLS = ['horizontal', 'vertical', 'coincident', 'midpoint', 'parallel', 'perpendicular', 'equal', 'tangent'];

// What a sketch is, as text: whether anything changed since it was opened or saved
const sketchKey = model => JSON.stringify([writeSketch(model), model.dims, model.angles, model.counts || [], model.words || []]);
const pathOf = rows => rows.map((p, i) => `${i ? 'L' : 'M'}${p[0]} ${p[1]}`).join('');

export default function SketchEditor({ session, modelSource, sourcePath, parameters: docParameters = [], meshes = [], onFinish, onCancel, checkpointRef, saveRef, savedAs, onDraft }) {
  sketchRenders.editor++;
  const start = useMemo(() => {
    if (session.checkpoint?.model) return session.checkpoint.model;
    const read = readSizes(session, docParameters), keep = [...sizesToKeep(session, session.name, modelSource)];      // sizes by name, as numbered entries with the name in front
    return { ...readSketch(read.entities, read.dimensions, read.angles), ...(read.counts?.length ? { counts: read.counts } : {}), ...(read.words?.length ? { words: read.words } : {}), ...(keep.length ? { keepSizes: keep } : {}), ...(session.name ? { trueSize: true } : {}) };
  }, [session]);   // eslint-disable-line react-hooks/exhaustive-deps
  const sizesNamed = useRef(!session.name || Boolean(session.sizes?.length)), sizeParameters = useRef(docParameters);      // a new sketch's sizes get names
  sizeParameters.current = docParameters;
  // an existing sketch opens on Select (as Edit Sketch does in SolidWorks): it opened on Line, so a double-click on a value to change it
  // drew a line instead (sketch pass 7). A new sketch starts on Line, ready to draw.
  const [model, setModel] = useState(start), [tool, setToolState] = useState(session.name ? 'select' : 'line'), [draft, setDraft] = useState(null);
  // Audit SK-024 / SK-025: a value named in this sketch (D1 = 20 mm) reads as inputs.D1 in its other dimensions before the sketch is written
  const namedKey = [...(model.dims || []), ...(model.angles || []), ...(model.counts || [])].filter(text => splitName(text).name).join('\n');
  const parameters = useMemo(() => sketchParameters(docParameters, model), [docParameters, namedKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  const opened = useRef(null), [confirmCancel, setConfirmCancel] = useState(false);
  const outlineWas = useRef(session.checkpoint?.outline || null), [outlineAsk, setOutlineAsk] = useState(null), savedNow = useRef(null); savedNow.current = savedAs;      // outlineCheck.js: how the outline was when the sketch was opened, and what Finish asks
  if (opened.current === null) opened.current = session.checkpoint?.opened || sketchKey(start);
  // where the pointer is and what it snapped to: a store, not state, so a pointer move re-renders only the PointerLayers that draw it (P3)
  const [cursorStore] = useState(pointerStore), setCursor = cursorStore.set;
  const [solved, setSolved] = useState(null), [selection, setSelection] = useState(() => new Set());
  const lastSelection = useRef(new Set()), previousSelection = useRef(null);      // Previous Selection (Ctrl+Shift+A): the selection that was left last
  useEffect(() => { previousSelection.current = rememberSelection(previousSelection.current, lastSelection.current, selection); lastSelection.current = selection; }, [selection]);
  // the way each tool takes its clicks, remembered between sketches (item 38: the Arc chip went back to 3 points every time)
  const [variants, setVariants] = useState(() => { let saved = {}; try { saved = JSON.parse(localStorage.getItem('mt-sketch-variants') || '{}') || {}; } catch { /* not remembered */ } return { ...DEFAULT_VARIANT, ...saved }; });
  useEffect(() => { try { localStorage.setItem('mt-sketch-variants', JSON.stringify(variants)); } catch { /* not remembered */ } }, [variants]);     // how Rectangle, Circle and Arc take their clicks
  const [firstPan] = useState(() => firstSketch(globalThis.localStorage));      // SK-045: the pan sentence in the first sketch only
  const [noteHigh, setNoteHigh] = useState(false);     // the pointer works near the bottom: the note goes to the top so it does not sit over that part of the drawing
  const [inferred, setInferred] = useState('');     // a rule the editor added without being asked, named for a few seconds
  useEffect(() => { if (!inferred) return undefined; const timer = setTimeout(() => setInferred(''), 5000); return () => clearTimeout(timer); }, [inferred]);
  const [slot, setSlot] = useState(null);     // the right-hand column's sketch slot, when the 3D view has one: the properties panel docks there
  useEffect(() => {     // the slot of this editor's own 3D view: climb until an ancestor holds one (other open tabs have slots of their own)
    let node = host.current?.parentElement;
    while (node && !node.querySelector('.sketch-slot')) node = node.parentElement;
    setSlot(node?.querySelector('.sketch-slot') || null);
  }, []);
  // The panels that lie over the drawing (Inspect or Constrainer on the right, the floating properties, the docked properties column or the Browser card when they float over it, the top bars), in drawing px: dimension values are kept out from under them (placeLabels). Measured after each render; set only on a change.
  // Not overlayInsets (Fit's side margins): it leaves out a panel in the middle of a narrow drawing (Inspect, 300 px of 615), the case this is for.
  const [covers, setCovers] = useState([]);
  useLayoutEffect(() => {
    const el = host.current; if (!el) return;
    const box = el.getBoundingClientRect();
    // and the bars along the top: the status chip, the tool's options under it, the palette notes and the Cancel/Finish corner (in a narrow, data-crowded drawing the chip and the options drop a row below the corner, and a value right under the top edge sat beneath them)
    const panels = [...el.querySelectorAll('.sk-side-panel, .sk-props:not(.docked), :scope > .sk-chip, :scope > .sk-corner'), slot?.closest('.three-parameters') || slot, ...document.querySelectorAll('.browser-tree')].filter(Boolean);
    const found = panels.map(panel => panel.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0 && r.left < box.right && r.right > box.left && r.top < box.bottom && r.bottom > box.top)
      .map(r => ({ left: Math.round(r.left - box.left), top: Math.round(r.top - box.top), right: Math.round(r.right - box.left), bottom: Math.round(r.bottom - box.top) }));
    setCovers(old => JSON.stringify(old) === JSON.stringify(found) ? old : found);
  });
  const [typed, setTyped] = useState(null);          // values typed while a line, rectangle or circle is being drawn: {fields: [...]}
  const [spacing, setSpacing] = useState({});         // how far each dimension sits from its shape (px), set by dragging its value
  const filletFirst = useRef(null);       // the first of two lines clicked for a fillet
  const [noteBox, setNoteBox] = useState(null);      // Tolerance and text of one dimension (DM-095): { index, x, y }
  const [menu, setMenu] = useState(null), panMoved = useRef(false), menuNow = useRef(null), zoomDrag = useRef(null);   // the right-click menu { x, y, items }, and whether a right-button press became a pan (then it is no click)
  const [relationHover, setRelationHover] = useState(null);      // audit SK-015: the names a row of the Relations list holds, lit on the drawing while the pointer is on the row
  const [refOffer, setRefOffer] = useState(null), dismissedOffers = useRef(new Set());   // a dimension the sketch already holds another way: offered as a reference dimension instead of an over-definition
  const [overGeo, setOverGeo] = useState(false), [loupe, setLoupe] = useState(false), [loupeZ, setLoupeZ] = useState(3), [skipped, setSkipped] = useState([]), [askValues, setAskValues] = useState(null);   // Select over Geometry (Shift+T), the magnifier (Shift+G), the instances a pattern skips (click an orb) and the Circular pattern box as typed
  const [keep, setKeep] = useState(null);           // after a drag: the length that was made, offered as a dimension
  const labelDrag = useRef(null);
  const [chipList, setChipList] = useState(null);      // the rules of a small shape's chip, listed (sketchChips.js)
  const [prompt, setPrompt] = useState(null), [size, setSize] = useState({ w: 0, h: 0 }), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const [view, setView] = useState(null), [snapGrid, setSnapGridState] = useState(() => { try { return localStorage.getItem('mt-sketch-snap') === '1'; } catch { return false; } });      // off until turned on (as in SolidWorks): on, a small circle's rim jumped to the 10 mm grid; snaps to points, edges and directions still work
  const setSnapGrid = value => { setSnapGridState(value); try { localStorage.setItem('mt-sketch-snap', value ? '1' : '0'); } catch { /* not remembered */ } };
  // Dimension values and rule marks can pile up over small shapes until nothing under them can be clicked (B31): they can be hidden.
  const [showLabels, setShowLabelsState] = useState(() => { try { return localStorage.getItem('mt-sketch-labels') !== '0'; } catch { return true; } });
  const setShowLabels = value => { setShowLabelsState(value); try { localStorage.setItem('mt-sketch-labels', value ? '1' : '0'); } catch { /* not remembered */ } };
  // P3 palette: dimensions, rule marks, points and the grid can each be hidden; Finish can add the rules the drawing nearly keeps first
  const [palette, setPaletteState] = useState(() => { let saved = {}; try { saved = JSON.parse(localStorage.getItem('mt-sketch-palette') || '{}') || {}; } catch { /* not remembered */ } return { dims: true, rules: true, points: true, grid: false, autoFinish: false, scaleFirst: true, ...saved }; });     // grid off until turned on, as SolidWorks (audit SK-086)     // scale on first dimension on, as SolidWorks has it (sketch pass 3: only the measured line moved)
  const setPalette = change => setPaletteState(old => { const next = { ...old, ...change }; try { localStorage.setItem('mt-sketch-palette', JSON.stringify(next)); } catch { /* not remembered */ } return next; });
  const [importKind, setImportKind] = useState(null);
  const [orbit, setOrbit] = useState(false), orbitNow = useRef(false);   // SK-019: orbit hands the mouse to the 3D view; drawing only while normal to the plane
  orbitNow.current = orbit;
  const [sketchSources, setSketchSources] = useState([]), blocksNow = useRef(null);
  const [referenceTool, setReferenceTool] = useState(''), [bodyReference, setBodyReference] = useState('');
  const solidOutputs = [...String(modelSource || '').matchAll(/\boutput\s+Solid\s+\w+\s+source\s+(?:steps|algorithm)\.(\w+\.\w+)/g)].map(match => match[1]);
  async function linkedItems(statement, reference, items = live.current.model.items, near = null, source = modelSource) {
    const sized = live.current.model || start, sizes = { dimensions: numbers(sized), angles: (sized.angles || []).map(text => evalAngle(text, parameters)), counts: evalCounts(sized) };
    const data = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ referencePreview: true, source_path: sourcePath, source,
      plane: session.plane, reference, ...linkRequest(items, statement, sizes, near) }) });
    return Object.assign(linkItems(statement, data), { notes: data.notes || [] });
  }
  async function addReference() {
    setBusy(true);
    try {
      const current = live.current.model;
      const link = newLink(current, session, bodyReference.trim(), referenceTool, palette.projectProfile && !['pierce', 'spot', 'datum', 'derived'].includes(referenceTool));
      const items = await linkedItems(link.statement, link.reference);
      commit({ ...current, ...link.lists, items: [...current.items, ...items] });
      setReferenceTool('');
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  }
  const [offsetGhost, setOffsetGhost] = useState([]), ghostSeq = useRef(0);
  const [ask, setAsk] = useState(null), [panel, setPanel] = useState(null), clipboard = useRef(null), fileInput = useRef(null), fileKind = useRef(null), paletteNow = useRef(palette);
  paletteNow.current = palette;
  const inferenceRadius = Number(getValues()[INFERENCE_RADIUS_ID]) || 7;      // audit SK-074: a Preference now, not a Properties field
  const displayOptions = { ellipseAxes: Boolean(palette.ellipseAxes), inferenceRadius, onDisplayChange: setPalette };
  const displayUnits = useDisplayUnits();      // the file's units: the equation curve box asks in them
  // Every size the editor shows or opens a box with is in the document's units and decimals (audit SK-007, X-002: format.js). A ref, so the callbacks made once read today's settings; a bare number typed in a box is in that unit too (dimText).
  const shownRef = useRef(displayUnits); shownRef.current = displayUnits;
  const shownLength = metres => lengthValue(metres, shownRef.current), shownAngle = degrees => angleValue(degrees, shownRef.current);
  const boxUnit = displayUnit(displayUnits), dimText = text => dimensionText(text, displayUnit(shownRef.current));
  const [dynamicPick, setDynamicPick] = useState(false);      // Dynamic mirror pressed with no line selected: the next click on a line (or the origin's axis) is its mirror line
  const [dynMirror, setDynMirror] = useState(null), dynSeen = useRef(new Set());      // Dynamic Mirror: the line mirrored in, and the edges already dealt with
  const trimPath = useRef(null), [trimShow, setTrimShow] = useState(null);      // Trim along a dragged path (P15): the path so far and its dry run
  // what the pointer is over (p:name or e:name), and whether a press there would grab it: stores too (P3), so only the edge or point concerned re-renders
  const [hoverStore] = useState(pointerStore), setHover = hoverStore.set, [grabStore] = useState(pointerStore);
  const [box, setBox] = useState(null), marquee = useRef(null);   // the box being dragged on empty paper
  const pending = useRef(null), rapid = useRef(null), host = useRef(null), history = useRef([]), future = useRef([]), sequence = useRef(0), live = useRef({}), drag = useRef(null), pan = useRef(null), inflight = useRef(false), queued = useRef(null), promptClosed = useRef(0), promptBox = useRef(null), typedIntoNothing = useRef(0);
  const { path: underlay, bounds: underlayBounds } = useMemo(() => underlayPath(meshes, session.plane), [meshes, session.plane]);
  const [overlay, setOverlay] = useState(() => (window.mtSketchOverlay?.path || '') === (sourcePath || '') ? window.mtSketchOverlay : null);
  useEffect(() => { const on = event => { if ((event.detail?.path || '') === (sourcePath || '')) setOverlay(event.detail); }; window.addEventListener('mt-sketch-overlay', on); return () => window.removeEventListener('mt-sketch-overlay', on); }, [sourcePath]);
  const otherLines = useMemo(() => otherSketchLines(overlay, session.plane, session.name || savedAs), [overlay, session.plane, session.name, savedAs]);     // the file's other sketches, faint
  const silhouette = useMemo(() => silhouettePath(meshes, session.plane), [meshes, session.plane]);
  const faceEdges = useMemo(() => faceBoundarySegments(meshes, session.plane), [meshes, session.plane]);
  // The solid whose face this sketch is on: a new sketch knows the module clicked, a saved one names it in its PlaneFromFace module. Face edges then bring the face's outline in linked to that solid (a `face` statement), as SolidWorks' Convert Entities does: the copy from the mesh stayed where it was when the part changed (sketch pass 7: width 60 -> 70 mm, the pocket offset from the face did not follow)
  const faceBody = useMemo(() => {
    const clicked = session.source?.face?.module;
    if (clicked && new RegExp(String.raw`\bmodule\s+[\w.]+\s+${clicked}\s*;`).test(modelSource || '')) return solidNameOf(modelSource, clicked);
    const planeModule = session.name && new RegExp(String.raw`\b${session.name}\.plane\s*=\s*(\w+)\.plane\s*;`).exec(modelSource || '')?.[1];
    return (planeModule && new RegExp(String.raw`\b${planeModule}\.solid\s*=\s*(\w+\.\w+)\s*;`).exec(modelSource || '')?.[1]) || null;
  }, [session, modelSource]);
  // the face's outline, linked: `face refN I` items (exact lines and arcs, construction), with the references list they need
  const linkedFaceOutline = async current => {
    const link = newLink(current, session, faceBody, 'face'), items = await linkedItems(link.statement, faceBody);
    return items.length ? { ...current, ...link.lists, items: [...current.items, ...items] } : null;
  };
  const sliced = useMemo(() => { const n = session.plane.normal, l = Math.hypot(...n) || 1; return meshSection(meshes, session.plane, { origin: session.plane.origin || [0, 0, 0], ...planeAxes(session.plane), n: n.map(c => c / l) }).map(([p, q]) => `M${p.join(' ')}L${q.join(' ')}`).join(''); }, [meshes, session.plane]);
  const bodySegments = useMemo(() => [...pathSegments(silhouette, underlay), ...faceEdges], [silhouette, underlay, faceEdges]);
  const bodyCorners = useMemo(() => outlineCorners(bodySegments), [bodySegments]);
  const measurable = useMemo(() => [...bodySegments, ...lineSegments(otherLines)], [bodySegments, otherLines]), measurableCorners = useMemo(() => outlineCorners(measurable), [measurable]);
  const woken = useRef([]), wakeCache = useRef(new Map());      // SK-036: the model points woken by hovering, and what each edge segment wakes
  useEffect(() => { woken.current = []; wakeCache.current = new Map(); }, [bodySegments]);

  // ---- solving
  const numbers = useCallback(current => current.dims.map(text => evalDimension(text, parameters)), [parameters]);
  const evalCounts = useCallback(current => (current?.counts || []).map(text => evalCount(text, parameters)), [parameters]);   // %0 in a pattern: an entry of the sketch's counts list
  // quick (audit SK-052): a step of a drag. The server leaves out what matters only once the pointer is let go and the answer is merged into the last full one; the drag's end asks for a full answer (pointer up).
  const solve = useCallback(async (current, moving, quick = false) => {
    const values = numbers(current), angles = (current.angles || []).map(text => evalAngle(text, parameters));
    const unread = unreadValue(current, values, angles);      // audit SK-040: the dimension is named and selected, so it can be found and fixed
    if (unread) { setProblem(unread.message); if (unread.key) setSelection(new Set([unread.key])); return; }
    if (inflight.current) { queued.current = [current, moving, quick]; return; }
    inflight.current = true;
    const id = ++sequence.current;
    try {
      const result = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(current, parameters), dimensions: values, angles, counts: evalCounts(current), ...(moving ? { drag: moving } : {}), ...(quick && moving ? { quick: true } : {}), ...(paletteNow.current?.autoOptions ? { auto: paletteNow.current.autoOptions } : {}) }) });
      const kept = moving && !result.solved ? lastShape.current.keep(current) : null;
      if (kept && id === sequence.current && !queued.current) {      // SK-093: a drag to where the relations cannot hold leaves the last shape that met them
        setModel(present => lastShape.current.keep(present) || present);
        if (!quick) { setInferred('It cannot go there with the relations it has, so it stays at the last place that fits.'); queued.current = [kept, undefined]; }
      } else if (id === sequence.current && !queued.current) {   // a newer model is waiting for its turn: this answer is already out of date
        if (result.solved) lastShape.current.put(applySolved(current, result.points, result.radii, result.ellipses, result));
        setSolved(old => result.partial && old ? { ...old, ...result } : result);
        if (!outlineWas.current && !moving) outlineWas.current = outlineOf(result);
        setProblem(result.solved ? '' : `${CONFLICT} ${result.failed.slice(0, 3).map(text => readableStatement(current, text, writeItem, parameters)).join('; ')}`);      // in words, not MT statements with #n (audit SK-016)
        setModel(present => {
          const named = result.partial ? present : namedRegions(present, result);      // the names round a region are the editor's own: not a change of the sketch (SK-101)
          if (named !== present && opened.current === sketchKey(present)) opened.current = sketchKey(named);
          const solvedNow = applySolved(named, result.points, result.radii, result.ellipses, result);
          if (!moving && opened.current === sketchKey(named)) opened.current = sketchKey(solvedNow);      // the solver's last digits are not a change made by the person
          return solvedNow;
        });
        // an automatic Horizontal/Vertical rule (line tool) that only repeats what the dimensions already fix comes out again (item 21). Every such rule waits here until an answer that includes it comes back: quick clicks overtake the solver, and an answer overtaken by a newer
        // one is skipped above, so keeping only the last line's rule lost the others and left the sketch Over-defined.
        const autos = autoRule.current; autoRule.current = [];
        const extra = autos.filter(auto => result.redundant?.includes(auto.text));
        if (extra.length) {
          const drop = new Set(extra.map(auto => auto.text));
          const without = model => ({ ...model, items: model.items.filter(item => !(item.refs?.length === 1 && drop.has(`${item.t} ${item.refs[0]}`))) });
          setModel(present => without(present)); setInferred(`Left out the automatic ${extra.map(auto => `${auto.t} relation on ${auto.line}`).join(', ')}: already held by the other relations and dimensions.`);
          queued.current = queued.current || [without(applySolved(current, result.points, result.radii, result.ellipses, result)), undefined];
        }
        if (result.outside?.length) setInferred(`${result.outside.map(names => names.length > 3 ? `The shape with ${names[0]}` : names.join(', ')).join(' and ')} is outside the outline now, so it is no longer a hole.`);      // DM-049
        const repeated = (result.redundant || []).find(text => /^dim\s/.test(text) && !dismissedOffers.current.has(text));
        setRefOffer(old => repeated ? (old?.text === repeated ? old : { text: repeated }) : null);
        const reach = typedReach.current; typedReach.current = null;
        const got = reach && result.points?.[reach.name];
        if (got && Math.hypot(got[0] - reach.at[0], got[1] - reach.at[1]) > 1e-6) {     // a typed position the other rules would not let the point reach
          const mmOf = value => lengthNumber(value, shownRef.current), unit = displayUnit(shownRef.current);
          setProblem(`Point ${reach.name} stopped at ${mmOf(got[0])}, ${mmOf(got[1])} ${unit}, not the ${mmOf(reach.at[0])}, ${mmOf(reach.at[1])} typed: its dimensions or relations hold it there. Change those, or take one out.`);
        }
      }
    } catch (failure) { setProblem(failure.message); }
    inflight.current = false;
    if (queued.current) { const [next, nextMoving, nextQuick] = queued.current; queued.current = null; solve(next, nextMoving, nextQuick); }
  }, [numbers, parameters]);
  const lastShape = useRef(null); lastShape.current ||= lastGoodShape();
  const autoRule = useRef([]);       // the rules the line tool added by itself and the solver has not answered for yet: [{ t, line, text }], taken out again if redundant
  const typedReach = useRef(null);     // a position typed in the properties panel: { name, at }, checked when the solve comes back
  const typedHolds = useRef({});      // points given a typed position: held there in every later solve (heldTargets) until typed again or dragged
  const spacingNow = useRef({}); spacingNow.current = spacing;
  useEffect(() => {
    if (session.checkpoint) {
      history.current = session.checkpoint.history.slice();
      future.current = session.checkpoint.future.slice();
      typedHolds.current = { ...session.checkpoint.holds };
      if (session.checkpoint.spacing) setSpacing(session.checkpoint.spacing);
    }
    if (!checkpointRef) return;
    checkpointRef.current = () => ({ model: live.current.model, history: history.current, future: future.current, holds: typedHolds.current, opened: opened.current, spacing: spacingNow.current, outline: outlineWas.current });
    // Another tab, or the Code view, takes this editor off the screen: the session keeps the sketch as it is now, with its undo, and the editor that comes back starts from it. It came back as it was first opened, and Finish then wrote that. After Finish or Cancel the session is gone.
    return () => { if (checkpointRef.current) session.checkpoint = checkpointRef.current(); checkpointRef.current = null; };
  }, []);
  useEffect(() => { noteOpenWork(sourcePath, '2d', sketchKey(model) === opened.current ? '' : session.name || savedAs ? `The sketch ${session.name || savedAs}` : 'The new sketch'); }, [model, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  const draftNow = useSketchDraft(onDraft && checkpointRef ? () => onDraft(sketchKey(live.current.model) === opened.current ? null : checkpointRef.current?.()) : null, [model, savedAs]);
  const drawAsConstruction = useRef(false);      // SK-017: set each render, read by commit (made once)
  const afterCommit = useRef(null);      // a typed value's dimension: added to the model of the click that finishes the shape (finishTyped sets it; the click's own commit runs it)
  const commit = useCallback((made, typed = null) => {
    let next = made;
    if (afterCommit.current) { const adjust = afterCommit.current; afterCommit.current = null; try { next = adjust(made) || made; } catch { next = made; } }
    if (drawAsConstruction.current) next = asConstruction(live.current.model, next);      // SK-017: the tool panel's Construction switch is on
    next = withSizeNames(live.current.model, next, sizeParameters.current, sizesNamed.current);
    history.current.push(live.current.model); future.current = [];
    typedReach.current = typed?.reach || null;
    if (typed?.drag) Object.assign(typedHolds.current, typed.drag);
    setModel(next); setProblem(''); solve(next, heldTargets(next, typedHolds.current, typed?.drag) || undefined);
  }, [solve]);
  useEffect(() => {
    if (!start.items.some(isLink)) { solve(start); return; }
    let active = true;
    setBusy(true);
    Promise.all(start.items.map(item => isLink(item) ? linkedItems(item.text, referenceFor(listsOf({}, session), item.text), start.items) : [item]))
      .then(groups => {
        if (!active) return;
        const ready = { ...start, ...listsOf({}, session), items: groups.flat() };
        opened.current = sketchKey(ready);
        setModel(ready); solve(ready);
        const notes = groups.flatMap(group => group.notes || []);      // a linked edge that is gone, or may be another one now (audit SK-078)
        if (notes.length) setInferred(notes.join(' '));
      }).catch(error => { if (active) setProblem(error.message); }).finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps

  // ---- the view
  useEffect(() => {
    const element = host.current; if (!element) return undefined;
    const observer = new ResizeObserver(() => setSize({ w: element.clientWidth, h: element.clientHeight }));
    observer.observe(element); setSize({ w: element.clientWidth, h: element.clientHeight });
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (view || !size.w) return;
    const points = pointsOf(start);
    if (points.length || underlayBounds) setView(fitView(points.length ? points.map(p => [p.u, p.v]) : underlayBounds.map(row => [row[0], row[1]]), size, 100, true, clearOf()));
    else {     // nothing drawn yet: the origin in the middle of the part the panels leave clear (it sat at the Browser panel's edge)
      const edge = clearOf() || { left: 0, top: 0, right: 0, bottom: 0 }, w = size.w - edge.left - edge.right, h = size.h - edge.top - edge.bottom;
      setView({ scale: Math.min(size.w, size.h) / 0.3, ox: w > size.w * 0.4 ? edge.left + w / 2 : size.w / 2, oy: h > size.h * 0.4 ? edge.top + h / 2 : size.h / 2 });
    }
  }, [size, view, start, underlayBounds]);
  // What floats over the drawing right now (the Browser panel beside it, the Finish bar, the status chip, the view toolbar), for Fit and zooms: positioned elements that overlap the drawing and are not part of it. Read from the page when asked, since panels open, close and move.
  const clearOf = () => clearInsets(host.current);
  const v = view || { scale: 2000, ox: size.w / 2, oy: size.h / 2 };
  const toScreen = useCallback(([a, b]) => [v.ox + a * v.scale, v.oy - b * v.scale], [v]);
  const toWorld = useCallback((x, y) => [(x - v.ox) / v.scale, (v.oy - y) / v.scale], [v]);
  const grid = gridStep(v.scale, (Number(getValues()['sketch.gridSpacing']) || 0) / 1000);      // audit SK-086: a set spacing, or one that follows the zoom
  // Everything drawn, as spots on the plane: the points, and the solved outline of each edge (a circle reaches past its centre). and the values put somewhere (at): Fit framed only the shapes, so a value placed out beside them ended up under the Browser or the status line
  const spotsOf = current => { const endless = new Set(live.current.solved?.infinite || []); return [...pointsOf(current).map(p => [p.u, p.v]), ...Object.entries(live.current.solved?.samples || {}).filter(([name]) => !endless.has(name)).flatMap(([, run]) => run), ...placedLabelSpots(current)]; };
  const viewHistory = useRef([]);     // the views before this one, for Shift+F (previous view)
  const goTo = next => setView(old => { viewHistory.current = rememberView(viewHistory.current, old); return next; });
  const zoomToSelection = useCallback(() => {     // Z: fill the view with what is selected (a point alone: a close look at it); nothing selected: the whole sketch
    const model = live.current.model, keys = [...live.current.selection].flatMap(key => {   // an edge also brings its end points (a straight line has no samples)
      const item = key.startsWith('e:') ? edgesOf(model).find(row => row.name === key.slice(2)) : null;
      const ends = !item ? [] : item.t === 'spline' ? item.points : [item.a, item.b, item.c].filter(Boolean);
      return [key, ...ends.map(name => `p:${name}`)];
    });
    const spots = selectionSpots(keys, name => { const at = pointAt(live.current.model, name); return at ? [at.u, at.v] : undefined; }, live.current.solved?.samples);
    if (!spots.length) { fit(); return; }
    const lone = spots.length === 1, near = lone ? [[spots[0][0] - 0.005, spots[0][1] - 0.005], [spots[0][0] + 0.005, spots[0][1] + 0.005]] : spots;
    goTo(fitView(near, size, 100, false, clearOf()));
  }, [size]);   // eslint-disable-line react-hooks/exhaustive-deps
  const previousView = useCallback(() => { const old = viewHistory.current.pop(); if (old) setView(old); }, []);
  const fit = useCallback(() => {     // F, Home or F6: show the whole sketch (or the body under it when nothing is drawn yet)
    const spots = spotsOf(live.current.model);
    goTo(fitView(spots.length ? spots : (underlayBounds || []).map(row => [row[0], row[1]]), size, 100, true, clearOf()));
  }, [size, underlayBounds]);   // eslint-disable-line react-hooks/exhaustive-deps
  const refitAfterSolve = useRef(false);     // a typed dimension changed the size: if the drawing went off screen or shrank to a speck, fit it again
  useEffect(() => {
    if (!refitAfterSolve.current || !solved) return;
    const before = refitAfterSolve.current;
    refitAfterSolve.current = false;
    if (refitAfterDimension(before, spotsOf(live.current.model), view, size)) fit();
  }, [solved]);   // eslint-disable-line react-hooks/exhaustive-deps
  const gridLines = useMemo(() => {
    const rows = [], [uLow, vHigh] = toWorld(0, 0), [uHigh, vLow] = toWorld(size.w, size.h);
    for (let i = Math.ceil(uLow / grid); i <= uHigh / grid; i++) { const x = v.ox + i * grid * v.scale; rows.push(<line key={`u${i}`} x1={x} x2={x} y1={0} y2={size.h} className={i % 5 ? 'sk-grid' : 'sk-grid major'} />); }
    for (let i = Math.ceil(vLow / grid); i <= vHigh / grid; i++) { const y = v.oy - i * grid * v.scale; rows.push(<line key={`v${i}`} x1={0} x2={size.w} y1={y} y2={y} className={i % 5 ? 'sk-grid' : 'sk-grid major'} />); }
    return rows;
  }, [v, grid, size, toWorld]);

  // ---- finding what is under the pointer
  const allPoints = useMemo(() => [pointAt(model, ORIGIN), ...pointsOf(model), ...alongEquations(model, derivedPointsOf(model))], [model]);   // a fillet's ends and centre too (32c)
  const samples = solved?.samples || {};
  const edgeLine = useCallback(edge => {
    if (samples[edge.name]) return samples[edge.name];
    const at = name => { const p = pointAt(model, name); return p ? [p.u, p.v] : [0, 0]; };
    if (edge.t === 'spline') return edge.points.map(at);
    if (edge.t === 'ellipse') return ellipsePoints(model, edge);
    if (edge.t === 'circle') { const c = at(edge.c); return Array.from({ length: 49 }, (_, i) => [c[0] + edge.r * Math.cos(i / 48 * 2 * Math.PI), c[1] + edge.r * Math.sin(i / 48 * 2 * Math.PI)]); }
    return [at(edge.a), at(edge.b)];
  }, [samples, model]);
  const nearestPoint = useCallback((x, y, except) => nearestPointOf(allPoints, x, y, toScreen, SNAP_PX, except), [allPoints, toScreen]);
  // the pick radius for lines follows Preferences > Sketching (tight, normal or generous)
  // The line a mirror works about under the pointer: a drawn line or centre line, else the origin's own axis (H, V), which needs no line drawn
  useEffect(() => { if (tool !== 'mirror') setDynamicPick(false); }, [tool]);
  const mirrorLineAt = (x, y) => {
    const edge = nearestEdge(x, y);
    if (edge && ['line', 'axis'].includes(edge.t)) return edge;
    const [ox, oy] = toScreen([0, 0]);
    return Math.abs(y - oy) <= EDGE_PX ? { name: 'H', t: 'axis' } : Math.abs(x - ox) <= EDGE_PX ? { name: 'V', t: 'axis' } : null;
  };
  const nearestEdge = useCallback((x, y, within) => nearestEdgeOf(edgesOf(model), edgeLine, x, y, toScreen, within || { tight: 5, generous: 13 }[getValues()['sketch.pickRadius']] || EDGE_PX), [model, edgeLine, toScreen]);
  const edgePaths = useMemo(() => new Map(edgesOf(model).map(edge => [edge.name, pathOf(edgeLine(edge))])), [model, edgeLine]);     // each edge's outline, worked out once per model
  const outline3d = useCallback(() => orbitLines(edgesOf(model), edgeLine, edge => isConstruction(model, edge.name), allPoints.filter(Boolean).map(p => [p.name, p.u, p.v])), [model, edgeLine, allPoints]);
  // SK-019 (round 3): a press or click in the turned 3D view, met with the plane, runs the editor's own pointer handlers at that plane point
  const planeHandlers = useRef(null);
  const onPlanePointer = detail => {
    const h = planeHandlers.current, svg = host.current?.querySelector('svg.sk-canvas:not(.sk-loupe-svg)');
    if (!h || !svg || !orbitNow.current || !detail?.uv) return;
    ({ down: h.onDown, move: h.onMove, hover: h.onMove, up: h.onUp })[detail.phase]?.(planePointerEvent(detail, h.toScreen, host.current.getBoundingClientRect(), svg));
  };
  useSketchInView({ host, plane: session.plane, view: v, size, name: session.name, orbit, outline: outline3d, drawing: tool !== 'select', onPlanePointer, onTurned: () => setOrbit(true), onNormal: () => setOrbit(false) });   // SK-019
  const dragged = () => drag.current ? (drag.current.points || [drag.current.name]) : [];     // the points being dragged: never a snap target for themselves
  const overrideStart = () => {      // Override dimensions on drag (Preferences > Sketch editing): the driving distances on the dragged points are set aside while it lasts, and take the dragged value at the end
    if (!drag.current || drag.current.held || !getValues()['sketch.overrideDimsOnDrag']) return;
    const { model: loose, held } = suspendDims(live.current.model, dragged());
    drag.current.held = held;
    if (held.length) { live.current.model = loose; setModel(loose); }
  };
  const snapsOff = useRef(null);      // Quick Snaps (right-click): the snaps switched off; empty means all on. Kept in this browser, so the next sketch has the same ones
  // audit SK-072: the snaps are Preferences (sketch.snap.*); what this browser kept before becomes them once
  if (snapsOff.current === null) { let kept = []; try { kept = legacySketchPrefs(window.localStorage, getValues()); } catch { /* no storage */ } if (kept.length) setValues(kept.reduce((values, [id, value]) => withChange(values, id, value), getValues())); snapsOff.current = snapsOffFrom(getValues()); }
  useEffect(() => settingsChanged(() => { snapsOff.current = snapsOffFrom(getValues()); }), []);
  const saveSnaps = off => { const changes = snapChanges(getValues(), off); if (changes.length) setValues(changes.reduce((values, [id, value]) => withChange(values, id, value), getValues())); };
  const locate = useCallback(event => {
    const box = host.current.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    const moving = dragged();
    let hit = nearestPoint(x, y, moving);
    // The point a line or arc starts from is a target only when the pointer is really on it (4 px): at the first view a 5 mm step lies inside
    // the usual snap radius, and the click used to land back on the point it started from.
    if (hit && draft?.start?.name === hit.name && (tool === 'line' || tool === 'arc' || tool === 'spline')) {
      const [sx, sy] = toScreen([hit.u, hit.v]);
      if (Math.hypot(sx - x, sy - y) > START_SNAP_PX) hit = nearestPoint(x, y, [...moving, hit.name]);
    }
    // Closing an outline: the line tool's first point wins over the grid and the guides a little further out than other points, with
    // Snap to grid on or off (hand build items 11/12: a closing click a few pixels off snapped to the grid and left the profile open).
    const closing = (tool === 'line') && draft?.start?.name && draft?.first?.name && draft.first.name !== draft.start.name ? pointAt(model, draft.first.name) : null;
    if (!hit && closing) { const [sx, sy] = toScreen([closing.u, closing.v]); if (Math.hypot(sx - x, sy - y) < CLOSE_PX) hit = closing; }
    let world = toWorld(x, y), guides = [], midpoint = null, onBody = null, onEdges = null, crossing = null, direction = null, quadrantAt = null, angleAt = null, lengthAt = false;
    // the corners and edges of the body seen through the sketch plane snap like points of the sketch (item 37; Alt turns it off)
    if (!hit && !event.altKey && !snapsOff.current.has('body') && !NO_GUIDES.includes(tool) && tool !== 'select') onBody = underlaySnap(bodyCorners, bodySegments, x, y, toScreen, SNAP_PX, 6);
    // audit SK-036: hovering a model edge wakes its midpoint (or a round edge's centre), a corner wakes itself; woken points snap and line up
    if (!hit && !event.altKey && !snapsOff.current.has('body') && !NO_GUIDES.includes(tool) && tool !== 'select' && bodySegments.length) {
      const woke = wokenUnder(woken.current, x, y, toScreen, SNAP_PX);
      if (woke && (!onBody || onBody.kind !== 'corner')) onBody = { at: woke.at, kind: ['centre', 'midpoint'].includes(woke.kind) ? woke.kind : 'woken' };
      else if (onBody?.kind === 'corner') woken.current = wake(woken.current, { kind: 'corner', at: onBody.at });
      else if (onBody?.kind === 'edge') { const index = segmentUnder(bodySegments, x, y, toScreen, 6); if (index >= 0) { if (!wakeCache.current.has(index)) wakeCache.current.set(index, wakeOf(bodySegments, index)); woken.current = wake(woken.current, wakeCache.current.get(index)); } }
    }
    if (hit) world = [hit.u, hit.v];
    else if (onBody) world = onBody.at;
    else if (!event.altKey && !NO_GUIDES.includes(tool)) {     // alignment guides help drawing; a tool that picks what is there uses the pointer as it is (item 34)
      // Select with nothing held only picks: no midpoint mark and no "in line" guides while the pointer just moves over the drawing (they showed under Select on 21 Nov). Dragging a point or a line under Select still lines it up with the others.
      const picking = !alignsPointer(tool, Boolean(drag.current));
      // Alignment help (as in SolidWorks and Fusion): the midpoint of a line, and a dashed guide when the cursor lines up horizontally or vertically with a point
      // already drawn or with where this shape started. The cursor snaps onto the guide; Alt turns all of it off.
      for (const edge of snapsOff.current.has('midpoint') || picking ? [] : edgesOf(model)) {
        const middle = middleOf(model, edge);
        if (!middle) continue;
        const [mx, my] = toScreen(middle);
        if (Math.hypot(mx - x, my - y) < SNAP_PX) { midpoint = middle; world = middle; if (edge.t !== 'axis' && holdsPoint(tool, draft)) onEdges = [`mid:${edge.name}`]; break; }      // the new point is held at the middle (SK-088)
      }
      // The line tools also snap onto an edge, or onto the crossing of two, and relate the new point to it (the relation is added when the point is made): the pointer
      // is then "on line" or "intersection", as in SolidWorks. A point or a midpoint nearby wins over both.
      if (!midpoint && holdsPoint(tool, draft)) {     // the tools whose clicks make points the snap can hold on an edge (S-a: the rectangle's corners, the polygon, slot and ellipse centres too)
        const snap = edgeSnap(edgesOf(model), edgeLine, x, y, toScreen, SNAP_PX), edgeOn = !snapsOff.current.has('edge');
        if (snap && edgeOn) { onEdges = snap.edges.map(row => row.name); crossing = snap.crossing; const spot = snap.crossing || snap.edges[0].at; world = toWorld(spot[0], spot[1]); }
        // a circle or arc: its four quadrant points (left, right, top, bottom) win over the rim as the pointer comes near one
        const round = snap && !snap.crossing && edgesOf(model).find(row => row.name === snap.edges[0].name && (row.t === 'circle' || row.t === 'arc' || row.t === 'ellipse'));
        const shape = round && (round.t === 'circle' ? (c => c && { c: [c.u, c.v], r: round.r })(pointAt(model, round.c)) : (g => g && { c: g.c, r: g.r, start: g.start, sweep: round.cw ? -g.sweep : g.sweep })(arcGeometry(model, round)));
        const quadrant = round?.t === 'ellipse' ? (!snapsOff.current.has('quadrant') && (c => c && ellipseQuadrantSnap({ c: [c.u, c.v], rx: round.rx, ry: round.ry, turn: round.turn }, x, y, toScreen, SNAP_PX))(pointAt(model, round.c))) : shape && !snapsOff.current.has('quadrant') && quadrantSnap(shape, x, y, toScreen, SNAP_PX);
        if (quadrant) { world = quadrant.at; onEdges = [round.name]; quadrantAt = quadrant.at; }
      }
      // A line started at an end point or on an edge snaps square to a line there (perpendicular), or along the tangent of a circle or arc there, when the pointer comes
      // close to that direction; the rule is added with the line. An edge or a crossing under the pointer wins.
      if (!midpoint && !onEdges && !snapsOff.current.has('direction') && (tool === 'line' || tool === 'axis') && draft?.start) {
        const from = draft.start.name ? (p => p && [p.u, p.v])(pointAt(model, draft.start.name)) : draft.start.at;
        const touching = from ? touchingEdges(edgesOf(model), draft.start, name => (p => p && [p.u, p.v])(pointAt(model, name))) : [];
        let snap = touching.length ? directionSnap(from, [x, y], touching, toScreen) : null;
        if (!snap && from) {      // no square or tangent direction: run parallel to a line that is already there (not one that ends at the start)
          const others = edgesOf(model).filter(edge => (edge.t === 'line') && edge.a !== draft.start.name && edge.b !== draft.start.name).map(edge => ({ name: edge.name, a: (p => p && [p.u, p.v])(pointAt(model, edge.a)), b: (p => p && [p.u, p.v])(pointAt(model, edge.b)) })).filter(row => row.a && row.b);
          snap = parallelSnap(from, [x, y], others, toScreen);
        }
        if (snap) { direction = { kind: snap.kind, edge: snap.edge }; world = toWorld(snap.point[0], snap.point[1]); }
      }
      if (!midpoint && !onEdges && !direction) {
        const anchors = allPoints.filter(point => !moving.includes(point.name)).map(point => [point.u, point.v]);
        const start = draft?.start?.at || (draft?.start?.name && pointAt(model, draft.start.name) && [pointAt(model, draft.start.name).u, pointAt(model, draft.start.name).v]) || draft?.corner || draft?.center?.at || draft?.centre?.at;
        if (start) anchors.push(start);
        if (!snapsOff.current.has('body')) anchors.push(...woken.current.map(row => row.at));      // SK-036: dotted guides to the model's woken points
        let across = null, along = null;   // the nearest point sharing a column (same u), and one sharing a row (same v)
        for (const [u, v] of snapsOff.current.has('inference') || picking ? [] : anchors) {
          const [sx, sy] = toScreen([u, v]), dx = Math.abs(sx - x), dy = Math.abs(sy - y);
          if (dx < inferenceRadius && (!across || dx < across.d)) across = { d: dx, u, v };
          if (dy < inferenceRadius && (!along || dy < along.d)) along = { d: dy, u, v };
        }
        if (snapGrid) world = [Math.round(world[0] / grid) * grid, Math.round(world[1] / grid) * grid];
        world = [across ? across.u : world[0], along ? along.v : world[1]];
        guides = [across && { from: [across.u, across.v], to: world, axis: 'u' }, along && { from: [along.u, along.v], to: world, axis: 'v' }].filter(Boolean);
        // angle snap: a line being drawn that points within 2 degrees of a multiple of the snap angle is turned to it (not when a point, guide or edge already caught it)
        if (!guides.length && !snapsOff.current.has('angle') && (tool === 'line' || tool === 'axis') && draft?.start) {
          const from = draft.start.name ? (p => p && [p.u, p.v])(pointAt(model, draft.start.name)) : draft.start.at;
          const turned = angleSnap(from, toWorld(x, y), Number(getValues()['sketch.snapAngle']) || 0);      // judged on where the pointer is, not on the grid point it rounded to
          if (turned) { world = turned.at; angleAt = turned.angle; }
        }
        // length snap: Shift held, a line's length goes to a whole number of grid steps (the grid need not be shown); its direction stays where the pointer is
        if (event.shiftKey && !snapsOff.current.has('length') && (tool === 'line' || tool === 'axis') && draft?.start) {
          const from = draft.start.name ? (p => p && [p.u, p.v])(pointAt(model, draft.start.name)) : draft.start.at;
          const stepped = lengthSnap(from, angleAt != null ? world : toWorld(x, y), grid);
          if (stepped) { world = stepped.at; lengthAt = true; }
        }
        // the grid, or a row guide and a column guide from the same point, landed on a point that is already there: that is a click on it
        if (!guides.length && snapGrid || guides.length === 2) hit = allPoints.find(point => !moving.includes(point.name) && Math.abs(point.u - world[0]) < 1e-9 && Math.abs(point.v - world[1]) < 1e-9) || null;
      }
    }
    // Ctrl held (as in SolidWorks): this click makes no automatic relation. It still lands where the snap put it, but nothing is held there.
    const noAuto = Boolean(event.ctrlKey || event.metaKey) && tool !== 'select';
    if (noAuto) { onEdges = null; crossing = null; direction = null; quadrantAt = null; }
    return { x, y, world, point: hit, guides, midpoint, onBody, onEdges, crossing, quadrant: quadrantAt, angleSnap: angleAt, lengthSnap: lengthAt, direction, noAuto, shift: Boolean(event.shiftKey) };
  }, [nearestPoint, toWorld, toScreen, snapGrid, grid, allPoints, model, draft, tool, bodyCorners, bodySegments, inferenceRadius]);

  // ---- tools
  // the tool picked again (its ribbon button, a click that went above the drawing) keeps a shape half drawn: the arc's third click on the
  // ribbon dropped the arc with no word (hand build item 32)
  const toolNow = useRef(tool); toolNow.current = tool;
  const recentTools = useRef(pushRecent([], tool));      // audit SK-042/084: the drawing tools used lately, newest first (Recent commands, Enter repeats)
  const setTool = useCallback(name => { if (name === toolNow.current) return; recentTools.current = pushRecent(recentTools.current, name); setToolState(name); setDraft(null); setPrompt(null); }, []);
  const ensure = (current, at) => at.point ? [current, at.point.name] : addPoint(current, at.world[0], at.world[1]);
  const startValue = at => at.point ? { name: at.point.name, at: [at.point.u, at.point.v] } : { at: at.world, ...(at.onEdges ? { onEdges: at.onEdges } : {}) };
  // A point made on an edge, or on two, is held there by an "on" rule (the edge's line, or circle), as the point is made.
  const relateOn = (current, name, edges) => (edges || []).reduce((model, edge) => edge.startsWith('mid:') ? addMidpoint(model, name, edge.slice(4)) : addMidpoint(model, name, edge, 'online'), current);
  // A rectangle corner or centre: the point it snapped to, or a new point held on the edge it was snapped onto ([model, name], name undefined for a free spot: the rectangle makes it)
  const holdCorner = (current, name, world, onEdges) => {
    if (name || !onEdges?.length) return [current, name];
    const [made, fresh] = addPoint(current, world[0], world[1]);
    return [relateOn(made, fresh, onEdges), fresh];
  };
  const resolveStart = (current, value) => {     // a point that was put on an edge by the snap is held there by a rule (circle centre, arc and spline points; the line tool does the same itself)
    if (value.name) return [current, value.name];
    const [made, name] = addPoint(current, value.at[0], value.at[1]);
    return [value.onEdges ? relateOn(made, name, value.onEdges) : made, name];
  };
  // S2: while a line chain is being drawn, A (or moving the pointer back onto the last point) turns the line into an arc that leaves that point along the last edge; the same again turns it back
  const awayFromStart = useRef(false), awayFrom = useRef(''), lastEscape = useRef(0), zoomArea = useRef(false), lastWheel = useRef(0);
  const toggleTangentArc = useCallback(() => {
    const now = live.current.model, start = live.current.draft?.start;
    if (!start?.name) return;
    const pointOf = name => { const p = pointAt(now, name); return p ? [p.u, p.v] : null; };
    const previous = [...edgesOf(now)].reverse().find(edge => (edge.t === 'line' || edge.t === 'arc') && (edge.a === start.name || edge.b === start.name) && tangentAtEnd(edge, start.name, pointOf));
    awayFromStart.current = false;
    if (live.current.draft?.arcMode) { setDraft(old => old && ({ ...old, arcMode: false, tangent: null, tangentEdge: null })); return; }
    if (!previous) { setProblem('A tangent arc needs a line or arc that ends at this point. Draw a line first, then press A or move back onto its end.'); return; }
    setDraft(old => old && ({ ...old, arcMode: true, tangent: tangentAtEnd(previous, start.name, pointOf), tangentEdge: previous.name, startAt: pointOf(start.name) }));
  }, []);
  const finishSpline = useCallback((closing, base = draft) => {
    if (!base?.points) { setDraft(null); return; }
    // The second click of a double click lands where the first one did: a point twice in the same place would make a spline that cannot be built.
    const placeOf = value => value.name ? (pointAt(live.current.model, value.name) ? [pointAt(live.current.model, value.name).u, pointAt(live.current.model, value.name).v] : null) : value.at;
    const distinct = base.points.filter((value, index, all) => { const here = placeOf(value), before = index ? placeOf(all[index - 1]) : null; return !(here && before && Math.hypot(here[0] - before[0], here[1] - before[1]) < 1e-9); });
    if (distinct.length < 2) { setDraft(null); return; }
    let m = live.current.model; const names = [];
    for (const value of distinct) { const [next, name] = resolveStart(m, value); m = next; names.push(name); }
    if (closing) names.push(names[0]);
    if (String(variants.spline || '').startsWith('control')) {       // a control-point spline: the clicks are its poles (P3)
      commit(addStatements(m, [`bspline ${freshName(m, 'b')} degree ${variants.spline === 'control5' ? 5 : 3} ${names.join(' ')}`])); setDraft(null);
      return;
    }
    const [next] = addEdge(m, 'spline', { points: names });
    commit(next); setDraft(null);
  }, [draft, commit, variants]);

  // A kind tab (Radius/Diameter, Horizontal/Vertical/Aligned ...) changes the value and leaves the value box with the keys and its text selected: the
  // click took the focus and the new text left the caret at its end, so typing 8 after Diameter made "20 mm8". The new value is put in the box at
  // once (flushSync), so the selection is there before the next key, however fast it comes.
  const changeKind = update => { flushSync(update); const box = promptBox.current; if (box) { box.focus(); box.select(); } };
  // The pick made, the dimension follows the pointer until a click places its value (draft.placing); Esc takes the pick back.
  const startPlacing = target => { setProblem(''); setPrompt(null); setDraft({ placing: target }); };
  const askDimension = useCallback((target, position) => {
    const a = target.a && pointAt(live.current.model, target.a), b = target.b && pointAt(live.current.model, target.b);
    let kind = target.kind, measured = 0, diameter = target.diameter;
    if (!kind) kind = target.edge ? 'radius' : Math.abs(a.v - b.v) < 1e-9 ? 'dx' : Math.abs(a.u - b.u) < 1e-9 ? 'dy' : 'distance';
    if (kind === 'radius') {
      const edge = edgesOf(live.current.model).find(row => row.name === target.edge);
      if (edge.t === 'circle') measured = edge.r;
      else { const c = pointAt(live.current.model, edge.c), s = pointAt(live.current.model, edge.a); measured = Math.hypot(s.u - c.u, s.v - c.v); }
      // a full circle is measured across (a hole is called out by its diameter, and SolidWorks offers that first); an arc by its radius
      if (diameter === undefined && !target.kind && edge.t === 'circle') diameter = true;
      if (diameter) measured *= 2;
    } else measured = (kind === 'dx' ? Math.abs(b.u - a.u) : kind === 'dy' ? Math.abs(b.v - a.v) : Math.hypot(b.u - a.u, b.v - a.v)) * (target.doubled && target.toLine ? 2 : 1);
    if (kind === 'distance' && target.arcs) measured = conditionedDistance(live.current.model, target.a, target.b, target.arcs) ?? measured;      // to the side of a circle (SK-010)
    const text = shownLength(measured);
    setPrompt({ ...target, kind, ...(diameter ? { diameter: true } : {}), x: position.x, y: position.y, text, auto: text });      // auto: the measured text, re-measured when the kind changes
  }, []);

  const selectedEdges = () => [...selection].filter(key => key.startsWith('e:')).map(key => key.slice(2));
  const applyRule = useCallback((name, at) => {
    const selectedPoints = [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2));
    if (selectedPoints.length === 2) { commit(addRule(live.current.model, name, selectedPoints)); setSelection(new Set()); return true; }
    const edge = at && nearestEdge(at.x, at.y);
    if (edge && (edge.t === 'line' || edge.t === 'axis')) { commit(addRule(live.current.model, name, [edge.name])); return true; }
    return false;
  }, [selection, commit, nearestEdge]);
  // A constraint worked out by constraintClick or constraintFromSelection: a rule, two points merged, or a point held at a line's middle.
  const applyConstraint = (current, apply) => {
    if (apply.merge) commit(mergePoints(current, apply.merge[0], apply.merge[1]));
    else if (apply.midpoint) commit(addMidpoint(current, apply.midpoint[0], apply.midpoint[1]));
    else if (apply.online) commit(addMidpoint(current, apply.online[0], apply.online[1], 'online'));     // the point held on the line, circle or arc
    else commit(addRule(current, apply.t, apply.refs));
  };

  // A P3 click tool (sketchTools.CLICK_TOOLS): its clicks are collected, then turned into statements; a tool that needs values opens a box.
  const toolResult = (result, at) => {
    if (!result) return;
    if (result.error) { setProblem(result.error); return; }
    if (result.ask) {
      // beside the click, clear of the copies a pattern would make (their orbs at the values offered): the box sat over one of a bolt circle's holes
      const click = [at?.x ?? 120, at?.y ?? 120], spots = [click];
      try { if (result.orbs) for (const orb of result.orbs(Object.fromEntries(result.ask.map(field => [field.key, field.value])), result.skip || [])) { const [ox, oy] = toScreen(orb.at); spots.push([ox - 18, oy - 18], [ox + 18, oy + 18]); } } catch { /* no orbs */ }
      const avoid = spots.length > 1 ? { x0: Math.min(...spots.map(q => q[0])), y0: Math.min(...spots.map(q => q[1])), x1: Math.max(...spots.map(q => q[0])), y1: Math.max(...spots.map(q => q[1])) } : null;
      const [x, y] = promptSpot(click, size.w ? size : null, avoid, { w: 250, h: Math.max(190, 55 + 59 * result.ask.length) }, 10, covers);      // as tall as its rows (Edit pattern went below the window)
      setSkipped(result.skip || []); setAskValues(null); setAsk({ title: result.title, fields: result.ask, finish: result.finish, orbs: result.orbs, preview: result.orbs ? setAskValues : result.ghost ? answers => setOffsetGhost(result.ghost(answers)) : undefined, x, y }); return;      // SK-070: a tool's own preview (the chamfer's cut)
    }
    setProblem(''); commit(result);
  };
  useEffect(() => {      // Fillet picked with corners already selected (or two lines that meet): the radius box opens at once, for all of them
    if (tool !== 'fillet') { filletFirst.current = null; return; }
    const now = live.current.model, points = cornerPoints(now, [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2)));
    const lines = [...selection].filter(key => key.startsWith('e:')).map(key => key.slice(2)), corner = lines.length === 2 ? sharedCorner(edgesOf(now), lines[0], lines[1]) : null;
    const names = points.length ? points : corner && cornerEdges(now, corner) ? [corner] : [];
    if (names.length) setPrompt({ fillet: names, x: Math.max(20, size.w / 2 - 110), y: 90, text: lastValue(window.localStorage, FILLET_KEY, '5 mm') });
  }, [tool]);   // eslint-disable-line react-hooks/exhaustive-deps
  // SK-073 / SK-079: a click on the part. Convert edge brings what was clicked in, linked; after "Pick the new edge" it takes the lost edge's name.
  const lostName = useRef(null);
  // `measure`: the Dimension tool's click (DM-032): what came in is measured in the same click, and is construction: as a line of the outline it was an open end.
  const toMeasure = useRef(null), broughtToMeasure = useRef([]);
  const partClick = async (key, at, measure = false) => {
    const now = live.current.model, scale = live.current.view?.scale ?? v.scale;
    const asked = key === 'pick-new-edge' ? pickForLost(now, lostName.current, { ...at, raw: toWorld(at.x, at.y) }, scale)
      : pickOnPart({ meshes, plane: session.plane, source: modelSource, sketch: session.name, model: now, session, profile: !measure, faceBody, otherLines }, { ...at, raw: toWorld(at.x, at.y) }, toScreen, scale, { loop: at.noAuto });
    if (!asked) { setTool('select'); return; }
    if (asked.error && measure && draft) { clickNow(at); return; }      // nothing to measure there: the click places the value
    if (asked.error) { setProblem(asked.error); return; }
    setBusy(true); setProblem('');
    try {
      if (asked.neighbour) {      // an edge or corner of another part, seen from the assembly: an input of this part, which the sketch then reads
        if (key === 'pick-new-edge') throw new Error('Click an edge of this part. For one of another part, choose Convert edge.');
        const brought = await bringIn({ mesh: asked.neighbour, plane: session.plane, at: asked.near.at, reach: asked.near.reach });
        const link = newLink(now, session, brought.reference, brought.reads, !measure), made = await linkedItems(link.statement, brought.reference, now.items, null, brought.source);
        const put = withPicked(live.current.model, link.lists, made, brought.words);
        if (measure) { measureTo(put, at, made[0]?.linkedStatement); return; }
        if (!put.known) commit(put.model);
        setSelection(new Set(put.names.map(name => `${put.model.items.some(item => item.name === name && item.t === 'point') ? 'p' : 'e'}:${name}`)));
        setInferred(put.known ? put.text : `Brought in ${brought.words}. Dimension to it; Finish in the assembly makes it follow.`);
        return;
      }
      const lists = { ...listsOf(now, session), ...asked.lists }, items = await linkedItems(asked.statement, referenceFor(lists, asked.statement), now.items, asked.near);
      if (key === 'pick-new-edge') { commit(withNewEdge(live.current.model, asked.statement, items)); setInferred(`${lostName.current} is that edge now. The sizes and relations to it stay.`); setTool('select'); return; }
      const made = withPicked(live.current.model, asked.lists, items, asked.body);
      if (measure) { measureTo(made, at, items[0]?.linkedStatement); return; }
      if (!made.known) commit(made.model);
      setSelection(new Set(made.names.map(name => `${made.model.items.some(item => item.name === name && item.t === 'point') ? 'p' : 'e'}:${name}`))); setInferred(made.text);
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  const measureTo = (made, at, statement) => {
    toMeasure.current = { name: made.names[0], at };
    if (made.known) { measureNow(); return; }
    broughtToMeasure.current.push({ before: live.current.model, statement });
    commit(made.model); setInferred(made.text);
  };
  const measureNow = () => {
    const next = toMeasure.current;
    if (!next || !live.current.model.items.some(item => item.name === next.name)) return;
    toMeasure.current = null;
    clickNow(clickOn(live.current.model, next.name, next.at, toScreen));
  };
  useEffect(() => { if (toMeasure.current) measureNow(); }, [model]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {      // the size was not made after all: what came in for it goes out again
    if (draft || prompt || busy || !broughtToMeasure.current.length) return undefined;
    const wait = setTimeout(() => {
      const now = live.current.model, brought = broughtToMeasure.current, steps = toMeasure.current ? 0 : unusedSteps(now, brought, history.current);
      broughtToMeasure.current = [];
      if (!steps) return;
      const before = history.current[history.current.length - steps];
      history.current.splice(-steps); setModel(before); solve(before); setInferred('');
    }, 300);
    return () => clearTimeout(wait);
  }, [draft, prompt, busy, model]);   // eslint-disable-line react-hooks/exhaustive-deps
  // SK-074: Project as linked statements, one for each body drawn; false when a body has no name in the model (its outline is then copied, as before)
  // `kind`: silhouette (the outline alone) and spun (about the line `axis`) go the same way (SK-075)
  const projectLinked = (kind = 'project', axis = null) => {
    const now = live.current.model, solids = [...new Set((meshes || []).filter(mesh => !isNeighbour(mesh.id)).map(mesh => solidOfMesh(mesh, modelSource)))];
    if (!solids.length || solids.includes(null)) return false;
    const bodies = [...new Set(solids.map(solid => solidBefore(modelSource, solid, session.name)).filter(Boolean))];
    if (!bodies.length) { setProblem('Every body here is made from this sketch, so its edges cannot go into it.'); return true; }
    setBusy(true); setProblem('');
    (async () => {
      let next = now;
      for (const body of bodies) {
        const link = newLink(next, session, body, kind, palette.projectProfile, kind === 'silhouette' ? ['outer'] : axis ? [axis] : []);
        next = { ...next, ...link.lists, items: [...next.items, ...await linkedItems(link.statement, body, next.items)] };
      }
      const many = edgesOf(next).length - edgesOf(now).length;
      if (many > MOST_PROJECTED) { setProblem(`That would bring in ${many} edges, too many for a sketch to work with. Use Convert edge and click the ones you need.`); return; }
      if (live.current.model !== now) { setProblem('The sketch was changed while the edges were worked out. Choose the tool again.'); return; }
      commit(next); setInferred(`Brought in ${many} edges ${{ silhouette: 'of the outline', spun: 'swept spinning about the line' }[kind] || 'seen through the plane'}, linked to ${bodies.join(' and ')}: they follow the part when it changes. Turn Keep link off for a plain copy.`);
    })().catch(failure => setProblem(failure.message)).finally(() => setBusy(false));
    return true;
  };
  // SK-082: the spots of the part a click snapped to, until the point drawn there is in the sketch; it is then held to that edge or corner of the part,
  // linked. What was drawn stays as it is when the part gives no such edge there or the sketch would then say the same thing twice.
  const snapSpots = useRef([]), linkingSnap = useRef(false), [snapTurn, setSnapTurn] = useState(0);      // the next spot waits its turn when shapes are drawn quickly
  useEffect(() => {
    const found = palette.linkSnaps === false || linkingSnap.current || drag.current ? [] : snappedPoints(model, snapSpots.current);
    if (!found.length) return;
    const [{ spot, point }] = found;
    snapSpots.current = snapSpots.current.filter(row => row !== spot);
    const [x, y] = toScreen(spot.at), asked = pickOnPart({ meshes, plane: session.plane, source: modelSource, sketch: session.name, model, session, profile: false, faceBody }, { x, y, world: spot.at }, toScreen, v.scale);
    if (asked.error || asked.neighbour) return;
    linkingSnap.current = true;
    const later = () => { snapSpots.current = [...snapSpots.current, spot]; };      // the sketch was changed meanwhile: once more with what it is now
    (async () => {
      const items = await linkedItems(asked.statement, asked.reference, model.items, { at: spot.at, reach: spot.kind === 'edge' ? 3 / v.scale : 1e-6, take: 'edge' });
      const now = live.current.model;
      if (drag.current || listsOf(now, session).references.length !== listsOf(model, session).references.length || now.items.some(item => item.name === items[0]?.name)) { later(); return; }
      const made = withPicked(now, asked.lists, items, asked.body), held = heldToPart(made.model, point, made.names[0]);
      if (!held) return;
      const answer = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(held, parameters), dimensions: numbers(held), angles: (held.angles || []).map(text => evalAngle(text, parameters)), counts: evalCounts(held) }) });
      if (!answer.solved || (answer.redundant || []).length > (live.current.solved?.redundant || []).length) return;
      if (live.current.model !== now) { later(); return; }
      commit(held); setInferred(`${made.names[0]} of ${asked.body} holds that point: it follows the part when it changes. Turn Link snaps off to take the place only.`);
    })().catch(() => { /* the point keeps the place it was given */ }).finally(() => { linkingSnap.current = false; setSnapTurn(turn => turn + 1); });
  }, [model, snapTurn]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!linkingSnap.current) snapSpots.current = []; }, [tool]);
  const runClickTool = (key, at) => {
    if (CLICK_TOOLS[key].steps[0] === 'part') { partClick(key, at); return; }
    const def = CLICK_TOOLS[key], taken = draft?.picks || [], step = def.steps[taken.length];
    const wantsEdge = ['edge', 'line', 'round'].includes(step);
    let edge = wantsEdge || !at.point ? nearestEdge(at.x, at.y) : null;
    // a click on the origin's own axis picks it when no drawn line is there (Mirror, Symmetric: the line step)
    if (!edge && step === 'line') { const [ox, oy] = toScreen([0, 0]); const near = Math.abs(at.y - oy) <= EDGE_PX ? 'H' : Math.abs(at.x - ox) <= EDGE_PX ? 'V' : null; if (near) edge = { name: near }; }
    const pick = { world: at.world, point: wantsEdge ? null : at.point?.name || null, edge: edge?.name || null };
    const fits = pickFits(live.current.model, step, pick);
    if (fits.error) { setProblem(fits.error); return; }
    const picks = [...taken, pick];
    if (picks.length < def.steps.length) { setProblem(''); setDraft({ picks }); return; }
    setDraft(null);
    const made = def.make(live.current.model, picks, { sides: Number(variants.polygon || 6), selection, parameters, g2: variants.blend === 'g2', level: variants.blend, mode: variants.chamfer || 'equal', samples: live.current.solved?.samples || {} });
    if (key === 'chamfer' && made?.ask) {      // the last distances are offered again, and kept when it is applied
      const fields = made.ask.map(field => ({ ...field, value: lastValue(window.localStorage, CHAMFER_KEY + field.key, field.value) }));
      toolResult({ ...made, ask: fields, finish: (current, answers) => { fields.forEach(field => rememberValue(window.localStorage, CHAMFER_KEY + field.key, answers[field.key])); return made.finish(current, answers); } }, at);
    } else toolResult(made, at);
  };
  const modelEdgeFor = at => takesModelEdge({ tool, variant: variants.dimension || 'smart', draft, prompt, at }) && !nearestEdge(at.x, at.y) ? modelEdgeUnder(measurableCorners, measurable, at.x, at.y, toScreen) : null;
  const click = (...args) => { const spot = palette.linkSnaps !== false && tool !== 'select' && snapSpot(args[0]); if (spot) snapSpots.current = [...snapSpots.current.slice(-7), spot]; if (modelEdgeFor(args[0])) { partClick('convert-edge', args[0], true); return undefined; } return clickNow(...args); };
  const clickNow = (...args) => runClick({ live, tool, variants, runClickTool, commit, CONSTRAINT_TOOLS, draft, applyRule, nearestEdge, applyConstraint, setDraft, setProblem, palette, setSelection, session, meshes, setPrompt, FILLET_KEY, filletFirst, setInferred, dynamicPick, mirrorLineAt, dynSeen, setDynMirror, setDynamicPick, setTool, selectedEdges, shownLength, allPoints, v, shownAngle, startPlacing, askDimension, shownRef, curveOverPoint, prompt, resolveStart, ensure, startValue, relateOn, autoRule, holdCorner, toWorld, slotHalf, toScreen, finishSpline, offsetPick, pickKey, askPathLength: (...row) => askPathLength(...row) }, ...args);      // sketchClick.js (audit SK-046)
  // Offset with nothing selected waits for a click, as SolidWorks' Offset Entities does: a sketch shape gives its chain; on a face, the
  // face's outline (dashed, not yet in the sketch) is brought in first and offset (sketch pass 7: Offset only said "select first" and the
  // face's outline could not be selected at all)
  const chainOf = (m, name) => { const row = edgesOf(m).find(e => e.name === name); return row && (row.t === 'line' || row.t === 'arc') ? chainFrom(m, [name]) : [name]; };
  const offsetPick = at => {
    const current = live.current.model, edge = nearestEdge(at.x, at.y);
    if (edge) { const chain = chainOf(current, edge.name); setSelection(new Set(chain.map(name => `e:${name}`))); setTool('select'); p3Command('offset', chain, current); return; }
    const missed = () => setProblem("Click a line, arc or circle to offset, or the face's outline. Esc stops.");
    // linked to the face's solid when it is known: the outline is read from the solid first (a saved sketch shows no outline from the
    // mesh), then the click picks its chain; else the outline from the mesh
    if (faceBody) { setBusy(true); linkedFaceOutline(current).then(next => { if (!next || !offsetFrom(current, next, at)) missed(); }).catch(failure => setProblem(failure.message)).finally(() => setBusy(false)); return; }
    if (!faceEdges.length || !offsetFrom(current, addConverted(current, faceEdges), at)) missed();
  };
  const offsetFrom = (current, next, at) => {      // the outline just brought in: its chain nearest the click is offset; false when the click is not near it
    const before = new Set(edgesOf(current).map(e => e.name));
    const made = edgesOf(next).filter(e => !before.has(e.name));
    const distance = row => {      // how far the click is from a brought-in shape, in the plane's units
      const P = name => pointAt(next, name), [u, w] = at.world;
      if (row.t === 'line') { const a = P(row.a), b = P(row.b), dx = b.u - a.u, dy = b.v - a.v, t = Math.max(0, Math.min(1, ((u - a.u) * dx + (w - a.v) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(a.u + t * dx - u, a.v + t * dy - w); }
      const c = P(row.c), r = row.t === 'circle' ? row.r : Math.hypot(P(row.a).u - c.u, P(row.a).v - c.v); return Math.abs(Math.hypot(u - c.u, w - c.v) - r);
    };
    const nearest = made.reduce((best, row) => (!best || distance(row) < distance(best) ? row : best), null);
    if (!nearest || distance(nearest) * v.scale > 14) return false;
    commit(next); setInferred(faceBody ? `Brought the face's outline in, linked to ${faceBody}, to offset it.` : "Brought the face's outline in as construction, to offset it.");
    const chain = chainOf(next, nearest.name);
    setSelection(new Set(chain.map(name => `e:${name}`))); setTool('select'); p3Command('offset', chain, next);
    return true;
  };

  // ---- grabbing what is already drawn: under the select tool and every drawing tool (not while a shape is being drawn, nor under a tool that works on a click)
  const canGrab = (tool === 'select' || getValues()['sketch.dragToMove'] !== false) && ['select', 'point', 'line', 'axis', 'rect', 'rect-centre', 'circle', 'arc', 'spline'].includes(tool);
  const grabTarget = at => {
    if (at.point) return at.point.name === ORIGIN || at.point.fixed || copyHeld(model, at.point.name) || heldByCurve(model, at.point.name) ? null : { points: [at.point.name] };
    const edge = nearestEdge(at.x, at.y);
    if (!edge) return null;
    const names = (edge.t === 'circle' || edge.t === 'ellipse') ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : edge.t === 'spline' ? edge.points : [edge.a, edge.b];
    const movable = names.filter(name => name !== ORIGIN && pointAt(model, name) && !pointAt(model, name).fixed && !copyHeld(model, name) && !heldByCurve(model, name));
    return movable.length ? { points: movable, edge: edge.name } : null;
  };

  // A click that lands on a line or a circle's rim but within reach of a point (a short line's corner, a small circle's centre) means the
  // line or circle when it is nearer to it than to the point (items 28 and 34). `except`: a point already picked, which keeps its lines.
  // Every tool that picks shapes asks this (Select, Dimension, the rule tools, Mirror ...): Select gave a small hole's centre for a click on
  // its rim, so it could not be selected to mirror it (sketch pass 3).
  const curveOverPoint = (at, current, except) => {
    if (!at.point) return at;
    const near = nearestEdge(at.x, at.y), a = near && (near.t === 'line' || near.t === 'axis') && pointAt(current, near.a), b = a && pointAt(current, near.b);
    if (b && ![near.a, near.b].includes(except) && edgeBeatsPoint(toScreen([at.point.u, at.point.v]), toScreen([a.u, a.v]), toScreen([b.u, b.v]), [at.x, at.y])) return { ...at, point: null };
    const round = near && (near.t === 'circle' || near.t === 'arc') && pointAt(current, near.c);
    if (!round) return at;
    const rim = near.t === 'circle' ? near.r : (p => p ? Math.hypot(p.u - round.u, p.v - round.v) : 0)(pointAt(current, near.a));
    return roundBeatsPoint(toScreen([at.point.u, at.point.v]), toScreen([round.u, round.v]), rim * v.scale, [at.x, at.y]) ? { ...at, point: null } : at;
  };
  const wordsAt = at => (!at.point && !nearestEdge(at.x, at.y, 4) && textAt(live.current.model, samples, at.world, 4 / v.scale)) || null;      // a letter, unless a line runs right under the pointer
  const pickKey = at => {
    if (at.point && (tool !== 'select' || palette.selPoints !== false)) return `p:${at.point.name}`;
    if (tool === 'select' && palette.selCurves === false) return null;
    const words = tool === 'select' && wordsAt(at), edge = !words && nearestEdge(at.x, at.y);      // a letter takes its whole text
    return edge || words ? `e:${edge?.name || words}` : null;
  };

  // ---- pointer
  // Picking inside the magnifier: a press, move or release over the loupe (or the rest of a press that began there) is treated as at the sketch point the loupe
  // shows under the pointer, so the normal pick, select and drag code runs on it unchanged.
  const loupeControl = useRef(null);
  const viewed = raw => {
    const ctl = loupeControl.current;
    if (!raw || !loupe || !ctl?.view || !host.current) return raw;
    const inside = Boolean(raw.target?.closest?.('.sk-loupe'));
    if (!ctl.held || (!inside && !ctl.pressed)) return raw;      // only a loupe held with Ctrl takes clicks; a loose one follows the pointer and is never under it
    const lb = host.current.querySelector('.sk-loupe')?.getBoundingClientRect(), box = host.current.getBoundingClientRect();
    const at = lb && loupeToSketch(ctl.view, [raw.clientX - lb.left, raw.clientY - lb.top], { clamp: ctl.pressed });
    if (!at) return raw;
    if (raw.type === 'pointerdown' && inside) ctl.pressed = true;
    return { type: raw.type, clientX: box.left + at[0], clientY: box.top + at[1], button: raw.button, buttons: raw.buttons, detail: raw.detail, pointerId: raw.pointerId, isPrimary: raw.isPrimary, pointerType: raw.pointerType,
      altKey: raw.altKey, shiftKey: raw.shiftKey, ctrlKey: raw.ctrlKey, metaKey: raw.metaKey, currentTarget: raw.currentTarget, nativeEvent: raw.nativeEvent,
      target: host.current.querySelector('svg.sk-canvas:not(.sk-loupe-svg)'), preventDefault: () => raw.preventDefault?.(), stopPropagation: () => raw.stopPropagation?.() };
  };
  const onDown = (...args) => runOnDown({ viewed, typedIntoNothing, live, host, panMoved, setMenu, setHover, pan, v, zoomDrag, tool, curveOverPoint, locate, prompt, nearestEdge, selectedEdges, setProblem, setPrompt, setInferred, promptBox, submitPrompt, palette, overGeo, drag, zoomArea, marquee, variants, trimPath, pickKey, canGrab, draft, grabTarget, pending, rapid, click }, ...args);      // sketchPointer.js (audit SK-046)
  const onMove = (...args) => runOnMove({ viewed, host, noteHigh, setNoteHigh, inferred, setInferred, labelDrag, v, setModel, shownLength, setSpacing, zoomDrag, panMoved, setView, pan, locate, setCursor, lastPointer, tool, live, toScreen, awayFrom, awayFromStart, toggleTangentArc, marquee, setBox, trimPath, setTrimShow, pending, typedHolds, drag, overrideStart, solve, panel, canGrab, draft, grabTarget, grabStore, pickKey, setHover }, ...args);      // sketchPointer.js (audit SK-046)
  // The pointer as it last was over the drawing (null once it has left). When the drawing, the view, the tool or the shape being drawn
  // changes under a pointer that is not moving (a click that trims or places, Delete, Ctrl+Z, a wheel zoom, a key that picks another
  // tool), what follows the pointer is worked out again from where it is: the snap ring, guides, badge, hover and ghost otherwise stayed
  // on a point that had gone, or showed the last tool's snaps, until the mouse moved (seen on 21 Nov: the ring of a trimmed-away end).
  useEffect(() => {     // opened from the Browser tree, the double-clicked row kept the keyboard focus: take it, so every letter goes to the sketch's tools
    const holder = document.activeElement;
    if (host.current && (!holder || holder === document.body || holder.closest?.('.browser-panel, .browser-tree, [role="tree"], .history-strip, .browser-row'))) host.current.focus({ preventScroll: true });
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps -- once, when the sketch opens
  const lastPointer = useRef(null);
  useLayoutEffect(() => {
    const last = lastPointer.current;
    if (!last || !host.current || drag.current || pan.current || marquee.current || trimPath.current || labelDrag.current || zoomDrag.current) return;
    const at = locate(last);
    setCursor(at);
    grabStore.set(Boolean(canGrab && !draft && !pending.current && grabTarget(at)));
    setHover(last.isPrimary === false ? null : pickKey(at));
  }, [locate, v.scale, v.ox, v.oy, variants, palette.selPoints, palette.selCurves]);   // eslint-disable-line react-hooks/exhaustive-deps -- locate already changes with the model, the draft and the tool
  const onUp = (...args) => runOnUp({ viewed, loupeControl, labelDrag, history, future, zoomDrag, rapid, tool, live, click, locate, setDraft, marquee, setBox, pan, zoomArea, setInferred, toWorld, goTo, size, palette, allPoints, edgeLine, toScreen, setSelection, selection, trimPath, setTrimShow, setProblem, commit, paletteNow, pending, drag, solve, setModel, host, nearestPoint, setKeep, shownLength }, ...args);      // sketchPointer.js (audit SK-046)
  planeHandlers.current = { onDown, onMove, onUp, toScreen };      // SK-019 (round 3): what a plane pointer from the turned 3D view runs
  const onWheel = event => {
    if (loupe && event.altKey) { event.preventDefault?.(); setLoupeZ(z => loupeZoom(z, -Math.sign(event.deltaY))); return; }      // Alt + wheel: the magnifier's strength
    const box = host.current.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    const settings = getValues(), factor = wheelFactor(event, Number(settings['nav.wheelSpeed']) || 1, Boolean(settings['nav.reverseZoom']));
    if (Date.now() - lastWheel.current > 700) viewHistory.current = rememberView(viewHistory.current, live.current.view || v);      // a burst of wheel turns is one step back
    lastWheel.current = Date.now();
    setView(old => { const base = old || v, scale = Math.min(2e6, Math.max(50, base.scale * factor)); return { scale, ox: x - (x - base.ox) * scale / base.scale, oy: y - (y - base.oy) * scale / base.scale }; });
  };
  useEffect(() => {   // React's wheel listener is passive, and the page must not scroll under the sketch
    const element = host.current; if (!element) return undefined;
    const stop = event => event.preventDefault();
    element.addEventListener('wheel', stop, { passive: false });
    return () => element.removeEventListener('wheel', stop);
  }, []);

  // ---- commands: the ribbon and the keyboard
  // a point typed to a position is held there in later solves; after undo or redo moves it, that hold is stale (it would pull the point back)
  const dropMovedHolds = (from, to) => { for (const name of Object.keys(typedHolds.current)) { const a = pointAt(from, name), b = pointAt(to, name); if (!a || !b || a.u !== b.u || a.v !== b.v) delete typedHolds.current[name]; } };
  // rules and dimensions are selected by their index in the items (r:N): after undo or redo the indexes point at other items, so the selection goes
  const undoAsked = useRef(0);
  const undo = useCallback((repeat = false) => { const before = history.current.pop(); if (before) { future.current.push(live.current.model); dropMovedHolds(live.current.model, before); setModel(before); solve(before); setDraft(null); setSelection(new Set()); } else {      // one undo for the whole document: with nothing left to undo in the sketch (and nothing changed in it), Ctrl+Z leaves the sketch and undoes the feature before it
      const now = live.current.model;
      // a held key (auto-repeat) or something still to redo must not carry Ctrl+Z out of the sketch into the features before it
      // audit SK-043: the first Ctrl+Z at the start says so; only a second one soon after leaves the sketch
      const step = undoAtStart({ unchanged: !future.current.length && sketchKey(now) === opened.current, repeat: repeat === true, askedAt: undoAsked.current });
      if (step === 'leave') { undoAsked.current = 0; onCancel(); window.setTimeout(() => window.dispatchEvent(new Event('mt-undo-feature')), 60); }
      else if (step === 'ask') { undoAsked.current = Date.now(); setInferred(UNDO_ASK); }
      else setInferred('Nothing left to undo in this sketch.');
    } }, [solve, onCancel]);
  useEffect(() => { if (!keep) return undefined; const timer = setTimeout(() => setKeep(null), 7000); return () => clearTimeout(timer); }, [keep]);
  useEffect(() => { if (!draft && tool !== 'point') setTyped(null); }, [draft]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setTyped(null); }, [tool]);
  const redo = useCallback(() => { const after = future.current.pop(); if (after) { history.current.push(live.current.model); dropMovedHolds(live.current.model, after); setModel(after); solve(after); setSelection(new Set()); } }, [solve]);
  // Audit SK-016 (2026-12-08): when the relations cannot all be met, a small card offers the ways out (sketchRepair.js): undo the last change,
  // make the culprit dimension driven, or remove the culprit relation. The solver tries each first (without keeping it): only those that
  // solve are offered, and the pointer on one draws what the sketch would become.
  const [repair, setRepair] = useState(null), [repairPreview, setRepairPreview] = useState(null), repairSeq = useRef(0), repairDismissed = useRef('');
  useEffect(() => {
    const id = ++repairSeq.current, culprits = solved && !solved.solved ? solved.culprits?.length ? solved.culprits : (solved.offers || []).map(row => row.text) : [];
    setRepairPreview(null);
    if (!culprits.length || repairDismissed.current === culprits.join('|')) { setRepair(null); return; }
    const current = live.current.model, previous = history.current[history.current.length - 1] || null;
    const trial = async candidate => {
      const values = numbers(candidate), angles = (candidate.angles || []).map(text => evalAngle(text, parameters));
      if (values.some(value => !Number.isFinite(value)) || angles.some(value => !Number.isFinite(value))) return null;
      return api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(candidate, parameters), dimensions: values, angles, counts: evalCounts(candidate) }) });
    };
    tryRepairs(repairChoices(current, previous, culprits, { writeItem, parameters, offers: solved.offers || [] }), trial).then(found => { if (id === repairSeq.current) setRepair(found.length ? { culprits, choices: found } : null); });
  }, [solved]);   // eslint-disable-line react-hooks/exhaustive-deps
  const applyRepair = choice => {
    setRepair(null); setRepairPreview(null);
    if (choice.kind === 'undo') undo(); else { commit(choice.model); setSelection(new Set()); }
    setInferred(choice.kind === 'undo' ? 'Undid the change that made the relations conflict.' : `${choice.label.replace(/^Make driven: /, 'Made driven: ').replace(/^Remove /, 'Removed ')}. The rest can be met.`);
  };
  const canFinish = solved?.closed && solved?.solved && !problem;
  // What Finish (and Save, which writes the open sketch too) puts in the MT, or why it cannot yet
  const written = useCallback(auto => {
    const state = live.current;
    if (state.model.editing) return { problem: `Block ${state.model.editing.name} is open. Press Done first.` };      // SK-114
    if (!state.solved?.solved) return { problem: state.solved ? 'Fix the conflicting relations first.' : 'The sketch is still being solved.' };
    if ((session.name || savedNow.current) && opened.current === sketchKey(state.model) && !(auto && state.solved.suggest?.length)) return { unchanged: true, saved: () => {} };      // nothing to write
    const linkedOnly = state.model.items.length && state.model.items.every(item => item.linkedStatement);
    if (!state.solved.closed && !state.solved.path_ok && !linkedOnly) return { problem: state.solved.profile_message || 'The sketch has no closed profile yet.' };
    const drawn = pointsOf(state.model).map(point => [point.u, point.v]), spots = drawn.length ? drawn : [[0, 0]];   // the sketch's reach on its plane, for framing the view afterwards
    const bounds = [[Math.min(...spots.map(p => p[0])), Math.min(...spots.map(p => p[1]))], [Math.max(...spots.map(p => p[0])), Math.max(...spots.map(p => p[1]))]];
    const out = auto && state.solved.suggest?.length ? applySuggestions(state.model, state.solved.suggest) : state.model;     // Finish with AutoConstrain (P3)
    const { references: held, ...lists } = listsOf(out, session), { entities, references, ...others } = usedReferences(writeLinked(out.items), held, lists);
    const sized = withSizeNames(null, out, sizeParameters.current, sizesNamed.current), put = writeSizes({ entities, dims: sized.dims, angles: sized.angles || [], counts: sized.counts, words: sized.words }, new Set(sized.keepSizes || []));
    return { ...put, ...(put.sizes.length || session.sizes?.length ? { renamed: sized.renamed || {} } : { sizes: undefined }), bounds, references, others, saved: () => { outlineWas.current = outlineOf(live.current.solved) || outlineWas.current; opened.current = sketchKey(out); if (sketchKey(live.current.model) === opened.current) noteOpenWork(sourcePath, '2d', ''); draftNow.current?.(); } };
  }, [session]);
  const readersNow = useRef(null); readersNow.current = () => profileReaders(modelSource, session.name || savedAs);
  const outlineQuestion = () => finishQuestion(live.current.solved, outlineWas.current, readersNow.current());
  const finish = useCallback(async anyway => {
    if (live.current.model.editing) { blocksNow.current.done(); return; }      // an open block is finished first (SK-114)
    const out = written(paletteNow.current.autoFinish);
    if (out.problem) { setProblem(out.problem); return; }
    if (out.unchanged) { await onFinish(null); return; }
    const question = anyway === true ? null : outlineQuestion();      // said before it is written; the person decides
    if (question) { setOutlineAsk(question); return; }
    setOutlineAsk(null); setBusy(true); setProblem('');
    try { await onFinish(out.entities, out.dims, out.angles, out.bounds, out.references, out.counts, out.others, out.sizes && { sizes: out.sizes, renamed: out.renamed }); } catch (failure) { setProblem(failure.message); setBusy(false); }
  }, [onFinish, written]);
  useEffect(() => {     // Ctrl+S with the sketch open saves it too (as SolidWorks does): a reload had lost a sketch not yet finished (sketch pass 7)
    if (!saveRef) return undefined;
    saveRef.current = () => { const question = outlineQuestion(); if (!question?.open) return written(false); setProblem(`Not saved yet: ${question.lines[0]} Press Finish to go on with it.`); return { problem: question.lines[0] }; };      // Save asks nothing, so it does not write what Finish asks about
    return () => { saveRef.current = null; };
  }, [saveRef, written]);
  live.current = { ...live.current, model, solved, selection, draft, view };
  drawAsConstruction.current = Boolean(palette.drawConstruction) && CONSTRUCTION_TOOLS.includes(tool);
  // Cancelling throws the sketch away (a new one) or its changes (an edit): ask first, unless nothing was drawn or changed.
  const requestCancel = useCallback(() => {
    const now = live.current.model;
    if (now.editing) { blocksNow.current.cancel(); return; }      // Esc in an open block leaves the block, not the sketch (SK-114)
    if (sketchKey(now) === opened.current) onCancel(); else setConfirmCancel(true);
  }, [onCancel]);
  const selectionConstraint = name => {      // a constraint tool picked with its two items already selected: apply it straight away
    const points = [...selection].filter(key => key.startsWith('p:')).map(key => key.slice(2));
    const edges = selectedEdges().map(edgeName => edgesOf(live.current.model).find(edge => edge.name === edgeName)).filter(Boolean);
    if (points.length + edges.length !== [...selection].length) return false;
    const apply = constraintFromSelection(name, points, edges);
    if (!apply) return false;
    applyConstraint(live.current.model, apply); setSelection(new Set());
    return true;
  };
  // A relation worked out for what is selected: level or upright for lines (each one), else the same path the ribbon's relation tools take.
  // The length along lines, arcs, circles and splines, asked for in the value box (DM-018, DM-019): a spline as long as the solver's own curve.
  const askPathLength = (names, spot) => {
    const now = live.current.model, along = line => line.slice(1).reduce((sum, p, i) => sum + Math.hypot(p[0] - line[i][0], p[1] - line[i][1]), 0);
    const rows = names.map(edgeName => edgesOf(now).find(edge => edge.name === edgeName)).filter(Boolean), length = rows.reduce((sum, edge) => sum + (edge.t === 'spline' ? along(edgeLine(edge)) : pathLength(now, [edge.name])), 0);
    const middle = rows.length && edgeLine(rows[0]), [x, y] = spot || (middle?.length ? toScreen(middle[Math.floor(middle.length / 2)]) : [size.w / 2, size.h / 2]);
    if (length > 0) { setProblem(''); setPrompt({ pathOf: names, x, y, text: shownLength(length) }); }
  };
  const applyRelation = name => {
    const points = [...selection].filter(key => key.startsWith('p:')), lines = selectedEdges().map(edgeName => edgesOf(live.current.model).find(edge => edge.name === edgeName)).filter(Boolean);
    if ((name === 'horizontal' || name === 'vertical') && !points.length && lines.length && lines.every(edge => edge.t === 'line' || edge.t === 'axis')) {
      commit(lines.reduce((current, edge) => addRule(current, name, [edge.name]), live.current.model)); setSelection(new Set()); return true;
    }
    if (name === 'pathlength') { askPathLength(lines.map(edge => edge.name)); setSelection(new Set()); return true; }      // DM-018: the value box at once
    if (EXTRA_RELATIONS.some(row => row.name === name)) { commit(applyExtraRelation(live.current.model, name, points.map(key => key.slice(2)), lines)); setSelection(new Set()); return true; }      // audit SK-065: from the right-click menu
    return selectionConstraint(name);
  };
  // Right-click: what is under the pointer joins the selection (unless it is in it already), then the menu for it opens. A right-drag that panned is not a click.
  const onContext = (...args) => runOnContext({ wordsAt, blockMenu, panMoved, tool, draft, locate, setDraft, live, setSelection, setMenu, nearestEdge, selection, snapsOff, history, future, snapGrid, recentTools }, ...args);      // sketchPointer.js (audit SK-046)
  menuNow.current = menu;      // read by the key handler, which is set up once: Escape closes an open menu before it does anything else
  // audit SK-081: a double-click on an edge with Select takes the chain it is in (as Onshape and Fusion do), as right-click > Select chain does
  const selectChainAt = event => {
    const under = event.target === host.current ? document.elementFromPoint(event.clientX, event.clientY) : event.target; if (!under?.closest?.('svg.sk-canvas') || under.closest('[data-mark]')) return;      // the editor holds the pointer of a press, so the event names the editor
    const at = locate(event), words = wordsAt(at), edge = at.point ? null : nearestEdge(at.x, at.y);
    const open = words || (edge && equationOf(live.current.model, edge.name)?.name); if (open || !edge) { if (open) toolResult(editShape(live.current.model, open, parameters), at); return; }
    const chain = chainOf(edgesOf(live.current.model), edge.name, live.current.model.made?.parts);
    setSelection(new Set([...chain.edges.map(name => `e:${name}`), ...chain.points.map(name => `p:${name}`)]));
    setInferred(`Selected the chain: ${chain.edges.length} shape${chain.edges.length === 1 ? '' : 's'} joined end to end.`);
  };
  const fitNext = useRef(false);      // a block opened or closed: the whole of what is on the paper now, once it is drawn
  useEffect(() => { if (fitNext.current) { fitNext.current = false; fit(); } }, [model]);   // eslint-disable-line react-hooks/exhaustive-deps
  const breakLink = name => { const made = brokenLink(live.current.model, name); if (!made) return; commit(made.model); setInferred(made.block ? `Unlinked: it is block ${made.block} of this sketch now, and stays as it is when its source changes.` : `Broke the link: ${made.many === 1 ? 'the edge is a fixed line' : `its ${made.many} edges are fixed lines`} now and ${made.many === 1 ? 'stays' : 'stay'} where ${made.many === 1 ? 'it is' : 'they are'}.`); };
  const blocks = useBlocks({ live, model, commit, setAsk, setProblem, setInferred, setTool, setSelection, selection, size, session, modelSource, sourcePath, api, unlink: breakLink, fitSoon: () => { fitNext.current = true; },
    values: { length: text => evalDimension(text, parameters), angle: text => evalAngle(text, parameters), count: text => evalCount(text, parameters) } });
  blocksNow.current = blocks;
  const runMenu = (...args) => runMenuItem({ blocks, menuNow, setMenu, live, commit, setSelection, setPalette, setInferred, dimensionGeometry, toWorld, setProblem, host, setPrompt, setNoteBox, readings, applyRelation, chainOf, selectedEdges, selection, setTool, setDraft, slot, undo, redo, fit, setSnapGrid, snapGrid, snapsOff, saveSnaps, finish, requestCancel, pickNewEdge: name => { lostName.current = name; setProblem(''); setSelection(new Set()); setTool('pick-new-edge'); }, breakLink, editPattern: (name, at) => toolResult(editPattern(live.current.model, name, parameters), at), editShape: (name, at) => toolResult(editShape(live.current.model, name, parameters), at) }, ...args);      // sketchPointer.js (audit SK-046)
  useEffect(() => {      // the menu closes on any press outside it, on Escape, and when the window loses focus
    if (!menu) return undefined;
    const outside = event => { if (!event.target.closest?.('.sk-context-menu')) setMenu(null); };
    const escape = event => { if (event.key === 'Escape') { event.stopImmediatePropagation(); setMenu(null); } };
    const blur = () => setMenu(null);
    window.addEventListener('pointerdown', outside, true);
    window.addEventListener('keydown', escape, true);
    window.addEventListener('blur', blur);
    return () => {
      window.removeEventListener('pointerdown', outside, true);
      window.removeEventListener('keydown', escape, true);
      window.removeEventListener('blur', blur);
    };
  }, [menu]);
  const command = useCallback(name => {
    if (name === 'finish') finish();
    else if (name === 'cancel') requestCancel();
    else if (name === 'undo') undo();
    else if (name === 'fit') fit();
    else if (name === 'convert') {
      if (faceBody) {
        setProblem(''); setBusy(true);
        const current = live.current.model, before = edgesOf(current).length;
        linkedFaceOutline(current).then(next => {
          if (!next) { setProblem('The face has no edges on this sketch plane to bring in.'); return; }
          commit(next); setInferred(`Brought in the face's ${edgesOf(next).length - before} edges, linked to ${faceBody}: they follow the part when it changes (construction, dashed: Extrude leaves them out). Offset them or untick Construction to use them in the profile.`);
        }).catch(failure => setProblem(failure.message)).finally(() => setBusy(false));
        return;
      }
      if (!faceEdges.length) { setProblem('This plane has no face edges to bring in: start the sketch on a face of a solid.'); return; }
      setProblem('');
      const before = edgesOf(live.current.model).length, next = addConverted(live.current.model, faceEdges), made = edgesOf(next).length - before;
      commit(next); setInferred(FACE_EDGES_ADDED(made));
    }
    else if ((name === 'horizontal' || name === 'vertical') && (applyRule(name) || applyRelation(name))) { /* applied to the selection: two points, or each selected line (sketch pass 9) */ }
    else if (CONSTRAINT_TOOLS.includes(name) && selectionConstraint(name)) { /* applied to the selection */ }
    else if (name === 'mirror' || name === 'pattern') {
      if (!selectedEdges().length) { setProblem('Select the shapes first: choose Select, click a line or shift-click several, then use ' + (name === 'mirror' ? 'Mirror.' : 'Pattern.')); return; }
      setProblem('');
      if (name === 'mirror') setTool('mirror'); else { setSkipped([]); setPrompt({ pattern: true, linked: true, x: Math.max(20, size.w / 2 - 110), y: 130, text: '3, 20, 0' }); }
    }
    else if (p3Command(name)) { /* a P3 command */ }
    else if (name.includes(':') && (VARIANTS[name.split(':')[0]] || name.startsWith('polygon:'))) {   // a ribbon way: rect:centre, circle:tan3, polygon:edge ...
      const [tool, way] = name.split(':');
      setVariants(old => (tool === 'polygon' ? { ...old, polygonMode: way } : { ...old, [tool]: way })); setDraft(null); setProblem(''); setTool(tool);
    }
    else if (name === 'loupe') setLoupe(on => !on);      // audit SK-083: these two are keys of the key map now, so the SolidWorks keys can give them G and T
    else if (name === 'over-geometry') setOverGeo(on => !on);
    else if (name === 'draw-construction') { const on = !paletteNow.current.drawConstruction; setPalette({ drawConstruction: on }); setInferred(constructionNote(on)); }      // audit SK-031 (Shift+Q in the key map)
    else if (name === 'shortcut-bar') window.dispatchEvent(new CustomEvent('mt-shortcut-bar', { detail: { mode: 'sketch', x: lastPointer.current?.clientX, y: lastPointer.current?.clientY } }));   // the S bar (ShortcutBar.jsx, audit X-007)
    else if (TOOL_HINTS[name]) setTool(name);
  }, [finish, requestCancel, undo, fit, applyRule, setTool, selection, size, faceEdges, commit, variants, palette, meshes]);   // eslint-disable-line react-hooks/exhaustive-deps
  // ---- P3 commands: tools that take clicks, act on the selection, read the body under the sketch, files, or switch the palette
  const askDerived = async () => {      // SK-115: the sketches of this file, and the ones its parts give out
    const own = linkable(modelSource, 'derived', session.name);
    setSketchSources(own); setBodyReference(own[0] || ''); setReferenceTool('derived');
    try {
      const found = await api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: 'sketch.sources', params: session.name ? { sketch: session.name } : {}, source: modelSource, source_path: sourcePath }) });
      const given = found.sources.map(row => row.reference).filter(name => !session.name || !madeFrom(modelSource, name.split('.')[0], session.name)), all = [...new Set([...own, ...given])];
      setSketchSources(all); setBodyReference(old => old || all[0] || '');
      if (!all.length) setProblem(found.closed.length ? `${found.closed[0].part} has sketch ${found.closed[0].sketch}, but does not give it out. Open the part, right-click the sketch in the Browser and choose Use in other parts.` : 'There is no other sketch to follow yet.');
    } catch (failure) { setProblem(failure.message); }
  };
  const p3Command = (...args) => runP3Command({ blocks, askDerived, projectLinked, modelSource, live, selectedEdges, selection, toScreen, size, covers, setProblem, palette, commit, setInferred, session, SELECTION_TOOLS, setTool, setPalette, setAsk, toolResult, setSelection, parameters, shownLength, previewOffset, shownRef, displayUnits, setPanel, clipboard, v, underlay, silhouette, setBodyReference, solidOutputs, setReferenceTool, meshes, setImportKind, fileKind, fileInput, setOrbit, fit, orbitNow, dynMirror, setDynMirror, setDynamicPick, dynSeen, runFullDefine }, ...args);      // sketchP3Commands.js (audit SK-046)
  const readFile = event => {
    const file = event.target.files?.[0], kind = fileKind.current;
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const current = live.current.model, text = String(reader.result || '');
      if (kind === 'canvas') {
        const image = new Image();
        image.onload = () => {
          const width = 0.1, height = width * image.height / (image.width || 1);
          commit(addStatements(current, [canvasStatement(current, text, [-width / 2, -height / 2], [width, height])]));
          setInferred('Laid the picture under the sketch, 100 mm wide, to trace over. Edit Canvas moves, sizes and fades it.');
        };
        image.src = text;
        return;
      }
      const texts = aerofoilStatements(current, text, 0.1);
      if (!texts.length) { setProblem('No aerofoil coordinates could be drawn from the file.'); return; }
      commit(addStatements(current, texts)); setInferred(`Inserted ${texts.filter(row => !row.startsWith('point')).length} shapes from ${file.name}.`);
    };
    if (kind === 'canvas') reader.readAsDataURL(file); else reader.readAsText(file);
  };
  useEffect(() => {
    const onCommand = event => command(event.detail?.command);
    window.addEventListener('mt-sketch-command', onCommand);
    return () => window.removeEventListener('mt-sketch-command', onCommand);
  }, [command]);
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-sketch-state', { detail: { active: true, tool } })); }, [tool]);
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-sketch-state', { detail: { active: false } })), []);
  useEffect(() => {
    const key = sketchKeyHandler({ menuNow, setMenu, prompt, setPrompt, setProblem, confirmCancel: confirmCancel || Boolean(outlineAsk), setConfirmCancel: open => { setOutlineAsk(null); setConfirmCancel(open); }, orbitNow, setOrbit, live, promptBox, tool, typedIntoNothing, typed, setTyped, variants, draft, shownRef, cursorStore, finish, undo, redo, command, previousSelection, setSelection, setInferred, selection, zoomArea, marquee, setBox, lastEscape, finishSpline, setDraft, askDimension, promptClosed, recentTools, setTool, toggleTangentArc, previousView, fit, zoomToSelection, commit });   // sketchKeyHandler.js (audit SK-046)
    const lost = () => { live.current.space = false; };   // Space let go in another window (Alt+Tab) never reaches us
    window.addEventListener('keydown', key, true); window.addEventListener('keyup', key, true); window.addEventListener('blur', lost);
    return () => { window.removeEventListener('keydown', key, true); window.removeEventListener('keyup', key, true); window.removeEventListener('blur', lost); };
  }, [draft, tool, prompt, typed, selection, undo, redo, finishSpline, finish, fit, zoomToSelection, previousView, toggleTangentArc, commit, command, setTool, confirmCancel, outlineAsk]);

  // ---- dimension prompt
  useEffect(() => {      // a doubled dimension opened to edit shows the whole width it was typed as, and keeps holding half of what is typed
    const whole = prompt?.index !== undefined && !prompt.doubled ? wholeOfHalf(prompt.text) : null;
    const across = prompt?.index !== undefined && live.current.model.items.some(item => item.t === 'dim' && item.across && item.value === `#${prompt.index}`);
    if (whole || across) setPrompt(row => row && ({ ...row, ...(whole && !across ? { text: whole } : {}), doubled: true }));
  }, [prompt?.index]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!prompt) { promptClosed.current = Date.now(); return undefined; }
    // the pointer events that opened the box can still move focus to the page once they finish, so focus again on the next frames
    const focus = () => { if (promptBox.current && document.activeElement !== promptBox.current) promptBox.current.focus(); };
    const frames = [requestAnimationFrame(() => requestAnimationFrame(focus)), window.setTimeout(focus, 120)];
    focus();
    return () => { cancelAnimationFrame(frames[0]); window.clearTimeout(frames[1]); };
  }, [prompt?.index, prompt?.edge, prompt?.a, prompt?.b, prompt?.pattern, prompt?.angleOf?.edge, Boolean(prompt)]);   // eslint-disable-line react-hooks/exhaustive-deps
  const finishTyped = (...args) => runFinishTyped({ typed, tool, variants, draft, dimText, parameters, setProblem, cursorStore, toScreen, afterCommit, setDraft, live, setTyped, finishSpline, allPoints, click, resolveStart, holdCorner, palette, commit }, ...args);      // sketchFinishTyped.js (audit SK-046)
  // What a box on a dimension measures, as the fields of a dimension item (a driven one needs no value).
  const drivenFields = box => box.anglePts ? { kind: 'anglepts', a: box.anglePts.a, b: box.anglePts.vertex, c: box.anglePts.c }
    : box.angleOf ? { kind: 'angle', a: box.angleOf.from, b: box.angleOf.edge }
    : box.arcAngle ? { kind: 'arcangle', edge: box.arcAngle } : box.arcLength ? { kind: 'arclength', edge: box.arcLength } : box.pathOf ? { kind: 'pathlength', edges: box.pathOf } : box.ellipseAxis ? { kind: box.axis, edge: box.ellipseAxis }
    : box.gapOf ? { kind: 'gap', a: box.gapOf.point, b: box.gapOf.line, ...(box.at ? { at: box.at } : {}) } : box.betweenOf ? { kind: 'between', a: box.betweenOf.line, b: box.betweenOf.other, ...(box.at ? { at: box.at } : {}) }
    : box.edge ? { kind: box.diameter ? 'diameter' : 'radius', edge: box.edge, ...(box.at ? { at: box.at } : {}) } : { kind: box.kind, a: box.a, b: box.b, ...(box.at ? { at: box.at } : {}), ...(box.kind === 'distance' && box.arcs ? { arcs: box.arcs } : {}) };
  // The one value box (audit X-001): its name, Esc, Space for the kind, and the kind switch shown only for an oblique pair of points (SK-004).
  const cancelPrompt = () => { if (tool === 'dimension') setDraft(dimensionBack(prompt, null).draft); setPrompt(null); };
  const pairAt = name => (p => p && [p.u, p.v])(name && pointAt(live.current.model, name));
  const editPair = prompt && (prompt.index !== undefined || prompt.drivenEdit !== undefined) ? editedPair(live.current.model, prompt) : null;      // audit SK-027: an existing pair switches kind in its box
  const kindChoice = Boolean(prompt) && (prompt.index === undefined || Boolean(editPair)) && prompt.angleEdit === undefined && !prompt.edge && !prompt.toLine && !prompt.pattern && !prompt.fillet && !prompt.angleOf && !prompt.anglePts && !prompt.gapOf && !prompt.betweenOf && !prompt.arcLength && !prompt.pathOf && !prompt.arcAngle && !prompt.ellipseAxis && (editPair ? obliquePair(pairAt(editPair.a), pairAt(editPair.b)) : obliquePair(pairAt(prompt.a), pairAt(prompt.b)));
  // another kind: the value is measured again for it, unless something was typed over the measured value
  const kindPrompt = (row, kind) => {
    if (!row || row.kind === kind) return row;
    const pair = row.index !== undefined || row.drivenEdit !== undefined ? editedPair(live.current.model, row) || {} : row;      // an edited one: its own two points; a plain value is measured again (SK-027)
    const a = pairAt(pair.a), b = pairAt(pair.b), fresh = (row.auto !== undefined && row.text === row.auto) || (row.index !== undefined && plainLength(row.text)) || row.drivenEdit !== undefined, text = fresh && a && b ? shownLength(pairMeasure(a, b, kind)) : row.text;
    return { ...row, kind, text, ...(fresh ? { auto: text } : {}), ...(row.driven && a && b ? { measured: shownLength(pairMeasure(a, b, kind)) } : {}), ...(kind !== 'distance' && row.arcs ? { arcs: undefined } : {}) };      // only a straight distance goes to a circle's side (SK-010)
  };
  const promptKeys = event => {
    if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); if (prompt.pick) { setPrompt(row => ({ ...row, pick: null })); setProblem(''); } else cancelPrompt(); return; }
    const box = event.target, whole = box.selectionStart === 0 && box.selectionEnd === box.value.length;      // Space over the whole value switches the kind; in an expression it is a space
    if (event.key === ' ' && kindChoice && whole) { event.preventDefault(); event.stopPropagation(); changeKind(() => setPrompt(row => kindPrompt(row, nextPairKind(row.kind)))); }
  };
  // The box is placed by its real size, measured once when it opens (it does not jump about while typing changes its height).
  const promptForm = useRef(null), [promptSize, setPromptSize] = useState(null), promptKey = prompt ? `${prompt.x},${prompt.y}` : '';
  useLayoutEffect(() => {
    const form = promptForm.current;
    if (!form || !promptKey || promptSize?.key === promptKey) return;
    if (form.offsetWidth && form.offsetHeight) setPromptSize({ key: promptKey, w: form.offsetWidth, h: form.offsetHeight });
  });
  const promptName = useRef(null);      // the box's name field (SK-024): Tab goes between it and the value (SK-026)
  const dimPreview = useDimPreview({ prompt, modelRef: live, parameters, unit: boxUnit, samples: solved?.samples });      // audit SK-021: what Enter would move, ghosted
  useFixedSize({ prompt, modelRef: live, parameters, unit: boxUnit, setPrompt });      // DM-038
  const submitPrompt = (...args) => runSubmitPrompt({ prompt, live, parameters, setProblem, shownRef, commit, setPrompt, drivenFields, dimText, FILLET_KEY, setSelection, setInferred, refitAfterSolve, spotsOf, selectedEdges, skipped, setSkipped, paletteNow, woken }, ...args);      // sketchSubmitPrompt.js (audit SK-046)

  // ---- drawing
  const loose = new Set(solved?.loose_points || []), looseEdges = new Set(solved?.loose_edges || []);
  const conflict = useMemo(() => conflictNames([...(solved?.redundant || []), ...(solved?.failed || [])], new Set([...allPoints.map(point => point.name), ...edgesOf(model).map(edge => edge.name)])), [solved, allPoints, model]);   // geometry the solver's complaints are about
  // the first item a constraint tool was given, shown as selected until the second click
  const remembered = key => CONSTRAINT_TOOLS.includes(tool) && Boolean(draft) && (key === `p:${draft.point}` || key === `e:${draft.edge}`);
  const edgeClass = edge => {
    const ends = edge.t === 'spline' ? edge.points : (edge.t === 'circle' || edge.t === 'ellipse') ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : [edge.a, edge.b];
    const free = ends.some(name => loose.has(name)) || looseEdges.has(edge.name);
    return `sk-edge${edge.t === 'axis' ? ' axis' : ''}${isConstruction(model, edge.name) ? ' construction' : ''}${free ? ' free' : ''}${edge.lost ? ' lost' : ''}${selection.has(`e:${edge.name}`) || remembered(`e:${edge.name}`) ? ' selected' : ''}${conflict.has(edge.name) ? ' conflict' : ''}`;     // ' hover' is added by HoverPath
  };
  // What the solver draws that is not one of the model's edges (madeEdgesOf has the sides of shapes kept as one statement): text. Drawn, not picked.
  const ownEdges = new Set(edgesOf(model).map(edge => edge.name));
  const serverConstruction = new Set(solved?.construction || []);
  const derived = Object.entries(samples).filter(([name]) => !ownEdges.has(name));
  // What follows the pointer is worked out from the cursor the PointerLayers pass in (P3): these run when the pointer moves, the editor does not render.
  const previewOf = shown => {
    if (!shown) return null;
    const cursor = typedCursor(shown);      // SK-012: with values typed, the preview runs to the point they give, not to the pointer
    const c = cursor.world;
    if (clickToolOf(tool, variants) && draft?.picks?.length) return [...draft.picks.map(pick => pick.world), c];
    if ((tool === 'line' || tool === 'axis') && draft?.start) { const a = draft.start.name ? (p => [p.u, p.v])(pointAt(model, draft.start.name)) : draft.start.at; return [a, c]; }
    if (tool === 'rect' && draft?.corner && variants.rect === 'centre') { const [cu, cv] = draft.corner, du = Math.abs(c[0] - cu), dv = Math.abs(c[1] - cv); return [[cu - du, cv - dv], [cu + du, cv - dv], [cu + du, cv + dv], [cu - du, cv + dv], [cu - du, cv - dv]]; }
    if (tool === 'rect' && draft?.corner) { const a = draft.corner; return [a, [c[0], a[1]], c, [a[0], c[1]], a]; }
    if (tool === 'circle' && draft?.through) { const t = [...draft.through, c]; if (t.length === 3) { const shape = arcThrough(t[0], t[1], t[2]); if (shape) { const r = Math.hypot(t[0][0] - shape.center[0], t[0][1] - shape.center[1]); return Array.from({ length: 65 }, (_, i) => [shape.center[0] + r * Math.cos(i / 64 * 2 * Math.PI), shape.center[1] + r * Math.sin(i / 64 * 2 * Math.PI)]); } } return t.length > 1 ? t : null; }
    if (tool === 'polygon' && draft?.center) { const corners = polygonCorners(draft.center.at, sizePoint(c, toWorld(cursor.x, cursor.y), draft.center.at), Number(variants.polygon || 6)); return [...corners, corners[0]]; }
    if (tool === 'slot' && draft?.first && !draft.second) return [draft.first.at, c];
    if (tool === 'slot' && draft?.second) return slotOutline(draft.first.at, draft.second.at, Math.max(slotHalf(draft.first.at, draft.second.at, c), 1e-9));
    if (tool === 'ellipse' && draft?.center && !draft.major) return [draft.center.at, c];
    if (tool === 'ellipse' && draft?.major) { const shape = ellipseFrom(draft.center.at, draft.major, c); return shape ? ellipsePoints({ items: [{ t: 'point', name: '·', u: draft.center.at[0], v: draft.center.at[1] }] }, { c: '·', ...shape }) : [draft.center.at, draft.major]; }
    if (tool === 'line' && draft?.arcMode && draft.tangent) { const from = (p => p && [p.u, p.v])(pointAt(model, draft.start.name)), shape = from && tangentArcFrom(from, draft.tangent, c); return shape ? arcPoints(shape.centre, shape.radius, from, c, shape.cw) : from ? [from, c] : null; }
    if (tool === 'arc' && draft?.centre && !draft.start) return [draft.centre.at, c];
    if (tool === 'arc' && draft?.start) { const st = draft.start.at, [cu, cv] = draft.centre.at, r = Math.hypot(st[0] - cu, st[1] - cv), from = Math.atan2(st[1] - cv, st[0] - cu), to = Math.atan2(c[1] - cv, c[0] - cu), tau = 2 * Math.PI, sweep = ((to - from) % tau + tau) % tau; return Array.from({ length: 49 }, (_, i) => [cu + r * Math.cos(from + sweep * i / 48), cv + r * Math.sin(from + sweep * i / 48)]); }
    if (tool === 'circle' && draft?.center) { const a = draft.center.at, rim = sizePoint(c, toWorld(cursor.x, cursor.y), a), r = Math.hypot(rim[0] - a[0], rim[1] - a[1]); return Array.from({ length: 65 }, (_, i) => [a[0] + r * Math.cos(i / 64 * 2 * Math.PI), a[1] + r * Math.sin(i / 64 * 2 * Math.PI)]); }
    if (tool === 'arc' && draft?.a && !draft.b) return [draft.a.at, c];
    if (tool === 'arc' && draft?.b) {
      const shape = arcThrough(draft.a.at, draft.b.at, c);
      if (!shape) return [draft.a.at, draft.b.at];
      const [cu, cv] = shape.center, r = Math.hypot(draft.a.at[0] - cu, draft.a.at[1] - cv), from = Math.atan2(draft.a.at[1] - cv, draft.a.at[0] - cu), to = Math.atan2(draft.b.at[1] - cv, draft.b.at[0] - cu), tau = 2 * Math.PI;
      const sweep = shape.cw ? -(((from - to) % tau + tau) % tau) : ((to - from) % tau + tau) % tau;
      return Array.from({ length: 49 }, (_, i) => [cu + r * Math.cos(from + sweep * i / 48), cv + r * Math.sin(from + sweep * i / 48)]);
    }
    if (tool === 'spline' && draft?.points) return [...draft.points.map(row => row.at), c];
    return null;
  };

  // SK-012: the pointer as the preview sees it while values are typed: moved to the point the typed values give (the pointer still sets the direction).
  const typedCursor = cursor => {
    if (!typed || !cursor) return cursor;
    const values = typedValues(tool, variants, draft, typed.fields, text => evalDimension(dimText(text), parameters));
    if (tool === 'line' && draft?.start?.name && String(typed.fields[1] ?? '').trim()) values[1] = (row => row.angle == null ? NaN : row.angle * 180 / Math.PI)(readLineAngle(typed.fields[1], { relative: Boolean(palette.relativeAngle), previous: previousDirection(model, draft.start.name) }));      // SK-068: the preview turns the way the placed line will
    const world = typedTarget(tool, variants, draft, values, cursor.world, name => (p => p && [p.u, p.v])(pointAt(model, name)));
    if (!world) return cursor;
    const [x, y] = toScreen(world);
    return { ...cursor, world, x, y };
  };
  // Dimension tool: what a click would measure, shown before the click (dashed, with its value).
  const ghostOf = cursor => {
    if (tool !== 'dimension' || prompt || !cursor) return null;
    const dimensioned = target => model.items.some(item => item.t === 'dim' && (target.edge ? item.edge === target.edge : [item.a, item.b].sort().join() === [target.a, target.b].sort().join()));
    const measureOf = target => {
      if (dimensioned(target)) return null;
      const a = target.a && pointAt(model, target.a), b = target.b && pointAt(model, target.b);
      if (target.edge) { const edge = edgesOf(model).find(row => row.name === target.edge); if (!edge) return null; if (edge.t === 'circle') return { kind: 'radius', ...target, value: edge.r }; const c = pointAt(model, edge.c), q = pointAt(model, edge.a); return { kind: 'radius', ...target, value: Math.hypot(q.u - c.u, q.v - c.v) }; }
      if (!a || !b) return null;
      const kind = target.kind || (Math.abs(a.v - b.v) < 1e-9 ? 'dx' : Math.abs(a.u - b.u) < 1e-9 ? 'dy' : 'distance');
      if (kind === 'distance' && target.arcs) return { ...target, kind, value: conditionedDistance(model, target.a, target.b, target.arcs) };      // SK-010
      return { ...target, kind, value: (kind === 'dx' ? Math.abs(b.u - a.u) : kind === 'dy' ? Math.abs(b.v - a.v) : Math.hypot(b.u - a.u, b.v - a.v)) * (target.doubled && target.toLine ? 2 : 1) };
    };
    if (draft?.placeApart) { const { kind, a, b } = draft.placeApart, placed = placedTarget(model, draft.placeApart, cursor.world), found = kind === 'gap' ? pointLine(model, a, b) : lineGap(model, a, b); return placed && found ? { ...placed, value: found.distance } : null; }
    if (draft?.placing) { const placed = placedTarget(model, draft.placing, cursor.world), round = placed?.edge && edgesOf(model).find(row => row.name === placed.edge), shown = placed && measureOf(placed); return shown && { ...shown, ...(round?.t === 'circle' ? { kind: 'diameter', value: round.r * 2 } : {}), at: placed.at }; }
    if (draft?.place) { const a = pointAt(model, draft.a), b = pointAt(model, draft.b), alongArc = arcEndsDimension(model, draft.a, draft.b, cursor.world), arc = alongArc && arcGeometry(model, alongArc.arclength); if (arc) return { kind: 'arclength', edge: alongArc.arclength, value: arc.length }; const placed = a && b && placedTarget(model, { a: draft.a, b: draft.b, kind: placementKind([a.u, a.v], [b.u, b.v], cursor.world) }, cursor.world), shown = placed && measureOf(placed); return shown && { ...shown, at: placed.at }; }
    if (draft?.a && cursor.point) return cursor.point.name !== draft.a ? measureOf({ a: draft.a, b: cursor.point.name }) : null;
    if (draft?.a) {     // a point, then a horizontal or vertical line
      const edge = nearestEdge(cursor.x, cursor.y);
      if (!(edge?.t === 'line' || edge?.t === 'axis') || edge.a === draft.a || edge.b === draft.a) return null;
      const kind = pointToLineKind(pointAt(model, edge.a), pointAt(model, edge.b));
      return kind ? measureOf({ a: draft.a, b: edge.a, kind }) : null;
    }
    if (cursor.point) return null;
    const edge = nearestEdge(cursor.x, cursor.y);
    if (edge?.t === 'line' || edge?.t === 'axis') return measureOf({ a: edge.a, b: edge.b });
    if (edge?.t === 'arc' || edge?.t === 'circle') return measureOf({ edge: edge.name });
    return null;
  };
  // While a point is dragged: the length of the line it belongs to.
  const dragLengthOf = cursor => {
    if (!drag.current?.moved || !cursor) return null;
    const line = edgesOf(model).find(row => row.t === 'line' && (row.a === drag.current.name || row.b === drag.current.name)), p = line && pointAt(model, line.a), q = line && pointAt(model, line.b);
    return p && q ? lengthValue(Math.hypot(q.u - p.u, q.v - p.v), displayUnits) : null;
  };
  // Where a dimension's value and its guide go, before labels are moved apart (labelSpots).
  // What the driven (reference) dimensions read, from the solver: in the order they are written.
  const readings = (() => { const map = new Map(); let next = 0; for (const item of model.items) if (item.t === 'dim' && item.driven) map.set(item, (solved?.measured || [])[next++]); return map; })();
  const unitsFor = item => (item.note?.dec !== undefined ? { ...displayUnits, decimals: Number(item.note.dec) } : displayUnits);      // DM-089: its own decimals
  const readingLabel = item => {
    const row = readings.get(item);
    if (!row) return '…';
    return ANGLE_DIMS.includes(item.kind) ? angleShown(row.value * 180 / Math.PI, unitsFor(item)) : lengthValue(row.value, unitsFor(item));
  };
  const angleMark = item => dressed(item.driven ? `(${readingLabel(item)})` : angleLabel(model, item, parameters, unitsFor(item)), item.note);
  const drawn = d => <g>{(d.extensions || []).map((path, i) => <path key={`x${i}`} d={path} className="sk-dim-line" />)}<path d={d.line} className="sk-dim-line" />{d.arrows.map((path, i) => <path key={`a${i}`} d={path} className="sk-dim-arrow" />)}</g>;
  // the middle of the shape each point belongs to (the points joined to it by edges): a dimension that was not placed goes on the side away from it
  const shapeMiddle = useMemo(() => {
    const joined = new Map(), link = (p, q) => { if (!p || !q) return; (joined.get(p) || joined.set(p, new Set()).get(p)).add(q); (joined.get(q) || joined.set(q, new Set()).get(q)).add(p); };
    for (const edge of edgesOf(model)) { link(edge.a, edge.b); link(edge.a, edge.c); link(edge.b, edge.c); }
    const middleOf = new Map();
    for (const start of joined.keys()) {
      if (middleOf.has(start)) continue;
      const seen = new Set([start]), queue = [start];
      while (queue.length) for (const next of joined.get(queue.shift()) || []) if (!seen.has(next)) { seen.add(next); queue.push(next); }
      const spots = [...seen].map(name => pointAt(model, name)).filter(Boolean);
      const middle = spots.length ? [spots.reduce((s, p) => s + p.u, 0) / spots.length, spots.reduce((s, p) => s + p.v, 0) / spots.length] : null;
      for (const name of seen) middleOf.set(name, middle);
    }
    return middleOf;
  }, [model]);
  // dx: > 0 when the points are below the middle of their shape (the value then goes under); dy: < 0 when they are left of it; along a
  // slanted line (normal = true): 1 to keep the usual side, -1 to turn to the other, the one away from the middle
  const outsideSide = (item, [x1, y1], [x2, y2], normal = false) => {
    const middle = shapeMiddle.get(item.a) || shapeMiddle.get(item.b);
    if (!middle) return normal ? 1 : 0;
    const [cx, cy] = toScreen(middle), mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    if (normal) { const nx = -(y2 - y1), ny = x2 - x1; return (cx - mx) * nx + (cy - my) * ny > 1e-6 ? -1 : 1; }
    return item.kind === 'dx' ? my - cy : mx - cx;
  };
  const dimSize = { small: 11, normal: 12, large: 14, larger: 16 }[getValues()['sketch.dimTextSize']] || 12, dimScale = dimSize / 12;      // audit SK-028: Preferences > Size of dimension values
  const dimensionGeometry = item => {
    const bracketDimension = (a, b, a2, b2) => drawBracket(a, b, a2, b2, item.flip), gapDimension = (from, to) => drawGap(from, to, item.flip);      // audit SK-058: `... flip`
    const number = item.driven ? NaN : Number(String(item.value).slice(1));
    const whole = !item.driven && String(item.value).startsWith('#') && ['dx', 'dy', 'distance', 'gap', 'between', 'major', 'minor'].includes(item.kind) ? (item.across ? model.dims[number] : wholeOfHalf(model.dims[number])) : null;     // a doubled width across a centre line
    const label = dressed(whole ? `${['major', 'minor'].includes(item.kind) ? '' : 'Ø'}${dimensionLabel(whole, parameters, unitsFor(item))}` : signedLabel(({ R: 'radius', 'Ø': 'diameter' })[radialSign(model, item)] || item.kind, item.driven ? `(${readingLabel(item)})` : String(item.value).startsWith('#') ? dimensionLabel(model.dims[number], parameters, unitsFor(item)) : lengthValue(Number(item.value), unitsFor(item))), item.note);
    let anchor, guide = null, project = null, start = 0;
    if (item.kind === 'major' || item.kind === 'minor') {      // the value sits beyond the end of that half-axis of the ellipse
      const edge = edgesOf(model).find(row => row.name === item.edge && row.t === 'ellipse'), c = edge && pointAt(model, edge.c); if (!c) return null;
      const turn = ((edge.turn || 0) + (item.kind === 'minor' ? 90 : 0)) * Math.PI / 180, len = item.kind === 'minor' ? edge.ry : edge.rx;
      const [x1, y1] = toScreen([c.u, c.v]), [x2, y2] = toScreen([c.u + len * Math.cos(turn), c.v + len * Math.sin(turn)]);
      const d = Math.hypot(x2 - x1, y2 - y1) || 1, reach = label.length * 3.3 + 16;
      anchor = [x2 + (x2 - x1) / d * reach, y2 + (y2 - y1) / d * reach]; guide = drawn(radialDimension([x1, y1], [x2, y2], false));
    } else if (item.kind === 'radius' || item.kind === 'diameter') {
      const edge = edgesOf(model).find(row => row.name === item.edge); if (!edge) return null;
      const c = pointAt(model, edge.c), end = edge.t === 'circle' ? c : pointAt(model, edge.a);
      if (!c || !end) return null;      // a circle round a fillet's centre (f2.c) has no place until the first solve has found the fillet
      const rim = edge.t === 'circle' ? [c.u + edge.r * Math.SQRT1_2, c.v + edge.r * Math.SQRT1_2] : [end.u, end.v];
      const [x1, y1] = toScreen([c.u, c.v]), [x2, y2] = toScreen(rim);
      // the value sits outside the rim, on the line out from the centre, so the centre point stays clear to click (hand build item 4)
      const d = Math.hypot(x2 - x1, y2 - y1) || 1, reach = label.length * 3.3 + 16, x3 = x2 + (x2 - x1) / d * reach, y3 = y2 + (y2 - y1) / d * reach;
      anchor = [x3, y3]; guide = drawn(radialDimension([x1, y1], [x2, y2], item.kind === 'diameter'));
      if (item.at && Math.hypot(item.at[0], item.at[1]) > 1e-12) {      // placed (at): the value where it was put, the arrow on the rim towards it
        const radius = Math.hypot(rim[0] - c.u, rim[1] - c.v), lift = Math.hypot(item.at[0], item.at[1]), towards = [c.u + item.at[0] / lift * radius, c.v + item.at[1] / lift * radius];
        const [rx, ry] = toScreen(towards), [ax, ay] = toScreen([c.u + item.at[0], c.v + item.at[1]]);
        anchor = [ax, ay]; guide = <g>{drawn(radialDimension([x1, y1], [rx, ry], item.kind === 'diameter'))}<line x1={rx} y1={ry} x2={ax} y2={ay} className="sk-dim-line" /></g>;
      }
    } else if (ANGLE_DIMS.includes(item.kind) || item.kind === 'pathlength') {      // pathlength (SK-057): a mark too
      return null;     // drawn as a mark beside the shape it measures (ruleGlyphs)
    } else if (item.kind === 'gap' || item.kind === 'between') {      // a point or a line's middle to a sloping line: the guide runs square to the line
      const found = item.kind === 'gap' ? pointLine(model, item.a, item.b) : lineGap(model, item.a, item.b), p = item.kind === 'gap' && pointAt(model, item.a);
      if (!found) return null;
      let [x1, y1] = toScreen(item.kind === 'gap' ? gapStart(model, item.a, item.b, item.arcs) : found.mid); const [fx, fy] = toScreen(found.foot);
      // doubled: from the shape's end across the centre line to its mirror place (whichever end lies on the centre line is the middle)
      const axisLine = whole && edgesOf(model).find(row => isCentreLine(model, row) && [item.a, item.b].includes(row.name)), ends = axisLine && [pointAt(model, axisLine.a), pointAt(model, axisLine.b)];
      const offAxis = ([x, y]) => { if (!ends?.[0] || !ends[1]) return 0; const [ax, ay] = toScreen([ends[0].u, ends[0].v]), [bx, by] = toScreen([ends[1].u, ends[1].v]); return Math.abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / (Math.hypot(bx - ax, by - ay) || 1); };
      const [sx, sy, mx, my] = whole && offAxis([x1, y1]) < offAxis([fx, fy]) ? [fx, fy, x1, y1] : [x1, y1, fx, fy];
      const [x2, y2] = whole ? [2 * mx - sx, 2 * my - sy] : [fx, fy];
      if (whole) { x1 = sx; y1 = sy; }
      const along = Math.hypot(x2 - x1, y2 - y1), beside = along < 2 ? label.length * 3.3 + 14 : 0;
      const base = item.at && dimBase(model, item);
      if (base && along >= 2) {      // placed (at): the value where it was put, the dimension line slid along the measured line to it (extension lines back)
        const [ax, ay] = toScreen([base[0] + item.at[0], base[1] + item.at[1]]), nx = -(y2 - y1) / along, ny = (x2 - x1) / along;
        const off = (ax - (x1 + x2) / 2) * nx + (ay - (y1 + y2) / 2) * ny, ox = nx * off, oy = ny * off;
        guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1 + ox, y1 + oy], [x2 + ox, y2 + oy]));
        anchor = [ax, ay];
      } else {
        anchor = whole ? [(mx + x2) / 2, (my + y2) / 2] : [(x1 + x2) / 2 + beside, (y1 + y2) / 2];      // doubled: on the mirror half, off the centre line
        guide = drawn(gapDimension([x1, y1], [x2, y2]));
      }
    } else if (item.kind === 'arclength') {      // the value sits outside the middle of the arc
      const arc = arcGeometry(model, item.edge); if (!arc) return null;
      const [x1, y1] = toScreen(arc.c), [x2, y2] = toScreen(arc.mid), d = Math.hypot(x2 - x1, y2 - y1) || 1, reach = label.length * 3.3 + 14;
      anchor = [x2 + (x2 - x1) / d * reach, y2 + (y2 - y1) / d * reach];
      guide = <line x1={x2} y1={y2} x2={x2 + (x2 - x1) / d * 6} y2={y2 + (y2 - y1) / d * 6} className="sk-dim-line" />;
    } else {
      // doubled: from the shape's point across the centre line to its mirror place; the point on the centre line is the middle (a and b may
      // be either way round: the dimension is written so its value is positive)
      const onAxis = name => edgesOf(model).some(edge => isCentreLine(model, edge) && (edge.a === name || edge.b === name));
      const [shapeEnd, middle] = whole && onAxis(item.a) && !onAxis(item.b) ? [item.b, item.a] : [item.a, item.b];
      const p = pointAt(model, shapeEnd), held = pointAt(model, middle); if (!p || !held) return null;
      const q = whole && item.kind === 'dx' ? { u: 2 * held.u - p.u, v: p.v } : whole && item.kind === 'dy' ? { u: p.u, v: 2 * held.v - p.v } : held;      // the mirror place keeps the point's own place along the centre line
      const rims = !whole && item.kind === 'distance' && conditionedEnds(model, item.a, item.b, item.arcs);      // to the side of a circle (SK-010): drawn rim to rim; `at` stays from the centres
      const [x1, y1] = toScreen(rims ? rims[0] : [p.u, p.v]), [x2, y2] = toScreen(rims ? rims[1] : [q.u, q.v]);
      // A zero-length horizontal or vertical distance has no line to sit on: its value goes beside the points instead of on them.
      const beside = label.length * 3.3 + 14;
      if (item.at && item.ordinate && (item.kind === 'dx' || item.kind === 'dy')) {     // an ordinate: a leader from the measured point (the second) to its value
        const [ax, ay] = toScreen([(p.u + q.u) / 2 + item.at[0], (p.v + q.v) / 2 + item.at[1]]), reach = label.length * 3.3 + 8;
        guide = item.kind === 'dx' ? <line x1={x2} y1={y2} x2={x2} y2={ay + (ay > y2 ? -9 : 9)} className="sk-dim-line" /> : <line x1={x2} y1={y2} x2={ax + (ax > x2 ? -reach : reach)} y2={y2} className="sk-dim-line" />;
        anchor = item.kind === 'dx' ? [x2, ay] : [ax, y2];
      }
      else if (item.at && ['dx', 'dy', 'distance'].includes(item.kind)) {
        const [ax, ay] = toScreen([(p.u + held.u) / 2 + item.at[0], (p.v + held.v) / 2 + item.at[1]]);      // `at` is from the middle of what it holds (the two points written), also when drawn doubled
        if (item.kind === 'dx') guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1, ay], [x2, ay]));
        else if (item.kind === 'dy') guide = drawn(bracketDimension([x1, y1], [x2, y2], [ax, y1], [ax, y2]));
        else { const nx = -(y2 - y1), ny = x2 - x1, l = Math.hypot(nx, ny) || 1, off = ((ax - (x1 + x2) / 2) * nx + (ay - (y1 + y2) / 2) * ny) / l, ox = nx / l * off, oy = ny / l * off; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1 + ox, y1 + oy], [x2 + ox, y2 + oy])); }
        anchor = [ax, ay];
      }
      // not placed: on the side away from the middle of its own shape (the points joined to these by edges), so it does not land inside the part
      else if (item.kind === 'dx' && outsideSide(item, [x1, y1], [x2, y2]) > 0) { const gap = spacing[item.value] ?? 22; project = (mx, my) => my; start = gap; const y = Math.max(y1, y2) + gap; anchor = [(x1 + x2) / 2 + (Math.abs(x2 - x1) < 2 ? beside : 0), y]; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1, y], [x2, y])); }
      else if (item.kind === 'dy' && outsideSide(item, [x1, y1], [x2, y2]) < 0) { const gap = spacing[item.value] ?? 26; project = (mx, my) => -mx; start = gap; const x = Math.min(x1, x2) - gap; anchor = [x, (y1 + y2) / 2 - (Math.abs(y2 - y1) < 2 ? 14 : 0)]; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x, y1], [x, y2])); }
      else if (item.kind === 'dx') { const gap = spacing[item.value] ?? 22; project = (mx, my) => -my; start = gap; const y = Math.min(y1, y2) - gap; anchor = [(x1 + x2) / 2 + (Math.abs(x2 - x1) < 2 ? beside : 0), y]; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1, y], [x2, y])); }
      else if (item.kind === 'dy') { const gap = spacing[item.value] ?? 26; project = (mx, my) => mx; start = gap; const x = Math.max(x1, x2) + gap; anchor = [x, (y1 + y2) / 2 - (Math.abs(y2 - y1) < 2 ? 14 : 0)]; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x, y1], [x, y2])); }
      else { const side = outsideSide(item, [x1, y1], [x2, y2], true), nx = -(y2 - y1) * side, ny = (x2 - x1) * side, l = Math.hypot(nx, ny) || 1, gap = spacing[item.value] ?? 18, ox = nx / l * gap, oy = ny / l * gap; project = (mx, my) => (mx * nx + my * ny) / l; start = gap; anchor = [(x1 + x2) / 2 + ox, (y1 + y2) / 2 + oy]; guide = drawn(bracketDimension([x1, y1], [x2, y2], [x1 + ox, y1 + oy], [x2 + ox, y2 + oy])); }
    }
    return { number, label, anchor, guide, project, start, width: label.length * 6.6 * dimScale + 12, placed: Boolean(item.at) };
  };
  // A press on a value or a rule mark that has a sketch point within reach is a press on the point (the point wins), and goes on to the
  // drawing; true when the mark should take it. Shift, Ctrl or Cmd adds the mark to the selection.
  useEffect(() => {   // Slice cuts the 3D view at the sketch plane too (the body in front of the plane is taken away), until it is switched off
    if (!palette.slice) return undefined;
    const n = session.plane.normal, o = session.plane.origin || [0, 0, 0];
    window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'section:plane', origin: o, normal: n } }));
    return () => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'section:clear' } }));
  }, [palette.slice, session.plane]);
  useEffect(() => {      // the chip's list closes on a click elsewhere or Esc
    if (!chipList) return undefined;
    const away = event => { if (!event.target.closest?.('.sk-chip-list, .sk-glyph.chip')) setChipList(null); };
    const key = event => { if (event.key === 'Escape') setChipList(null); };
    window.addEventListener('pointerdown', away, true); window.addEventListener('keydown', key, true);      // first: the editor's own Esc stops it
    return () => { window.removeEventListener('pointerdown', away, true); window.removeEventListener('keydown', key, true); };
  }, [chipList]);
  const markPress = (event, key) => {
    if (locate(event).point) return false;
    const keys = Array.isArray(key) ? key : [key]; key = keys[0];      // a centre mark stands for several rules: they are selected together
    const marked = live.current.model.items[Number(String(key).slice(2))], isDim = marked?.t === 'dim';   // selection filter: dimensions and rules each switch off
    if ((isDim && palette.selDims === false) || (!isDim && palette.selRules === false)) return false;
    if (tool !== 'select' && tool !== 'dimension' && !CONSTRAINT_TOOLS.includes(tool)) return false;     // a drawing tool: the click is a point of the shape (item 27)
    event.stopPropagation();
    const additive = event.shiftKey || event.ctrlKey || event.metaKey;
    setSelection(previous => keys.length > 1 ? (additive && keys.every(row => previous.has(row)) ? new Set([...previous].filter(row => !keys.includes(row))) : new Set([...(additive ? previous : []), ...keys])) : toggleSelection(previous, key, additive));
    return !additive;
  };
  const flipFromArrow = (event, item) => {      // audit SK-058: a click on an arrowhead turns the arrows in or out (`... at DU DV flip`)
    if (event.button !== 0 || !event.target.classList?.contains('sk-dim-arrow') || !FLIP_KINDS.includes(item.kind)) return;
    event.stopPropagation(); event.preventDefault();
    runMenu({ run: { type: 'action', name: 'markFlip', arg: model.items.indexOf(item) } });
  };
  const dimHover = (item, number, label) => {      // audit SK-024: its name on hover, and what a click on it does while a box is open (SK-025)
    const text = !item.driven && String(item.value).startsWith('#') ? model.dims[number] : '', size = splitName(text).size, name = boundName(text) || splitName(text).name;
    return `${label}${name && !size ? ` (inputs.${name})` : ''}. ${item.driven ? 'Driven: double-click to make it driving.' : 'Double-click to change it.'} While another value box is open, click it to use ${name ? 'its name there' : 'it there (it is named D1, D2 ...)'}.`;
  };
  // A click on a dimension's value while a value box is open puts its name in the box at the caret, naming it D1, D2 ... first if it has no name (audit SK-025)
  const takeDimension = index => {
    const now = live.current.model, done = dimensionReference(now, index, parameters, isAngleBox(now, prompt));
    if (done.problem) { setProblem(done.problem); return; }
    if (done.model !== now) commit(done.model);
    const box = promptBox.current, at = insertAtCaret(shownValue({ ...prompt, driven: false }), box?.selectionStart, box?.selectionEnd, done.reference);      // in what the field shows (the value, its name in the header)
    setProblem(''); setPrompt(row => row && fromField({ ...row, driven: false }, at.text));
    if (done.named) setInferred(`Named that dimension ${done.named}: this value now follows it.`);
    setTimeout(() => { const field = promptBox.current; if (field) { field.focus(); field.setSelectionRange(at.caret, at.caret); } }, 0);
  };
  const dimensionMark = (item, index, ghostMark, placedAt = null) => {
    const shape = dimensionGeometry(item); if (!shape) return null;
    const { number, label, guide, project, start, width } = shape, natural = shape.anchor, anchor = placedAt || natural, key = `r:${model.items.indexOf(item)}`;
    const moved = Math.hypot(anchor[0] - natural[0], anchor[1] - natural[1]) > 1;      // nudged off its place by another value: a thin leader back to it
    return <g key={index} data-mark={ghostMark ? undefined : model.items.indexOf(item)} className={`sk-dim${selection.has(key) ? ' selected' : ''}${item.driven ? ' driven' : ''}`} onPointerDown={ghostMark ? undefined : event => flipFromArrow(event, item)}>
      {!ghostMark && <title>{dimHover(item, number, label)}</title>}{FLIP_KINDS.includes(item.kind) && !ghostMark ? <g className="sk-flippable">{guide}</g> : guide}
      {moved && <line x1={natural[0]} y1={natural[1]} x2={anchor[0]} y2={anchor[1]} className="sk-dim-line sk-dim-leader" />}
      <g transform={`translate(${anchor[0] - width / 2} ${anchor[1] - 10 * dimScale})`} onPointerDown={event => {
          if (ghostMark !== true && prompt?.pattern && prompt.pick === 'dim') {      // the pattern box waits for the dimension to vary
            event.stopPropagation(); event.preventDefault();
            const done = pickedDimension(live.current.model, selectedEdges(), prompt.text, model.items.indexOf(item));
            setProblem(done.problem); if (!done.problem) { setPrompt(row => ({ ...row, text: done.text, pick: null })); setInferred(`Each copy changes ${done.text.split('vary ')[1]?.split(' ')[0]} only.`); }
            setTimeout(() => promptBox.current?.focus(), 0);
            return;
          }
          if (ghostMark !== true && event.button === 0 && prompt && !prompt.pattern && !prompt.pick && model.items.indexOf(item) !== editedIndex(model, prompt)) { event.stopPropagation(); event.preventDefault(); takeDimension(model.items.indexOf(item)); return; }      // SK-025
          if (!markPress(event, key) || ghostMark === true) return;
          const index = model.items.indexOf(item), at0 = PLACED_KINDS.includes(item.kind) && (item.at || atOfAnchor(model, item, anchor, toWorld));
          if (at0) labelDrag.current = { place: true, index, at0, x: event.clientX, y: event.clientY, before: live.current.model, moved: false };      // anywhere, either side (as in SolidWorks)
          else if (project) labelDrag.current = { value: item.value, gap: start, project, x: event.clientX, y: event.clientY };
        }}
        onDoubleClick={event => { event.stopPropagation(); if (String(item.value).startsWith('#')) { const box = host.current.getBoundingClientRect(); setPrompt({ index: number, x: event.clientX - box.left, y: event.clientY - box.top, kind: item.kind, text: model.dims[number] }); } else if (item.driven) { const box = host.current.getBoundingClientRect(), reading = readingLabel(item); setPrompt({ drivenEdit: model.items.indexOf(item), driven: true, x: event.clientX - box.left, y: event.clientY - box.top, kind: item.kind, text: reading === '…' ? '' : reading, measured: reading }); } }}>
        <rect width={width} height={20 * dimScale} rx={5} /><text x={width / 2} y={14 * dimScale} style={{ fontSize: dimSize }}>{label}</text></g></g>;
  };

  // An angle between two lines that meet at a corner, or at three points, drawn as an arc with arrowheads at the corner (sketchDimDraw.angleArc); null when
  // the lines do not meet, so the value stays a mark beside the line.
  const angleDrawing = item => {
    const rows = edgesOf(model), line = name => rows.find(row => row.name === name && row.t === 'line');
    let vertex, a, b;
    if (item.kind === 'anglepts') { vertex = pointAt(model, item.b); a = pointAt(model, item.a); b = pointAt(model, item.c); }
    else if ((item.kind === 'angle' || item.kind === 'corner') && item.b) {
      const first = line(item.a), second = line(item.b), shared = first && second && [first.a, first.b].find(name => name === second.a || name === second.b);
      if (!shared) return null;
      vertex = pointAt(model, shared); a = pointAt(model, first.a === shared ? first.b : first.a); b = pointAt(model, second.a === shared ? second.b : second.a);
    } else return null;
    return vertex && a && b ? angleArc(toScreen([vertex.u, vertex.v]), toScreen([a.u, a.v]), toScreen([b.u, b.v]), 38, item.kind) : null;
  };
  // While the radius box is open, the arc each corner would get, dashed (corners of two straight lines; a corner with an arc in it is drawn when it is applied).
  const filletGhosts = (() => {
    if (!prompt?.fillet) return [];
    let radius; try { radius = evalDimension(dimText(prompt.text), parameters); } catch { return []; }
    if (!(radius > 0)) return [];
    if (prompt.curves) { const made = filletPlace(model, ...prompt.curves, radius, solved?.samples); if (!made) return []; const [t1, t2, centre] = [...made.touch, made.centre].map(toScreen); return [{ name: 'curves', path: arcPath(t1, t2, centre, Math.hypot(t1[0] - centre[0], t1[1] - centre[1])), ends: [t1, t2] }]; }
    return (Array.isArray(prompt.fillet) ? prompt.fillet : [prompt.fillet]).map(name => {
      const lines = cornerEdges(model, name), corner = pointAt(model, name);
      if (!lines || !corner || !lines.every(edge => edge.t === 'line')) return null;
      const far = edge => pointAt(model, edge.a === name ? edge.b : edge.a);
      const [a, b] = [far(lines[0]), far(lines[1])];
      const arc = a && b && cornerArc([corner.u, corner.v], [a.u, a.v], [b.u, b.v], radius);
      if (!arc) return { name, bad: toScreen([corner.u, corner.v]) };      // does not fit: a cross at the corner
      const t1 = toScreen(arc.t1), t2 = toScreen(arc.t2), centre = toScreen(arc.centre);
      return { name, path: arcPath(t1, t2, centre, Math.hypot(t1[0] - centre[0], t1[1] - centre[1])), ends: [t1, t2] };
    }).filter(Boolean);
  })();
  const angleArcs = model.items.map((item, index, all) => item.t === 'dim' && ANGLE_DIMS.includes(item.kind) && !item.hidden && !(String(item.value).startsWith('@') && all.findIndex(other => other.t === 'dim' && other.value === item.value) < index) ? { index, item, arc: angleDrawing(item) } : null).filter(row => row?.arc);      // a shared step (@k) is drawn once

  // A mark for every rule, beside the shape it holds, so nothing that constrains the drawing is hidden. Marks on one shape stack.
  // Values shown, and where the placed ones (dim ... at) sit: the rule marks keep off those (sketch pass 6: an = under the 25 mm value)
  const shownDims = showLabels ? dimsOf(model).filter((item, index, all) => !item.hidden && !item.linkedStatement && (!String(item.value).startsWith('#') || all.findIndex(other => other.value === item.value) === index)) : [];      // SK-060: a hidden one is not drawn
  const labelBox = shape => ({ x: shape.anchor[0], y: shape.anchor[1], w: shape.width, h: 20 });
  const shownShapes = shownDims.map(dimensionGeometry), placedBoxes = shownShapes.filter(shape => shape?.placed).map(labelBox);
  const ruleGlyphs = (() => {
    // Marks that would land on one another move, whatever they belong to: an edge's H and a point's Midpoint at that edge's middle were drawn
    // in the same place (a centre rectangle, sketch pass 5). A mark tries the four corners round its spot before stepping further out, and
    // keeps off placed values and off the drawing's points, so the marks of a small slot no longer pile up on one side (sketch pass 6)
    const taken = [], out = [];
    const pointSpots = pointsOf(model).map(p => toScreen([p.u, p.v]));
    // A mark's box: the rect drawn for it (see the render below) runs from x - half to x - half + w
    const markBox = (x, y, w) => { const half = Math.max(9, (w - 8) / 2 + 4); return { l: x - half, r: x - half + w, t: y - 8, b: y + 8 }; };
    const clash = (box, pad = 2) => taken.some(o => o.l < box.r + pad && o.r > box.l - pad && o.t < box.b + pad && o.b > box.t - pad)
      || placedBoxes.some(b => b.x - b.w / 2 < box.r + pad && b.x + b.w / 2 > box.l - pad && b.y - b.h / 2 < box.b + pad && b.y + b.h / 2 > box.t - pad)
      || pointSpots.some(([px, py]) => px > box.l - 3 && px < box.r + 3 && py > box.t - 3 && py < box.b + 3);
    const CORNERS = [[1, -1], [1, 1], [-1, -1], [-1, 1]];
    // (mark text, out): the mark's width comes from its text; out = the screen direction away from the shape (a fillet's mark goes outside
    // its corner, not over the arc: sketch pass 7, the bottom corners' R 8 mm sat on the rounded corners)
    const spot = (key, u, v, text = '=', out = null) => {
      const [x, y] = toScreen([u, v]), w = typeof text === 'number' ? text : Math.max(18, text.length * 7.2 + 8), half = Math.max(9, (w - 8) / 2 + 4);      // text, or a width (a chip of icons)
      const order = out ? [...CORNERS].sort((a, b) => (b[0] * out[0] + b[1] * out[1]) - (a[0] * out[0] + a[1] * out[1])) : CORNERS;
      let at = null;
      for (let ring = 0; ring < 8 && !at; ring++) for (const [sx, sy] of order) {
        const tx = x + (sx > 0 ? 4 + half : -(4 + w - half)) + sx * ring * 20, ty = y + sy * 13 + sy * (ring > 3 ? (ring - 3) * 14 : 0);
        if (!clash(markBox(tx, ty, w))) { at = [tx, ty]; break; }
      }
      at ||= [x + 4 + half, y - 13];
      taken.push(markBox(at[0], at[1], w));
      return at;
    };
    const derivedPointOf = name => { const p = model.derived?.[name]; return p ? [p.u, p.v] : null; };
    const edgeAt = name => edgesOf(model).find(item => item.name === name && item.t !== 'ellipse');
    const middle = edge => {
      if (!edge) return null;
      if (edge.t === 'line' || edge.t === 'axis') { const p = pointAt(model, edge.a), q = pointAt(model, edge.b); return p && q ? [(p.u + q.u) / 2, (p.v + q.v) / 2] : null; }
      if (edge.t === 'spline') { const line = edgeLine(edge); return line[Math.floor(line.length / 2)] || null; }
      const c = pointAt(model, edge.c); return c ? [c.u, c.v] : null;
    };
    const centred = centredGroups(model), covered = new Set(centred.flatMap(row => row.rules));
    for (const row of centred) {      // a centre rectangle's helper rules: one mark at the centre, selecting all of them
      const c = pointAt(model, row.centre); if (!c) continue;
      const [x, y] = spot(`c:${row.centre}`, c.u, c.v);
      out.push({ key: `r:${row.rules[0]}`, keys: [...row.rules.map(index => `r:${index}`), ...row.helpers.map(name => `p:${name}`)], x, y, mark: '⌖', icon: 'centred', title: `Centred on ${row.centre} (its edges' midpoints held level and upright with it): select and press Delete to free it` });
    }
    // Equal rules that chain into one group (a circular pattern ties each copy to the original: c1 = c2, c1 = c3 ...) are marked once per
    // shape, the group's construction rays not at all, and a click on any of its marks selects every rule of the group (sketch pass 6: ten = in a row)
    const equalGroup = new Map(), find = name => { while (equalGroup.has(name) && equalGroup.get(name) !== name) name = equalGroup.get(name); return name; };
    model.items.forEach(item => { if (item.t === 'equal') for (const ref of item.refs) { if (!equalGroup.has(ref)) equalGroup.set(ref, ref); equalGroup.set(find(ref), find(item.refs[0])); } });
    const groupRules = new Map(), groupMembers = new Map();
    model.items.forEach((item, index) => { if (item.t !== 'equal') return; const root = find(item.refs[0]); groupRules.set(root, [...(groupRules.get(root) || []), index]); for (const ref of item.refs) groupMembers.set(root, new Set([...(groupMembers.get(root) || []), ref])); });
    const equalDone = new Set();
    // Plain marks (H, V, =, T ...) wait until every rule is seen: those on a small shape are gathered into one chip (sketchChips.js)
    const plain = [], later = (owner, u, v, glyph) => plain.push({ owner, at: [u, v], glyph });
    const sharedAngle = new Set();      // angle values held in one entry (@k, a pattern's step) are written once
    const MARKS = { fixcurve: ['F', 'Fixed curve'], horizontal: ['H', 'Horizontal'], vertical: ['V', 'Vertical'], parallel: ['∥', 'Parallel'], perpendicular: ['⊥', 'Perpendicular'], equal: ['=', 'Equal'], tangent: ['T', 'Tangent'] };
    model.items.forEach((item, index) => {
      const key = `r:${index}`;
      if (item.t === 'construction' || covered.has(index)) return;      // shown by the dashed line itself / by the centre mark
      if (item.t === 'dim' && item.hidden) return;      // audit SK-060 (round 3): an angle hidden from its menu has no mark either
      if (item.t === 'fillet') {     // the radius beside the corner it rounds; a double click edits it
        const p = pointAt(model, filletPoint(model, item)); if (!p) return;
        const number = Number(String(item.value).slice(1));
        const label = dimensionLabel(String(item.value).startsWith('#') ? model.dims[number] : item.value, parameters, displayUnits);   // a written radius too, in the document's units (X-001)
        const all = pointsOf(model), mid = all.length ? [all.reduce((sum, q) => sum + q.u, 0) / all.length, all.reduce((sum, q) => sum + q.v, 0) / all.length] : [p.u, p.v];
        const [x, y] = spot(`f:${item.name}`, p.u, p.v, `R ${label}`, [Math.sign(p.u - mid[0]) || 1, -(Math.sign(p.v - mid[1]) || 1)]);
        out.push({ key, x, y, mark: `R ${label}`, title: `Fillet ${item.name}: double-click to change the radius, select and press Delete to remove`, dim: String(item.value).startsWith('#') ? number : undefined });
        return;
      }
      const chamfer = chamferRef(item);
      if (chamfer) {      // a chamfer's distances beside the cut line; a double click edits the first
        const a = derivedPointOf(`${chamfer.name}.t1`), b = derivedPointOf(`${chamfer.name}.t2`); if (!a || !b) return;
        const mark = `Chamfer ${[...chamfer.indexes.map(number => dimensionLabel(model.dims[number], parameters, displayUnits)), ...(chamfer.angle !== null ? [`${chamfer.angle}°`] : [])].join(' × ')}`, [x, y] = spot(`c:${chamfer.name}`, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, mark);
        out.push({ key, x, y, mark, title: `Chamfer ${chamfer.name}: double-click to change the distance, select and press Delete to remove`, dim: chamfer.indexes[0], dimKind: 'chamfer' });
        return;
      }
      const offset = offsetRef(item);
      if (offset) {      // an offset's distance (S-l): beside its first copied point, else the middle of the first edge it copies; a double click edits the entry
        const edge = edgeAt(offset.edges[0]), at = derivedPointOf(`${offset.name}.q0`) || (edge ? middle(edge) : null);
        if (!at) return;
        const mark = `${offset.scale === '*0.5' ? 'Width' : 'Offset'} ${offset.minus ? '-' : ''}${dimensionLabel(model.dims[offset.index], parameters, displayUnits)}`, [x, y] = spot(`o:${offset.name}`, at[0], at[1], mark);
        out.push({ key, x, y, mark, title: `Offset ${offset.name}: double-click to change the distance, select and press Delete to remove`, dim: offset.index, dimKind: 'offset' });
        return;
      }
      if (EDGE_RULES.includes(item.t)) {
        const [mark, title] = MARKS[item.t];
        const joint = (item.t === 'tangent' || item.t === 'perpendicular') && jointOf(model, item.refs);
        if (joint) { later(item.refs[0], joint[0], joint[1], { key, mark, icon: item.t, title: `${title} (${item.refs.join(', ')}): select and press Delete to remove` }); return; }
        if (item.t === 'equal' && (groupMembers.get(find(item.refs[0]))?.size || 0) > 2) {
          const root = find(item.refs[0]); if (equalDone.has(root)) return; equalDone.add(root);
          const keys = groupRules.get(root).map(number => `r:${number}`), members = [...groupMembers.get(root)];
          for (const ref of members) {
            if (isConstruction(model, ref)) continue;
            const edge = edgeAt(ref), at = edge ? middle(edge) : null; if (!at) continue;
            later(ref, at[0], at[1], { key: keys[0], keys, mark, icon: item.t, title: `Equal (${members.filter(name => !isConstruction(model, name)).join(', ')}): select and press Delete to remove the group` });
          }
          return;
        }      // once, where they meet
        item.refs.forEach(ref => {
          const edge = edgeAt(ref), at = edge ? middle(edge) : (() => { const p = pointAt(model, ref); return p ? [p.u, p.v] : null; })();
          if (!at) return;
          later(ref, at[0], at[1], { key, mark, icon: item.t, title: `${title}: select and press Delete to remove` });
        });
      } else if (item.t === 'symmetric') {
        const p = pointAt(model, item.b); if (!p) return;
        later(item.b, p.u, p.v, { key, mark: '⇄', icon: 'symmetric', title: `Mirror image of ${item.a} in ${item.line}: select and press Delete to unlink` });
      } else if (item.t === 'dim' && (item.kind === 'angle' || item.kind === 'corner')) {
        const edge = edgeAt(item.a), at = edge && middle(edge); if (!at) return;
        const arc = angleDrawing(item), [x, y] = arc ? [arc.label[0] - 12, arc.label[1] + 13] : spot(item.a, at[0], at[1]);
        out.push({ key, x, y, mark: `∠ ${angleMark(item)}`, ...(item.driven ? {} : { angle: index }), title: `Angle${item.b ? ` from ${item.a} to ${item.b}` : ' from the horizontal'}: ${item.driven ? '' : 'double-click to change it, '}select and press Delete to remove` });
      } else if (item.t === 'dim' && item.kind === 'anglepts') {
        const p = pointAt(model, item.b); if (!p) return;
        if (String(item.value).startsWith('@')) { if (sharedAngle.has(item.value)) return; sharedAngle.add(item.value); }
        const arc = angleDrawing(item), [x, y] = arc ? [arc.label[0] - 12, arc.label[1] + 13] : spot(item.b, p.u, p.v);
        const sharing = String(item.value).startsWith('@') ? model.items.map((other, number) => other.t === 'dim' && other.value === item.value ? `r:${number}` : null).filter(Boolean) : [key];
        out.push({ key, ...(sharing.length > 1 ? { keys: sharing } : {}), x, y, mark: `∠ ${angleMark(item)}${sharing.length > 1 ? ` ×${sharing.length}` : ''}`, ...(item.driven ? {} : { angle: index }), title: sharing.length > 1 ? `One step of ${angleMark(item)} held by ${sharing.length} angles (a circular pattern): double-click the value to change every step; select and press Delete to remove them` : `Angle at ${item.b} between ${item.a} and ${item.c}: ${item.driven ? '' : 'double-click to change it, '}select and press Delete to remove` });
      } else if (item.t === 'dim' && (item.kind === 'doubleangle' || item.kind === 'pathlength')) {      // audit SK-057 (round 3): marks beside the (first) line
        const name = item.kind === 'pathlength' ? item.edges[0] : item.a, edge = edgeAt(name), at = edge && middle(edge); if (!at) return;
        const [x, y] = spot(name, at[0], at[1]);
        const value = item.kind === 'doubleangle' ? angleMark(item) : item.driven ? `(${readingLabel(item)})` : dimensionLabel(String(item.value).startsWith('#') ? model.dims[Number(String(item.value).slice(1))] : item.value, parameters, displayUnits);
        out.push({ key, x, y, mark: item.kind === 'doubleangle' ? `2∠ ${value}` : `⤳ ${value}`, ...(item.driven || item.kind === 'pathlength' ? {} : { angle: index }),
          title: item.kind === 'doubleangle' ? `Angle doubled about ${item.b} (line ${item.a} and its mirror): select and press Delete to remove` : `Path length of ${item.edges.join(', ')}: right-click > Edit value to change it, select and press Delete to remove` });
      } else if (item.t === 'dim' && item.kind === 'arcangle') {
        const arc = arcGeometry(model, item.edge); if (!arc) return;
        const [x, y] = spot(item.edge, arc.mid[0], arc.mid[1]);
        out.push({ key, x, y, mark: `∠ ${angleMark(item)}`, ...(item.driven ? {} : { angle: index }), title: `How far ${item.edge} sweeps: ${item.driven ? '' : 'double-click to change it, '}select and press Delete to remove` });
      } else if (POINT_LINE_RULES.includes(item.t)) {
        const p = pointAt(model, item.a); if (!p) return;
        later(item.a, p.u, p.v, { key, mark: item.t === 'midpoint' ? 'M' : '⊙', icon: item.t, title: `${item.t === 'midpoint' ? 'Midpoint of' : 'On'} ${item.b}: select and press Delete to remove` });
      }
    });
    // A small shape's plain marks as one chip under it ("T4 =2 H"); a click selects them all and lists them (chipList)
    const { shapeOf, chipped } = chippedShapes(model, plain.map(row => row.owner), toScreen);
    const buckets = new Map();
    for (const row of plain) {
      const shape = shapeOf.get(row.owner);
      if (chipped.has(shape)) { buckets.set(shape, [...(buckets.get(shape) || []), { ...row.glyph, owner: row.owner }]); continue; }
      const [x, y] = spot(row.owner, row.at[0], row.at[1], row.glyph.mark); out.push({ ...row.glyph, x, y });
    }
    for (const [shape, glyphs] of buckets) {
      const box = chipped.get(shape), mark = chipText(glyphs.map(glyph => glyph.mark)), [u, v] = toWorld((box.left + box.right) / 2, box.bottom + 6);
      const parts = chipParts(glyphs), width = chipWidth(parts);      // audit SK-013: the chip's marks drawn as icons, each kind once with its count
      const [x, y] = spot(`chip:${shape}`, u, v, width, [0, 1]);
      const keys = [...new Set(glyphs.flatMap(glyph => glyph.keys || [glyph.key]))];
      out.push({ key: keys[0], keys, x, y, mark, parts, width, chip: glyphs, title: `${glyphs.length} relations on this small shape: click to list them and pick one` });
    }
    return getValues()['sketch.hideGlyphsFar'] !== false && v.scale < 1200 ? [] : out;      // far out, the marks would cover the drawing
  })();

  // Values moved apart so none covers another (or a rule mark): a 0 mm distance between two points one above the other put its value on
  // the circle's radius value.
  const labelSpots = (() => {
    const shapes = shownShapes, box = labelBox;
    const marks = ruleGlyphs.map(glyph => { const w = glyphWidth(glyph); return { x: glyph.x - Math.max(9, (w - 8) / 2 + 4) + w / 2, y: glyph.y, w, h: 16 }; });
    // a value put somewhere (at) stays there and the others keep clear of it; the others are also kept inside the view and off the panels.
    // A value put under a panel or a top bar (the status chip, the Cancel/Finish corner) is moved out from under it, the nearest way: it was
    // hidden there (placed with a click just under the top edge, or panned up under the bars)
    const view = size.w ? size : null, kept = new Map(shapes.filter(shape => shape?.placed).map(shape => [shape, underCover(box(shape), covers) || overEdge(box(shape), view) ? clearOfCovers(box(shape), view, covers) : box(shape)]));
    const free = shapes.filter(shape => shape && !shape.placed), spots = placeLabels(free.map(box), [...marks, ...kept.values()], { view, covers });
    let next = 0;
    return shapes.map(shape => !shape ? null : shape.placed ? (b => b.x === shape.anchor[0] && b.y === shape.anchor[1] ? shape.anchor : [b.x, b.y])(kept.get(shape)) : spots[next++]);
  })();
  const open = Boolean(solved && !solved.closed && profileEdges(model).length > 0);     // lines drawn but no closed profile yet
  const variant = variants[tool], clickTool = clickToolOf(tool, variants);
  const hintRow = clickTool ? CLICK_TOOLS[clickTool].hints : tool === 'mirror' && dynamicPick ? MIRROR_DYNAMIC : TOOL_HINTS[variant && variant !== DEFAULT_VARIANT[tool] ? `${tool}-${variant}` : tool] || TOOL_HINTS[tool];
  const stage = clickTool ? (draft?.picks?.length || 0) : draft?.trimPicks ? Math.min(draft.trimPicks.length, 2) : draft ? (tool === 'arc' ? (draft.b || draft.start ? 2 : 1) : tool === 'ellipse' ? (draft.major ? 2 : 1) : tool === 'circle' && draft.through ? draft.through.length : 1) : 0;
  // The picked shapes the value box asks about, as a box on screen, so the box opens beside them, not over them (promptSpot)
  const promptAvoid = (() => {
    if (!prompt) return null;
    const edited = prompt.index !== undefined ? model.items.find(item => item.t === 'dim' && item.value === `#${prompt.index}`) : null;
    const points = [prompt.a, prompt.b, prompt.gapOf?.point, prompt.anglePts?.a, prompt.anglePts?.vertex, prompt.anglePts?.c, edited?.a, edited?.b];
    const edgeNames = [prompt.edge, prompt.line, prompt.toLine, prompt.betweenOf?.line, prompt.betweenOf?.other, prompt.gapOf?.line, prompt.angleOf?.edge, prompt.angleOf?.from, prompt.ellipseAxis, prompt.arcLength, ...(prompt.pathOf || []), ...(edited?.edges || []), edited?.edge];
    const spots = points.filter(Boolean).map(name => pointAt(model, name)).filter(Boolean).map(p => toScreen([p.u, p.v]));
    for (const edge of edgesOf(model).filter(row => edgeNames.includes(row.name))) {
      const c = edge.c && pointAt(model, edge.c);
      if (c && (edge.t === 'circle' || edge.t === 'arc' || edge.t === 'ellipse')) {
        const r = edge.t === 'circle' ? edge.r : edge.t === 'ellipse' ? Math.max(edge.rx || 0, edge.ry || 0) : (q => q ? Math.hypot(q.u - c.u, q.v - c.v) : 0)(pointAt(model, edge.a));
        spots.push(toScreen([c.u - r, c.v - r]), toScreen([c.u + r, c.v + r]));
      } else for (const end of [edge.a, edge.b]) { const q = end && pointAt(model, end); if (q) spots.push(toScreen([q.u, q.v])); }
    }
    if (prompt.pattern) {      // a linear pattern's box: clear of the shapes copied and of where the copies go (their orbs)
      const rule = (() => { try { return readPattern(prompt.text); } catch { return null; } })(), names = selectedEdges();
      for (const edge of edgesOf(model).filter(row => names.includes(row.name))) for (const end of [edge.a, edge.b, edge.c]) { const q = end && pointAt(model, end); if (q) spots.push(toScreen([q.u, q.v])); }
      if (rule) for (const orb of linearOrbs(model, names, rule, [])) { const [ox, oy] = toScreen(orb.at); spots.push([ox - 16, oy - 16], [ox + 16, oy + 16]); }
    }
    // padded so a level line is a band, not a box of no height, and the value placed at the click kept clear too (audit SK-006)
    return promptAvoidBoxes(spots, prompt.pattern || prompt.fillet ? null : { x: prompt.x, y: prompt.y, text: prompt.text });
  })();
  const placing = tool !== 'dimension' ? null : (draft?.placeBetween || (draft?.placing?.toLine && isCentreLine(model, edgesOf(model).find(row => row.name === draft.placing.toLine)))) ? 'axis' : draft?.placing ? 'line' : draft?.placeApart ? 'apart' : draft?.placeAngle ? 'angle' : draft?.place ? 'points' : null;
  const toolRow = toolHint(hintRow, stage), hint = placing ? PLACE_HINTS[placing].text : toolRow.text;      // SK-050: short; the full words in the tooltip
  const shownHint = statusHint(hint, { more: placing ? PLACE_HINTS[placing].more : toolRow.more, pan: firstPan, drafting: Boolean(draft) });
  const redundant = solved?.redundant || [];
  const heldNow = Object.keys(typedHolds.current || {}).filter(name => pointAt(model, name)).length;      // typed Across/Up keep a point in place for this session only: the count says so
  const { text: status, tone: statusTone } = sketchState({ solved, empty: !model.items.length, redundantText: solved?.solved && redundant.length ? readableStatement(model, redundant[0], writeItem, parameters) : '', held: heldNow });
  const areasOffered = areaOffer(solved), [joinedKept, setJoinedKept] = useState(false);      // audit SK-102, SK-103
  const openNow = outlineWord(solved) || (solved?.solved && outlineWas.current && openedWords(solved, outlineWas.current, readersNow.current()) ? 'the outline is open' : '') || openPart(solved, open, openLabel), dangling = useMemo(() => danglingCount(relationRows(model, constraintRows(model, writeItem), solved, parameters)), [model, solved, parameters]), picks = filterBadge(palette);
  useEffect(() => { window.dispatchEvent(new CustomEvent('mt-sketch-stats', { detail: sketchCounts(model, solved, { edgesOf, pointsOf }) })); }, [model, solved]);      // audit SK-079: the status bar counts the sketch
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-sketch-stats', { detail: null })), []);
  useEffect(() => { const paint = () => applyCursorTokens(host.current); paint(); window.addEventListener('mt-theme-change', paint); return () => window.removeEventListener('mt-theme-change', paint); }, []);      // SK-047: the pointer marks in the theme's colours
  const originAt = toScreen([0, 0]);
  const centreNames = new Set(edgesOf(model).map(edge => edge.c).filter(Boolean));
  // the line the pointer would end: nearly level or upright, so the rule it will get is named at the pointer before the click (not with Ctrl held, or with automatic constraints off)
  // S-m: Fully Define Sketch (a ribbon button) and the option "Dimension new shapes fully" (palette.dimnew): dimensions from the origin until nothing is free
  const defineBusy = useRef(false), runFullDefine = useRef(null), knownEdges = useRef(null);
  // audit SK-039: the box has SolidWorks' options (relations first, baseline / chain / ordinate, the datums, which side); the proposal list under
  // them follows each change, and Accept keeps what it lists. The options are remembered (palette.fullDefine).
  const defineSeq = useRef(0), proposal = useRef(null);
  const defineOnce = async (base, only, options) => {
    const o = fullDefineOptions(options);
    const out = await fullyDefine(base, result => api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(result, parameters), dimensions: numbers(result), angles: (result.angles || []).map(text => evalAngle(text, parameters)), counts: evalCounts(result) }) }), { only, ...o });
    if (out.added) out.model = placeOutside(base, out.model, 1 / v.scale, { side: o.side, ordinate: o.scheme === 'ordinate' });      // the values in rows outside the outline (option C)
    out.title = `Fully define: ${out.added} dimension${out.added === 1 ? '' : 's'}${out.relations ? ` and ${out.relations} relation${out.relations === 1 ? '' : 's'}` : ''} proposed`;
    out.lines = [...addedRelationLines(base, out.model), ...addedDimensionLines(base, out.model), out.dof ? `${out.dof} degree${out.dof === 1 ? '' : 's'} would still be free.` : 'The sketch would be fully defined.'];
    return out;
  };
  runFullDefine.current = async (only, propose = false) => {
    if (defineBusy.current) return;
    defineBusy.current = true;
    try {
      const base = live.current.model, options = fullDefineOptions(palette.fullDefine);
      const out = await defineOnce(base, only, options), made = out.added + (out.relations || 0);
      if (live.current.model.items.length !== base.items.length || live.current.model.dims.length !== base.dims.length) { setInferred('The sketch changed while it was being dimensioned, so nothing was added.'); return; }
      if (propose) {     // the proposal is listed first, with the options; Accept keeps it (only if the sketch is still as it was)
        proposal.current = out;
        const fields = fullDefineFields(options, pointsOf(base).map(point => point.name), datumLines(base)), seen = { key: JSON.stringify(Object.fromEntries(fields.map(field => [field.key, field.value]))) };
        setAsk({ fullDefine: true, title: out.title, lines: out.lines, okLabel: 'Accept', fields, x: Math.max(20, size.w / 2 - 130), y: 120,
          preview: values => {
            const key = JSON.stringify(values); if (key === seen.key) return; seen.key = key;
            setPalette({ fullDefine: fullDefineOptions(values) });
            const id = ++defineSeq.current;
            defineOnce(base, only, values).then(next => { if (id !== defineSeq.current) return; proposal.current = next; setAsk(old => old?.fullDefine ? { ...old, title: next.title, lines: next.lines } : old); }).catch(() => {});
          },
          finish: m => {
            const chosen = proposal.current;
            if (!chosen || !(chosen.added + (chosen.relations || 0))) return { error: chosen?.stopped || 'Nothing to add: the sketch is fully defined.' };
            return (m.items.length === base.items.length && m.dims.length === base.dims.length) ? chosen.model : { error: 'The sketch changed since the proposal, so nothing was added.' };
          } });
        return;
      }
      if (made) { commit(out.model); setInferred(out.dof ? `Added ${out.added} dimension${out.added === 1 ? '' : 's'}; ${out.dof} degree${out.dof === 1 ? '' : 's'} still free. ${out.stopped}` : `Added ${out.added} dimension${out.added === 1 ? '' : 's'}: the sketch is fully defined.`); }
      else setInferred(out.stopped || (only ? 'The new shape is already held.' : 'Nothing to dimension: the sketch is fully defined.'));
    } catch (error) { setProblem(`Could not dimension the sketch: ${error?.message || error}`); }
    finally { defineBusy.current = false; }
  };
  useEffect(() => {      // with the option on, a finished shape is dimensioned fully once the pointer is done with it
    const names = new Set(edgesOf(model).map(edge => edge.name)), before = knownEdges.current;
    if (!before) { knownEdges.current = names; return undefined; }
    const fresh = [...names].filter(name => !before.has(name));
    if (!fresh.length || draft || !palette.dimnew || tool === 'select') { if (!fresh.length || tool === 'select' || !palette.dimnew) knownEdges.current = names; return undefined; }
    const only = new Set();
    for (const edge of edgesOf(model).filter(row => fresh.includes(row.name))) for (const key of ['a', 'b', 'c']) if (edge[key]) only.add(edge[key]);
    knownEdges.current = names;
    const timer = window.setTimeout(() => runFullDefine.current?.(only), 500);
    return () => window.clearTimeout(timer);
  }, [model, draft, palette.dimnew, tool]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {      // Dynamic Mirror: a finished shape (not one still being drawn) gets its twin
    if (!dynMirror || draft) return;
    const out = dynamicMirror(model, dynMirror, dynSeen.current);
    dynSeen.current = out.seen;
    if (out.gone) { setDynMirror(null); setInferred('The mirror line is gone, so Dynamic mirror is off.'); return; }
    if (out.model !== model) commit(out.model);
  }, [model, draft, dynMirror]);   // eslint-disable-line react-hooks/exhaustive-deps
  // S-k: what Inspect sketch finds and where (open ends, crossings, overlaps), marked on the drawing and listed in the panel
  const [checkFocus, setCheckFocus] = useState(null), [checkUse, setCheckUse] = useState('extrude');
  const checks = panel === 'inspect' ? featureChecks(model, samples, checkUse, { display: displayUnits }) : [];
  // S-j: the copies Mirror (over the line under the pointer) or Pattern (while its box is open) would make, dashed, before the click or Enter
  // S-j: the copy the Offset box would make, dashed, while its distance is typed: the candidate sketch is solved by the server (without being kept) and the edges it adds are drawn
  const previewOffset = useCallback(async (current, edges, text, options = {}) => {
    const id = ++ghostSeq.current, distance = offsetDistance(text, displayUnit(shownRef.current), parameters);
    if (!distance || !edges.length) { setOffsetGhost([]); return; }
    try {
      const candidate = offsetStatement(current, edges, distance, { ...options, parameters });
      if (!candidate || candidate.error) { setOffsetGhost([]); return; }
      const values = numbers(candidate), angles = (candidate.angles || []).map(item => evalAngle(item, parameters));
      if (values.some(value => !Number.isFinite(value)) || angles.some(value => !Number.isFinite(value))) { setOffsetGhost([]); return; }
      const result = await api('/api/sketch/solve', { method: 'POST', body: JSON.stringify({ entities: filledRows(candidate, parameters), dimensions: values, angles, counts: evalCounts(candidate) }) });
      // the solver names every edge it drew: the ones the sketch has not got yet are the copy
      const had = live.current.solved?.samples || {}, endless = new Set(result?.infinite || []);
      if (id === ghostSeq.current && result?.samples) setOffsetGhost(Object.entries(result.samples).filter(([name, run]) => !(name in had) && !endless.has(name) && Array.isArray(run) && run.length > 1).map(([, run]) => run));
    } catch { if (id === ghostSeq.current) setOffsetGhost([]); }
  }, [parameters]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!ask?.preview) { ghostSeq.current++; setOffsetGhost([]); } }, [ask]);
  const mirrorGhostOf = cursor => {      // follows the pointer: drawn in a PointerLayer
    try {
      if (tool === 'mirror' && cursor && !prompt) {
        const edge = mirrorLineAt(cursor.x, cursor.y), chosen = selectedEdges();
        if (!edge || !chosen.length || chosen.includes(edge.name)) return [];
        return newOutlines(model, mirrorEdges(model, chosen, edge.name, false));
      }
    } catch { /* no preview */ }
    return [];
  };
  // SK-019 (round 4): while orbited, the rubber band (the same preview the drawing shows) is drawn on the sketch plane in the 3D view
  useSketchDraftInView({ orbit, store: cursorStore, linesOf: cursor => draftLines(previewOf(cursor), mirrorGhostOf(cursor)), deps: [draft, tool, typed, variants, model, prompt] });
  // The status chip starts after the Browser panel and the Cancel/Finish bar sits at the right: in a narrow drawing they met and the bar hid the chip,
  // so when they would touch, the chip (and the tool's options under it) move down below the bar
  const [crowded, setCrowded] = useState(false);
  useLayoutEffect(() => {
    const el = host.current;
    if (!el || typeof ResizeObserver === 'undefined') return undefined;
    const check = () => {
      const chip = el.querySelector(':scope > .sk-chip:not(.sk-tool-options):not(.sk-palette-note)'), corner = el.querySelector(':scope > .sk-corner');
      if (!chip || !corner) return;
      if (!corner.getClientRects().length) { setCrowded(false); return; }   // Cancel and Finish are in the ribbon (viewBars.css, GAP-102)
      const a = chip.getBoundingClientRect(), b = corner.getBoundingClientRect();
      setCrowded(a.right + 8 > b.left);
    };
    check();
    const watch = new ResizeObserver(check);
    watch.observe(el);
    for (const node of el.querySelectorAll(':scope > .sk-chip, :scope > .sk-corner')) watch.observe(node);
    return () => watch.disconnect();
  }, []);
  const copyGhost = (() => {
    try {
      if (prompt?.pattern) { const rule = patternRule(model, selectedEdges(), prompt.text, parameters); return rule ? newOutlines(model, patternWithSkip(model, selectedEdges(), rule, skipped)) : []; }
    } catch { /* a half-typed step: no preview */ }
    return [];
  })();
  const patternOrbs = (() => {      // the instances a pattern would make, as orbs to click (skip one)
    try {
      if (prompt?.pattern) { const rule = patternRule(model, selectedEdges(), prompt.text, parameters); return rule ? linearOrbs(model, selectedEdges(), rule, skipped) : []; }
      if (ask?.orbs && askValues) return ask.orbs(askValues, skipped);
    } catch { /* half-typed */ }
    return [];
  })();
  // what the pointer would measure, in a chip beside it: the angle being placed, or the radius and sweep of the arc being drawn
  const liveChipOf = cursor => {
    if (!cursor) return null;
    if (tool === 'dimension' && draft?.placeAngle) {
      const rows = edgesOf(model), end = name => { const line = rows.find(row => row.name === name), a = line && pointAt(model, line.a), b = line && pointAt(model, line.b); return a && b ? { a: [a.u, a.v], b: [b.u, b.v] } : null; };
      const first = end(draft.placeAngle.first), second = end(draft.placeAngle.second);
      return first && second ? liveAngleText(first, second, cursor.world) : null;
    }
    if (tool === 'arc' && draft && !(draft.a && !draft.b)) return arcReadoutText(arcReadout(draft, cursor.world, arcThrough), displayUnits);
    return null;
  };
  const levelOf = cursor => {
    if (!cursor || tool !== 'line' || !draft?.start || cursor.noAuto || getValues()['sketch.autoConstrain'] === false) return null;
    const from = draft.start.name ? (p => p && [p.u, p.v])(pointAt(model, draft.start.name)) : draft.start.at;
    return autoLevel(from, cursor.world);
  };
  // The context toolbar: with Select, what is selected (one to four points, lines or circles) shows the relations that fit it, in a small bar over the selection.
  const contextBar = contextBarOf({ tool, busy: Boolean(menu || prompt || draft || drag.current || box), selection, model, toScreen, edgeLine, size });      // SketchContextBar.jsx
  const relativeTo = tool === 'line' && palette.relativeAngle && draft?.start?.name ? previousDirection(model, draft.start.name) : null;      // audit SK-068: the readout's angle from the last line
  const readoutOf = cursor => cursor && !typed && !prompt ? liveReadout(tool, variants, draft?.start?.name && !draft.start.at ? { ...draft, start: { ...draft.start, at: (p => p && [p.u, p.v])(pointAt(model, draft.start.name)) }, relativeTo } : draft, cursor.world, displayUnits) : null;      // what typing would set, beside the pointer while a shape is drawn
  useEffect(() => { if (panel && slot) window.dispatchEvent(new Event('mt-open-inspector')); }, [panel, slot]);      // they open in the Inspect tab, which may be behind the Chat
  const dockSide = element => slot ? createPortal(element, slot) : element;      // audit SK-088: Relations and Inspect dock in the right-hand column with Properties
  const hoverKindOf = hover => !hover ? null : hover.startsWith('p:') ? 'point' : (edge => !edge ? null : (edge.t === 'line' || edge.t === 'axis') ? 'line' : (edge.t === 'circle' || edge.t === 'arc' || edge.t === 'ellipse') ? 'round' : 'curve')(edgesOf(model).find(row => `e:${row.name}` === hover));
  return <div className="sketch-editor" ref={host} tabIndex={-1} data-orbit={orbit ? 'on' : undefined} data-shaded={palette.shaded !== false ? 'on' : undefined} data-crowded={crowded ? 'on' : undefined} data-pointer={draftlessTool(tool) || CONSTRAINT_TOOLS.includes(tool) ? 'arrow' : 'cross'} data-dragging={drag.current?.moved ? 'on' : undefined} data-drafting={draft ? 'on' : undefined} data-construction={drawAsConstruction.current ? 'on' : undefined} onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerLeave={() => { lastPointer.current = null; setCursor(null); setHover(null); if (draft && !drag.current && !pan.current) setInferred(LEFT_DRAWING); }} onWheel={onWheel}
    onContextMenu={onContext} onDoubleClick={event => { if (tool === 'spline') finishSpline(false); else if (tool === 'select') selectChainAt(event); }} data-tool={tool} aria-label="Sketch editor">
    <PointerAttributes host={host} stores={[hoverStore, grabStore]} attributes={() => ({ 'data-hover': hoverKindOf(hoverStore.get()) || undefined, 'data-grab': grabStore.get() && !pending.current ? 'on' : undefined })} />
    <svg className="sk-canvas" width={size.w} height={size.h} role="img" aria-label={`Sketch on ${session.title}`}>
      {palette.grid && gridLines}
      <line x1={0} x2={size.w} y1={originAt[1]} y2={originAt[1]} className="sk-axis u" /><line x1={originAt[0]} x2={originAt[0]} y1={0} y2={size.h} className="sk-axis v" />
      <g transform={`matrix(${v.scale} 0 0 ${-v.scale} ${v.ox} ${v.oy})`}>
        {(solved?.canvases || []).map(row => <g key={`img:${row.name}`} transform={`translate(${row.at[0]} ${row.at[1] + row.size[1]}) scale(1 -1)${row.angle ? ` rotate(${-row.angle} 0 ${row.size[1]})` : ''}`}>
          <image href={row.image} width={row.size[0]} height={row.size[1]} opacity={row.opacity} preserveAspectRatio="none" className="sk-canvas-image" /></g>)}
        {(solved?.regions || []).map((rings, index) => <path key={`region:${index}`} d={rings.map(ring => `${pathOf(ring)}Z`).join('')} className="sk-region" fillRule="evenodd" />)}
        {tool === 'region' && (solved?.areas || []).map((area, index) => <path key={`area:${index}`} d={area.rings.map(ring => `${pathOf(ring)}Z`).join('')} className={`sk-area${area.statement >= 0 ? ' used' : ''}`} fillRule="evenodd"
          onPointerDown={event => { if (event.button !== 0) return; event.stopPropagation(); commit(toggleArea(live.current.model, area)); }}><title>{area.statement >= 0 ? 'Click to leave this area out' : 'Click to use this area'}</title></path>)}
        {palette.freedom && Object.entries(solved?.free_ways || {}).map(([name, way]) => { const at = solved.points[name], reach = 20 / v.scale; return at && <path key={`free:${name}`} className="sk-free-way" pointerEvents="none"
          d={(way.length ? [way] : [[1, 0], [0, 1]]).map(([u, w]) => freeArrow(at, u, w, reach)).join('')} />; })}
        {[...(solved?.crosses || []), ...(solved?.twice || [])].map((row, index) => <circle key={`cross:${index}`} cx={row.at[0]} cy={row.at[1]} r={7 / v.scale} className="sk-cross-mark" pointerEvents="none" />)}
        {palette.slice && <path d={sliced} className="sk-slice" />}
        {silhouette && !palette.slice && <path d={silhouette} className="sk-silhouette" />}
        {underlay && !palette.slice && <path d={underlay} className="sk-underlay" />}
        {otherLines.length > 0 && <path d={otherLines.map(line => pathOf(line)).join('')} className="sk-underlay sk-other-sketch" pointerEvents="none" />}
        {faceEdges.length > 0 && <path d={faceEdges.map(([p, q]) => `M${p.join(' ')}L${q.join(' ')}`).join('')} className="sk-face-edges" />}
        {derived.map(([name, line]) => <path key={`d:${name}`} d={pathOf(line)} className={`sk-edge derived${serverConstruction.has(name) ? ' construction' : ''}${selection.has(`e:${name.split('.')[0]}`) ? ' selected' : ''}`} />)}
        {edgesOf(model).map(edge => <HoverPath key={edge.name} hover={hoverStore} keyName={`e:${edge.name}`} d={edgePaths.get(edge.name)} className={edgeClass(edge)} />)}
        {palette.ellipseAxes && edgesOf(model).filter(edge => edge.t === 'ellipse').map(edge => {
          const axes = ellipsePoints(model, edge, 4);
          if (!axes.length) return null;
          return <path key={edge.name} aria-label={`Axes of ${edge.name}`} className="sk-edge construction" pointerEvents="none"
            d={pathOf([axes[0], axes[2]]) + pathOf([axes[1], axes[3]])} />;
        })}
        {[...copyGhost, ...offsetGhost].map((line, index) => <path key={`copy${index}`} d={pathOf(line)} className="sk-preview" pointerEvents="none" />)}
        {dimPreview.ghost.map((line, index) => <path key={`dimghost${index}`} d={pathOf(line)} className="sk-preview sk-dim-preview" pointerEvents="none" />)}
        <PointerLayer store={cursorStore} render={cursor => { const preview = previewOf(cursor); return <>{mirrorGhostOf(cursor).map((line, index) => <path key={`mirror${index}`} d={pathOf(line)} className="sk-preview" pointerEvents="none" />)}{preview && <path d={pathOf(preview)} className="sk-preview" />}</>; }} />
      </g>
      {showLabels && palette.dims && shownDims.map((item, index) => dimensionMark(item, index, false, labelSpots[index]))}
      <PointerLayer store={cursorStore} render={cursor => (ghost => ghost && <g className="sk-ghost">{dimensionMark(ghost, 'ghost', true)}</g>)(ghostOf(cursor))} />
      {showLabels && palette.rules && ruleGlyphs.map((glyph, order) => <g key={`${glyph.key}:${order}`} data-mark={glyph.key.slice(2)} className={`sk-glyph${glyph.chip ? ' chip' : ''}${(glyph.keys || [glyph.key]).every(key => selection.has(key)) ? ' selected' : ''}`} transform={`translate(${glyph.x} ${glyph.y})`}
        onPointerDown={event => { const taken = markPress(event, glyph.keys || glyph.key); if (glyph.chip && taken !== false) setChipList({ x: glyph.x, y: glyph.y + 12, rows: glyph.chip }); }}
        onDoubleClick={glyph.dim === undefined && glyph.angle === undefined ? undefined : event => { event.stopPropagation(); const box = host.current.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top; if (glyph.angle !== undefined) setPrompt({ angleEdit: glyph.angle, x, y, text: angleEditText(model, model.items[glyph.angle]) }); else setPrompt({ index: glyph.dim, x, y, kind: glyph.dimKind || 'radius', text: model.dims[glyph.dim] }); }}><title>{glyph.title}</title>{glyphBody(glyph)}</g>)}
      {panel === 'inspect' && checks.map((row, index) => { const [x, y] = toScreen(row.at), focus = checkFocus === row || (checkFocus && checkFocus.message === row.message); return <g key={`check:${index}`} className="sk-check-mark" pointerEvents="none"><circle cx={x} cy={y} r={focus ? 13 : 9} className="sk-inspect-mark" /><title>{row.message}</title></g>; })}
      {palette.curvatureComb && <g className="sk-comb" pointerEvents="none">{sketchCombs(samples, name => (item => item?.t === 'spline' ? 'spline' : item?.t === 'raw' ? String(item.text).split(/\s+/)[0] : null)(model.items.find(item => item.name === name || (item.t === 'raw' && String(item.text).split(/\s+/)[1] === name))), { length: 40 / v.scale })
        .map(comb => <g key={comb.name}>{comb.teeth.map(([foot, tip], i) => <line key={i} x1={toScreen(foot)[0]} y1={toScreen(foot)[1]} x2={toScreen(tip)[0]} y2={toScreen(tip)[1]} />)}<path d={pathOf(comb.tips.map(toScreen))} /></g>)}</g>}      {/* audit SK-069: the curvature comb */}
      {repairPreview?.result?.samples && <g className="sk-repair-ghost" pointerEvents="none">{Object.entries(repairPreview.result.samples).filter(([name, run]) => Array.isArray(run) && run.length > 1 && !(repairPreview.result.infinite || []).includes(name)).map(([name, run]) => <path key={name} d={pathOf(run.map(toScreen))} />)}</g>}
      {relationHover && <g className="sk-rel-hover" pointerEvents="none">{relationHover.map(name => edgePaths.has(name) ? <path key={name} d={pathOf(edgeLine(edgesOf(model).find(edge => edge.name === name)).map(toScreen))} />
        : (p => p && (([x, y]) => <circle key={name} cx={x} cy={y} r={6} />)(toScreen([p.u, p.v])))(pointAt(model, name) || model.derived?.[name]))}</g>}
      {(panel === 'inspect' || open) && (solved?.inspect?.loose_ends || []).map(name => (p => p && (s => <circle key={`loose:${name}`} cx={s[0]} cy={s[1]} r={8} className={panel === 'inspect' ? 'sk-inspect-mark' : 'sk-open-end'}><title>Open end</title></circle>)(toScreen([p.u, p.v])))(pointAt(model, name) || model.derived?.[name]))}
      {panel === 'inspect' && (solved?.inspect?.crossings || []).map((row, index) => (s => <path key={`cross:${index}`} d={`M${s[0] - 6} ${s[1] - 6}L${s[0] + 6} ${s[1] + 6}M${s[0] - 6} ${s[1] + 6}L${s[0] + 6} ${s[1] - 6}`} className="sk-inspect-mark" />)(toScreen(row.at)))}
      {(palette.points ? allPoints : allPoints.filter(point => point.name === ORIGIN || selection.has(`p:${point.name}`))).map(point => { const [x, y] = toScreen([point.u, point.v]), chosen = selection.has(`p:${point.name}`) || remembered(`p:${point.name}`); return <HoverDot key={point.name} hover={hoverStore} keyName={`p:${point.name}`} cx={x} cy={y} r={chosen ? 5 : point.name === ORIGIN ? 3.5 : 3.2}
        className={`sk-point${point.name === ORIGIN ? ' origin' : ''}${loose.has(point.name) ? ' free' : ''}${chosen ? ' selected' : ''}${conflict.has(point.name) ? ' conflict' : ''}`} />; })}
      <text x={originAt[0] + 8} y={originAt[1] + 16} className="sk-origin-label">O</text>
      <SplineHandles model={model} parameters={parameters} toScreen={toScreen} scale={v.scale} onEdit={point => p3Command('spline-handle-pull', [point])} />
      {angleArcs.map(({ index, arc }) => <g key={`arc:${index}`} className="sk-dim-arc" pointerEvents="none"><path d={arc.path} className="sk-dim-line" />{arc.arrows.map((path, i) => <path key={i} d={path} className="sk-dim-arrow" />)}</g>)}
      {filletGhosts.map(ghost => ghost.path ? <g key={`fg:${ghost.name}`} className="sk-fillet-ghost" pointerEvents="none"><path d={ghost.path} />{ghost.ends.map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r={3} />)}</g> : <path key={`fg:${ghost.name}`} className="sk-fillet-bad" pointerEvents="none" d={`M${ghost.bad[0] - 7} ${ghost.bad[1] - 7}L${ghost.bad[0] + 7} ${ghost.bad[1] + 7}M${ghost.bad[0] - 7} ${ghost.bad[1] + 7}L${ghost.bad[0] + 7} ${ghost.bad[1] - 7}`} />)}
      {box && <rect className={`sk-marquee ${box.x1 >= box.x0 ? 'window' : 'crossing'}`} x={Math.min(box.x0, box.x1)} y={Math.min(box.y0, box.y1)} width={Math.abs(box.x1 - box.x0)} height={Math.abs(box.y1 - box.y0)} pointerEvents="none" />}
      <PointerLayer store={cursorStore} render={cursor => {      // the snap marks, guides and badges beside the pointer
        const readout = readoutOf(cursor), levelNow = levelOf(cursor), pointerBase = cursor && !draftlessTool(tool) ? pointerKind(cursor, centreNames) : null;
        const pointer = pointerBase === null || pointerBase === 'aligned' || pointerBase === 'horizontal' || pointerBase === 'vertical' ? (levelNow || pointerBase) : pointerBase;      // what the pointer is on, for the badge beside it
        return <>
          {cursor?.point && (p => <circle cx={p[0]} cy={p[1]} r={9} className="sk-snap" />)(toScreen([cursor.point.u, cursor.point.v]))}
          {cursor?.onEdges && !cursor.midpoint && (p => cursor.crossing ? <path d={`M${p[0] - 6} ${p[1] - 6}L${p[0] + 6} ${p[1] + 6}M${p[0] - 6} ${p[1] + 6}L${p[0] + 6} ${p[1] - 6}`} className="sk-cross" /> : <circle cx={p[0]} cy={p[1]} r={4} className="sk-onedge" />)(toScreen(cursor.world))}
          {cursor && !readout && !typed && !prompt && getValues()['sketch.cursorCoordinates'] && <text className="sk-guide-label" x={cursor.x + 16} y={cursor.y - 14} pointerEvents="none">{`${lengthNumber(cursor.world[0], displayUnits)}, ${lengthValue(cursor.world[1], displayUnits)}`}</text>}
          {readout && <g className="sk-readout" transform={`translate(${cursor.x + 16} ${cursor.y - 28})`} pointerEvents="none"><rect width={readout.length * 6.6 + 14} height={19} rx={4} /><text x={7} y={13}>{readout}</text></g>}
          {cursor && tool === 'line' && draft?.start?.name && (here => { const at = here && toScreen([here.u, here.v]), cue = at && lineArcCue({ tool, draft, away: awayFromStart.current, gap: Math.hypot(at[0] - cursor.x, at[1] - cursor.y), canArc: Boolean(tangentSource(model, draft.start.name)) }); return cue && <g className={`sk-arc-cue${cue.near ? ' near' : ''}`} pointerEvents="none"><path d={lineArcGlyph(cue.to, at[0], at[1])} /><title>{cue.to === 'arc' ? 'Move back onto the point (or press A) for a tangent arc' : 'Move back onto the point (or press A) for a line'}</title></g>; })(pointAt(model, draft.start.name))}
          {cursor && <PointerBadge x={cursor.x + 16} y={cursor.y + 20} badge={pointerBadge(pointer && (['point', 'centre', 'intersection', 'edge', 'body', 'aligned', 'perpendicular', 'tangent', 'parallel', 'quadrant', 'angle', 'length'].includes(pointer) || pointer === levelNow) ? pointer : null, { noAuto: cursor.noAuto, drawing: !draftlessTool(tool) && !CONSTRAINT_TOOLS.includes(tool) })} />}
          {(cursor?.guides || []).map(guide => { const a = toScreen(guide.from), b = toScreen(guide.to); return <g key={guide.axis}><line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} className="sk-guide" /><circle cx={a[0]} cy={a[1]} r={4.5} className="sk-guide-end" /></g>; })}
          {woken.current.map(row => (p => <path key={`wk:${row.at.join(',')}`} className={`sk-woken ${row.kind}`} d={row.kind === 'centre' ? `M${p[0] - 5} ${p[1]}H${p[0] + 5}M${p[0]} ${p[1] - 5}V${p[1] + 5}` : row.kind === 'midpoint' ? `M${p[0]} ${p[1] - 5}L${p[0] + 4.5} ${p[1] + 3.5}H${p[0] - 4.5}Z` : `M${p[0] - 3.5} ${p[1] - 3.5}h7v7h-7Z`} pointerEvents="none" />)(toScreen(row.at)))}
          {tool === 'dimension' && cursor && (found => found && (p => found.segment ? <line x1={toScreen(found.segment[0])[0]} y1={toScreen(found.segment[0])[1]} x2={toScreen(found.segment[1])[0]} y2={toScreen(found.segment[1])[1]} className="sk-body-snap sk-body-edge" /> : <rect x={p[0] - 5} y={p[1] - 5} width={10} height={10} className="sk-body-snap" />)(toScreen(found.at)))(modelEdgeFor(cursor))}
          {cursor?.onBody && (p => cursor.onBody.kind === 'corner' ? <rect x={p[0] - 5} y={p[1] - 5} width={10} height={10} className="sk-body-snap" /> : <circle cx={p[0]} cy={p[1]} r={4} className="sk-body-snap" />)(toScreen(cursor.onBody.at))}
          {cursor?.midpoint && (p => <g><path d={`M${p[0]} ${p[1] - 8} L${p[0] + 7} ${p[1] + 5} L${p[0] - 7} ${p[1] + 5} Z`} className="sk-mid" /><text x={p[0] + 11} y={p[1] - 6} className="sk-guide-label">midpoint</text></g>)(toScreen(cursor.midpoint))}
          {cursor?.guides?.length > 0 && !cursor.point && (p => <text x={p[0] + 12} y={p[1] - 8} className="sk-guide-label">{cursor.guides.length > 1 ? 'aligned both ways' : cursor.guides[0].axis === 'u' ? 'in line vertically' : 'in line horizontally'}</text>)(toScreen(cursor.world))}
        </>;
      }} />
      {trimShow && <g className="sk-trim-path" pointerEvents="none">
        <polyline points={trimShow.path.map(p => toScreen(p).join(',')).join(' ')} fill="none" stroke="currentColor" strokeDasharray="4 3" opacity="0.7" />
        {trimShow.hits.map(hit => { const [x, y] = toScreen([hit.u, hit.v]); return <circle key={`${hit.edge}:${x}:${y}`} cx={x} cy={y} r={5} fill="none" stroke="var(--sk-bad)" strokeWidth={2} />; })}
      </g>}
      <PatternOrbs orbs={patternOrbs} toScreen={toScreen} onToggle={key => setSkipped(old => toggleSkip(old, key))} />
      {prompt?.pattern && (() => { try { return <PatternArrows centre={selectionCentre(model, selectedEdges())} rule={patternRule(model, selectedEdges(), prompt.text, parameters)} toScreen={toScreen} />; } catch { return null; } })()}
      {(tool === 'move' || tool === 'rotate') && !ask && !draft && <SketchMoveHandles model={model} selection={selection} samples={samples} toScreen={toScreen} toWorld={toWorld} host={host} scale={v.scale} display={displayUnits} parameters={parameters} onResult={(made, at) => toolResult(typeof made === 'function' ? made(live.current.model) : made, at)} />}
    </svg>
    {loupe && <SketchLoupe host={host} store={cursorStore} size={size} zoom={loupeZ} control={loupeControl} />}
    {overGeo && <div className="sk-chip sk-palette-note" role="status" style={{ top: 58 }}>Select over geometry: a box can start on a shape (Shift+T)</div>}
    <SketchStatusChip session={session} title={outlineTitle(solved) || [mechanismNote(model, solved), open && solved.profile_message].filter(Boolean).join('. ') || undefined} status={status} statusTone={statusTone} openNow={openNow} dangling={dangling} picks={picks} />
    <SketchCorner busy={busy} onCancel={requestCancel} onFinish={finish} />
    {outlineAsk && <OutlineAsk ask={outlineAsk} onBack={() => setOutlineAsk(null)} onFinish={() => finish(true)} />}
    {confirmCancel && <DiscardAsk saved={Boolean(session.name || savedAs)} onKeep={() => setConfirmCancel(false)} onDiscard={() => { setConfirmCancel(false); onCancel(); }} />}
    {showsPanel(tool, VARIANTS) && <SketchToolPanel tool={tool} choices={VARIANTS[tool]} polygonModes={POLYGON_MODES} variants={variants} palette={palette} setPalette={setPalette}
      onVariant={(key, id) => { setVariants(old => ({ ...old, [key]: id })); setDraft(null); }} />}{/* SK-017: docked at the left, short labels, the long text as tooltips */}
    {ask && <AskBox key={JSON.stringify(ask.fields.map(field => field.key)) + ask.x} ask={ask} onChange={ask.preview} onCancel={() => { setAsk(null); setAskValues(null); }} onDone={answers => { const made = ask.finish(live.current.model, ask.orbs ? { ...answers, skip: skipped } : answers); if (made?.error) { setProblem(made.error); return; } setAsk(null); setAskValues(null); toolResult(made); }}      // refused: the box stays, with what was typed
      />}
    {panel === 'constrainer' && dockSide(<ConstrainerPanel docked={Boolean(slot)} rows={relationRows(model, constraintRows(model, writeItem), solved, parameters)} selectedNames={[...selection].filter(key => /^[pe]:/.test(key)).map(key => key.slice(2))}
      onHover={row => setRelationHover(row ? row.entities : null)} onClose={() => { setPanel(null); setRelationHover(null); }}
      onRemove={row => { setRelationHover(null); commit({ ...model, items: model.items.filter((_, index) => index !== row.index) }); }}
      onPick={row => { const item = model.items[row.index]; const refs = [item.a, item.b, item.c, item.edge, item.line, ...(item.refs || [])].filter(Boolean); setSelection(new Set(refs.map(ref => edgesOf(model).some(edge => edge.name === ref) ? `e:${ref}` : `p:${ref}`))); }} />)}
    {panel === 'inspect' && dockSide(<InspectPanel docked={Boolean(slot)} solved={solved} checks={checks} use={checkUse} onUse={setCheckUse} say={text => readableStatement(model, text, writeItem, parameters)} onShow={row => { setCheckFocus(row); setSelection(new Set(row.edges.map(name => `e:${name}`))); }} onClose={() => { setPanel(null); setCheckFocus(null); }} onApply={() => command('auto')}
      onCloseGaps={gaps => { commit(closeGaps(live.current.model, gaps)); setInferred(`Closed ${gaps.length} gap${gaps.length === 1 ? '' : 's'}: the ends are one point now. Undo opens ${gaps.length === 1 ? 'it' : 'them'} again.`); }} />)}
    {referenceTool && <div className="sk-prompt" style={{ left: '50%', top: '20%', transform: 'translateX(-50%)' }} role="dialog" aria-label="Linked body geometry">
      <label>{{ derived: 'Sketch to follow', pierce: 'Curve or path', curve: 'Curve or path', datum: 'Axis or line', spot: 'Point' }[referenceTool] || 'Source body'}<input list="sk-body-outputs" value={bodyReference} onChange={event => setBodyReference(event.target.value)} /></label>
      <datalist id="sk-body-outputs">{(referenceTool === 'derived' ? sketchSources : ['pierce', 'curve', 'datum', 'spot'].includes(referenceTool) ? linkable(modelSource, referenceTool, session.name) : solidOutputs).map(ref => <option key={ref} value={ref} />)}</datalist>
      <button type="button" disabled={busy || !bodyReference.trim()} onClick={addReference}>{{ derived: 'Bring the sketch in', include: 'Include linked edges', pierce: 'Mark where it goes through', curve: 'Bring the curve in', datum: 'Bring the line in', spot: 'Bring the point in' }[referenceTool] || 'Intersect linked body'}</button>
      <button type="button" onClick={() => setReferenceTool('')}>Cancel</button>
    </div>}
    {blocks.view}
    {importKind && createPortal(<SketchImportDialog kind={importKind} model={model} onClose={() => setImportKind(null)} onInsert={(rows, said) => {
      commit({ ...addStatements(live.current.model, rows), trueSize: true }); setImportKind(null); setInferred(said);
    }} />, document.body)}
    <input ref={fileInput} type="file" hidden onChange={readFile} aria-hidden="true" tabIndex={-1} />
    {palette.autoFinish && <div className="sk-chip sk-palette-note" role="status">Finish adds AutoConstrain relations</div>}
    {palette.projectProfile && <div className="sk-chip sk-palette-note" role="status" style={{ top: palette.autoFinish ? 30 : undefined }}>Projects as profile</div>}
    {slot ? createPortal(<SketchProperties {...displayOptions} display={displayUnits} docked snap={snapGrid} onSnap={setSnapGrid} labels={showLabels} onLabels={setShowLabels} model={model} selection={selection} solved={solved} parameters={parameters} onChange={commit} onProblem={setProblem} />, slot)
      : <SketchProperties {...displayOptions} display={displayUnits} snap={snapGrid} onSnap={setSnapGrid} labels={showLabels} onLabels={setShowLabels} model={model} selection={selection} solved={solved} parameters={parameters} onChange={commit} onProblem={setProblem} />}
    {problem && !(repair && !refOffer && !keep && problem.startsWith(CONFLICT)) && <div className="sk-bar sk-problem" data-high={noteHigh ? 'on' : undefined} role="alert">{problem}</div>}
    {inferred && !problem && <div className="sk-bar sk-note sk-inferred" data-high={noteHigh ? 'on' : undefined} role="status">{inferred}</div>}
    <div className="sk-viewbar" role="toolbar" aria-label="View" onPointerDown={event => event.stopPropagation()} onPointerUp={event => event.stopPropagation()}>   {/* a click on a button is not a click on the sketch (it placed a point under Fit while a line was drawn) */}
      <button type="button" title="Fit the whole sketch (F)" aria-label="Fit the sketch" onClick={fit}><Maximize size={14} /></button>
      <button type="button" title="Zoom to the selection (Z)" aria-label="Zoom to selection" onClick={zoomToSelection}><ZoomIn size={14} /></button>
      <button type="button" title="Zoom to an area: then drag a box (Shift+Z)" aria-label="Zoom to area" onClick={() => { zoomArea.current = true; setInferred('Zoom to area: drag a box on the sketch. Esc cancels.'); }}><ScanSearch size={14} /></button>
      <button type="button" title="Back to the previous view (Shift+F)" aria-label="Previous view" onClick={previousView}><ViewBack size={14} /></button>
      <button type="button" className={orbit ? 'on' : undefined} aria-pressed={orbit} title={orbit ? 'Normal to the sketch: back to drawing (Esc, Ctrl+8)' : 'Orbit: turn the 3D view to see the sketch on its plane in the part'} aria-label={orbit ? 'Normal to the sketch' : 'Orbit'} onClick={() => setOrbit(!orbit)}>{orbit ? <Crosshair size={14} /> : <Orbit size={14} />}</button>
      {!orbit && <SnapStrip />}
    </div>
    {orbit && <div className="sk-bar sk-orbit-note" role="status">Orbit: drag to turn the view; drag a point to move it on the plane{tool !== 'select' ? ', click to place' : ''}. <button type="button" className="sk-pill done" onClick={() => setOrbit(false)}><Crosshair size={14} />Normal to<kbd>Esc</kbd></button></div>}
    {tool === 'dimension' && <DimLockBadge placing={draft?.placing} cursorStore={cursorStore} />}
    <SketchStatusLine hint={shownHint} placing={tool === 'dimension' ? draft?.placing : null} onMore={setInferred} cursorStore={cursorStore} displayUnits={displayUnits} grid={grid} />
    <PointerLayer store={cursorStore} render={cursor => { const liveChip = liveChipOf(cursor), dragLength = dragLengthOf(cursor); return <>
      {liveChip && !dragLength && cursor && <div className="sk-drag-chip" style={{ left: cursor.x + 14, top: cursor.y - 30 }}>{liveChip}</div>}
      {dragLength && cursor && <div className="sk-drag-chip" style={{ left: cursor.x + 14, top: cursor.y - 30 }}>{dragLength}</div>}</>; }} />
    {contextBar && <SketchContextBar contextBar={contextBar} act={{ applyRelation, commit, live, setSelection, setTool, setDraft, setInferred, p3Command }} />}
    {menu && <div className="scene-context-menu sk-context-menu" role="menu" style={{ position: 'fixed', left: menu.x, top: menu.y }} ref={fitMenu} onContextMenu={event => event.preventDefault()}><SceneMenu items={menu.items} onRun={runMenu} iconFor={item => item.relation ? <RelationIcon name={item.relation} size={15} /> : null} /></div>}
    {refOffer && !keep && <div className="sk-bar sk-keep sk-reference" role="status" title={REFERENCE_MORE}>{REFERENCE_OFFER}
      <button type="button" className="sk-pill done" onPointerDown={event => event.stopPropagation()} onClick={() => {
        const now = live.current.model, tokens = text => text.trim().split(/\s+/).slice(0, -1).join(' ');       // the solver's text has the value where the file has #n
        const index = now.items.findIndex(item => item.t === 'dim' && !item.driven && tokens(writeItem({ ...item, at: undefined, ordinate: undefined })) === tokens(refOffer.text));
        setRefOffer(null);
        if (index < 0) { dismissedOffers.current.add(refOffer.text); setProblem(`Could not find "${refOffer.text}" among the dimensions to make it a reference. Select the repeating dimension and use Make reference from its right-click menu.`); return; }     // never close the offer having done nothing
        const item = now.items[index], fields = dimFields(item);
        commit(addDriven(removeRule(now, index), fields)); setInferred('Made it a reference dimension: it shows the measurement and holds nothing.');
      }}>Make reference</button>
      <button type="button" className="sk-pill" onPointerDown={event => event.stopPropagation()} onClick={() => { dismissedOffers.current.add(refOffer.text); setRefOffer(null); }}>Keep it</button></div>}
    {repair && !refOffer && !keep && <div className="sk-bar sk-keep sk-repair" role="group" aria-label="Ways to resolve the conflict" onPointerDown={event => event.stopPropagation()}>
      <span title={problem || undefined}>The relations cannot all be met. Each of these solves it (point at one to see the result):</span>
      {repair.choices.map(choice => <button key={choice.id} type="button" className={`sk-pill${choice.kind === 'undo' ? ' done' : ''}`} onPointerEnter={() => setRepairPreview(choice)} onPointerLeave={() => setRepairPreview(null)} onFocus={() => setRepairPreview(choice)} onBlur={() => setRepairPreview(null)} onClick={() => applyRepair(choice)}>{choice.label}</button>)}
      <button type="button" className="sk-pill" onClick={() => { repairDismissed.current = repair.culprits.join('|'); setRepair(null); setRepairPreview(null); }}>Fix it myself</button></div>}
    {areasOffered && !(areasOffered.closed && joinedKept) && !repair && !refOffer && !keep && tool === 'select' && <div className="sk-bar sk-keep" role="group" aria-label="Areas of the sketch" onPointerDown={event => event.stopPropagation()}>
      <span>{areasOffered.text}</span>
      <button type="button" className="sk-pill done" onClick={() => setTool('region')}>Choose areas</button>
      {areasOffered.closed ? <button type="button" className="sk-pill" onClick={() => setJoinedKept(true)}>Keep as it is</button>
        : areasOffered.areas.length > 1 && <button type="button" className="sk-pill" onClick={() => commit(useAllAreas(live.current.model, areasOffered.areas))}>Use them all</button>}</div>}
    {keep && <div className="sk-bar sk-keep" role="status">Keep {keep.text} as a dimension?
      <button type="button" className="sk-pill done" onPointerDown={event => event.stopPropagation()} onClick={() => { commit(addDimension(live.current.model, { kind: 'distance', a: keep.a, b: keep.b }, keep.text)); setKeep(null); }}>Keep</button>
      <button type="button" className="sk-pill" onPointerDown={event => event.stopPropagation()} onClick={() => setKeep(null)}>No</button></div>}
    {typed && <TypedHud typed={typed} setTyped={setTyped} finishTyped={finishTyped} cursorStore={cursorStore} size={size} tool={tool} variants={variants} draft={draft} displayUnits={displayUnits} model={model} palette={palette} setPalette={setPalette} />}
    {chipList && <div className="sk-prompt sk-chip-list" role="dialog" aria-label="Relations on this shape" style={{ left: Math.max(8, Math.min(chipList.x - 20, size.w - 260)), top: Math.min(chipList.y, size.h - 40 - chipList.rows.length * 26) }} onPointerDown={event => event.stopPropagation()}>
      {chipList.rows.map((row, index) => { const keys = row.keys || [row.key], on = keys.every(key => selection.has(key)); return <button key={index} type="button" className={on ? 'on' : ''} title="Select this relation (Delete removes it)"
        onClick={event => setSelection(previous => event.shiftKey || event.ctrlKey || event.metaKey ? new Set([...previous, ...keys]) : new Set(keys))}>{row.icon ? <RelationIcon name={row.icon} size={14} /> : <b>{row.mark}</b>} {((name, title) => title.includes('(') || title.includes(` ${name}`) ? title : `${title} ${name}`)(row.owner, String(row.title).split(':')[0])}</button>; })}
    </div>}
    {noteBox && <DimNoteBox key={noteBox.index} at={noteBox} size={size} model={model} unit={boxUnit} onDone={next => { commit(next); setNoteBox(null); }} onCancel={() => setNoteBox(null)} />}
    {prompt && <DimPromptBox prompt={prompt} setPrompt={setPrompt} model={model} parameters={parameters} displayUnits={displayUnits} boxUnit={boxUnit} promptForm={promptForm} promptBox={promptBox} promptName={promptName} dimPreview={dimPreview}
      style={(([left, top]) => ({ left, top }))(promptSpot([prompt.x, prompt.y], size.w ? size : null, promptAvoid, promptSize?.key === promptKey ? promptSize : undefined, undefined, covers))}
      submitPrompt={submitPrompt} cancelPrompt={cancelPrompt} promptKeys={promptKeys} changeKind={changeKind} shownAngle={shownAngle} shownLength={shownLength} setProblem={setProblem} kindChoice={kindChoice} kindPrompt={kindPrompt} />}
  </div>;
}

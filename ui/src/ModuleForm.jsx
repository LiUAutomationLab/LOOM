import { rowOfOtherKind } from './kindRows.js';
import { FAMILY_SIZES, familyChosen, familySizes, lengthUnused } from './standardFamilies.js';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, ChevronRight, Pin, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { toolLabelFor, toolPromptFor } from './toolPrompts.js';
import MateKindTabs from './MateKindTabs.jsx';   // AS-001: Standard / Advanced / Mechanical tabs
import { loosePickText, openPickKind } from './pickRows.js';   // Hands-on HS-14 (2026-12-08)
import { directionMode, loftEnds, vectorIn } from './loftTangentHandles.js';
import { freshPointName, guideFieldsFor, guideHandlesFor, pointEntries, withPointAfter, withoutPoint } from './guideHandles.js';
import { namesIn, plainText } from './plainText.js';
import { pickSortFor, avoidBodiesFor, originAlias, isQuietDefault, countPicks, dropLastPick, lastPick, valueHandleFor, lengthMetres, lengthText, restateLength, addPick, changedBindings, choicesFor, defaultBindings, fitsClickedRadius, directionHintFor, edgeWordMeaning, pickPromptFor, previewOutcome, missingRequired, parseDirectedPicks, pickArrowFor, pickedValue, pickOnlyFor, pickLabelFor, pickLimitFor, nextPickField, pickSnapFor, pointFieldKind, selectorWords, shortClass, toggleWord, withUnit, wordsIn, pickKeepsDirection, pickEntityField, fileAcceptFor, browseTitle, pickSetsFlip, typedFrameRow, axisPickRole, pickSetsAxisEnds, framePickRow, framePickText, typedAxisUnused, flipArrowFor, flippedText } from './moduleCommands.js';
import { PICK_BODIES, bodyFilledByPick, lineOfClick, explodeTrailClick, explodeTrailBodyRow, referenceStepRow, shellNeedsOpening, withExtraChoices, artworkExpression } from './insertGuesses.js';
import PlasticRuleChoice from './PlasticRuleChoice.jsx';
import ReferenceEntities from './ReferenceEntities.jsx';
import { useDisplayUnits } from './documentSettings.js';
import { placementWithUnits } from './placementUnits.js';
import { followedRows, getModelExtent, getModelReach, insertLengths, insertStarts } from './modelScale.js';
import { patternOrbsFor, skipList, toggleInstance, instancePoints, oldSkipInstances, dropOldSkip, orbsFor, featureAnchor, axisFromText, patternFromTrace, placeFromSteps } from './featurePatternOrbs.js';
import { writesPreview } from './commandHints.js';
import MtCode from './MtCode.jsx';
import { flipSign, offsetHint } from './offsetHint.js';
import { secondArrow, secondArrowDrag } from './directionArrows.js';
import { besideOffset, declaredRoleOf, defaultedPartRow, placementAt } from './assemblyInsert.js';
import { groupOn as classGroupOn, groupOfRow, layoutRows, panelGroupsFor, rowShown, toggledValues, withoutUnusedFill } from './extrudeGroups.js';
import DockedPanel from './DockedPanel.jsx';
import KernelError from './KernelError.jsx';
import { fractionLength, lengthEcho } from './format.js';   // Round 3 PF-062
import PlaneConstraints from './PlaneConstraints.jsx';   // Round 3 PF-037
import { recalledValues, rememberValues, rememberedRows } from './lastUsed.js';
import { groupOn, groupValues, groupedNames, groupsFor } from './panelGroups.js';
import { carryRadius, edgeCallouts, edgeRadiusRows, fitRadii, listItems, perEdgeRow, radiusToggleFor, setEdgeRadius } from './multiRadius.js';
import { pickInSpaceFor, regionPlaneFor } from './regionPick.js';
import { edgeDimensionLines, hasEdgeDims } from './edgeDims.js';
import { namedFacePoints } from './faceMarks.js';
import HoleFavourites from './HoleFavourites.jsx';
import { takesFavourites } from './holeFavourites.js';
import { missedPick, setFeaturePanelOpen } from './featurePicking.js';
import { bodyPickRow, frameChanges, instead, isClickMate, mateClickRow, mateRowUnused, mateStepRank, withMateTarget } from './matePicks.js';
import { spaced } from './ribbonMenu.js';
import { api } from './model.js';
import { ruleOverrides, sheetRowWords, withRule } from './sheetRowWords.js';
import { useSheetMeasure } from './sheetMeasure.js';
import { useFastenerFit } from './fastenerFit.js';
import { placementKey, turnsWhilePlacing } from './formPlacementKeys.js';
import { flangeHandleFrom } from './flangeHandle.js';
import { arcCentre, fixedHinge, hingeAxis, hingeFrom } from './arcHandle.js';   // tool guide TG-109: the rotate handle of Place and Place many
import { PLACE_KEY_TO_PORT, placeArrowAnchor, placeDefault, placementPorts, placeTransform, withPlaceRows } from './placeBindings.js';   // a part's place rows (placeDx ... placeAngle) on its own panel, AS-014 follow-up
import { SKETCH_FOR_FEATURE, wantsSketch } from './sketchThenFeature.js';
import HarnessTableButton from './HarnessTable.jsx';   // TR-127: the wires, segments and connectors of a harness as tables
import { HarnessBuilder, LeadButton, PortNameChoices, useRoutePicks } from './RoutePickParts.jsx';   // tool guide batch D: ports, routes and harness nodes by clicks
import { portOnWords } from './routePicks.js';
import { CONSTRUCTION_BODIES, carriedTo, constructionStep, copiedPick, droppedIndex, fillsOwnBodies, makeFirstFor, mateSetClick, nextPickAfter, oneOfMissing, oneOfUnset, planeWithSketch, sketchRowFor } from './constructionInputs.js';   // tool guide batch I (2026-12-09)
import { isShownOutput, materialExpression, moveDirectedPick } from './moduleCommands.js';
import './featureGuide.css';
import { directionSpec, directionChoices, currentDirection, applyDirection, directionRowRole, sketchOfCurve } from './directionControl.js';
import { ghostInputs, ghostKey } from './inputGhost.js';
import { evaluateHint, suggestNext, isNumericType } from './expressionHints.js';
import { plainName, zeroWords } from './plainWords.js';
import { notePreviewSeconds, previewDelay, setLivePreview } from './previewPolicy.js';
import { useSetting } from './useSettings.js';
import { onSetAside } from './panelSave.js';
import { bodyWords, enterStopsAt, firstRow, handleSaysNothing, mateBodyRow, rowChoices, rowNotUsed, splitPrompt, stillNeeded, toolRowName } from './panelRows.js';   // hand-built assembly, 2026-12-13
import { guideStep, isSelectRow, takenSelections, toggleReference, referenceFor, firstMissingSelection, statusPrompt, endControls, wizardStepsFor, wizardPrompt, hasEndControls, isMerged, mergeValue, isReversed, reverseValue, operationChoices, operationValues, operationWord, defaultTarget, valueWords, defaultWords, planeRowsWithSketch } from './featureGuide.js';
import MateKindsList from './MateKindsList.jsx';
import CouplingDriver from './CouplingDriver.jsx';
import { isDriverPort } from './couplingDrivers.js';
import { mateFlipFor, tabFlips } from './mateFlip.js';
import { isMateModule } from './classPresentation.js';
import { trimFlipFor, trimFlipped, trimKeptSide } from './trimFlip.js';
import PlacementRows, { useCoordinateClick } from './PlacementRows.jsx';   // tool guide batch F (2026-12-09)
import { clickRowRole, originFillText, originWantType } from './clickPlacement.js';
import { TRADE_NOTES, needsMoreBodies } from './tradeTools.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

// The rows that take a click on a body (axisAt: points on a round face or rim) also stand for the line the origin's X, Y and Z give (axis): a circular pattern about Z.
const AXIS_LINE_OF = { axisAt: 'axis' };

function HolePositions({ value, units, decimals, onChange }) {
  const picks = parseDirectedPicks(value);
  const [fields, setFields] = useState({}), [problem, setProblem] = useState('');
  useEffect(() => { setFields({}); setProblem(''); }, [value, units]);
  if (!picks) return null;
  const commit = (index, axis, text) => {
    const metres = lengthMetres(text, [], units);
    if (metres === null || !Number.isFinite(metres)) { setProblem('Enter a coordinate with a length unit.'); return; }
    const next = moveDirectedPick(value, index, axis, metres);
    if (next !== null) { setProblem(''); onChange(next); }
  };
  return <div className="hole-positions" role="group" aria-label={t('Hole positions')}>
    {picks.map((pick, index) => <div key={index} className="hole-position">
      <small>{t('Hole')} {index + 1}</small>
      {['X', 'Y', 'Z'].map((label, axis) => {
        const key = `${index}-${axis}`;
        return <label key={label}>{label}<input aria-label={`Hole ${index + 1} ${label}`} value={fields[key] ?? lengthText(pick.point[axis], units, decimals)}
          onChange={event => setFields(previous => ({ ...previous, [key]: event.target.value }))}
          onBlur={event => { if (fields[key] !== undefined) commit(index, axis, event.target.value); }}
          onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); event.stopPropagation(); event.currentTarget.blur(); } }} /></label>;
      })}
    </div>)}
    {problem && <p role="alert">{problem}</p>}
  </div>;
}

// Multiple radius (Audit PF-007): one radius box per picked edge, in pick order; the same boxes stand beside the edges in the 3D view.
function EdgeRadii({ at, radii, fallback, onCommit }) {
  const rows = edgeRadiusRows(at, radii, fallback);
  const [fields, setFields] = useState({});
  useEffect(() => { setFields({}); }, [at, radii]);
  return <div className="edge-radii" role="group" aria-label={t('Radius of each edge')}>
    {rows.map(row => <label key={row.index} className="edge-radius"><small>{t('Edge')} {row.index + 1}</small>
      <input aria-label={`Edge ${row.index + 1} radius`} value={fields[row.index] ?? row.shown} spellCheck={false}
        onChange={event => setFields(previous => ({ ...previous, [row.index]: event.target.value }))}
        onBlur={event => { if (fields[row.index] !== undefined) onCommit(row.index, event.target.value); }}
        onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); event.stopPropagation(); event.currentTarget.blur(); } }} /></label>)}
    <p className="step-hint">{t('One radius per edge.')} <InfoTip about={t('the radii')}>{t('The boxes beside the edges in the 3D view set them too.')}</InfoTip></p>
  </div>;
}

// Edit Feature / Insert Feature: one row per input of the module's MT class. In edit mode each row shows the
// expression bound now and only changes are sent; in insert mode every filled row is sent with the new
// module's name. Inputs offer matching references (outputs of other modules, parameters) as suggestions.
// Typing `width = 40 mm` in a row creates the parameter `width` and binds it.
// The allowed range of a field is a tooltip on its box, not a line of its own under it.
const rangeOf = row => (row.domain?.min !== undefined ? `allowed: ${row.domain.min} to ${row.domain.max}` : undefined);

const KIND_HEIGHT = { group: null, height: 0 };     // the tallest form of the kinds group last shown (see kindHeight)
// whether a panel's preview is on its way: the workspace greys the model's numbers meanwhile (LibraryWorkspace, mt-model-updating)
const busyPreview = busy => window.dispatchEvent(new CustomEvent('mt-preview-busy', { detail: { busy } }));
// A panel whose preview is in the source: the draft autosave waits (it saved a leftover preview module, and a recovered draft held an extra base flange)
window.mtPreviewing = window.mtPreviewing || 0;
const previewingSource = delta => { window.mtPreviewing = Math.max(0, window.mtPreviewing + delta); window.dispatchEvent(new CustomEvent('mt-preview-source', { detail: { count: window.mtPreviewing } })); };

// A field's name read as words: seedOnly -> Seed only, spacing2 -> Spacing 2, endCondition -> End condition (the MT name stays in the code view).
export const fieldLabel = plainName;   // plainWords.js: one reader of MT names (Audit X-004)

// The field a face click also fills with the body it landed on, by class and pick field (a pick named `at` fills `solid` when the class has one).
// The mates and joints: the click on the part fills the part, the click on the parent fills the parent (Mate many: the part of its list the click is on).
const MATE_BODIES = { fromPoint: 'solid', toPoint: 'parent' };
// A weld's seam edge fills `solid` when no face was clicked first (the edge alone places the weld); after the faces it leaves the bodies they set.
const WELD_BODIES = { faceA: 'solid', faceB: 'other', seam: 'solid' };
const BODY_KEPT_AFTER = { seam: 'faceA' };
// The module a click's body came from, unless it is the tool being filled in (its own preview): null then, and the body row keeps its value.
export const ownResultOr = (clicked, own) => (clicked && clicked !== own ? clicked : null);
const BODY_OF_PICK = { GussetAtFaces: { faceA: 'solid', faceB: 'other' }, WeldBeadAtFaces: WELD_BODIES, IntermittentWeldAtFaces: WELD_BODIES, CamFollower: { followerAt: 'solid' }, PathMate: { fromPoint: 'solid', pathAt: 'pathSolid' }, Extrude: { fromAt: 'fromSolid', alongAt: 'alongSolid' }, MateSolids: { fromPoint: 'fromSolid', toPoint: 'parent' },
  ...Object.fromEntries(['MateSolid', 'MateFaces', 'Constrain', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint'].map(name => [name, MATE_BODIES])),
  ...CONSTRUCTION_BODIES, ...PICK_BODIES };   // Align, Fillet solids, Surface intersection, Blend surface: each face click fills its own body (TG re-check batch C, insertGuesses.js)

// Browse beside a field that names a library file (Import STEP, From DXF, Insert mesh ...): the chosen file is sent to the Studio, kept in the open model's project
// folder (reference/) and the field gets its library path as an MT string. Typing a path in the field still works.
export function uploadReference(file, sourcePath) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open('POST', '/api/library/reference/upload');
    request.setRequestHeader('X-File-Name', encodeURIComponent(file.name));
    request.setRequestHeader('X-Source-Path', encodeURIComponent(sourcePath || ''));
    request.setRequestHeader('X-MT-Transport', 'shared-workspace-v1');
    request.onerror = () => reject(new Error('The file could not be sent'));
    request.onload = () => {
      let reply = {};
      try { reply = JSON.parse(request.responseText); } catch { /* not JSON */ }
      if (request.status !== 200 || !reply.path) reject(new Error(reply.error || 'The file was refused')); else resolve(reply);
    };
    request.send(file);
  });
}

function BrowseFile({ row, accept, sourcePath, onChosen }) {
  const input = useRef(null), [busy, setBusy] = useState(false), [note, setNote] = useState('');
  const choose = async event => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    setBusy(true); setNote('');
    try { const reply = await uploadReference(file, sourcePath); onChosen(JSON.stringify(reply.path)); setNote(reply.reused ? `${reply.path} (already in the project)` : `Kept as ${reply.path}`); }
    catch (failure) { setNote(failure.message); }
    finally { setBusy(false); }
  };
  return <><button type="button" className="module-word mf-browse" disabled={busy || !sourcePath} title={browseTitle(sourcePath, accept)}
    onClick={() => input.current?.click()}>{busy ? t('Sending…') : t('Browse…')}</button>
    <input ref={input} type="file" hidden accept={accept} aria-label={t('{name} file', { name: row.name })} onChange={choose} />
    {note && <small className="mf-browse-note" role="status">{note}</small>}</>;
}

export default function ModuleForm({ module, mode = 'edit', describe, moduleOfObject, suggestWords, suggestions = [], onSubmit, onCancel, onPreview, onRevert, onCommand, currentSource, sourcePath, kinds = [], onKind }) {
  const inserting = mode === 'insert';
  const [activate, setActivate] = useState(false);
  const [configuration, setConfiguration] = useState('');
  const [placement, setPlacement] = useState({});
  const [placeFocus, setPlaceFocus] = useState('');   // the Component placement value last opened (dx, dy, dz, angle): its handle is in the 3D view
  const [placeOnFace, setPlaceOnFace] = useState(false);   // the next click on a face places the inserted part there (AS-012)
  const namedMaterial = /(?:^|\.)AssignMaterial$/.test(module.class);
  const [materials, setMaterials] = useState([]);
  useEffect(() => {
    if (!namedMaterial) return undefined;
    let cancelled = false;
    api('/api/materials').then(result => { if (!cancelled) setMaterials(result.materials || []); }).catch(() => {});
    return () => { cancelled = true; };
  }, [namedMaterial]);
  // Sheet-metal rows say what the build uses: the rule's values, the sheet's bend radius, the hem gap an empty row means (hands-on HS-05/06/10)
  const sheetPanel = /(^|\.)SheetMetal\./.test(module.class), [sheetRules, setSheetRules] = useState({});
  useEffect(() => {
    if (!sheetPanel) return undefined;
    let cancelled = false;
    api('/api/p6/rules?pack=sheet_rules').then(result => { if (!cancelled) setSheetRules(Object.fromEntries((result.rules || []).map(rule => [rule.name, rule.values]))); }).catch(() => {});
    return () => { cancelled = true; };
  }, [sheetPanel]);
  // The panel belongs to its document: while another design tab is in front (this one is hidden, still mounted with what was typed), it listens to nothing and sends nothing to the 3D view.
  const [visible, setVisible] = useState(true);
  const mergeTarget = useRef(undefined);   // the body a merged result joins: chosen when the panel opens, before a live preview adds this feature's own solid to the list
  if (mergeTarget.current === undefined) mergeTarget.current = defaultTarget(suggestions);
  const [info, setInfo] = useState(null), [values, setValues] = useState(module.startValues || module.bindings || {}), [name, setName] = useState('');
  const sheetMeasured = useSheetMeasure(module.class, values, currentSource, sourcePath);   // audit SM-024: Convert to sheet metal's measured thickness
  // the bodies there were when the panel opened: an inserted tool's preview (hole_1, named by the server, not here) comes later and is no body to work on
  const bodiesAtOpen = useRef(suggestions);
  // A part inserted into an assembly lands beside what is already there (20 mm past it along X), not on top of it at the origin, where the
  // parts overlapped and their faces could not be told apart for a mate. The offset is shown in the placement and can be changed.
  // The offset clears the new part's own size too (HA-09): it is set from the assembly's extent at once, then from the part's box when the
  // server has it (part.bounds), unless it was typed meanwhile.
  useEffect(() => {
    const box = window.mtModelBox;
    if (!inserting || !info?.component || !box || declaredRoleOf(currentSource?.() ?? '') !== 'Assembly') return undefined;
    const guess = besideOffset(box); let gone = false;
    setPlacement(old => (old.dx || old.dy || old.dz) ? old : { ...old, dx: guess });
    Promise.resolve(onCommand?.('part.bounds', { class: module.class })).then(result => {
      const better = besideOffset(box, result?.bounds);
      if (gone || !result?.bounds || better === guess) return;
      setPlacement(old => (old.dx === guess && !old.dy && !old.dz ? { ...old, dx: better } : old));
    }).catch(() => {});
    return () => { gone = true; };
  }, [inserting, info?.component]);   // eslint-disable-line react-hooks/exhaustive-deps
  // A weld at faces stops at the model's other bodies (a gusset in the corner): inserting one fills `avoid` with them, as the model stood when
  // the panel opened (before a live preview adds this weld's own bead to the list), until the row is opened or changed by hand.
  const avoidFrom = useRef(undefined);
  if (avoidFrom.current === undefined) avoidFrom.current = suggestions;
  const { units, decimals, angles, dual, fractions } = useDisplayUnits();
  useEffect(() => { if (!visible) return undefined; setFeaturePanelOpen(true); return () => setFeaturePanelOpen(false); }, [visible]);   // not while another design tab is in front: a click there would not select     // the Browser tree now picks into this panel
  // The document's units can change while the panel is open (Browser > Document Settings > Units): the lengths typed here follow.
  const lastUnits = useRef(units);
  useEffect(() => {
    if (lastUnits.current === units) return;
    lastUnits.current = units;
    setValues(previous => Object.fromEntries(Object.entries(previous).map(([port, text]) => [port, restateLength(text, units)])));
  }, [units]);
  // What is sent: a bare number typed into a Length or Angle field gets its unit (the document's units, or degrees). The fields keep what was typed.
  const textNames = useMemo(() => namesIn(suggestions), [suggestions]);
  const sent = useMemo(() => { const types = Object.fromEntries((info?.parameters || []).map(row => [row.name, row.type])); return Object.fromEntries(Object.entries(values).map(([port, text]) => [port, namedMaterial && port === 'material' ? materialExpression(text, module.bindings?.material) : plainText(withUnit(originAlias(artworkExpression(module.class, port, text), types[port]), types[port], units), types[port], textNames, module.bindings?.[port])])); }, [values, info, units, namedMaterial, module.bindings, textNames]);
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [expose, setExpose] = useState(inserting ? true : Boolean(module.exposed));
  const [previewError, setPreviewError] = useState('');   // why the last live preview failed (cleared by a change or a preview that works)
  const [active, setActive] = useState(module.openRow || ''), [picked, setPicked] = useState('');   // openRow: the row a caller opens first (the Browser's Place...)
  useEffect(() => { if (active) setPlaceFocus(''); }, [active]);   // a row opened: the Component placement handle gives way to the row's
  const [pinned, setPinned] = useState(false);   // audit PF-053: the edit panel's pushpin keeps it open after OK, as SolidWorks' Keep Visible
  const routePicks = useRoutePicks({ className: module.class, rows: info?.parameters || [], active, values, setValues, setActive, setPicked, moduleOfObject, suggestions, visible, units, decimals });   // tool guide batch D
  // A value the panel guessed (the model's newest output of that type) until the row is opened or the value changed: shown as "guessed:
  // check it", not done, so a wrong guess does not look finished (a Gusset's three points came from unrelated points and every row was ticked)
  const looked = useRef(new Set());
  if (active) looked.current.add(active);   // the field being filled, and what the last click in the 3D view did
  useEffect(() => {    // a weld's avoid list follows the bodies welded (see avoidFrom) until it is opened by hand
    if (!inserting || !info || looked.current.has('avoid') || !(info.parameters || []).some(row => row.name === 'avoid')) return;
    const bodies = avoidBodiesFor(module.class, avoidFrom.current, values);
    if ((bodies || '') !== String(values.avoid ?? '')) setValues(previous => ({ ...previous, avoid: bodies || '' }));
  }, [info, values.solid, values.other]);   // eslint-disable-line react-hooks/exhaustive-deps
  // The inputs a tool reads are drawn faded while its panel is open (2026-11-24): Thicken's surface (the tool takes its place as a model output,
  // so without this the surface being thickened is not seen at all), and a loft's sections, a sweep's path: curves and profiles (inputGhost.js)
  const ghostItems = ghostInputs(info?.parameters || [], values), ghostItemsKey = ghostKey(ghostItems);
  useEffect(() => {
    if (!visible || !ghostItems.length || !currentSource || !sourcePath) return undefined;
    let gone = false, source = '';
    try { source = currentSource() || ''; } catch { return undefined; }
    if (!source) return undefined;
    api('/api/library/input-ghost', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source, items: ghostItems }) })
      .then(result => { if (!gone) window.dispatchEvent(new CustomEvent('mt-input-ghost', { detail: { meshes: result?.meshes || (result?.mesh ? [result.mesh] : []), curves: result?.curves || [] } })); })
      .catch(() => {});
    return () => { gone = true; window.dispatchEvent(new CustomEvent('mt-input-ghost', { detail: null })); };
  }, [ghostItemsKey, visible, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  // A new Extrude surface on a sketch goes square to the sketch (as CATIA's Extrude does) until the Direction is chosen by hand
  useEffect(() => {
    const spec = directionSpec(info?.parameters || [], info?.class);
    if (!inserting || !spec?.from || looked.current.has('direction') || !sketchOfCurve(values.curve)) return;
    if (currentDirection(spec, values) === 'sketch') return;
    setValues(previous => ({ ...previous, ...applyDirection(spec, 'sketch', previous) }));
  }, [info, values.curve]);   // eslint-disable-line react-hooks/exhaustive-deps
  // A click on an object in the 3D view (LibraryWorkspace sends `mt-object-picked` with the module that made it) fills the field being edited
  // with that module's output of the field's type, then moves to the next empty required field.
  useEffect(() => {
    if (!visible) return undefined;
    const rows = info?.parameters || [];
    const fill = (row, value) => {
      const next = { ...values, [row.name]: value, ...planeWithSketch(module.class, row.name, value) };   // a web's sketch brings its plane (tool guide TG-158)
      setValues(next); setPicked(`${row.name} = ${value}`);
      const picks = rows.find(item => item.name === 'at' && pickOnlyFor(module.class, 'at'));   // Fillet, Chamfer, Press pull ...: once the solid is chosen, the edges or faces are picked next, by clicking them
      const following = picks && row.name !== 'at' && String(next.solid ?? '').trim() && !String(next.at ?? '').trim() ? picks
        : rows.find(item => item.name !== row.name && item.required && !item.default && !String(next[item.name] ?? '').trim());
      if (following && !needsMoreBodies(module.class, row.name, value)) { setActive(following.name); setTimeout(() => document.querySelector(`.module-form input[aria-label="${following.name} expression"]`)?.focus(), 0); }
    };
    const onPick = event => {
      const row = rows.find(item => item.name === active) || rows[0], from = event.detail?.module;
      if (!row || !from) return;
      if (!inserting && from === module.name) { setPicked(`${module.name} is the feature being edited.`); return; }     // it cannot use itself
      const trail = explodeTrailClick(module.class, from, suggestions);   // Explode trail: the exploded part clicked fills both of its rows (TG-102)
      if (trail) { setValues(previous => ({ ...previous, ...trail })); setPicked(`exploded = ${trail.exploded}, solid = ${trail.solid}`); return; }
      const found = lineOfClick(row, from, suggestions) || referenceFor(from, row.type, suggestions, event.detail?.output);   // a bend line: the line drawn in the sketch clicked (TG-053)
      if (!found) { setPicked(`${from} has no ${row.type || 'matching'} output for ${row.name}.`); return; }
      const result = toggleReference(found, row.type, values[row.name]);   // a List field adds the click to its list; a click on what is already chosen takes it out
      if (result.removed) { setValues(previous => ({ ...previous, [row.name]: result.value })); setPicked(`${from} taken out of ${row.name}`); return; }
      fill(row, result.value);
    };
    const onOrigin = event => {   // a click on the origin item the 3D view lit up for this field: Origin.XY, Origin.Z, Origin.O
      let row = rows.find(item => item.name === active) || rows[0];
      const line = row && AXIS_LINE_OF[row.name] && rows.find(item => item.name === AXIS_LINE_OF[row.name] && item.type === 'Line');       // the pick row of a circle takes an origin axis as its axis line
      if (line) row = line;
      const text = row && event.detail?.name ? originFillText(row.type, event.detail.name) : null;   // Rectangle's plane: "XY" (TG-176)
      if (text) fill(row, text);
    };
    window.addEventListener('mt-object-picked', onPick); window.addEventListener('mt-origin-picked', onOrigin);
    return () => { window.removeEventListener('mt-object-picked', onPick); window.removeEventListener('mt-origin-picked', onOrigin); };
  }, [info, active, values, suggestions, visible]);
  // The 3D view lights up the origin item this field takes (a Point, a Line or a Plane) and lets a click on it fill the field.
  useEffect(() => {
    const row = (info?.parameters || []).find(item => item.name === active) || info?.parameters?.[0];
    const line = row && AXIS_LINE_OF[row.name] && (info?.parameters || []).find(item => item.name === AXIS_LINE_OF[row.name] && item.type === 'Line');
    if (visible) window.dispatchEvent(new CustomEvent('mt-origin-want', { detail: { type: originWantType((line || row)?.type) } }));
  }, [info, active, visible]);
  useEffect(() => () => { window.dispatchEvent(new CustomEvent('mt-origin-want', { detail: { type: null } })); }, []);
  useEffect(() => {
    let cancelled = false;
    describe(module.class).then(result => { if (!cancelled) setInfo(withPlaceRows(withMateTarget(module.class, withExtraChoices(module.class, result)), { inserting, bindings: module.bindings, wanted: module.openGroup === 'place' })); }).catch(failure => { if (!cancelled) setError(failure.message); });
    return () => { cancelled = true; };
  }, [module.class, describe]);
  // A click that opens a row folds the one above it, so the second press of a double-click landed on whatever had moved under the pointer (a tick
  // box, hand-built stand 2026-12-13). A repeated press counts only where the first one did.
  const firstPress = useRef(null);
  const holdRepeatedClick = event => {
    const spot = event.target.closest?.('button, input, select, textarea, label, .step-row') || event.target;
    if (event.detail <= 1) { if (event.type === 'mousedown') firstPress.current = spot; return; }
    const first = firstPress.current;
    if (first && first !== spot && !first.contains(spot) && !spot.contains(first)) { event.preventDefault(); event.stopPropagation(); }
  };
  const filledSizes = useRef({});           // the sizes the panel put in by itself: those of rows it does not show are not written
  const recalledRows = useRef(new Set());   // the rows filled with the values the last feature of this type was given (Audit PF-011)
  // Inserting: lengths whose class default is far out of proportion to the model (a 1 m extrude on a 10 mm plate) start at a size that suits it, and a feature that takes picks
  // (Fillet, Chamfer ...) opens with its edges field ready, so a click on the model is the first thing it expects.
  useEffect(() => {
    if (!inserting || !info || info.component) return;
    setValues(previous => {
      // the values the last feature of this type was given fill the rows that opened empty, before any size is worked out from the model (Audit PF-011)
      const recalled = recalledValues(module.class, rememberedRows(info.parameters || [], port => Boolean(pickOnlyFor(module.class, port))), previous, undefined, text => restateLength(text, units));
      Object.keys(recalled).forEach(port => recalledRows.current.add(port));
      const next = { ...previous, ...recalled };
      // a zero amount stays empty (its placeholder says the default) and is not written
      const lengths = (info.parameters || []).filter(row => row.type === 'Length' && !String(next[row.name] ?? '').trim() && row.default && !isQuietDefault(row));
      const sizes = insertLengths(module.class, lengths.map(row => ({ name: row.name, metres: lengthMetres(String(row.default), [], 'm') })), getModelReach());   // a Box starts at 50 mm, not its class default of 1 m
      for (const row of lengths) {
        if (!(row.name in sizes)) continue;      // a joint limit or a stock length: its class default is written as it stands
        const size = sizes[row.name];
        next[row.name] = size !== null ? lengthText(size, units, decimals) : restateLength(String(row.default), units);   // a class default of 0.005 m is written as 5 mm when the file works in mm
        filledSizes.current[row.name] = next[row.name];
      }
      // start values that are not lengths (an Angle plane at 45 deg, TG-193): only into a row of the class that opened empty
      for (const [port, text] of Object.entries(insertStarts(module.class))) if ((info.parameters || []).some(row => row.name === port) && !String(next[port] ?? '').trim()) next[port] = text;
      return next;
    });
  }, [info]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Editing: lengths a feature holds as 0.005 m are shown in the document's unit (5 mm); only a change of the number counts as an edit.
  const shownBindings = useMemo(() => {
    const lengths = new Set((info?.parameters || []).filter(row => row.type === 'Length').map(row => row.name));
    return Object.fromEntries(Object.entries(module.bindings || {}).map(([port, text]) => [port, lengths.has(port) ? restateLength(text, units) : text]));
  }, [module.bindings, info, units]);
  useEffect(() => { if (!inserting && info) setValues(previous => ({ ...previous, ...Object.fromEntries(Object.entries(shownBindings).filter(([port]) => previous[port] === module.bindings?.[port])) })); }, [info, units]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Show a new solid result by default. The server retargets consumed outputs, so
  // a finishing operation replaces its input without drawing duplicate bodies.
  // a surface too: Extrude surface was inserted unshown (2026-11-24); a sub-assembly of several parts through its parts port (`shown`, HA-07)
  const showable = Boolean(info?.shown) || (info?.outputs || []).filter(isShownOutput).length === 1;
  useEffect(() => { if (info) setExpose(inserting ? showable : Boolean(module.exposed)); }, [info]);   // eslint-disable-line react-hooks/exhaustive-deps
  const exposeChanged = !inserting && showable && expose !== Boolean(module.exposed);      // editing can show or hide the result in 3D too
  // While a point field has focus, clicking an edge or face in the 3D view adds a point there (the viewer shows a dot under the cursor).
  // a Mate's Part or Parent row open: a face click fills that side's face and its part in one (Hands-on HA-12, matePicks.js)
  const pickTarget = (info?.parameters || []).find(row => row.name === (bodyPickRow(module.class, active) || active) && pointFieldKind(row.type)) || null;
  const [under, setUnder] = useState(''), [missed, setMissed] = useState('');   // missed: what to click instead, at the open row, after a click that named nothing (GAP-079)
  useEffect(() => { setMissed(''); }, [active, values]);
  useCoordinateClick({ cls: module.class, active, visible, pickTarget, setValues, setActive, setPicked, units, decimals });   // a point, a tube end, a centre: a click fills x, y, z (TG-168 ...)
  // A fillet carries on along every edge that continues smoothly from a picked one (tangentChain, on by default; Open CASCADE always does it): the viewer lights that
  // whole run for each pick and says how many edges it holds, so the extra edges are seen before the fillet is applied, not after.
  const reach = module.class === 'Geometry.Operations.FilletEdges' && pickTarget?.name === 'at' && !/^\s*false\s*$/i.test(String(values.tangentChain ?? ''));
  const reachBefore = useRef(reach);
  useEffect(() => {   // tangentChain switched after picking: the lit runs and the "rounds 8 edges" note no longer hold (the live preview shows what is rounded now)
    if (reachBefore.current === reach) return;
    reachBefore.current = reach;
    setPicked(previous => (/ It rounds \d+ edges/.test(previous) ? '' : previous));
    window.dispatchEvent(new CustomEvent('mt-pick-count', { detail: { count: 0 } }));
  }, [reach]);
  useEffect(() => {
    if (!pickTarget || !visible) return undefined;
    window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: true, reach, only: pickSortFor(module.class, pickTarget.name), arrow: pickArrowFor(module.class, pickTarget.name), snap: pickSnapFor(module.class, pickTarget.name), skipNew: axisPickRole(module.class, pickTarget.name) === 'step', plane: regionPlaneFor(module.class, pickTarget.name, values, window.mtGuideTrace),
      space: pickInSpaceFor(module.class, pickTarget.name) ? { at: lastPick(values[pickTarget.name]) } : null } }));   // plane: a region of the sketch clicked on its own plane (Audit PF-022); space: a click off the model is a point in space (TG-254)
    const onHover = event => setUnder(event.detail ? `${event.detail.kind} at ${event.detail.point.map(value => (value * 1000).toFixed(2)).join(', ')} mm` : '');
    const onMissed = event => { const text = missedPick(event.detail?.want, event.detail?.mode); if (text) setMissed(text); };   // a click that named nothing is answered (GAP-079)
    window.addEventListener('mt-point-hover', onHover); window.addEventListener('mt-pick-missed', onMissed);
    return () => { window.removeEventListener('mt-point-hover', onHover); window.removeEventListener('mt-pick-missed', onMissed); window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: false } })); setUnder(''); };
  }, [reach, pickTarget?.name, visible]);
  // TG-254: a row of measured points (Fit curve ...): the plane a click in space lands on goes through the row's last point, so it follows each click
  const spaceRow = pickTarget && visible && pickInSpaceFor(module.class, pickTarget.name) ? pickTarget.name : null, spaceText = spaceRow ? values[spaceRow] : '';
  useEffect(() => { if (spaceRow) window.dispatchEvent(new CustomEvent('mt-pick-space', { detail: { at: lastPick(spaceText) } })); }, [spaceRow, spaceText]);
  useEffect(() => {   // Place on a face (Audit AS-012, 2026-12-08): one click on a face of the assembly puts the part's origin there
    if (!placeOnFace || !visible || pickTarget) return undefined;
    window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: true, only: 'face' } }));
    const onPoint = event => { setPlacement(old => placementAt(event.detail?.point, old)); setPlaceOnFace(false); };
    window.addEventListener('mt-point-picked', onPoint);
    return () => { window.removeEventListener('mt-point-picked', onPoint); window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: false } })); };
  }, [placeOnFace, visible, pickTarget?.name]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Audit SM-003 (2026-12-08): an Edge flange's bend arrow stays at the last edge clicked and is a button there: the view sends `mt-flange-flip-click`
  // and `flip` turns over; the view is told the flip so the arrow points the way the flange will now bend.
  const mateFlip = mateFlipFor(module.class), flipArrow = flipArrowFor(module.class) || mateFlip, flipText = String(values.flip ?? '');   // a mate's flip too (AS-011)
  const matePicked = Boolean(String(values.fromPoint ?? '').trim() || String(values.toPoint ?? '').trim());
  useEffect(() => {
    if (!flipArrow || !visible) return undefined;
    if (mateFlip && !matePicked) { window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: null })); window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: { flip: false, mate: true } })); return undefined; }   // no pick left: no arrow either, until the next one
    window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: { flip: /^\s*true\s*$/i.test(flipText), ...(mateFlip ? { mate: true } : {}) } }));
    return undefined;
  }, [flipArrow, flipText, visible, matePicked]);
  useEffect(() => {
    if (!flipArrow || !visible) return undefined;
    const onFlip = () => setValues(previous => ({ ...previous, flip: flippedText(previous.flip) }));
    window.addEventListener('mt-flange-flip-click', onFlip);
    return () => { window.removeEventListener('mt-flange-flip-click', onFlip); window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: null })); };
  }, [flipArrow, visible]);
  useEffect(() => (mateFlip && visible ? tabFlips(() => setValues(previous => ({ ...previous, flip: flippedText(previous.flip) }))) : undefined), [mateFlip, visible]);   // Tab in the view flips a mate (AS-011)
  // While a mate's panel is open the view shows how its part can still move (dofTriad.js), also with View options > How a part can move off.
  const matePart = isMateModule(module) ? /^\s*(\w+)/.exec(String(values.solid ?? ''))?.[1] || '' : null;
  useEffect(() => {
    if (matePart === null || !visible) return undefined;
    window.dispatchEvent(new CustomEvent('mt-mate-panel', { detail: { part: matePart } }));
    return () => window.dispatchEvent(new CustomEvent('mt-mate-panel', { detail: null }));
  }, [matePart, visible]);
  // TG-246 (2026-12-09): Trim by plane's flip arrow. The view draws it on the cutting plane toward the kept side (trimFlip.js); a click on it keeps
  // the other side: keep turns over and keepAt (which wins over keep) is cleared. The plane is read from the last build's trace.
  const trimFlip = trimFlipFor(module.class);
  const trimPlane = trimFlip ? (() => { const [owner, port] = String(values.plane ?? '').trim().split('.'); const trace = Array.isArray(window.mtGuideTrace) ? window.mtGuideTrace : [];
    return owner && port ? trace.find(item => String(item?.instance_path || '').split('.').pop() === owner)?.outputs?.[port] : null; })() : null;
  const trimBounds = trimFlip ? (() => { const [owner, port] = String(values.solid ?? '').trim().split('.'); const trace = Array.isArray(window.mtGuideTrace) ? window.mtGuideTrace : [];
    return owner && port ? trace.find(item => String(item?.instance_path || '').split('.').pop() === owner)?.outputs?.[port]?.bounds : null; })() : null;
  const trimSide = trimFlip ? trimKeptSide(trimPlane, values, trimBounds) : null;
  const trimKey = trimSide ? [...trimSide.position, ...trimSide.direction].map(part => part.toFixed(6)).join() : '';
  useEffect(() => {
    if (!trimFlip || !visible) return undefined;
    window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: trimSide ? { flip: false, at: { position: trimSide.position, direction: trimSide.direction } } : null }));
    return undefined;
  }, [trimFlip, trimKey, visible]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!trimFlip || !visible) return undefined;
    const onFlip = () => { setValues(previous => ({ ...previous, ...trimFlipped(trimPlaneRef.current, previous) })); setPicked('The other side is kept (arrow clicked in the 3D view)'); };
    window.addEventListener('mt-flange-flip-click', onFlip);
    return () => { window.removeEventListener('mt-flange-flip-click', onFlip); window.dispatchEvent(new CustomEvent('mt-flange-flip-state', { detail: null })); };
  }, [trimFlip, visible]);   // eslint-disable-line react-hooks/exhaustive-deps
  const trimPlaneRef = useRef(null);
  trimPlaneRef.current = trimPlane;
  // Plane-and-length features (Extrude, Rib, Base flange, Emboss): tell the workspace which plane and length are typed, so the 3D view can draw the way it will grow.
  const hint = directionHintFor(module.class);
  const hintPlane = hint ? String(values[hint.plane] ?? '').trim() : '', hintTyped = hint ? String(values[hint.length] ?? (info?.parameters || []).find(row => row.name === hint.length)?.default ?? '') : '';
  const hintLength = hint?.reverse && isReversed(values[hint.reverse]) ? flipSign(hintTyped) : hintTyped;   // Extrude turns by its Reverse button, not by a negative depth
  const hintTwo = secondArrow(hint, values, info?.parameters);   // PF-032: { mid } or { length } of Direction 2, or null (directionArrows.js)
  useEffect(() => {
    if (!hint || !visible) return undefined;
    window.dispatchEvent(new CustomEvent('mt-direction-hint', { detail: { plane: hintPlane, length: hint.signed ? hintLength : '', anyLength: hintLength, units, ...(hintTwo || {}) } }));
    return () => window.dispatchEvent(new CustomEvent('mt-direction-hint', { detail: null }));
  }, [Boolean(hint), hintPlane, hintLength, units, visible, JSON.stringify(hintTwo), valueHandleFor(module.class, active)?.field]);   // a draft angle's ring takes the arrow's place while its box is edited, and gives it back after (PF-032)
  // Dragging the arrow's tip in the 3D view sets the length field (Extrude distance, Rib depth, ...) in the document's units; a feature that only grows
  // one way cannot go negative.
  const unitsNow = useRef({ units, decimals }); unitsNow.current = { units, decimals };
  const valuesNow = useRef(values); valuesNow.current = values;
  // A size with a handle in the view (a Fillet radius, a Shell thickness): the ring sits at the last edge clicked, or on top of the model, and dragging it sets the field.
  // The Insert panel's Component placement box (2026-12-09): the value last opened there has the place rows' handle (an arrow along X, Y or Z, the
  // ring round the vertical axis), read from and written to the box through the port names (placeBindings.js placementPorts)
  const placeField = inserting && info?.component && placeFocus ? PLACE_KEY_TO_PORT[placeFocus] || '' : '';
  const sizeHandle = placeField ? valueHandleFor(module.class, placeField) : valueHandleFor(module.class, active);
  const handleValues = placeField ? placementPorts(placement) : values;
  const writeHandle = placeField ? change => setPlacement(old => ({ ...old, ...placeTransform(change(placementPorts(old))) })) : setValues;
  const sizeText = sizeHandle ? String(handleValues[sizeHandle.field] ?? '').trim() || String((info?.parameters || []).find(row => row.name === sizeHandle.field)?.default ?? placeDefault(sizeHandle.field)) : '';
  const sizeValue = sizeHandle ? (sizeHandle.unit === 'count' ? (/^\s*\d+\s*$/.test(sizeText) ? parseInt(sizeText, 10) : null) : sizeHandle.unit === 'scale' ? (/^\s*\d+(?:\.\d+)?\s*$/.test(sizeText) ? parseFloat(sizeText) : null) : sizeHandle.unit === 'deg' ? (() => { const match = /^\s*(-?\d+(?:\.\d+)?)\s*(deg|rad|°)?\s*$/i.exec(sizeText); return match ? (/rad/i.test(match[2] || '') ? parseFloat(match[1]) * 180 / Math.PI : parseFloat(match[1])) : null; })() : lengthMetres(sizeText, [], units)) : null;
  // A loft's end tangent: the arrow starts at the centre of the end section (read from the build's trace) and runs along the tangent direction, into the loft.
  const [traceTick, setTraceTick] = useState(0);
  useEffect(() => {
    if ((sizeHandle?.anchor !== 'section' && sizeHandle?.anchor !== 'sweep' && sizeHandle?.anchor !== 'hinge' && sizeHandle?.along !== 'flange' && !patternOrbsFor(module.class)) || !visible) return undefined;   // a loft's end handle, a swept surface's arrow and a feature pattern's orbs read the trace
    const onTrace = () => setTraceTick(tick => tick + 1);
    window.addEventListener('mt-guide-trace', onTrace);
    return () => window.removeEventListener('mt-guide-trace', onTrace);
  }, [sizeHandle?.anchor, module.class, visible]);
  const sectionEnd = sizeHandle?.anchor === 'section' ? (() => {
    const word = directionMode(values[`${sizeHandle.end}Direction`]);
    if (word === 'none') return null;
    const vector = word === 'vector' ? vectorIn(values[`${sizeHandle.end}Vector`]) : null;
    if (word === 'vector' && !vector) return null;
    return loftEnds(values.profiles, window.mtGuideTrace, { [sizeHandle.end]: vector })[sizeHandle.end];
  })() : null;
  const sectionKey = sectionEnd ? [...sectionEnd.origin, ...sectionEnd.direction, sectionEnd.reach].join() : '';
  // an extruded surface: where the kernel started the sweep and which way it went (Normal to sketch, an edge, Reverse), from the last build
  const sweep = sizeHandle?.anchor === 'sweep' ? (() => {
    const own = module.name || name.trim();
    const row = (Array.isArray(window.mtGuideTrace) ? window.mtGuideTrace : []).find(item => String(item?.instance_path || '').split('.').pop() === own && item?.outputs?.surface?.sweep_direction);
    const surface = row?.outputs?.surface;
    if (surface && Array.isArray(surface.sweep_origin)) return { origin: surface.sweep_origin, direction: surface.sweep_direction };
    // not built yet with these values (an edit rolls the model back to before it): worked out here from the curve and the choice
    const trace = Array.isArray(window.mtGuideTrace) ? window.mtGuideTrace : [];
    const outputOf = text => { const [owner, port] = String(text ?? '').trim().split('.'); return trace.find(item => String(item?.instance_path || '').split('.').pop() === owner)?.outputs?.[port]; };
    const first = outputOf(values.curve)?.points?.[0], origin = Array.isArray(first) ? first : Array.isArray(first?.coordinates) ? first.coordinates : null;
    const spec = directionSpec(info?.parameters || [], info?.class), key = currentDirection(spec, values), flip = /^\s*true\s*$/.test(String(values.flip ?? '')) ? -1 : 1;
    const direction = key === 'line' ? null : key === 'sketch' || key === 'plane' ? outputOf(values.plane)?.normal?.map(part => flip * part) : (() => {
      const parts = (spec?.fields || []).map((field, index) => { const text = String(values[field] ?? '').trim(); return text === '' ? spec.defaults[index] : Number(text); });
      return parts.length === 3 && parts.every(Number.isFinite) && parts.some(Boolean) ? parts.map(part => flip * part) : null;
    })();
    return origin && direction ? { origin, direction } : null;
  })() : null;
  // audit SM-003 round 3: a flange's length (a jog's height) is an arrow along the built flange, from where its flat starts (flangeHandle.js)
  const flangeAim = sizeHandle?.along === 'flange' ? flangeHandleFrom(window.mtGuideTrace, inserting ? '' : module.name, module.class, sizeHandle.field) : null;
  // TG-109 (2026-12-09): Place's angle is an arc round the hinge, read back from the build (placeHinge); with no hinge clicked or typed it is the
  // vertical axis through the origin, as the kernel turns it. A hinge clicked but not built yet: the plain ring at the click (dragged sideways)
  const hingeArc = sizeHandle?.anchor === 'hinge' ? (() => {
    const fixed = fixedHinge(sizeHandle), clicked = fixed ? null : lastPick(values.axisAt);   // placeAngle: the vertical axis through the origin, always
    const hinge = fixed || hingeFrom(window.mtGuideTrace, inserting ? '' : module.name) || (!clicked && !String(values.axis ?? '').trim() ? [[0, 0, 0], [0, 0, 1]] : null);
    if (!hinge) return clicked ? { anchor: clicked } : null;
    const box = getModelExtent(), middle = box ? box.low.map((low, i) => (low + box.high[i]) / 2) : null;
    return { anchor: arcCentre(hinge, clicked || middle), arc: { axis: hingeAxis(hinge) } };
  })() : null;
  const sizeAnchor = flangeAim ? flangeAim.anchor : sizeHandle?.anchor === 'hinge' ? hingeArc?.anchor ?? null : sizeHandle?.anchor === 'sweep' ? sweep?.origin ?? null : sizeHandle?.anchor === 'section' ? sectionEnd?.origin ?? null : sizeHandle?.anchor === 'place' ? placeArrowAnchor(sizeHandle.field, handleValues, text => lengthMetres(text, [], units)) : sizeHandle?.anchor === 'pick' ? lastPick(values.at) : sizeHandle ? (() => { const box = getModelExtent(); return box ? [(box.low[0] + box.high[0]) / 2, (box.low[1] + box.high[1]) / 2, box.high[2]] : null; })() : null;
  // Press pull moves a face along its own normal: the arrow follows the picked face, not the screen. The normal is the direction the last pick carries.
  const fixedDirection = sweep ? sweep.direction : sizeHandle?.along === 'fixed' ? (sizeHandle.direction || (() => { const parts = sizeHandle.directionFields.map(field => Number(String(values[field] ?? '').trim() || (info?.parameters || []).find(row => row.name === field)?.default)); return parts.every(Number.isFinite) && parts.some(Boolean) ? parts : null; })()) : null;
  const sizeNormal = flangeAim ? flangeAim.direction : sizeHandle?.anchor === 'section' ? sectionEnd?.direction ?? null : sizeHandle?.along === 'normal' ? (parseDirectedPicks(/^\s*\[/.test(String(values.at ?? '')) ? values.at : `[${String(values.at ?? '').trim()}]`)?.at(-1)?.direction?.map(part => (sizeHandle.invert ? -part : part)) ?? null) : fixedDirection;   // a hole's depth runs into the face: against its outward normal
  useEffect(() => {
    if (!sizeHandle || !visible) return undefined;
    window.dispatchEvent(new CustomEvent('mt-value-handle', { detail: sizeAnchor && Number.isFinite(sizeValue) && !handleSaysNothing(module.class, sizeHandle, sizeText) ? { anchor: sizeAnchor, value: sizeValue, name: sizeHandle.field, ...(sizeNormal ? { direction: sizeNormal } : {}), ...(sizeHandle.unit ? { unit: sizeHandle.unit, min: sizeHandle.min, max: sizeHandle.max } : {}), ...(hingeArc?.arc ? { arc: hingeArc.arc } : {}) } : null }));
    return () => window.dispatchEvent(new CustomEvent('mt-value-handle', { detail: null }));
  }, [sizeHandle?.field, sizeAnchor?.join(), sizeValue, sizeNormal?.join(), hingeArc?.arc?.axis?.join(), visible]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!sizeHandle || !visible) return undefined;
    const onDrag = event => writeHandle(previous => ({ ...previous, [sizeHandle.field]: event.detail.text !== undefined ? event.detail.text : event.detail.count !== undefined ? String(event.detail.count) : event.detail.scale !== undefined ? String(Number(event.detail.scale.toFixed(3))) : event.detail.degrees !== undefined ? `${Math.round(event.detail.degrees)} deg` : lengthText(Math.min(sectionEnd ? sectionEnd.reach * 0.95 : Infinity, Math.max(sizeHandle.min ?? -Infinity, event.detail.metres)), unitsNow.current.units, unitsNow.current.decimals) }));
    window.addEventListener('mt-value-drag', onDrag);
    return () => window.removeEventListener('mt-value-drag', onDrag);
  }, [sizeHandle?.field, placeField, visible, sectionKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  // F-m: a feature pattern shows an orb at every instance in the 3D view; a click on one adds it to (or takes it off) the skip list, the field follows and the preview rebuilds.
  // The seed sits where the repeated feature is (read from the model text), else on top of the model; the other copies come from the typed values.
  const orbKind = patternOrbsFor(module.class);
  const orbValue = name => String(values[name] ?? '').trim() || String((info?.parameters || []).find(row => row.name === name)?.default ?? '');
  const orbNumber = name => { const text = orbValue(name); return /^-?\d+(?:\.\d+)?$/.test(text) ? Number(text) : NaN; };
  const orbLength = name => lengthMetres(orbValue(name), [], units) ?? NaN;
  const orbAngle = name => { const found = /^(-?\d+(?:\.\d+)?)\s*(deg|rad|°)?$/i.exec(orbValue(name)); return found ? (/rad/i.test(found[2] || '') ? Number(found[1]) : Number(found[1]) * Math.PI / 180) : NaN; };
  const orbSignature = orbKind ? ['count', 'spacing', 'nx', 'ny', 'nz', 'count2', 'spacing2', 'nx2', 'ny2', 'nz2', 'seedOnly', 'angle', 'countA', 'countB', 'dxA', 'dyA', 'dzA', 'dxB', 'dyB', 'dzB', 'alignment', 'flip', orbKind.skip, orbKind.oldSkip, orbKind.feature].filter(Boolean).map(name => orbValue(name)).join('|') : '';
  useEffect(() => {
    if (!orbKind || !visible) return undefined;
    const box = getModelExtent();
    let source = ''; try { source = currentSource?.() || ''; } catch { /* no source */ }
    const built = patternFromTrace(window.mtGuideTrace, module.name);   // what the kernel made of this pattern, when it has been built: the repeated feature's own centre, the axis it turned about, each copy's move
    const seed = built?.seed || featureAnchor(source, orbValue(orbKind.feature)) || (box ? [(box.low[0] + box.high[0]) / 2, (box.low[1] + box.high[1]) / 2, box.high[2]] : null);
    const typedAxis = axisFromText(source, orbValue('axis'));
    const axisPoint = built?.axisPoint || typedAxis?.point || (box ? [(box.low[0] + box.high[0]) / 2, (box.low[1] + box.high[1]) / 2, box.low[2]] : null), axisDirection = built?.axisDirection || typedAxis?.direction || [0, 0, 1];
    const counts = { count: orbNumber('count'), countA: orbNumber('countA'), countB: orbNumber('countB') };
    const points = placeFromSteps(instancePoints(orbKind.kind, seed, orbKind.kind === 'linear'
      ? { count: counts.count, spacing: orbLength('spacing'), n: [orbNumber('nx'), orbNumber('ny'), orbNumber('nz')], count2: orbNumber('count2'), spacing2: orbLength('spacing2'), n2: [orbNumber('nx2'), orbNumber('ny2'), orbNumber('nz2')], seedOnly: orbValue('seedOnly') === 'true' }
      : orbKind.kind === 'circular'
        ? { count: counts.count, angle: orbAngle('angle'), axisPoint, axisDirection }
        : { countA: counts.countA, countB: counts.countB, a: [orbLength('dxA'), orbLength('dyA'), orbLength('dzA')], b: [orbLength('dxB'), orbLength('dyB'), orbLength('dzB')], alignment: orbValue('alignment').replace(/"/g, ''), reverse: orbValue('flip') === 'true' }), built?.seed ? built : null);
    const skipped = [...(skipList(orbValue(orbKind.skip)) || []), ...(orbKind.oldSkip ? oldSkipInstances(orbValue(orbKind.oldSkip), counts.countA, counts.countB) : [])];
    window.dispatchEvent(new CustomEvent('mt-pattern-orbs', { detail: points.length > 1 ? { orbs: orbsFor(points, skipped), editable: skipList(orbValue(orbKind.skip)) !== null } : null }));
    return () => window.dispatchEvent(new CustomEvent('mt-pattern-orbs', { detail: null }));
  }, [orbKind?.kind, orbSignature, units, visible, traceTick]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!orbKind || !visible) return undefined;
    const onClick = event => setValues(previous => {
      const index = event.detail?.index, field = orbKind.skip, text = String(previous[field] ?? '').trim() || String((info?.parameters || []).find(row => row.name === field)?.default ?? '');
      if (orbKind.oldSkip) {   // a place left out by the old column,row list comes back from there
        const countA = Number(String(previous.countA ?? '').trim() || (info?.parameters || []).find(row => row.name === 'countA')?.default), countB = Number(String(previous.countB ?? '').trim() || (info?.parameters || []).find(row => row.name === 'countB')?.default);
        const old = String(previous[orbKind.oldSkip] ?? '');
        if (oldSkipInstances(old, countA, countB).includes(index)) return { ...previous, [orbKind.oldSkip]: dropOldSkip(old, index, countA) };
      }
      const next = toggleInstance(text, index);
      return next === null ? previous : { ...previous, [field]: next };
    });
    window.addEventListener('mt-pattern-orb-click', onClick);
    return () => window.removeEventListener('mt-pattern-orb-click', onClick);
  }, [orbKind?.kind, visible]);   // eslint-disable-line react-hooks/exhaustive-deps
  // F-h: a Sweep or GuidedLoft marks the points of its guide curves in the 3D view (read from the text: plain numbers, or an expression of lets and configuration defaults, drawn hollow and not draggable). Marking only, for now.
  const [guideTick, setGuideTick] = useState(0);
  const guideKey = guideFieldsFor(module.class)?.map(field => String(values[field] ?? '')).join('|');
  useEffect(() => {
    if (!guideKey || !visible || !currentSource) return undefined;
    let points = [];
    try { points = guideHandlesFor(module.class, values, currentSource()); } catch { points = []; }
    window.dispatchEvent(new CustomEvent('mt-guide-points', { detail: { points } }));
    return () => window.dispatchEvent(new CustomEvent('mt-guide-points', { detail: { points: [] } }));
  }, [guideKey, visible, module.class, guideTick]);   // eslint-disable-line react-hooks/exhaustive-deps
  // F-h steps 2 and 3: a dot let go in the 3D view writes its new spot into the point module's x, y and z; Delete on a dot takes the point out of its curve's list; a double click
  // on the line between two dots adds a point there. The dialog's own preview is taken back first (it would otherwise build from the old text and undo the edit), and the dialog
  // previews again from the new text when something in it is changed.
  const mm = metres => `${Number((metres * 1000).toFixed(3))} mm`;
  useEffect(() => {
    if (!guideKey || !visible || !onCommand) return undefined;
    const edit = async work => {
      const state = live.current;
      state.token++;
      if (state.applied) { try { await onRevert?.(state.group); } catch { /* the draft is already gone */ } state.applied = false; }
      state.base = null;
      try { await work(); } catch (failure) { setPreviewError(String(failure?.message || failure || 'That guide edit could not be made.')); }
      setGuideTick(tick => tick + 1);
    };
    const onMove = event => {
      const { name: point, at } = event.detail || {};
      if (!point || !Array.isArray(at) || at.some(value => !Number.isFinite(value))) return;
      edit(() => onCommand('module.edit', { name: point, bindings: Object.fromEntries(['x', 'y', 'z'].map((axis, index) => [axis, mm(at[index])])) }));
    };
    const onRemove = event => {
      const { curve, name: point } = event.detail || {};
      const entries = curve && pointEntries(currentSource(), curve), list = entries && withoutPoint(entries, point);
      if (!list) { setPreviewError(entries ? 'A guide keeps at least two points.' : 'That guide lists its points in a form the handles cannot edit.'); return; }
      edit(async () => {
        const changed = await onCommand('module.edit', { name: curve, bindings: { points: list } });
        try { await onCommand('module.delete', { name: point }, changed?.source !== undefined ? { from: changed.source } : undefined); } catch { /* another module still reads it: it stays */ }
      });
    };
    const onInsert = event => {
      const { curve, after, at } = event.detail || {};
      const source = currentSource(), entries = curve && pointEntries(source, curve), fresh = freshPointName(source), list = entries && withPointAfter(entries, after, fresh);
      if (!list || !Array.isArray(at) || at.some(value => !Number.isFinite(value))) return;
      edit(async () => {
        const made = await onCommand('module.insert', { class: 'Geometry.Points.PointXYZ', name: fresh, after, bindings: { x: mm(at[0]), y: mm(at[1]), z: mm(at[2]) } });
        await onCommand('module.edit', { name: curve, bindings: { points: list } }, made?.source !== undefined ? { from: made.source } : undefined);      // the second command starts from the first one's text, not from a draft that may not have caught up
      });
    };
    window.addEventListener('mt-guide-move', onMove); window.addEventListener('mt-guide-remove', onRemove); window.addEventListener('mt-guide-insert', onInsert);
    return () => { window.removeEventListener('mt-guide-move', onMove); window.removeEventListener('mt-guide-remove', onRemove); window.removeEventListener('mt-guide-insert', onInsert); };
  }, [guideKey, visible, onCommand, onRevert]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!hint || !visible) return undefined;
    const onDrag = event => {
      const two = secondArrowDrag(hint, valuesNow.current, event.detail, unitsNow.current);   // PF-032: the second arrow, or either arrow of a mid plane
      if (two) { setValues(previous => ({ ...previous, ...two })); setPicked(`${Object.keys(two)[0]} set by dragging in the 3D view`); return; }
      const metres = hint.signed ? event.detail.length : Math.max(0, event.detail.length);
      setValues(previous => ({ ...previous, [hint.length]: event.detail.text ?? lengthText(metres, unitsNow.current.units, unitsNow.current.decimals) }));   // text: an equation typed in the pill (PF-034)
      setPicked(`${hint.length} set by dragging in the 3D view`);
    };
    // Audit PF-033 (2026-12-08): a click on the arrow (not a drag) reverses it: Reverse turned over, or the sign of a length that may be negative
    const onFlip = () => {
      if (hint.reverse) { setValues(previous => ({ ...previous, [hint.reverse]: reverseValue(previous[hint.reverse]) })); setPicked('Reversed by clicking the arrow in the 3D view'); }
      else if (hint.signed) { setValues(previous => ({ ...previous, [hint.length]: flipSign(String(previous[hint.length] ?? hintTyped)) })); setPicked('Reversed by clicking the arrow in the 3D view'); }
    };
    window.addEventListener('mt-direction-drag', onDrag); window.addEventListener('mt-direction-flip', onFlip);
    return () => { window.removeEventListener('mt-direction-drag', onDrag); window.removeEventListener('mt-direction-flip', onFlip); };
  }, [Boolean(hint), visible]);
  // The viewer keeps each picked face or edge lit; it is told how many picks the field holds so it can drop the lit ones when a pick is deleted.
  useEffect(() => {
    if (!pickTarget || !visible) return;
    window.dispatchEvent(new CustomEvent('mt-pick-count', { detail: { count: (String(values[pickTarget.name] ?? '').match(/Pick\(/g) || []).length } }));
  }, [pickTarget?.name, values, visible]);
  useEffect(() => () => { window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: { active: false, close: true } })); }, []);
  // Multiple radius (Audit PF-007): one radius per picked edge. A pick taken out drops its radius, so the counts the kernel checks still match; each
  // edge gets a box beside it in the 3D view (mt-pick-callouts), and a radius typed there comes back as mt-pick-callout-value.
  const perEdge = (info?.parameters || []).some(row => perEdgeRow(module.class, row.name));
  const radiusFallback = perEdge ? ((listItems((info?.parameters || []).find(row => row.name === 'radii')?.default) || [])[0] || '') : '';
  const commitEdgeRadius = (index, text) => setValues(previous => ({ ...previous, radii: setEdgeRadius(previous.at, previous.radii, index, withUnit(text, 'Length', unitsNow.current.units), radiusFallback) }));
  useEffect(() => {
    if (!perEdge) return;
    setValues(previous => { const next = fitRadii(previous.at, previous.radii); return next === previous.radii ? previous : { ...previous, radii: next }; });
  }, [perEdge, countPicks(values.at)]);   // eslint-disable-line react-hooks/exhaustive-deps
  const calloutKey = perEdge && visible ? JSON.stringify(edgeCallouts(values.at, values.radii, radiusFallback)) : '';
  useEffect(() => {
    if (!calloutKey) return undefined;
    window.dispatchEvent(new CustomEvent('mt-pick-callouts', { detail: { items: JSON.parse(calloutKey) } }));
    return () => window.dispatchEvent(new CustomEvent('mt-pick-callouts', { detail: { items: [] } }));
  }, [calloutKey]);
  // the faces a failed feature names (a shell's faces curved tighter than the wall) are lit red in the 3D view while the error shows (Audit PF-027, round 3)
  const warnKey = visible ? JSON.stringify(namedFacePoints(error || previewError)) : '[]';
  useEffect(() => {
    if (warnKey === '[]') return undefined;
    window.dispatchEvent(new CustomEvent('mt-warn-faces', { detail: { points: JSON.parse(warnKey) } }));
    return () => window.dispatchEvent(new CustomEvent('mt-warn-faces', { detail: { points: [] } }));
  }, [warnKey]);
  // a hole placed from two edges shows the distances as dimensions in the 3D view while the panel is open (Audit PF-026, round 3)
  const edgeDimsKey = visible && hasEdgeDims(info?.parameters || []) ? JSON.stringify(edgeDimensionLines(values, { units })) : '';
  useEffect(() => {
    if (!edgeDimsKey) return undefined;
    window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { items: JSON.parse(edgeDimsKey) } }));
    return () => window.dispatchEvent(new CustomEvent('mt-view-dimensions', { detail: { items: [] } }));
  }, [edgeDimsKey]);
  useEffect(() => {
    if (!perEdge || !visible) return undefined;
    const onValue = event => { const { index, text } = event.detail || {}; if (Number.isInteger(index)) commitEdgeRadius(index, text); };
    window.addEventListener('mt-pick-callout-value', onValue);
    return () => window.removeEventListener('mt-pick-callout-value', onValue);
  }, [perEdge, visible, radiusFallback]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!pickTarget || !visible) return undefined;
    // a mate's click goes to the side it belongs on: with the part's face picked, a click on another part is the parent's face (Hands-on HA-13, matePicks.js)
    const onPoint = event => {
      const clicked = event.detail.objectId && moduleOfObject?.(event.detail.objectId), clickedBody = clicked && referenceFor(clicked, 'Solid', suggestions, moduleOfObject.output?.(event.detail.objectId));
      const routed = mateClickRow(module.class, pickTarget.name, values, clickedBody);
      takePick((routed && (info?.parameters || []).find(row => row.name === routed)) || pickTarget, event);
    };
    const takePick = (pickTarget, event) => {
      const limit = pickLimitFor(module.class, pickTarget.name);   // a face fillet's A and B rows take one click each
      const next = addPick(limit && countPicks(values[pickTarget.name]) >= limit ? '' : values[pickTarget.name], pickTarget.type, event.detail.point, pickKeepsDirection(module.class, pickTarget.name) ? event.detail.direction : undefined);
      if (next === null) { setPicked(`${pickTarget.name} holds an expression: clear it to pick points`); return; }
      if (limit && countPicks(next) >= limit) { const following = nextPickField(info?.parameters, { ...values, [pickTarget.name]: next }, pickTarget.name, module.class); if (following) setActive(following.name); else if (pickTarget.name !== active) setActive(pickTarget.name); }   // a click sent to the other side of a mate opens that side's row
      const entity = pickEntityField(module.class, pickTarget.name), kind = event.detail.kind === 'edge' ? 'edge' : 'face';   // Constrain: a face or an edge, as clicked
      // the body the click landed on fills the field it belongs to (a Gusset's first face: solid; its second: other, when another body), so the
      // body is the one clicked, not the newest one guessed
      // a tool with one body input (a tapped hole, a vent, a fillet's edges): the click's body is that body, whatever the panel guessed
      const solidRows = (info?.parameters || []).filter(row => row.type === 'Solid');
      const ownBody = BODY_OF_PICK[String(module.class || '').split('.').pop()]?.[pickTarget.name];
      const keptBody = ownBody && BODY_KEPT_AFTER[pickTarget.name] && String(values[BODY_KEPT_AFTER[pickTarget.name]] ?? '').trim();
      const bodyField = keptBody || fillsOwnBodies(module.class) ? null : ownBody
        || (pickTarget.name === 'axisAt' && info?.parameters?.some(row => row.name === 'axisSolid') ? 'axisSolid' : null)   // the axis is on the body clicked
        || (solidRows.length === 1 && pointFieldKind(pickTarget.type) ? solidRows[0].name : null);
      // a click on this tool's own result (its preview, drawn in place of the body it works on) is a click on that body: the body row stays,
      // or a Hole Wizard's second position set solid = hole_1.solid, a loop (live check 2026-12-08). Inserting, the tool has no name yet: only
      // the bodies there were at open count.
      const madeBy = bodyField && event.detail.objectId && ownResultOr(moduleOfObject?.(event.detail.objectId), module.name), body = madeBy && referenceFor(madeBy, (info?.parameters || []).find(row => row.name === bodyField)?.type || 'Solid', inserting ? bodiesAtOpen.current : suggestions, moduleOfObject.output?.(event.detail.objectId));   // Blend surface's row is a Surface
      if (body) looked.current.add(bodyField);     // the body comes from the click now: checked, not guessed
      // a mate's two clicks put the faces against each other (flip), as a CAD mate does, unless flip was set by hand: unflipped the part sat
      // flush, sunk into the parent. A hole's axis has no outside, so flip only turns the part end for end there: axisEnds "picks" lets the
      // kernel take the way round from the two clicks when both are round (the part's clicked end goes in first, at the clicked opening)
      const flip = {
        ...(entity && pickSetsFlip(module.class) && !looked.current.has('flip') && info?.parameters?.some(row => row.name === 'flip') ? { flip: 'true' } : {}),
        ...(entity && pickSetsAxisEnds(module.class) && !looked.current.has('axisEnds') && info?.parameters?.some(row => row.name === 'axisEnds') ? { axisEnds: '"picks"' } : {}),
      };
      // a Cylinder's axis click also sizes it to the face or rim clicked (radius 0: the kernel takes that radius), unless a radius was typed
      const fit = fitsClickedRadius(module.class, pickTarget.name) && !looked.current.has('radius') && !looked.current.has('diameter') ? { radius: lengthText(0, unitsNow.current.units, unitsNow.current.decimals) } : {};
      setValues(previous => ({ ...previous, [pickTarget.name]: next, ...(entity ? { [entity]: `"${kind}"` } : {}), ...flip, ...fit,
        ...(body && !(bodyField !== 'solid' && body === previous.solid) ? { [bodyField]: body } : {}),
        // tool guide batch I: In a hole's wall click also names its opening; a Mate set's click adds the part and its number (constructionInputs.js)
        ...copiedPick(module.class, pickTarget.name, next, previous),
        ...(mateSetClick(module.class, pickTarget.name, previous, event.detail.objectId ? referenceFor(ownResultOr(moduleOfObject?.(event.detail.objectId), module.name), 'Solid', suggestions, moduleOfObject.output?.(event.detail.objectId)) : '') || {}) }));
      if (nextPickAfter(module.class, pickTarget.name)) setActive(nextPickAfter(module.class, pickTarget.name));
      const where = event.detail.kind === 'space' ? 'in space (on the plane facing you through the last point)' : `on the ${event.detail.kind}`;   // TG-254
      setPicked(`Picked ${where}`);      // the row itself counts the picks
      if (event.detail.reach > 1) setPicked(`Edge added. It rounds ${event.detail.reach} edges, lit in the view: this one and ${event.detail.reach - 1} that continue smoothly from it. To round only this one, set tangentChain to false (that works for straight edges; a curved one may be refused)`);
    };
    window.addEventListener('mt-point-picked', onPoint);
    return () => window.removeEventListener('mt-point-picked', onPoint);
  }, [pickTarget?.name, pickTarget?.type, values, visible]);
  // Picks on faces can be written as a selector rule (`top`) when one word names each picked face and no other: the server checks on the solid the
  // operation will receive. It is offered, not applied: a rule also names every face that fits it after later changes.
  const [rule, setRule] = useState(null), [swapped, setSwapped] = useState(null);
  useEffect(() => {
    const picks = pickOnlyFor(module.class, 'at') === 'face' && suggestWords ? parseDirectedPicks(values.at) : null;
    const solid = String(values.solid ?? '').trim();
    if (!picks || !/^[A-Za-z_]\w*\.[A-Za-z_]\w*$/.test(solid) || String(values.selector ?? '').trim()) { setRule(null); return undefined; }
    let cancelled = false;
    const timer = window.setTimeout(() => { suggestWords(solid, picks).then(result => { if (!cancelled) setRule(result?.words ? result : null); }).catch(() => { if (!cancelled) setRule(null); }); }, 350);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [module.class, suggestWords, values.at, values.solid, values.selector]);
  useEffect(() => { if (swapped && values.selector !== JSON.stringify(swapped.words.join(', '))) setSwapped(null); }, [swapped, values.selector]);
  const useRule = () => { setSwapped({ at: values.at, words: rule.words }); setValues(previous => ({ ...previous, at: '', selector: JSON.stringify(rule.words.join(', ')) })); };
  const usePicks = () => { setValues(previous => ({ ...previous, at: swapped.at, selector: '' })); setSwapped(null); };
  // Fillet and Chamfer round the edges you choose, as in SolidWorks, Fusion and CATIA: with nothing chosen they used to round every edge of the solid, because the class
  // default for `selector` is "all". Now an edge (a click in the 3D view) or a word such as "all" or "top" has to be chosen, and a click does not also write selector = "all".
  const edgeClass = pickOnlyFor(module.class, 'at') === 'edge' && (info?.parameters || []).some(row => row.name === 'selector');   // Fillet, Chamfer: edges by click or by word
  const needsEdges = inserting && edgeClass;
  const chosenEdges = Boolean(String(values.at ?? '').trim() || String(values.selector ?? '').trim());
  const changes = useMemo(() => {
    if (!inserting) return frameChanges(module.class, changedBindings(shownBindings, sent), values, false, shownBindings);   // a clicked face replaces the typed axis rows (Hands-on HA-19)
    const defaults = info?.component ? {} : defaultBindings(info, sent);
    if (needsEdges) delete defaults.selector;
    const typed = Object.fromEntries(Object.entries(sent).filter(([, text]) => String(text ?? '').trim()).map(([port, text]) => [port, String(text).trim()]));
    const defaultOf = port => values[port] ?? (info?.parameters || []).find(row => row.name === port)?.default ?? '';
    return frameChanges(module.class, withoutUnusedFill(module.class, { ...defaults, ...typed }, filledSizes.current, defaultOf), values);   // Hands-on HA-19
  }, [inserting, shownBindings, sent, info, needsEdges, values]);
  const missing = useMemo(() => [...missingRequired(info, values), ...(needsEdges && !chosenEdges ? ['edges'] : []), ...(info && shellNeedsOpening(module.class, values, inserting) ? ['at'] : []), ...(info && inserting && oneOfUnset(module.class, values) ? [oneOfUnset(module.class, values)] : [])], [info, values, needsEdges, chosenEdges]);   // eslint-disable-line react-hooks/exhaustive-deps -- a Shell: faces clicked or Open chosen (TG-240)
  const firstRun = useRef(true);
  useEffect(() => { if (firstRun.current) { firstRun.current = false; return; } setError(current => (current && !busy ? '' : current)); setPreviewError(''); }, [values, name, expose]);   // eslint-disable-line react-hooks/exhaustive-deps
  const fitting = useFastenerFit({ cls: module.class, inserting, info, values, setValues, setPicked, currentSource, sourcePath, shown: text => restateLength(text, units) });   // a fastener's size and length from its hole (GAP-106, 107)
  const ready = (inserting ? info !== null : Object.keys(changes).length > 0 || exposeChanged) && !missing.length && !fitting && (!inserting || /^[A-Za-z_]\w*$|^$/.test(name));
  // Live preview: a moment after a valid change the result is applied to the draft (one undo step, shared with the OK) so the 3D view shows it; Cancel or closing the panel
  // takes it back. OK runs the command on the draft as it was when the panel opened, so nothing is inserted twice.
  const live = useRef({ group: `preview-${Math.random().toString(36).slice(2)}`, base: null, applied: false, token: 0, submitted: false, flight: null });   // flight: the preview being built
  const exposeNow = inserting ? showable && expose : exposeChanged ? expose : undefined;
  const insertOptions = { expose: exposeNow };
  if (inserting && module.class === 'Geometry.Assembly.Component') insertOptions.activate = activate;
  if (inserting && info?.component) {
    if (configuration) insertOptions.configuration = configuration;
    insertOptions.placement = placementWithUnits(placement, { units, angles });   // a bare 200 is 200 mm (HP-07)
  }
  const changesKey = JSON.stringify([changes, insertOptions]);   // the changes by value: a new object with the same content must not start another preview
  const [previewAgain, setPreviewAgain] = useState(0);      // put back after a save took the preview out
  const previewOn = useSetting('design.livePreview') !== false;   // PF-031: the preview can be switched off (previewPolicy.js)
  useEffect(() => {
    if (!onPreview || !currentSource || !info || !ready || busy || !previewOn) { if (visible) busyPreview(false); return undefined; }
    if (visible) busyPreview(true);      // from the change until its preview is in: the numbers on screen are the old value's (item 49)
    const timer = setTimeout(async () => {
      const state = live.current;
      if (state.submitted) { if (visible) busyPreview(false); return; }   // OK was pressed first: the command builds this text already, a preview would build it a second time
      if (state.base === null) state.base = currentSource();
      const mine = ++state.token;
      const began = performance.now();
      const flight = onPreview(changes, name.trim() || undefined, insertOptions, { from: state.base, group: state.group, isStale: () => state.token !== mine, onApplied: () => { state.applied = true; if (!state.counted) { state.counted = true; previewingSource(1); } } });
      state.flight = flight;   // an OK pressed now waits for it (submit)
      const result = await flight;
      notePreviewSeconds((performance.now() - began) / 1000);   // PF-031: the next wait follows what this one took
      if (state.flight === flight) state.flight = null;
      if (mine === state.token && visible) busyPreview(false);
      if (mine !== state.token || state.submitted) return;
      const outcome = previewOutcome(result);
      if (outcome.applied) state.applied = true;
      if (state.applied && !state.counted) { state.counted = true; previewingSource(1); }
      if (outcome.error !== null) setPreviewError(outcome.error);
    }, previewDelay());
    return () => { clearTimeout(timer); };
  }, [changesKey, name, exposeNow, ready, previewOn, previewAgain]);
  const asideNow = useRef(null), setAside = useRef(false);
  asideNow.current = () => {      // a save while the preview is in the text: it comes out first (GAP-014, panelSave.js)
    const state = live.current;
    if (!visible || state.submitted) return null;
    const base = state.base;
    state.token++; setAside.current = true;      // one still being built is dropped, and started again after
    if (!state.applied) return null;
    onRevert?.(state.group);
    if (state.counted) { state.counted = false; previewingSource(-1); }
    Object.assign(state, { base: null, applied: false, group: `preview-${Math.random().toString(36).slice(2)}` });
    return { name: inserting ? spaced(shortClass(module.class)) : module.name, base };
  };
  useEffect(() => onSetAside(() => asideNow.current(), () => { if (setAside.current) { setAside.current = false; setPreviewAgain(count => count + 1); } }), []);
  useEffect(() => () => busyPreview(false), []);   // eslint-disable-line react-hooks/exhaustive-deps   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { const state = live.current; state.token++; if (state.applied && !state.submitted) onRevert?.(state.group); if (state.counted) { state.counted = false; previewingSource(-1); } }, []);   // only this panel's own preview   // eslint-disable-line react-hooks/exhaustive-deps
  const submit = async (event, again = false) => {
    event.preventDefault();
    if (!ready) return;
    setBusy(true); setError(''); setPreviewError('');
    const state = live.current;
    try {
      state.submitted = true;   // no new preview starts from here
      // OK while the preview is still being built ("Updating the preview..."): wait for it, then insert. Dropping it as stale raced it, and the
      // panel could stay open with the preview in the draft, which X then took away, and the next Insert undid (hands-on HA-05, 2026-12-08)
      if (state.flight) await Promise.resolve(state.flight).catch(() => null);
      state.token++;
      const keep = !inserting && pinned;
      await onSubmit(changes, name.trim() || undefined, insertOptions, state.applied ? { from: state.base, group: state.group, final: true } : undefined, again || keep);
      if (keep) { state.submitted = false; state.applied = false; setBusy(false); setPicked('Applied. The panel stays open: the pin is in'); }   // PF-053: the next change starts a fresh preview
      // the next feature of this type opens with these values (Audit PF-011)
      if (inserting) { if (info && !info.component) rememberValues(module.class, rememberedRows(info.parameters || [], port => Boolean(pickOnlyFor(module.class, port))), sent); window.dispatchEvent(new Event('mt-feature-added')); }
    } catch (failure) { live.current.submitted = false; setError(failure?.message || 'This could not be applied. Try OK again, or Cancel.'); setBusy(false); }   // never a silent failure (HA-05)
  };
  useEffect(() => {   // another part inserted while this part's Insert is open (the + of the next one): this one goes in first, it is not taken back (HA-05)
    const finish = event => { if (visible && inserting && info?.component && ready && !busy && event.detail) event.detail.done = submit({ preventDefault() {} }).then(() => live.current.submitted); };
    window.addEventListener('mt-insert-finish', finish);
    return () => window.removeEventListener('mt-insert-finish', finish);
  });
  // Docked at the top left of the 3D view (like SolidCraft's PropertyManager): no dimming backdrop, so the model stays visible and clickable
  // while the form is open. Escape and Cancel close it; a click on the model does not.
  // The panel is a short list of steps (Fusion's compact panel with the step logic of a guided tool): each input is a row with a dot (done, current, waiting), the current
  // row is open and takes the next click in the 3D view, Enter moves on, the extras sit under More.
  // Direction, Merge result and the end condition are controls of their own (Reverse is a button, not the sign of a number), so their inputs are not rows.
  const labelOf = row => toolLabelFor(module.class, row.name) || pickLabelFor(module.class, row.name) || fieldLabel(row.name);   // Edges, Faces
  const controls = endControls(info?.parameters || [], info?.class);
  const dirSpec = directionSpec(info?.parameters || [], info?.class), dirKey = currentDirection(dirSpec, values);
  const dirRole = name => directionRowRole(dirSpec, dirKey, name);
  const handled = new Set([controls.reverse, controls.merge, controls.direction].filter(Boolean));
  // Extrude's rows in groups (From, Direction 1, Direction 2, Draft, Thin feature): a group that is off, and a row its end condition does not use, are not shown (Audit PF-001)
  const classGroups = panelGroupsFor(module.class), [tickedGroups, setTickedGroups] = useState(() => new Set()), [closedGroups, setClosedGroups] = useState(() => new Set());
  const valueOf = port => values[port] ?? (info?.parameters || []).find(row => row.name === port)?.default ?? '';
  const rows = (info?.parameters || Object.keys(values).map(port => ({ name: port, type: '' }))).filter(row => !handled.has(row.name) && dirRole(row.name) !== 'hidden'
    && !lengthUnused(module.class, row.name, values) && !rowOfOtherKind(module.class, row.name, values)      // Component pattern: only the rows of the kind chosen
    && !mateRowUnused(module.class, row.name, values) && !(inserting && isClickMate(module.class) && row.name === 'kind' && kinds.length > 1)      // the type of mate is chosen in its own row
    && !rowNotUsed(module.class, row.name, values, info?.parameters)
    && !typedAxisUnused(module.class, row.name, values)   // a frame's typed axis, once its point is a clicked face or edge (Audit AS-003)
    && (!classGroups || rowShown(module.class, row.name, valueOf, tickedGroups)));
  const hasValue = row => Boolean(String(values[row.name] ?? '').trim());
  const wizardSteps = wizardStepsFor(module.class);   // Hole Wizard keeps to its own steps, in order
  const withSketch = planeRowsWithSketch(rows, values);   // a plane that only repeats the profile's sketch goes under More (Audit PF-005, 2026-12-08)
  const isPrimary = row => (withSketch.includes(row.name) || mateBodyRow(module.class, row.name) || bodyFilledByPick(module.class, row.name) || explodeTrailBodyRow(module.class, row.name)) && active !== row.name ? false : constructionStep(module.class, row.name) !== null ? constructionStep(module.class, row.name) : classGroups && groupOfRow(module.class, row.name) ? true : wizardSteps ? wizardSteps.includes(row.name) : clickRowRole(module.class, row.name) ? clickRowRole(module.class, row.name) === 'step' || (clickRowRole(module.class, row.name) === 'typed' && Boolean(String(module.bindings?.[row.name] ?? '').trim())) : dirRole(row.name) ? dirRole(row.name) === 'step' : axisPickRole(module.class, row.name) ? axisPickRole(module.class, row.name) === 'step' || Boolean(String(module.bindings?.[row.name] ?? '').trim()) : typedFrameRow(module.class, row.name) ? Boolean(String(module.bindings?.[row.name] ?? '').trim()) : row.required || !row.default || (row.name === 'at' && pickOnlyFor(module.class, 'at')) || ['Length', 'Angle', 'Integer', 'Real', 'Number'].includes(row.type)
    || Boolean(choicesFor(row)) || Boolean(String(module.bindings?.[row.name] ?? '').trim()) || referenceStepRow(module.class, row.name)   // Reference sketch: the bodies to bring in (TG-177)
    // a list of what a required row takes (Union's Tools beside Tool): a step of its own, so Enter in Tool goes on to it (hand build item 50)
    || Boolean(/^List<(.+)>$/.exec(row.type || '') && (info?.parameters || []).some(other => other.required && other.type === /^List<(.+)>$/.exec(row.type)[1]));
  const picksFirst = row => (row.name === 'at' || /^(Solid|Plane|Point|Curve|Line|ClosedProfile|Profile|Surface|List<)/.test(row.type || '') ? 0 : 1);   // what to click comes before what to type
  // Rows that belong together sit in a group of their own (Direction 2, From, Limits, Feature scope); an optional one has a tick in its title (Audit PF-010)
  // a class with groups of its own (Extrude, extrudeGroups.js) uses only those
  const groups = wizardSteps || classGroups ? [] : groupsFor(module.class, rows), inGroup = groupedNames(groups);
  const [groupTicks, setGroupTicks] = useState(() => (module.openGroup ? { [module.openGroup]: true } : {}));   // openGroup: a group a caller opens (Place)
  const groupOpen = group => groupTicks[group.id] ?? (group.optional ? groupOn(group, values) : false);
  const openGroupRows = groups.filter(groupOpen).flatMap(group => group.rows);
  const isStep = row => perEdgeRow(module.class, row.name) || isPrimary(row);   // a multiple-radius fillet's radii: a box per edge, a step of its own (Audit PF-007)
  // a part's input that has a default is no step of its Insert panel: it sits under More (hands-on HA-04, assemblyInsert.js)
  const steps = rows.filter(row => !inGroup.has(row.name) && isStep(row) && !defaultedPartRow(info, row) && !(edgeClass && row.name === 'selector')).map((row, index) => ({ row, index })).sort((a, b) => (wizardSteps ? wizardSteps.indexOf(a.row.name) - wizardSteps.indexOf(b.row.name) : 0) || picksFirst(a.row) - picksFirst(b.row) || mateStepRank(module.class, a.row.name) - mateStepRank(module.class, b.row.name) || a.index - b.index).map(item => item.row);
  if (steps.length < 2) for (const row of rows) if (!steps.includes(row) && !inGroup.has(row.name) && !defaultedPartRow(info, row) && /^(String|Boolean)$/.test(row.type || '') && row.name !== 'selector' && steps.length < 2) steps.push(row);   // a tool with one input (Material) shows its main choice too
  const extras = rows.filter(row => !steps.includes(row) && !inGroup.has(row.name));
  const [moreOpen, setMoreOpen] = useState(false);
  const shownSteps = [...steps, ...openGroupRows, ...(moreOpen ? extras : [])];   // in the order drawn, so Enter goes on through an open group
  const tickGroup = (group, on) => {
    setGroupTicks(previous => ({ ...previous, [group.id]: on }));
    if (group.optional) setValues(previous => ({ ...previous, ...groupValues(group, on) }));
    if (on && group.rows[0]) setActive(group.rows[0].name);
  };
  const at = shownSteps.findIndex(row => row.name === active);
  const last = at >= 0 && at === shownSteps.length - 1;
  const panel = useRef(null), [choicesFor_, setChoicesFor] = useState(null);
  // the step being filled in is kept fully in view, its hint line too (the Distance row's second hint line sat under the buttons, sketch pass 7)
  useEffect(() => {
    const timer = window.setTimeout(() => reveal(panel.current?.querySelector('.step-row.now'), { block: 'nearest' }), 80);
    return () => window.clearTimeout(timer);
  }, [active, module?.class]);
  useEffect(() => {   // another design tab in front hides this panel's pane (checked a few times a second: cheaper than it sounds, and it works while the window is in the background)
    const check = () => { const element = panel.current; if (element) setVisible(element.getClientRects().length > 0); };
    const timer = window.setInterval(check, 300);
    return () => window.clearInterval(timer);
  }, []);
  // Guided selection: "1 of 3: Select profile" for the open step, what the selections took (click one to take it out), and a short line for the status bar.
  const picksOf = row => pickOnlyFor(module.class, row.name);
  // Steps counted in the order they are drawn: a class's groups can draw its rows in another order than its inputs (Hole wizard: Type above
  // Positions numbered 5, 6, 1, 7, 8 and the header said 3 of 8 for the first row drawn; SM-006 live check 2026-12-09)
  const drawnSteps = classGroups ? layoutRows(module.class, shownSteps).flatMap(({ rows: inGroup }) => inGroup).filter(row => steps.includes(row)) : steps;
  const guide = info ? guideStep(drawnSteps, active, picksOf, labelOf) : null, taken = info ? takenSelections(steps, values, picksOf) : [];
  const activeRow = steps.find(row => row.name === active) || null;
  const heading = spaced(shortClass(module.class));
  useEffect(() => {
    if (!visible) { window.dispatchEvent(new CustomEvent('mt-status-prompt', { detail: { text: '' } })); return; }   // another tab in front: its status bar is not ours to fill
    const text = activeRow ? statusPrompt(activeRow, picksOf(activeRow), heading, labelOf) : '';
    window.dispatchEvent(new CustomEvent('mt-status-prompt', { detail: { text } }));
  }, [activeRow?.name, info, visible]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => window.dispatchEvent(new CustomEvent('mt-status-prompt', { detail: { text: '' } })), []);
  // A right-click in the 3D view while a required selection is still empty says what to select first.
  const [firstHint, setFirstHint] = useState('');
  const guideNow = useRef(null); guideNow.current = { steps, values, picksOf };
  useEffect(() => {
    const onMenu = event => {
      if (event.target?.tagName !== 'CANVAS' || !panel.current || panel.current.offsetParent === null) return;
      const need = firstMissingSelection(guideNow.current.steps, guideNow.current.values, guideNow.current.picksOf);
      setFirstHint(need ? need.text : '');
      if (need) setActive(need.name);
    };
    window.addEventListener('contextmenu', onMenu, true);
    return () => window.removeEventListener('contextmenu', onMenu, true);
  }, []);
  useEffect(() => { if (firstHint && !firstMissingSelection(steps, values, picksOf)) setFirstHint(''); }, [values]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Changing Kind (Cut: through all, to a face...) mounts another form that is shorter or taller, so OK moved under the pointer (hand build
  // item 6): the form keeps the height of the tallest kind seen in this group, and OK stays put.
  const kindGroup = inserting && kinds.length > 1 ? kinds.map(kind => kind.class).join() : null;
  const [kindHeight] = useState(() => (kindGroup && KIND_HEIGHT.group === kindGroup ? KIND_HEIGHT.height : 0));
  useEffect(() => {
    const element = panel.current;
    if (!kindGroup || !element || typeof ResizeObserver === 'undefined') return undefined;
    if (KIND_HEIGHT.group !== kindGroup) { KIND_HEIGHT.group = kindGroup; KIND_HEIGHT.height = 0; }
    const watch = new ResizeObserver(() => { KIND_HEIGHT.height = Math.max(KIND_HEIGHT.height, element.offsetHeight); });
    watch.observe(element);
    return () => watch.disconnect();
  }, [kindGroup]);
  useEffect(() => {   // the open row takes the keyboard
    if (!active) return;
    const timer = setTimeout(() => panel.current?.querySelector(`[aria-label="${active} expression"]`)?.focus({ preventScroll: true }), 0);
    return () => clearTimeout(timer);
  }, [active, info]);
  useEffect(() => {   // the first row that still needs something opens first
    if (!info || active) return;
    // a required input still empty first; then a point to click (a Box corner filled in for you with the origin still takes the next click on the model);
    // then the first value to type (an Extrude's Distance, as SolidWorks puts the cursor in the depth): an optional reference left empty (From plane)
    // took the keys before, so a typed depth went into it and the preview failed
    const first = firstRow(module.class, steps, values, { inserting, oneOf: oneOfUnset(module.class, values) });
    if (first) setActive(first.name);
  }, [info]);   // eslint-disable-line react-hooks/exhaustive-deps
  // OK is there as soon as everything required is in (as in SolidWorks).
  // Enter applies the panel only from its last row (or with Ctrl); from any other row it moves on to the next one, so typing XY in Angle
  // plane's Plane box and pressing Enter no longer inserts the plane with the default axis and angle unseen (hand build item 39)
  useEffect(() => {      // typing the first letter of a button's label presses it (O: OK, C: Cancel, A: Apply), when no text box has the keyboard
    const key = event => {
      if (!panel.current || panel.current.offsetParent === null) return;   // this panel's design tab is not the one in front
      if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.key.length !== 1) return;
      const letter = event.key.toLowerCase();
      if (!['o', 'c', 'a'].includes(letter)) return;
      const target = document.activeElement;
      if (target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable)) return;
      if (document.querySelector('.modal-backdrop, .sketch-editor')) return;
      const word = { o: 'OK', c: 'Cancel', a: 'Apply' }[letter];
      const button = [...(panel.current?.querySelectorAll('.modal-actions button') || [])].find(item => item.textContent.trim().startsWith(word === 'OK' ? 'OK' : word));
      if (!button || button.disabled) return;
      event.preventDefault(); event.stopImmediatePropagation(); button.click();
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  }, []);
  useEffect(() => {      // audit SM-022: while a form's At row takes clicks, Tab turns the tool over and the arrow keys turn it (formPlacementKeys.js)
    if (!turnsWhilePlacing(module.class)) return undefined;
    const key = event => {
      if (!panel.current || panel.current.offsetParent === null || event.ctrlKey || event.metaKey || event.altKey) return;
      const target = document.activeElement;
      const typing = Boolean(target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable));
      const change = placementKey(module.class, active, event.key, { shift: event.shiftKey, typing, values });
      if (!change) return;
      event.preventDefault(); event.stopImmediatePropagation();
      setValues(previous => ({ ...previous, [change.field]: change.value }));
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  }, [module.class, active, values]);   // eslint-disable-line react-hooks/exhaustive-deps
  const goNext = event => {
    const here = event?.target?.closest?.('[data-step]')?.dataset.step || active, index = shownSteps.findIndex(row => row.name === here);
    // Enter applies from the last row, and from any row once only rows not worth a stop are left after it: a later row stops Enter when it is
    // required, the list beside a required pick (Union's Tools, item 50), a Hole Wizard step, or a number whose default is not zero (Angle
    // plane's 30 deg, items 33/39) or a zero that stands for something (GAP-030, GAP-039: a cylinder's height, a hole's depth); Extrude's Start
    // offset (0 mm) does not, so Enter in Distance applies, as OK does (sketch pass 3)
    const listOfRequired = row => Boolean(/^List<(.+)>$/.exec(row.type || '') && (info?.parameters || []).some(other => other.required && other.type === /^List<(.+)>$/.exec(row.type)[1]));
    const worthStop = row => row.required || listOfRequired(row) || Boolean(wizardSteps?.includes(row.name)) || enterStopsAt(module.class, row, values);
    const lastRow = index < 0 || index === shownSteps.length - 1 || !shownSteps.slice(index + 1).some(worthStop);
    if (ready && !busy && (lastRow || event?.ctrlKey || event?.metaKey)) { submit({ preventDefault() {} }); return; }
    const needing = shownSteps.filter(row => missing.includes(row.name) || (row.name === 'at' && missing.includes('edges')));
    const target = ready ? shownSteps[index + 1] : (needing.find(row => shownSteps.indexOf(row) > index) || needing.find(row => row.name !== here) || needing[0]);
    if (!target) return;
    setActive(target.name);
    requestAnimationFrame(() => {     // its box, or for a row of picks (Tools) its first control, so the focus has moved on either way
      const row = panel.current?.querySelector(`[data-step="${target.name}"]`);
      (row?.querySelector('input:not([type="checkbox"]), select, textarea') || row?.querySelector('.step-body button') || row?.querySelector('button'))?.focus();
    });
  };
  // The edges a Fillet or Chamfer works on can be clicked or named by words (parallel-z): with words chosen the row says so, not "No edges picked yet".
  const chosenWords = row => (edgeClass && row.name === 'at' ? wordsIn(values.selector) || (String(values.selector ?? '').trim() ? [String(values.selector).trim()] : []) : []);
  const pickCountText = (row, kind) => {
    const picks = kind === 'vertex' ? 'corner' : kind, n = countPicks(values[row.name]), words = chosenWords(row);
    if (kind === 'point') return loosePickText(row.type, n);   // clicks on a row that names no one kind (HS-14)
    if (pointFieldKind(row.type) === 'single') return n ? `Placed on the ${picks} picked` : `No ${picks} picked yet`;   // one point: a click moves it
    const clicked = n ? `${n} ${picks}${n === 1 ? '' : 's'} picked` : '';
    if (words.length) return clicked ? `${clicked}, and the ${picks}s ${words.join(', ')}` : `${picks.replace(/^./, char => char.toUpperCase())}s: ${words.join(', ')}`;
    return clicked || `No ${picks}s picked yet`;
  };
  // a joint's clicked frame reads "Face of cap1": the face or edge clicked (its Entity field) on the part the click filled (Audit AS-003)
  const framePicked = row => framePickRow(module.class, row.name) && countPicks(values[row.name]) > 0;
  const framePickWords = row => framePickText(values[pickEntityField(module.class, row.name)], (body => bodyWords(body, suggestions) || body)(values[BODY_OF_PICK[String(module.class || '').split('.').pop()]?.[row.name] || 'solid']));
  const sheetInputs = (info?.parameters || []).map(row => row.name);
  const ruleOverride = row => ruleOverrides(module.class, row.name, values, sheetInputs);
  const sheetWords = row => sheetRowWords(module.class, row.name, values, { inputs: sheetInputs, source: sheetPanel ? (() => { try { return currentSource?.() || ''; } catch { return ''; } })() : '', rules: sheetRules, shown: text => restateLength(text, units), measured: sheetMeasured });
  const summaryOf = row => {
    if (framePicked(row)) return framePickWords(row);
    const picks = pickOnlyFor(module.class, row.name);
    if (picks) { const n = countPicks(values[row.name]), words = chosenWords(row); return [n ? `${n} picked` : '', words.join(', ')].filter(Boolean).join(' + '); }
    if (ruleOverride(row)) return sheetWords(row);   // a Sheet rule sets this row (hands-on HS-10)
    if (portOnWords(values[row.name])) return portOnWords(values[row.name]);   // a clicked port reads 'pump: outlet' (tool guide batch D)
    const text = bodyWords(values[row.name], suggestions) || valueWords(values[row.name]);   // sketch_1.profile reads 'Sketch 1 · profile' (Audit PF-005); the value itself is unchanged
    if (text) return text.length > 26 ? `${text.slice(0, 25)}…` : text;
    return sheetWords(row) ?? zeroWords(module.class, row, values) ?? defaultWords(row, value => (row.type === 'Length' ? restateLength(value, units) : value));
  };
  const promptOf = row => {
    if (wizardSteps && wizardPrompt(row.name, values)) return wizardPrompt(row.name, values);
    if (toolPromptFor(module.class, row.name)) return toolPromptFor(module.class, row.name);
    const picks = pickOnlyFor(module.class, row.name);
    if (picks) return pickPromptFor(picks, row.name, row.type);
    if (row.type === 'Solid') return 'Click a solid in the 3D view or the Browser.';
    if (pointFieldKind(row.type)) return row.type === 'Point' ? 'Click a face, edge or corner in the 3D view, or type a point.' : pickInSpaceFor(module.class, row.name) ? 'Click faces, edges, corners or empty space in the 3D view to add points (in space: on the plane facing you through the last point).' : 'Click faces, edges or corners in the 3D view to add points.';   // TG-254
    if (row.type === 'Plane') return 'Click a plane in the 3D view or the Browser, or choose one from the list (the origin planes XY, XZ and YZ are there).';   // a face click gives no plane: make one on it first (Plane > On face)
    if (inserting && wantsSketch(row, values, suggestions)) return 'The model has no sketch for this yet: Sketch it now draws one and brings you back here.';   // hands-on HS-08
    if (/Profile|Curve/.test(row.type || '')) return 'Click the sketch in the 3D view or the Browser.';
    return '';   // a number row needs no prompt: the unit is beside the box
  };
  // The line under the open row: only a row that waits for a click says what to click; what a typed value means waits behind an icon (TXT-034)
  const waitsForClick = row => Boolean(pickOnlyFor(module.class, row.name) || ['Solid', 'Plane'].includes(row.type) || pointFieldKind(row.type)) || /Profile|Curve/.test(row.type || '') || /\bclick/i.test(promptOf(row));
  const promptLine = (row, inline = '') => { const text = promptOf(row); const [first, rest] = splitPrompt(text);   // one line, the rest behind the icon (GAP-020)
    if (missed && row.name === active) return <p className={`step-hint missed${inline}`} role="status">{missed}.</p>;
    return !text || !waitsForClick(row) ? null : <p className={`step-hint${inline}`}>{first}{framePickRow(module.class, row.name) && ' Alt + click takes the one behind.'}{rest && <> <InfoTip about={labelOf(row)}>{rest}</InfoTip></>}</p>; };
  const promptTip = row => { const text = promptOf(row); return text && !waitsForClick(row) ? <InfoTip about={labelOf(row)}>{text}</InfoTip> : null; };
  // Expression fields: what the text works out to ("= 80 mm") and what could come next (a parameter, a function, a constant, a unit), under the open row.
  const documentParameters = useMemo(() => suggestions.filter(item => item.text.startsWith('inputs.')), [suggestions]);
  const exprLine = row => {
    if (!isNumericType(row.type) || choicesFor(row) || pickOnlyFor(module.class, row.name)) return null;
    // Round 3 PF-062: a length typed as a fraction is sent as its decimal (withUnit), and the line says what it is ("= 1.375 in"), with the
    // second unit and inch fractions when Preferences ask for them ("= 34.925 mm [1 3/8 in]")
    const text = values[row.name] ?? '', fraction = row.type === 'Length' && fractionLength(text, units);
    const shown = fraction ? null : evaluateHint(text, row.type, documentParameters, units), next = suggestNext(text, row.type, documentParameters);
    const echo = row.type === 'Length' && !shown?.value && !shown?.error ? lengthEcho(text, { units, decimals, dual, fractions }) || (fraction ? `= ${fraction}` : null) : null;
    if (!shown && !next.length && !echo) return null;
    return <span className="mf-eval-line">
      {shown?.value && <small className="mf-eval" role="status" aria-label={t('{name} value', { name: row.name })}>{shown.value}</small>}
      {echo && <small className="mf-eval" role="status" aria-label={t('{name} in other units', { name: row.name })}>{echo}</small>}
      {shown?.error && <small className="mf-eval bad" role="status" aria-label={t('{name} problem', { name: row.name })}>{shown.error}</small>}
      {next.length > 0 && <span className="mf-suggest" role="group" aria-label={t('{name} suggestions', { name: row.name })}>{next.map(item => <button type="button" key={item.label} tabIndex={-1} className="module-word" title={item.note ? `${item.label}: ${item.note}` : item.label}
        onMouseDown={event => event.preventDefault()} onClick={() => setValues(previous => ({ ...previous, [row.name]: item.insert }))}>{item.label}</button>)}</span>}
    </span>;
  };
  const driverLine = row => isDriverPort(module.class, row.name) && <CouplingDriver port={row.name} type={row.type} value={values[row.name]} self={module.name} onCommand={onCommand}
    onChoose={text => setValues(previous => ({ ...previous, [row.name]: text }))} />;   // a coupling's driver: chosen by joint (Audit AS-019)
  const inlineRow = row => !pickOnlyFor(module.class, row.name) && (['Length', 'Angle', 'Integer', 'Real', 'Number', 'Boolean'].includes(row.type) || Boolean(choicesFor(row)));   // a value: typed right on its row
  const [moreWords, setMoreWords] = useState(false);
  // A row's box that takes focus (a click on it, Tab, or Enter moving to it) has its whole value selected, so typing replaces it ("45 mm", not "45 mm100 mm").
  // The mouseup of the click that focused it would put the caret where the pointer was, so that one mouseup is held back; a second click in a focused box places the caret as usual.
  const selectAll = input => {
    input.select?.(); input.dataset.keepSelection = '1';
    window.setTimeout(() => { delete input.dataset.keepSelection; }, 600);
  };
  const keepSelection = event => { if (event.currentTarget.dataset.keepSelection) { event.preventDefault(); delete event.currentTarget.dataset.keepSelection; } };   // the mouseup of the click that focused the box
  const control = row => {
    if (module.class.endsWith('.StandardPart') && row.name === 'family') {
      const families = Object.keys(FAMILY_SIZES);
      return <><select aria-label={t('Choose hardware family')} value={values.family || '"dowel pin"'}
        onChange={event => setValues({ ...values, ...familyChosen(event.target.value, values.size ?? '"6"') })}>
        <option value="" disabled>{t('Choose family')}</option>
        {families.map(family => <option key={family} value={JSON.stringify(family)}>{family}</option>)}
      </select><input aria-label={t('family expression')} value={values.family || ''} placeholder={t('Family or parameter')}
        onChange={event => setValues({ ...values, family: event.target.value })} /></>;
    }
    if (module.class.endsWith('.StandardPart') && row.name === 'size' && familySizes(values.family || '"dowel pin"')) {
      return <><select aria-label={t('Choose size')} value={values.size || '"6"'} onChange={event => setValues({ ...values, size: event.target.value })}>
        <option value="" disabled>{t('Choose size')}</option>
        {familySizes(values.family || '"dowel pin"').map(size => <option key={size} value={JSON.stringify(size)}>{size}</option>)}
      </select><input aria-label={t('size expression')} value={values.size || ''} placeholder={t('Size or parameter')}
        onChange={event => setValues({ ...values, size: event.target.value })} /></>;
    }
    if (module.class.endsWith('.MateSet') && row.name === 'kinds') {   // one row per mate with its type, not a JSON list box (Audit AS-024)
      return <MateKindsList value={values.kinds || ''} onChange={kinds => setValues(previous => ({ ...previous, kinds }))} />;
    }
    if (/(?:^|\.)AssignPlasticRule$/.test(module.class) && row.name === 'rule') return <PlasticRuleChoice value={values.rule} onFocus={() => setActive('rule')} onChange={text => setValues(previous => ({ ...previous, rule: text }))} />;   // TG-135, TG-145
    if (namedMaterial && row.name === 'material') {
      let value = values.material ?? '';
      try { if (value.startsWith('"')) value = JSON.parse(value); } catch { /* allow an incomplete name while typing */ }
      return <><input aria-label={t('Material name')} list="feature-material-names" value={value} placeholder={t('Steel')}
        onFocus={() => setActive(row.name)} onChange={event => setValues(previous => ({ ...previous, material: event.target.value }))} />
        <datalist id="feature-material-names">{materials.map(item => <option key={item.name} value={item.name} />)}</datalist></>;
    }
    if (module.class === 'Geometry.Planes.AutoPlane' && row.name === 'constraints')   // a constraint per pick (Round 3 PF-037)
      return <PlaneConstraints picks={countPicks(values.at)} value={values.constraints} onChange={text => setValues(previous => ({ ...previous, constraints: text }))} />;
    if (perEdgeRow(module.class, row.name) && countPicks(values.at) > 0 && listItems(values[row.name]) !== null)   // a radius box per picked edge (Audit PF-007)
      return <EdgeRadii at={values.at} radii={values[row.name]} fallback={radiusFallback} onCommit={commitEdgeRadius} />;
    const options = suggestions.filter(item => !row.type || item.type === row.type || item.type === `named:${row.type}`), choices = rowChoices(module.class, row);
    return choices ? <select aria-label={t('{name} expression', { name: row.name })} title={rangeOf(row)} value={values[row.name] ?? ''} onFocus={() => setActive(row.name)}
      onChange={event => setValues(previous => (row.name === 'rule' ? withRule(module.class, { ...previous, rule: event.target.value }) : { ...previous, [row.name]: event.target.value }))}>
      <option value="">{defaultWords(row) || 'choose'}</option>
      {choices.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
    </select>
      : <><span className="mf-choice-box"><input aria-label={t('{name} expression', { name: row.name })} title={rangeOf(row)} value={ruleOverride(row) ? '' : values[row.name] ?? ''} readOnly={ruleOverride(row)} spellCheck={false} list={options.length ? `suggest-${row.name}` : undefined}
        onFocus={event => { setActive(row.name); selectAll(event.target); }} onMouseUp={keepSelection} placeholder={needsEdges && row.name === 'selector' ? t('or a word: all, top ...') : sheetWords(row) ?? zeroWords(module.class, row, values) ?? (row.default ? defaultWords(row, value => (row.type === 'Length' ? restateLength(value, units) : value)) : row.type === 'Length' ? t('number in {units}, or an expression', { units: units }) : 'expression')}
        onChange={event => { const text = event.target.value; setValues(previous => ({ ...previous, [row.name]: text, ...(inserting ? followedRows(module.class, row.name, text, previous, looked.current) : {}) })); /* Extrude two sides: side 2 follows side 1 until opened (TG-209) */ }} />
      {/* the browser's own list shows only entries matching what is typed, so with a value in the box it opened empty (item 33): this one
          lists every choice (the origin planes XY, YZ, XZ among them) whatever the box holds */}
      {options.length > 0 && !inlineRow(row) && <button type="button" className="mf-choice-open" aria-label={t('Choose {name}', { name: row.name })} aria-haspopup="listbox" aria-expanded={choicesFor_ === row.name}
        onClick={() => setChoicesFor(current => current === row.name ? null : row.name)}>▾</button>}</span>
      {fileAcceptFor(module.class, row.name) && <BrowseFile row={row} accept={fileAcceptFor(module.class, row.name)} sourcePath={sourcePath}
        onChosen={text => { setActive(row.name); setValues(previous => ({ ...previous, [row.name]: text })); }} />}
      {choicesFor_ === row.name && <div className="mf-choice-list" role="listbox" aria-label={t('{name} choices', { name: row.name })}>{[...options].reverse().map(item => <button type="button" role="option" key={item.text}
        aria-selected={String(values[row.name] ?? '') === item.text} onClick={() => { setValues(previous => ({ ...previous, [row.name]: item.text })); setChoicesFor(null); }}>
        <b title={item.text}>{valueWords(item.text)}</b>{item.note && <small>{item.note}</small>}</button>)}</div>}
      {options.length > 0 && <datalist id={`suggest-${row.name}`}>{options.map(item => <option key={item.text} value={item.text} label={item.note} />)}</datalist>}</>;
  };
  const pickOnly = row => /^\s*(\[\s*(Pick\([^)]*\)\s*,?\s*)*\]|Pick\([^)]*\))?\s*$/.test(String(values[row.name] ?? ''));   // nothing but clicked picks: no text box, just the count
  const stepBody = row => {
    const picks = openPickKind(module.class, row, values[row.name]), words = edgeClass && row.name === 'at' ? selectorWords(module.class, 'selector') : null;   // HS-14: any row of clicks reads as a count, not Pick text
    return <div className="step-body">
      {!((picks || framePicked(row)) && pickOnly(row)) && control(row)}
      {inserting && wantsSketch(row, values, suggestions) && <button type="button" className="module-word" title={t('Close this panel, draw the profile, and come back here with it when the sketch is finished')}
        onClick={() => window.dispatchEvent(new CustomEvent(SKETCH_FOR_FEATURE, { detail: { class: module.class, values } }))}>{t('Sketch it now')}</button>}   {/* hands-on HS-08 */}
      {inserting && <LeadButton className={module.class} row={row} values={values} suggestions={suggestions} ports={routePicks.ports} />}   {/* tool guide batch D: Make a pipe route first, Add a port first */}
      {/\.PortIn$/.test(module.class) && row.name === 'name' && <PortNameChoices ports={routePicks.ports} moduleOf={routePicks.moduleOf} solid={values.solid} value={values.name} onChoose={text => setValues(previous => ({ ...previous, name: text }))} />}
      {/\.Cables\.Harness$/.test(module.class) && ['wires', 'segments', 'connectors'].includes(row.name) && <HarnessTableButton values={values} ports={routePicks.ports} moduleOf={routePicks.moduleOf} setValues={setValues} />}
      {/\.Cables\.(Harness|HarnessSegment)$/.test(module.class) && (row.name === 'nodeNames' || row.name === 'segments') && <HarnessBuilder rowName={row.name} values={values} nodes={routePicks.nodes} firstNode={routePicks.firstNode} onFirst={routePicks.setFirstNode} setValues={setValues} />}
      {/* tool guide batch I (2026-12-09): a line, path or curve row gets Sketch it now too, and some rows a lead to the tool that makes their input */}
      {inserting && !wantsSketch(row, values, suggestions) && sketchRowFor(module.class, row.name) && <button type="button" className="module-word" title={t('Close this panel, draw the lines in a new sketch, and come back here with them when the sketch is finished')}
        onClick={() => window.dispatchEvent(new CustomEvent(SKETCH_FOR_FEATURE, { detail: { class: module.class, values, row: row.name } }))}>{t('Sketch it now')}</button>}
      {inserting && makeFirstFor(module.class, row.name, values[row.name], suggestions) && (lead => <button type="button" className="module-word" title={lead.title}
        onClick={() => window.dispatchEvent(new CustomEvent(SKETCH_FOR_FEATURE, { detail: { class: module.class, values, row: row.name, make: lead.class, replace: Boolean(lead.replace), output: lead.output, carry: carriedTo(lead, values, row.name) } }))}>{lead.label}</button>)(makeFirstFor(module.class, row.name, values[row.name], suggestions))}
      {oneOfMissing(module.class, row.name, values) && <p className="step-hint" role="status">{oneOfMissing(module.class, row.name, values)}</p>}
      {exprLine(row)}
      {driverLine(row)}
      {promptLine(row)}{promptTip(row)}
      {picks && <span className="module-picks" role="group" aria-label={t('{name} picks', { name: row.name })}>
        <small>{pickCountText(row, picks)}</small>
        {countPicks(values[row.name]) > 0 && <>{pointFieldKind(row.type) !== 'single' && <button type="button" className="module-word" onClick={() => setValues(previous => ({ ...previous, [row.name]: dropLastPick(previous[row.name]), ...droppedIndex(module.class, row.name, previous) }))}>{t('Remove last')}</button>}
          <button type="button" className="module-word" onClick={() => setValues(previous => ({ ...previous, [row.name]: '', ...droppedIndex(module.class, row.name, previous, true) }))}>{t('Clear')}</button></>}
      </span>}
      {framePicked(row) && pickOnly(row) && <span className="module-picks" role="group" aria-label={t('{name} picks', { name: row.name })}>
        <small>{framePickWords(row)}</small>
        {/* Re-pick empties the point so the next click sets it (the part it filled stays); Clear also forgets what the click landed on */}
        <button type="button" className="module-word" title={t('Click another face, hole or edge in the 3D view')} onClick={() => { setActive(row.name); setValues(previous => ({ ...previous, [row.name]: '' })); }}>{t('Re-pick')}</button>
        <button type="button" className="module-word" onClick={() => setValues(previous => ({ ...previous, [row.name]: '', [pickEntityField(module.class, row.name)]: '' }))}>{t('Clear')}</button>
      </span>}
      {row.name === 'entities' && /(?:^|\.)ReferenceSketch$/.test(module.class) && <ReferenceEntities values={values} setValues={setValues} setActive={setActive} />}
      {row.name === 'at' && /(?:^|\.)HoleAtPoints$/.test(module.class) && <HolePositions value={values.at} units={units} decimals={decimals}
        onChange={text => setValues(previous => ({ ...previous, at: text }))} />}
      {words && <span className="module-words" role="group" aria-label={t('edge words')}>
        {words.filter(word => moreWords || ['all', 'top', 'bottom', 'straight', 'circular', 'holes'].includes(word)).map(word => <button type="button" key={word} className={`module-word${(wordsIn(values.selector) || []).includes(word) ? ' on' : ''}`} title={edgeWordMeaning(word) || undefined}
          aria-pressed={(wordsIn(values.selector) || []).includes(word)} onClick={() => { const next = toggleWord(values.selector, word); if (next !== null) setValues(previous => ({ ...previous, selector: next })); }}>{word === 'all' ? t('All edges') : word}</button>)}
        <button type="button" className="module-word" onClick={() => setMoreWords(open => !open)}>{moreWords ? 'less' : 'more'}</button>
      </span>}
      {selectorWords(module.class, row.name) && <span className="module-words" role="group" aria-label={t('{name} words', { name: row.name })}>
        {selectorWords(module.class, row.name).map(word => <button type="button" key={word} className={`module-word${(wordsIn(values[row.name]) || []).includes(word) ? ' on' : ''}`}
          aria-pressed={(wordsIn(values[row.name]) || []).includes(word)} onClick={() => { const next = toggleWord(values[row.name], word); if (next !== null) setValues(previous => ({ ...previous, [row.name]: next })); }}>{word}</button>)}
      </span>}
      {row.name === 'at' && (rule || swapped) && <span className="module-rule" role="status">
        {swapped
          ? <>{t('Written as the rule')} <code>{swapped.words.join(', ')}</code>. <button type="button" className="module-word" onClick={usePicks}>{t('Use picks again')}</button></>
          : <>{t('These picks can be written as a rule:')} <code>{rule.words.join(', ')}</code> ({rule.words.map(word => rule.meanings?.[word] || word).join('; ')}{t('). A rule names every face that fits it, now and after later changes.')} <button type="button" className="module-word" onClick={useRule}>{t('Use rule instead')}</button></>}
      </span>}
    </div>;
  };
  const guessedRow = row => inserting && module.guessed?.[row.name] !== undefined && !looked.current.has(row.name)
    && String(values[row.name] ?? '').trim() === String(module.guessed[row.name]).trim();
  const stepRow = (row, number) => {
    const open = active === row.name, filled = hasValue(row) || chosenWords(row).length > 0, short = missing.includes(row.name) || (row.name === 'at' && missing.includes('edges'));
    const guess = guessedRow(row) && !open;
    const dot = <span className="step-dot" title={guess ? t('Filled in for you from the model: check it') : recalledRows.current.has(row.name) && values[row.name] !== undefined ? t('The value the last one was given') : undefined}>{guess ? '?' : filled && !open ? <Check size={10} /> : number || ''}</span>;
    if (inlineRow(row)) {   // the value is on the row itself: click it and type, or Tab to it; no stepping needed
      return <div className={`step-row inline${open ? ' now' : guess ? ' guessed' : filled ? ' done' : ''}${short && !open ? ' is-missing' : ''}`} key={row.name} data-step={row.name}>
        <div className="step-head static">{dot}
          <span className="step-name" onClick={event => { setActive(row.name); const field = event.currentTarget.closest('.step-row')?.querySelector('input:not([type=checkbox]), select, textarea'); field?.focus(); }}>{labelOf(row)}{open && <> {promptTip(row)}</>}</span>{control(row)}</div>   {/* a click on the label takes the row, as focusing its field does (and so shows the row's 3D handle) */}
        {open && exprLine(row)}
        {open && driverLine(row)}
        {open && promptLine(row, ' inline-hint')}
      </div>;
    }
    return <div className={`step-row${open ? ' now' : guess ? ' guessed' : filled ? ' done' : ''}${short && !open ? ' is-missing' : ''}`} key={row.name} data-step={row.name}>
      <button type="button" className="step-head" aria-expanded={open} onClick={() => setActive(row.name)}>
        {dot}<span className="step-name">{labelOf(row)}{row.required && !filled && !instead(row, values) && <b title={t('Required')}> *</b>}</span>
        {!open && <span className="step-value">{summaryOf(row)}{guess && <em className="step-guess" title={t('Filled in from the model, not chosen by you. Check it.')}>guessed</em>}</span>}
      </button>
      {open && stepBody(row)}
    </div>;
  };
  // a mate asks for its two clicks first, then which type of mate it is (GAP-057); any other tool says its kind at the top
  const mateTool = isClickMate(module.class);
  const kindRow = inserting && kinds.length > 1 && onKind && <div className="step-row inline kind" data-step="kind">
    <div className="step-head static"><span className="step-dot">≡</span><span className="step-name">{toolRowName(kinds, info?.parameters)}</span>
      {kinds.some(kind => kind.tab) ? <MateKindTabs kinds={kinds} cls={module.class} values={values} onKind={onKind} /> : <select aria-label={t('Kind')} value={module.class} onChange={event => onKind(event.target.value, values)}>
        {kinds.map(kind => <option key={kind.class} value={kind.class}>{kind.label}</option>)}
      </select>}</div>
  </div>;
  const lastPickRow = mateTool ? steps.findLastIndex(row => framePickRow(module.class, row.name) || pointFieldKind(row.type)) : -1;
  return <DockedPanel>
    <form className="modal module-form step-panel" role="dialog" aria-modal="true" aria-labelledby="module-form-title" onSubmit={submit} onMouseDownCapture={holdRepeatedClick} onClickCapture={holdRepeatedClick} ref={panel} style={kindHeight ? { minHeight: kindHeight } : undefined}
      onKeyDown={event => {
        if (event.key === 'Escape' && !busy) onCancel();
        else if (event.key === 'Enter' && !event.shiftKey && /^(INPUT|SELECT)$/.test(event.target.tagName) && event.target.type !== 'checkbox' && !event.target.closest('.module-name')) { event.preventDefault(); goNext(event); }
      }}>
      <div className="modal-heading"><h2 id="module-form-title"><span className="module-verb">{inserting ? t('Insert') : t('Edit')}</span> {inserting ? spaced(shortClass(module.class)) : module.name} <small>{inserting ? module.class.split('.').slice(1, -1).join(' · ') : spaced(shortClass(module.class))}</small></h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} disabled={busy} onClick={onCancel}><X size={16} /></button></div>
      <div className="modal-body">
        {inserting && !info && !error && <p className="module-summary" role="status">{t('Loading inputs…')}</p>}
        {guide && <div className="guide-bar" role="status" aria-label={t('Guided selection')}><b>{guide.text}</b>
          {firstHint && <span className="guide-warn">{firstHint}</span>}
          {steps.some(row => isSelectRow(row, picksOf(row))) && <span className="guide-taken">{taken.map(item => <button type="button" key={item.name} className="guide-chip" title={`${labelOf(item)}: ${bodyWords(item.text, suggestions) || valueWords(item.text)}. Click to take it out.`}
            onClick={() => { setValues(previous => ({ ...previous, [item.name]: '' })); setActive(item.name); }}><span>{labelOf(item)}: {framePicked(item) ? framePickWords(item) : bodyWords(item.text, suggestions) || valueWords(item.text)}</span> ×</button>)}</span>}
        </div>}
        <div className="step-list">
          {info && (hasEndControls(controls) || dirSpec) && <div className="step-row inline direction" data-step="direction">
            <div className="step-head static"><span className="step-dot">⇄</span><span className="step-name">{dirSpec || controls.reverse || controls.direction ? t('Direction') : t('Result')}</span>
              <span className="mf-direction">
                {dirSpec && <select aria-label={t('Direction to go along')} title={t('Which way it goes: square to the sketch or a plane, along an edge, or along an axis. Reverse turns it.')} value={dirKey}
                  onChange={event => { const key = event.target.value; looked.current.add('direction'); setValues(previous => ({ ...previous, ...applyDirection(dirSpec, key, previous) }));
                    const next = key === 'plane' ? dirSpec.plane : key === 'line' ? dirSpec.axisAt : key === 'custom' ? dirSpec.fields[0] : null;
                    if (next) setActive(next); }}>
                  {directionChoices(dirSpec, values).map(choice => <option key={choice.key} value={choice.key}>{choice.label}</option>)}
                </select>}
                {controls.reverse && <button type="button" className={`module-word${isReversed(values[controls.reverse]) ? ' on' : ''}`} aria-pressed={isReversed(values[controls.reverse])} title={t('Turn the feature the other way')}
                  onClick={() => setValues(previous => ({ ...previous, [controls.reverse]: reverseValue(previous[controls.reverse]) }))}>{t('Reverse')}</button>}
                {controls.direction && <select aria-label={t('Direction')} value={values[controls.direction] ?? ''} onChange={event => setValues(previous => ({ ...previous, [controls.direction]: event.target.value }))}>
                  <option value="">{defaultWords((info.parameters || []).find(row => row.name === controls.direction)) || 'default'}</option>
                  {choicesFor((info.parameters || []).find(row => row.name === controls.direction)).map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
                </select>}
                {controls.merge && operationChoices(info.parameters || []).length > 0 && <select aria-label={t('Operation')} title={t('New body, join it to the bodies, cut it out of them, or keep only what it shares with them (Audit PF-001)')} value={`"${operationWord(values[controls.merge])}"`}
                  onChange={event => setValues(previous => operationValues(previous, operationWord(event.target.value), mergeTarget.current, (info.parameters || []).some(row => row.name === 'targets')))}>
                  {operationChoices(info.parameters || []).map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}</select>}
                {controls.merge && !operationChoices(info.parameters || []).length && <label className="mf-merge" title={t('Join the result to the body it touches instead of leaving a separate one')}><input type="checkbox" aria-label={t('Merge result')} checked={isMerged(values[controls.merge])}
                  onChange={event => setValues(previous => {
                    const on = event.target.checked, next = { ...previous, [controls.merge]: mergeValue(on, previous[controls.merge]) };
                    if ((info.parameters || []).some(row => row.name === 'targets')) {
                      if (on && !String(previous.targets ?? '').trim()) { const target = mergeTarget.current; if (target) next.targets = `[${target}]`; }
                      else if (!on && isMerged(previous[controls.merge])) next.targets = '';
                    }
                    return next;
                  })} /> {t('Merge result')}</label>}
              </span></div>
          </div>}
          {!mateTool && kindRow}
          {takesFavourites(module.class) && <HoleFavourites values={values} onValues={setValues} />}   {/* Audit PF-006: Hole Wizard favourites */}
          {onKind && radiusToggleFor(module.class) && <div className="step-row inline radius-toggle" data-step="multiple-radius">   {/* Audit PF-007: Multiple radius as a tick of the Fillet panel */}
            <div className="step-head static"><span className="step-dot">R</span>
              <label className="mf-merge" title={t('Give each picked edge its own radius, in one fillet so the blends meet at shared corners')}><input type="checkbox" aria-label={t('Multiple radius')} checked={radiusToggleFor(module.class).on}
                onChange={() => onKind(radiusToggleFor(module.class).other, carryRadius(module.class, values))} /> {radiusToggleFor(module.class).label}</label></div>
          </div>}
          {inserting && info?.component && <fieldset className="component-placement"><legend>{t('Component placement')}</legend>
            {info.configurations?.length > 0 && <label><span>{t('Configuration')}</span><select value={configuration} onChange={event => setConfiguration(event.target.value)}>
              <option value="">{t('Current model')}</option>{info.configurations.map(id => <option key={id}>{id}</option>)}</select></label>}
            {Object.entries({ dx: 'X offset', dy: 'Y offset', dz: 'Z offset', angle: 'Rotation about Z' }).map(([key, label]) =>
              <label key={key}><span>{label}</span><input value={placement[key] || ''} placeholder={key === 'angle' ? t('0 deg') : t('0 mm')}
                title={key === 'angle' ? t('Type the turn, or drag the ring round the arc in the 3D view (steps of 5 degrees; Alt for single degrees)') : t('Type the offset, or drag the arrow along {value} in the 3D view', { value: key.slice(1).toUpperCase() })}
                onFocus={() => { setActive(''); setPlaceOnFace(false); setPlaceFocus(key); }}
                onChange={event => setPlacement(old => ({ ...old, [key]: event.target.value }))} /></label>)}
            <button type="button" className="module-word" aria-pressed={placeOnFace} title={t('Click a face of the assembly in the 3D view: the part\'s origin goes there')}
              onClick={() => { setActive(''); setPlaceFocus(''); setPlaceOnFace(on => !on); }}>{placeOnFace ? t('Click a face in the 3D view...') : t('Place on a face')}</button>
          </fieldset>}
          {inserting && module.class === 'Geometry.Assembly.Component' && <label><input type="checkbox" checked={activate} onChange={event => setActivate(event.target.checked)} /> {t('Activate component after creation')}</label>}
          {classGroups ? layoutRows(module.class, shownSteps).map(({ group, rows: inGroup }) => {
            const number = row => (steps.includes(row) ? drawnSteps.indexOf(row) + 1 : null);
            if (!group) return inGroup.map(row => stepRow(row, number(row)));
            const on = classGroupOn(group, valueOf, tickedGroups), open = on && !closedGroups.has(group.id);
            return <div className={`step-group${on ? ' on' : ''}`} key={group.id} data-group={group.id} role="group" aria-label={group.label}>
              <div className="step-group-head">
                {group.toggle ? <label title={t('{label}: tick to use it', { label: group.label })}><input type="checkbox" aria-label={group.label} checked={on} onChange={event => {
                  const ticked = event.target.checked;
                  setTickedGroups(previous => { const next = new Set(previous); if (ticked) next.add(group.id); else next.delete(group.id); return next; });
                  setValues(previous => toggledValues(group, ticked, previous));
                }} /> {group.label}</label> : <span>{group.label}</span>}
                {on && <button type="button" className="icon-button step-group-fold" aria-expanded={open} title={open ? t('Fold the group') : t('Open the group')}
                  onClick={() => setClosedGroups(previous => { const next = new Set(previous); if (next.has(group.id)) next.delete(group.id); else next.add(group.id); return next; })}>
                  {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}</button>}
              </div>
              {open && inGroup.map(row => stepRow(row, number(row)))}
            </div>;
          }) : <>
          {info && <PlacementRows cls={module.class} info={info} values={values} setValues={setValues} active={active} setActive={setActive} setPicked={setPicked} visible={visible} inserting={inserting} units={units} decimals={decimals} />}
          {steps.map((row, index) => <React.Fragment key={row.name}>{stepRow(row, index + 1)}{index === lastPickRow && kindRow}</React.Fragment>)}
          {mateTool && lastPickRow < 0 && kindRow}
          {groups.map(group => {   // Direction 2, From, Limits ...: an optional group is ticked on, a plain one opened (Audit PF-010)
            const on = groupOpen(group), set = group.rows.filter(row => hasValue(row)).length;
            return <div className={`step-group${on ? ' on' : ''}${group.optional ? ' optional' : ''}`} key={group.id} data-group={group.id} role="group" aria-label={group.title}>
              <div className="step-group-head">
                {group.optional
                  ? <label title={on ? t('Untick to leave out {value}: its values go back to the defaults', { value: group.title.toLowerCase() }) : t('Tick to use {value}', { value: group.title.toLowerCase() })}><input type="checkbox" aria-label={group.title} checked={on} onChange={event => tickGroup(group, event.target.checked)} /><span className="step-name">{group.title}</span></label>
                  : <button type="button" aria-expanded={on} onClick={() => tickGroup(group, !on)}><span className="step-dot">{on ? <ChevronDown size={10} /> : <ChevronRight size={10} />}</span><span className="step-name">{group.title}</span></button>}
                {!on && !group.optional && set > 0 && <span className="step-value">{t('{set} set', { set: set })}</span>}
              </div>
              {on && <div className="step-group-rows">{group.rows.map(row => stepRow(row, null))}</div>}
            </div>;
          })}
          {moreOpen && extras.map(row => stepRow(row, null))}
          </>}
          {(extras.length > 0 || inserting || info?.summary) && <div className="step-row more">
            <button type="button" className="step-head" aria-expanded={moreOpen} onClick={() => setMoreOpen(open => !open)}>
              <span className="step-dot">{moreOpen ? <ChevronDown size={10} /> : <ChevronRight size={10} />}</span><span className="step-name">{t('More')}</span>
              {!moreOpen && <span className="step-value">{[...extras.map(labelOf).slice(0, 2).map(text => text.toLowerCase()), 'name', 'code'].slice(0, 3).join(', ')}</span>}
            </button>
            {moreOpen && <div className="step-body">
              {inserting && <label className="field module-field module-name"><span>name<small>optional</small></span>
                <input aria-label={t('Module name')} value={name} spellCheck={false} placeholder={t('chosen for you')} onChange={event => setName(event.target.value)} /></label>}
              {info?.summary && <details className="module-about"><summary>{t('About this feature')}</summary><p className="module-summary">{info.summary}</p></details>}
              {(() => {   // the MT this form writes, as it will appear in the code view
                const text = inserting ? writesPreview(module.class, changes, name.trim()) : Object.entries(changes).map(([port, value]) => (value === null ? `${module.name}.${port} removed` : `${module.name}.${port} = ${value};`)).join(String.fromCharCode(10));
                const any = text && (inserting ? Object.keys(changes).length > 0 : true);
                return any ? <details className="module-code"><summary>{t('MT this writes')}</summary><MtCode className="module-writes" label={t('MT this writes')} text={text} /></details> : null;
              })()}
            </div>}
          </div>}
        </div>
        {TRADE_NOTES[shortClass(module.class || '')] && <p className="module-pick" role="note">{TRADE_NOTES[shortClass(module.class || '')]}</p>}
        {/OffsetPlane$/.test(module.class || '') && <p className="module-pick" role="status">{offsetHint(values.plane, values.distance)} <button type="button" className="button" onClick={() => setValues(current => ({ ...current, distance: flipSign(current.distance) }))}>{t('Flip')}</button></p>}
        {mateFlip && /^\s*-/.test(String(values.offset ?? '')) && <p className="module-pick" role="status">{t('A minus offset goes into the other part.')} <button type="button" className="button" onClick={() => setValues(current => ({ ...current, offset: flipSign(current.offset) }))}>{t('Flip')}</button></p>}{/* DM-125 */}
        {suggestions.length > 0 && picked && <p className={`module-pick${pickTarget ? ' picking' : ''}`} role="status">{`${picked}.`}{pickTarget && under ? ` Now: ${under}.` : ''}</p>}
        {showable && <label className="module-expose"><input type="checkbox" checked={expose} onChange={event => setExpose(event.target.checked)} /><span>{t('Show in the 3D view')}</span></label>}
        {missing.length > 0 && <p className="module-needs" role="status">{needsEdges && missing.includes('edges') ? `Choose the edges: click them in the 3D view, or pick a word such as all or top.${missing.length > 1 ? ' Also needs: ' + missing.filter(name => name !== 'edges').map(name => labelOf({ name })).join(', ') : ''}` : t('Still needed: {value}', { value: stillNeeded(module.class, missing, name => labelOf({ name })) })}</p>}
      </div>
      <div className="modal-actions">{error ? <KernelError className="three-group-error module-action-error" role="alert" text={error} />
        : previewError && <KernelError className="three-group-error module-action-error module-preview-error" role="alert" text={previewError} />}
        <button type="button" className="button" disabled={busy} onClick={onCancel}>{t('Cancel')}</button>
        {inserting && <button type="button" className="button" disabled={busy || !ready} title={t('Add this and keep the command open for the next one')} onClick={() => submit({ preventDefault() {} }, true)}>{t('Apply')}</button>}
        {onPreview && <label className="module-preview-toggle" title={t('Show the result in the 3D view as you change it. Off: the model is built once, at OK')}><input type="checkbox" checked={previewOn} onChange={event => setLivePreview(event.target.checked)} />{t('Preview')}</label>}
        {!inserting && <button type="button" className={`icon-button module-pin${pinned ? ' on' : ''}`} aria-pressed={pinned} aria-label={t('Keep the panel open after OK')} title={pinned ? t('Pinned: OK applies the change and the panel stays open. Click to unpin') : t('Pin: keep the panel open after OK, to change the feature again')} onClick={() => setPinned(on => !on)}><Pin size={14} /></button>}
        <button type="button" className="button primary" disabled={busy || !ready} onClick={() => submit({ preventDefault() {} })}>{busy ? t('Applying…') : 'OK'}</button></div>
    </form>
  </DockedPanel>;
}

// Right-click menus that fit what was clicked: empty space, a flat face, a curved face, an edge or a corner of a body in the 3D view.
// Pure functions (no React, no three.js) so the menus can be tested: the 3D view finds the target, this module lists the items, and the
// view runs an item by its `run` record:
//   { type: 'insert', class, bindings }   open the insert panel of a class with inputs filled in (mt-insert-module)
//   { type: 'action', action, target }    a ribbon action (mt-action), for example 'inspect:measure'
//   { type: 'module', action, name(s) }   a Browser action on a module of the open file (mt-module-act): edit, find, timeline, delete...
//   { type: 'view', detail }              a 3D view command (mt-view-command)
//   { type: 'face', purpose }             sketch or put a plane on the clicked face (the face-pick path of the sketcher)
//   { type: 'local', name }               handled inside the 3D view (visibility, selection, export of this body, ask)
//   { type: 'entity', action }            pick the clicked face or edge, then grow the pick as the pick bar does: 'loop' (Select Loop), 'tangent' (Tangent Chain / Faces)
// The menu of a face, edge or corner keeps to about ten rows, the commonest first; the rest are under More (Audit PF-018, 2026-12-08: the flat-face menu had ~30 rows
// and ran off the window).
import { flatPartItems } from './partWork.js';
import { pickToken } from './moduleCommands.js';
import { tintAskItem, tintItem } from './displayStates.js';
import { uncutItem } from './uncutParts.js';

// The modules of the open file that made a body, newest first: the call chain's entries one level below the file itself
// (`make_output.topWood` -> topWood). Entries deeper down (`make_output.top.plate`) are inside one of those modules.
export function bodyModules(callChain = [], openPath = '') {
  const names = [];
  for (const entry of callChain || []) {
    // a module written inside a loop runs once per item (make_output.each_i[3].whitePawn): the loop step is not a module of the file
    const parts = String(entry?.instance_path || '').split('.').filter(part => !/^each_\w+\[\d+\]$/.test(part));
    if (parts.length === 2 && parts[1] && !names.includes(parts[1])) names.push(parts[1]);
  }
  const last = callChain?.[callChain.length - 1];
  if (openPath && last?.source_path && last.source_path !== openPath) return [];   // a body from another file: not this file's modules
  return names.reverse();
}

// `module.port` of the solid a new feature on this body should read: the newest module's output. A member of a frame is one of a list, so it is
// named by its number (`frame.members[0]`): the whole list does not fit a tool that takes one body (audit TR-009, 2026-12-13).
const FRAME = /\/(Custom)?StructuralMember\.mt$/;
export function solidOf(callChain = [], openPath = '') {
  for (const entry of [...(callChain || [])].reverse()) {
    const parts = String(entry?.instance_path || '').split('.');
    if (parts.length === 2 && parts[1] && (!openPath || callChain[callChain.length - 1]?.source_path === openPath)) {
      const number = FRAME.test(entry.source_path || '') && callChain.map(inner => String(inner?.instance_path || '').slice(entry.instance_path.length).match(/^\.each_\w+\[(\d+)\]\.\w+$/)).find(Boolean)?.[1];
      // a joint gives its part as `solid` and again in the list `solids`: the one body is meant
      const one = entry.output_port === 'solids' && callChain.some(item => item?.instance_path === entry.instance_path && item.output_port === 'solid');
      return `${parts[1]}.${one ? 'solid' : entry.output_port || 'solid'}${number ? `[${number}]` : ''}`;
    }
  }
  return '';
}

// Whether the triangles [range) of a mesh lie in one plane: every triangle normal within half a degree of the first. `positions` is the flat
// xyz array, `index` the triangle index array.
export function facePlanar(positions, index, range) {
  if (!positions || !index || !range || range[1] <= range[0]) return false;
  let first = null;
  const normal = triangle => {
    const [a, b, c] = [0, 1, 2].map(k => index[triangle * 3 + k] * 3);
    const u = [positions[b] - positions[a], positions[b + 1] - positions[a + 1], positions[b + 2] - positions[a + 2]];
    const v = [positions[c] - positions[a], positions[c + 1] - positions[a + 1], positions[c + 2] - positions[a + 2]];
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], length = Math.hypot(...n);
    return length > 0 ? n.map(x => x / length) : null;
  };
  for (let triangle = range[0]; triangle < range[1]; triangle++) {
    const n = normal(triangle);
    if (!n) continue;
    if (!first) { first = n; continue; }
    if (Math.abs(first[0] * n[0] + first[1] * n[1] + first[2] * n[2]) < 0.99996) return false;   // within half a degree: the view's mesh is single precision
  }
  return Boolean(first);
}

const pickList = target => (target?.point ? `[${pickToken(target.point, target.direction)}]` : '');
const insert = (cls, target, extra = {}) => ({ type: 'insert', class: cls, bindings: { ...(target.solid ? { solid: target.solid } : {}), ...extra } });
const atInsert = (cls, target, extra = {}) => insert(cls, target, { at: pickList(target), ...(cls.endsWith('Edges') || cls.endsWith('Faces') ? { selector: '""' } : {}), ...extra });
// Construct items for what was clicked (Model > Construct classes of P1): an axis, plane or point from that face, edge or corner, as plain rows of the
// More sub-menu (which has no sub-menus of its own)
const constructRows = (target, rows) => rows.map(([label, cls]) => ({ id: `construct:${cls}`, label, icon: 'Axis3d', run: atInsert(`Geometry.${cls}`, target) }));
// Normal To (Ctrl+8): the view looks straight at the face; again, at its back. Audit PF-019 (2026-12-08)
export const NORMAL_TO_KEY = 'Ctrl+8';
const normalTo = target => ({ id: 'normal-to', label: 'Normal To', icon: 'ScanEye', key: NORMAL_TO_KEY, run: { type: 'view', detail: { action: 'view:normal-to', frame: { center: target.point, normal: target.direction, half: 0, front: true } } } });
// Select Loop and Tangent Chain / Faces, the pick bar's commands (EntityTools.jsx), from the right-click. Audit PF-008 (2026-12-08)
const selectLoop = { id: 'select-loop', label: 'Select Loop', icon: 'SquareDashed', run: { type: 'entity', action: 'loop' } };

// The items of the menu for `target` = { kind: 'empty'|'face'|'edge'|'vertex', planar, id, label, point, direction, modules, solid }
// and `state` = { selected: number, hidden: boolean, ghosted: boolean, hits: [{id, label}] (everything under the cursor), canAsk }.
export function sceneMenu(target = { kind: 'empty' }, state = {}) {
  const items = [], add = (item) => items.push(item), rule = () => items.length && !items[items.length - 1].rule && items.push({ rule: true });
  const more = [], later = item => more.push(item), laterRule = () => more.length && !more[more.length - 1].rule && more.push({ rule: true });   // the More sub-menu
  const modules = target.modules || [], newest = modules[0];
  const findItems = () => {
    if (!newest) return;
    later({ id: 'find-browser', label: 'Find in Browser', icon: 'ListTree', run: { type: 'module', action: 'find', name: newest } });
    later({ id: 'find-timeline', label: 'Find in Timeline', icon: 'History', run: { type: 'module', action: 'timeline', name: newest } });
  };
  const editItems = () => {
    if (!modules.length) return;
    add(modules.length === 1 ? { id: 'edit-feature', label: 'Edit Feature', icon: 'PencilLine', run: { type: 'module', action: 'edit', name: newest } }
      : { id: 'edit-feature', label: 'Edit Feature', icon: 'PencilLine', children: modules.map(name => ({ id: `edit:${name}`, label: name, run: { type: 'module', action: 'edit', name } })) });
    add({ id: 'edit-profile', label: 'Edit Profile Sketch', icon: 'PencilRuler', run: { type: 'module', action: 'editProfile', names: modules } });
  };
  // The body rows every face, edge and corner menu ends with: Measure, Appearance, Hide and Delete on the menu, the rest under More, then More itself.
  const bodyTail = () => {
    rule();
    add({ id: 'measure', label: 'Measure', icon: 'Ruler', run: { type: 'action', action: 'inspect:measure', target: actionTarget(target, true) } });
    add({ id: 'appearance', label: 'Appearance', icon: 'Palette', key: 'A', run: { type: 'action', action: 'manage:appearance', target: actionTarget(target, target.kind === 'face') } });
    if (target.id) { later(tintAskItem([target.id])); later(uncutItem([target.id])); }
    if (state.part) add({ id: 'part', label: `Part ${state.part.name}`, icon: 'Link2', children: flatPartItems(state.part.name, state.part) });      // in an assembly: replace, copy with mates, sub-assembly
    rule();
    add({ id: 'hide', label: 'Hide', icon: 'EyeOff', key: 'V', run: { type: 'local', name: 'hide' } });
    if (newest) add({ id: 'delete', label: 'Delete', icon: 'Trash2', key: 'Del', danger: true, run: { type: 'module', action: 'delete', name: newest } });
    laterRule();
    later({ id: 'material', label: 'Physical Material', icon: 'Weight', run: { type: 'action', action: 'manage:material', target: actionTarget(target, false) } });
    later({ id: 'properties', label: 'Properties', icon: 'Info', run: { type: 'action', action: 'inspect:properties', target: actionTarget(target, false) } });
    later({ id: 'save-mesh', label: 'Save As Mesh', icon: 'Download', run: { type: 'local', name: 'save-mesh' } });
    later({ id: 'move-drag', label: 'Move (drag)', icon: 'Move3d', run: { type: 'view', detail: { action: 'view:move-triad', id: target.id, solid: target.solid } } });
    laterRule();
    later({ id: 'select-other-list', label: 'Select Other (faces, edges…)', icon: 'Layers', key: 'Alt+click', run: { type: 'view', detail: { action: 'view:select-other' } } });   // everything under the pointer
    findItems();
    const rows = tidy(more);
    if (rows.length) { rule(); add({ id: 'more', label: 'More', icon: 'Layers2', children: rows }); }
  };
  if (target.kind !== 'empty' && (state.hits || []).length > 1)
    add({ id: 'select-other', label: 'Select Other', icon: 'Layers', children: state.hits.map(hit => ({ id: `select:${hit.id}`, label: hit.label || hit.id, run: { type: 'local', name: 'select', id: hit.id } })) });
  if (target.kind === 'empty') {
    add({ id: 'create-sketch', label: 'Create Sketch', icon: 'PencilLine', key: 'K', run: { type: 'action', action: 'sketch:new' } });
    add({ id: 'navigate', label: 'Navigate', icon: 'Move3d', children: [
      { id: 'nav-orbit', label: 'Orbit', run: { type: 'view', detail: { action: 'view:nav:orbit' } } },
      { id: 'nav-pan', label: 'Pan', run: { type: 'view', detail: { action: 'view:nav:pan' } } },
      { id: 'nav-zoom', label: 'Zoom', run: { type: 'view', detail: { action: 'view:nav:zoom' } } },
      { id: 'nav-spin', label: 'Continuous orbit', run: { type: 'view', detail: { action: 'view:nav:spin' } } }] });
    add({ id: 'fit', label: 'Fit', icon: 'Expand', key: 'F6', run: { type: 'view', detail: { action: 'fit' } } });
    add({ id: 'home', label: 'Home View', icon: 'Home', run: { type: 'view', detail: { action: 'view:iso' } } });
    add({ id: 'zoom-selection', label: 'Zoom to Selection', icon: 'Expand', run: { type: 'view', detail: { action: 'view:zoomSelection' } } });
    rule();
    add({ id: 'show-all', label: state.ghosted && !state.hidden ? 'Unisolate' : 'Show All', icon: 'Eye', disabled: !state.hidden && !state.ghosted, run: { type: 'local', name: 'show-all' } });
    add({ id: 'origin', label: state.originShown === false ? 'Show Origin' : 'Hide Origin', icon: 'Crosshair', run: { type: 'local', name: 'origin' } });
    rule();
    add({ id: 'extrude', label: 'Extrude', icon: 'ArrowUpFromLine', key: 'E', run: { type: 'insert', class: 'Geometry.Solids.Extrude', bindings: {} } });   // the one Extrude with end conditions (Audit PF-001)
    add({ id: 'fillet', label: 'Fillet', icon: 'CornerUpRight', key: 'F', run: { type: 'insert', class: 'Geometry.Operations.FilletEdges', bindings: {} } });
    rule();
    add({ id: 'undo', label: 'Undo', icon: 'Undo2', key: 'Ctrl+Z', run: { type: 'action', action: 'edit:undo' } });
    add({ id: 'redo', label: 'Redo', icon: 'Redo2', key: 'Ctrl+Y', run: { type: 'action', action: 'edit:redo' } });
    return tidy(items);
  }
  const faceSelections = () => {   // the pick bar's face commands
    laterRule();
    later(selectLoop);
    later({ id: 'tangent-faces', label: 'Tangent Faces', icon: 'Link2', run: { type: 'entity', action: 'tangent' } });
  };
  if (target.kind === 'face' && target.planar) {
    add({ id: 'create-sketch', label: 'Create Sketch', icon: 'PencilLine', run: { type: 'face', purpose: 'sketch' } });
    // Audit PF-054 (2026-12-08): this runs Press Pull on the face, so it says so (it was labelled Extrude, with Extrude's key E)
    add({ id: 'press-pull', label: 'Press Pull', icon: 'Move3d', key: 'Q', run: atInsert('Geometry.Operations.PressPullFaces', target) });
    add({ id: 'hole', label: 'Hole Here', icon: 'CircleDot', run: atInsert('Geometry.Operations.HoleAtPoints', target) });
    rule(); editItems();
    rule(); add(normalTo(target));
    later({ id: 'offset-plane', label: 'Offset Plane', icon: 'Layers2', run: { type: 'face', purpose: 'plane' } });
    later({ id: 'shell', label: 'Shell', icon: 'SquareDashed', run: insert('Geometry.Operations.ShellSolid', target) });
    later({ id: 'draft', label: 'Draft', icon: 'Triangle', run: atInsert('Geometry.Operations.DraftFaces', target) });
    later({ id: 'delete-face', label: 'Delete Face', icon: 'Minus', run: atInsert('Geometry.Operations.DeleteFaces', target) });
    faceSelections();
    laterRule();
    constructRows(target, [['Axis Perpendicular To Face', 'Curves.AxisNormalToFace'], ['Tangent Plane', 'Planes.TangentPlane']]).forEach(later);
    laterRule();
    later({ id: 'section', label: 'Section View', icon: 'SquareSplitHorizontal', run: { type: 'view', detail: { action: 'section:plane', origin: target.point, normal: target.direction } } });
    later({ id: 'print-face', label: 'Print Face (lay on it)', icon: 'Printer', run: atInsert('Geometry.Operations.LayOnFace', target) });
    later({ id: 'print-stl', label: 'Save As Mesh On This Face (STL)', icon: 'Download', run: { type: 'action', action: 'export:stlbinary', target: { only: [target.id].filter(Boolean), lay: target.point } } });
    bodyTail();
    return tidy(items);
  }
  if (target.kind === 'face') {   // a curved face
    add({ id: 'press-pull', label: 'Press Pull', icon: 'Move3d', key: 'Q', run: atInsert('Geometry.Operations.PressPullFaces', target) });
    add({ id: 'draft', label: 'Draft', icon: 'Triangle', run: atInsert('Geometry.Operations.DraftFaces', target) });
    add({ id: 'delete-face', label: 'Delete Face', icon: 'Minus', run: atInsert('Geometry.Operations.DeleteFaces', target) });
    rule(); editItems();
    later({ id: 'shell', label: 'Shell', icon: 'SquareDashed', run: insert('Geometry.Operations.ShellSolid', target) });
    faceSelections();
    laterRule();
    constructRows(target, [['Axis Through Cylinder/Cone/Torus', 'Curves.AxisThroughRound'], ['Tangent Plane', 'Planes.TangentPlane']]).forEach(later);
    bodyTail();
    return tidy(items);
  }
  // an edge or a corner
  if (target.kind === 'edge') {
    add({ id: 'fillet', label: 'Fillet', icon: 'CornerUpRight', key: 'F', run: atInsert('Geometry.Operations.FilletEdges', target) });
    add({ id: 'chamfer', label: 'Chamfer', icon: 'Slash', key: 'C', run: atInsert('Geometry.Operations.ChamferEdges', target) });
    rule();
    add(selectLoop);   // the edges round a face this edge bounds
    add({ id: 'tangent-chain', label: 'Tangent Chain', icon: 'Link2', run: { type: 'entity', action: 'tangent' } });
  }
  constructRows(target, target.kind === 'vertex' ? [['Point At Vertex', 'Points.PointAtVertex']]
    : [['Axis Through Edge', 'Curves.AxisThroughEdge'], ['Point At Centre Of Circle', 'Points.PointAtCentre'], ['Axis Through Round Edge', 'Curves.AxisThroughRound']]).forEach(later);
  rule(); editItems();
  bodyTail();
  return tidy(items);
}

// The mini toolbar of a picked face, edge or corner (the pick bar, EntityTools.jsx): the commands used most for that kind of pick, taken from its
// right-click menu so both run the same way, as SolidWorks' context toolbar. A flat face: Sketch on it, Press Pull it, look Normal To it, Hide the
// body; a curved face: Press Pull, Hide; an edge: Fillet, Chamfer, Edit Feature, Hide; a corner: Edit Feature, Hide. The bar's own Edit (the step
// that made the face) stands for Edit Feature on a face. Audit PF-017 (2026-12-08)
const PICK_BAR = { flat: ['create-sketch', 'press-pull', 'normal-to', 'hide'], curved: ['press-pull', 'hide'], edge: ['fillet', 'chamfer', 'edit-feature', 'hide'], vertex: ['edit-feature', 'hide'] };
export function pickBarItems(target) {
  if (!target || !['face', 'edge', 'vertex'].includes(target.kind)) return [];
  const wanted = PICK_BAR[target.kind === 'face' ? (target.planar ? 'flat' : 'curved') : target.kind];
  const items = sceneMenu(target, {}).filter(item => !item.rule && !item.children);
  return wanted.map(id => items.find(item => item.id === id)).filter(Boolean);
}

// What an action needs to know about the click: the body, the module that made it, and the picked point when it matters.
function actionTarget(target, withPoint) {
  return { kind: target.kind, id: target.id || null, module: (target.modules || [])[0] || null, point: withPoint ? target.point || null : null, direction: withPoint ? target.direction || null : null };
}

// No rule first, last or twice.
function tidy(items) {
  const out = [];
  for (const item of items) if (!(item.rule && (!out.length || out[out.length - 1].rule))) out.push(item);
  while (out.length && out[out.length - 1].rule) out.pop();
  return out;
}

// Audit AS-005 (2026-12-08): a component row's own commands, as a CAD component menu has them. Fix holds the component where it is (its `grounded`
// input; mates then move the other parts onto it), Float lets mates and drags move it again; Isolate hides every other body, as on a body row.
// `bodyId` is a shown body the component makes (null: nothing of it is shown, so there is nothing to isolate).
// Round 3 (2026-12-09): a plain part module (`module Bottle.Cup cup;`) has the same row commands. It has no `grounded` input, so the file keeps
// it in its `fixed` list (`fixedParts`, from the document); the server's component.fix writes either. Isolate keeps every body the part makes.
export function componentRowItems(module = {}, { bodyId = null, fixedParts = [], marks = null, names = [] } = {}) {
  const fixed = String(module.bindings?.grounded ?? '').trim() === 'true' || (fixedParts || []).includes(module.name);
  return [
    { id: fixed ? 'float' : 'fix', label: fixed ? 'Float (free to move)' : 'Fix in place', icon: fixed ? 'Move3d' : 'Anchor',
      run: { type: 'command', command: 'component.fix', params: { name: module.name, fixed: !fixed } } },
    { id: 'isolate', label: 'Isolate', icon: 'ScanEye', disabled: !bodyId, run: { type: 'local', name: 'isolate' } },
    { id: 'place', label: 'Place (where it is)…', icon: 'Move', run: { type: 'local', name: 'place' } },   // one component node: its transform (AS-014 round 3)
    ...(marks ? markItems(module.name, marks, names.includes(module.name) ? names : [module.name]) : []),
    ...(marks ? loadItems(module.name, marks, names.includes(module.name) ? names : [module.name]) : []),
    { rule: true },
  ];
}
// Reference only (AS-016), Not in parts list (AS-155) and One line in parts list (TR-146): ticks on the part, or on every part selected with it. `marks` is the file's document.
function markItems(name, marks, names) {
  const reference = (marks.reference_only || []).includes(name), unlisted = (marks.not_in_parts_list || []).includes(name);
  const tick = (id, label, on, title, command, key) => ({ id, label, icon: on ? 'Check' : undefined, checked: on, title, run: { type: 'command', command, params: { names, [key]: !on } } });
  return [tick('reference', 'Reference only', reference, 'Shown, but not counted in mass, clash checks or the parts list', 'component.reference', 'reference'),
    tick('unlisted', 'Not in parts list', unlisted, 'Leave it out of the parts list. Its mass still counts.', 'component.unlisted', 'unlisted'),
    ...(reference || unlisted ? [] : [tick('one-line', 'One line in parts list', (marks.one_line_in_parts_list || []).includes(name), 'List it as one item, not as its parts. For a unit that is not taken apart.', 'component.one_line', 'oneLine')])];
}
// Large assemblies (AS-150, AS-151): a light stand-in for the part, or the part left out of what the window builds. Checks and exports use it whole.
export const STAND_INS = [['box', 'Box'], ['outline', 'Outline'], ['outer', 'Outer faces'], ['full', 'Full']];
function loadItems(name, marks, names) {
  const now = marks.simplified?.[name] || 'full', closed = (marks.notOpen || []).includes(name);
  return [{ id: 'simplify', label: 'Show as', icon: 'Box', children: STAND_INS.map(([kind, label]) => ({ id: `simplify:${kind}`, label: kind === now ? `${label} ✓` : label, run: { type: 'command', command: 'component.simplify', params: { names, as: kind } } })) },
    { id: 'open-part', label: closed ? 'Open in this assembly' : 'Do not open', title: closed ? 'Build and show it again' : 'Leave it out of what the window builds. Checks and exports still use it.', run: { type: 'command', command: 'component.open', params: { names, open: closed } } }];
}
// The module a component is made of (its first solid read from another module), for Open part on the component's row.
export function componentPartModule(module = {}, modules = []) {
  const names = String(module.bindings?.solids ?? '').match(/\b[A-Za-z_]\w*(?=\.)/g) || [];
  return names.map(name => modules.find(row => row.name === name)).find(Boolean) || null;
}

// The menu of a result that is no body (a plane, a point, a curve the file gives out): its row stood under Reference with the body menu, where none
// of the first ten rows fitted it, and Del did nothing (the user, 2026-12-13: "why can't I delete this plane"). The row is a line of the file's
// results; the step that makes it has a row of its own, so taking the line away keeps the step.
// The step an output reads, from the line of the file itself (`output Plane plane source steps.plane_face.plane;`); '' when it reads none by name.
export function outputMaker(source = '', name = '') {
  return new RegExp(`\\boutput\\s+[^;]*?\\b${String(name).replace(/\W/g, '')}\\s+source\\s+(?:steps|algorithm)\\.(\\w+)\\.`).exec(String(source || ''))?.[1] || '';
}
export function shapeRowMenu(target = {}) {
  const newest = target.maker, hidden = target.visible === false;
  return tidy([
    { id: 'show', label: hidden ? 'Show' : 'Hide', key: 'V', icon: hidden ? 'Eye' : 'EyeOff', run: { type: 'local', name: hidden ? 'show' : 'hide' } },
    ...(target.id ? [{ id: 'zoom-body', label: 'Zoom to Selection', icon: 'Expand', run: { type: 'view', detail: { action: 'view:zoomSelection', ids: [target.id] } } }] : []),
    ...(newest ? [{ rule: true }, { id: 'edit-feature', label: `Edit ${newest}`, icon: 'PencilLine', run: { type: 'module', action: 'edit', name: newest } }] : []),
    { rule: true },
    { id: 'remove', label: 'Delete from the results', key: 'Del', icon: 'Trash2', danger: true, run: { type: 'module', action: 'remove-output', name: target.output || target.label } },
  ]);
}

// The menu of a body row in the Browser: the same body commands as a right-click on it in the 3D view, plus the row's own (rename, lock,
// isolate, remove from the outputs, export it alone). `target` = { kind: 'body', id, label, key, modules, solid }.
export function bodyRowMenu(target = {}, state = {}) {
  const modules = target.modules || [], newest = modules[0], items = [];
  const add = item => items.push(item), rule = () => items.length && !items[items.length - 1].rule && items.push({ rule: true });
  add({ id: 'move', label: 'Move/Copy', icon: 'Move3d', key: 'M', run: insert('Geometry.Operations.MoveCopy', target) });
  add({ id: 'move-drag', label: 'Move (drag)', icon: 'Move3d', run: { type: 'view', detail: { action: 'view:move-triad', id: target.id, solid: target.solid } } });
  add({ id: 'components', label: 'Create Components from Bodies', icon: 'Layers', run: insert('Geometry.Assembly.ComponentsFromBodies', target) });
  rule();
  add({ id: 'material', label: 'Physical Material', icon: 'Weight', run: { type: 'action', action: 'manage:material', target: { kind: 'body', id: target.id, module: newest } } });
  add({ id: 'appearance', label: 'Appearance', icon: 'Palette', key: 'A', run: { type: 'action', action: 'manage:appearance', target: { kind: 'body', id: target.id, module: newest } } });
  if (target.id) { add(tintItem([target.id])); add(uncutItem([target.id])); }
  add({ id: 'properties', label: 'Properties', icon: 'Info', run: { type: 'action', action: 'inspect:properties', target: { kind: 'body', id: target.id, module: newest } } });
  rule();
  add({ id: 'save-mesh', label: 'Save As Mesh (STL)', icon: 'Download', run: { type: 'local', name: 'save-mesh' } });
  add({ id: 'export', label: 'Export…', icon: 'Download', children: ['step', 'stl', 'iges', 'glb'].map(format => ({ id: `export:${format}`, label: format === 'glb' ? 'glTF (.glb)' : format.toUpperCase(),
    run: { type: 'local', name: 'export', format } })) });
  add({ id: 'slicer', label: 'Send to Slicer', icon: 'Printer', run: { type: 'action', action: 'make:slicer', target: { id: target.id, module: newest } } });
  rule();
  if (newest) {
    add({ id: 'copy', label: 'Copy', key: 'Ctrl+C', icon: 'Layers2', run: { type: 'module', action: 'copy', name: newest } });
    add({ id: 'paste', label: 'Paste', key: 'Ctrl+V', icon: 'Layers2', disabled: !state.canPaste, run: { type: 'module', action: 'paste', name: newest } });
    add({ id: 'rename', label: 'Rename', key: 'F2', icon: 'PencilLine', run: { type: 'module', action: 'rename', name: newest } });
  }
  add({ id: 'show', label: target.visible === false ? 'Show' : 'Hide', key: 'V', icon: target.visible === false ? 'Eye' : 'EyeOff', run: { type: 'local', name: target.visible === false ? 'show' : 'hide' } });
  add({ id: 'isolate', label: 'Isolate', icon: 'ScanEye', run: { type: 'local', name: 'isolate' } });
  add({ id: 'zoom-body', label: 'Zoom to Selection', icon: 'Expand', run: { type: 'view', detail: { action: 'view:zoomSelection', ids: [target.id] } } });
  add({ id: 'detail', label: 'Mesh detail', icon: 'Layers', children: ['default', 'coarse', 'normal', 'fine', 'ultra'].map(level => ({ id: `detail:${level}`, label: (state.detail || 'default') === level ? `${level} ✓` : level, run: { type: 'local', name: 'detail', detail: level } })) });
  add({ id: 'lock', label: state.locked ? 'Unlock' : 'Lock', icon: 'Crosshair', run: { type: 'local', name: 'lock' } });
  add({ id: 'find-timeline', label: 'Find in Timeline', icon: 'History', run: { type: 'module', action: 'timeline', name: newest } });
  rule();
  if (target.output) add({ id: 'remove', label: 'Remove (keep its history)', icon: 'Minus', run: { type: 'module', action: 'remove-output', name: target.output } });
  if (newest) add({ id: 'delete', label: 'Delete', key: 'Del', icon: 'Trash2', danger: true, run: { type: 'module', action: 'delete', name: newest } });
  return tidy(items);
}

// Extra rows of a sketch module's menu in the Browser: make a solid of it, look at it, export it, put another sketch in its place, and what the
// 3D view shows of it (CM052): the sketch itself, its shaded profile, its dimension values. `display` = { shown, profile, dims } (sketchProfiles.displayOf).
// A 3D sketch (Sketch3D) has only Show/Hide of the display rows.
// Audit SK-035: `planes` (sketchPlaneChoices) adds Change Sketch Plane: the sketch's plane binding set to another plane.
export function sketchRowItems(module, otherSketches = [], display = null, planes = [], assembly = false) {
  const three = module.class === 'Geometry.Sketches.Sketch3D', show = (what, value) => ({ type: 'sketch-display', module: module.name, what, value });
  const shown = display ? [
    { id: 'sketch-show', label: display.shown ? 'Hide' : 'Show', icon: display.shown ? 'EyeOff' : 'Eye', key: 'V', run: show('shown', !display.shown) },
    ...(three ? [] : [
      { id: 'sketch-profile', label: display.profile ? 'Hide Profile' : 'Show Profile', icon: 'SquareDashed', disabled: !display.shown, run: show('profile', !display.profile) },
      { id: 'sketch-dims', label: display.dims ? 'Hide Dimensions' : 'Show Dimensions', icon: 'Ruler', disabled: !display.shown, run: show('dims', !display.dims) }]),
    { rule: true }] : [];
  const zoom = { id: 'zoom-sketch', label: 'Zoom to Selection', icon: 'Expand', key: 'Z', disabled: Boolean(display && !display.shown), run: { type: 'view', detail: { action: 'view:zoomSelection', sketch: module.name } } };   // the camera comes in on this sketch's curves
  if (three) return tidy([...shown, zoom, { id: 'find-timeline', label: 'Find in Timeline', icon: 'History', run: { type: 'module', action: 'timeline', name: module.name } }]);
  return tidy([
    ...shown,
    { id: 'extrude', label: 'Extrude', icon: 'ArrowUpFromLine', key: 'E', run: { type: 'insert', class: 'Geometry.Solids.Extrude', bindings: { profile: `${module.name}.profile` } } },   // Audit PF-001
    zoom,
    { id: 'look-at', label: 'Normal To', icon: 'ScanEye', run: { type: 'module', action: 'look', name: module.name } },   // straight at the sketch's plane; again, from behind (PF-019)
    { id: 'export-dxf', label: 'Export DXF…', icon: 'Download', run: { type: 'local', name: 'export', format: 'sketchdxf', module: module.name } },
    ...(assembly && /"\s*block\s/.test(String(module.bindings?.entities || '')) ? [{ id: 'block-parts', label: 'Make parts from its blocks…', icon: 'PackagePlus', title: 'A part file for a block, with an instance on every copy that follows the sketch', run: { type: 'part-work', detail: { mode: 'block', sketch: module.name } } }] : []),      // SK-137
    { id: 'share-sketch', label: 'Use in other parts', icon: 'Link2', run: { type: 'command', command: 'sketch.share', params: { name: module.name } } },      // SK-115: an output the sketches of an assembly can follow
    ...(planes.length > 1 ? [{ id: 'change-plane', label: 'Change Sketch Plane', icon: 'Layers2', children: [{ id: 'plane:face', label: 'Pick a face…', run: { type: 'sketch', command: 'to-face', name: module.name } }, ...planes.map(plane => ({ id: `plane:${plane.text}`, label: plane.current ? `${plane.label} ✓` : plane.label, disabled: plane.current,
      run: { type: 'command', command: 'module.edit', params: { name: module.name, bindings: { plane: plane.text } } } }))] }] : []),
    ...(/\.Sketch$/.test(module.class || '') ? [{ id: 'sketch-frame', label: 'Origin and Horizontal', icon: 'Move3d', children: [      // SK-004
      { id: 'frame:origin', label: 'Origin on a corner or a round edge…', run: { type: 'sketch', command: 'set-origin', name: module.name } },
      { id: 'frame:along', label: 'Horizontal along an edge…', run: { type: 'sketch', command: 'set-along', name: module.name } },
      { id: 'frame:off', label: 'As the plane gives them', disabled: !module.bindings?.origin && !module.bindings?.horizontal, run: { type: 'command', command: 'sketch.set_frame', params: { name: module.name, origin: null, along: null } } }] }] : []),
    ...(otherSketches.length ? [{ id: 'replace', label: 'Replace Sketch', icon: 'Layers', children: otherSketches.map(name => ({ id: `replace:${name}`, label: name,
      run: { type: 'module', action: 'replace', name: module.name, with: name } })) }] : []),
    { id: 'find-timeline', label: 'Find in Timeline', icon: 'History', run: { type: 'module', action: 'timeline', name: module.name } },
  ]);
}

// The menu of a feature chip on the History strip. `module` is the module row, `state` = { marker, selected: [names], canPaste }.
export function historyMenu(module, state = {}) {
  const name = module.name, sketch = module.class === 'Geometry.Sketches.Sketch', group = (state.selected || []).includes(name) && state.selected.length > 1 ? state.selected : [name];
  return tidy([
    { id: 'edit', label: sketch ? 'Edit Sketch' : 'Edit Feature', icon: 'PencilLine', disabled: module.suppressed, run: { type: 'module', action: 'edit', name } },
    ...(sketch ? [] : [{ id: 'edit-profile', label: 'Edit Profile Sketch', icon: 'PencilRuler', disabled: module.suppressed, run: { type: 'module', action: 'editProfile', name } }]),
    { id: 'rename', label: 'Rename', icon: 'PencilLine', key: 'F2', run: { type: 'module', action: 'rename', name } },
    { id: 'group', label: group.length > 1 ? `Group ${group.length} Features (MT class)` : 'Group Features (MT class)', icon: 'Layers', disabled: module.suppressed, run: { type: 'module', action: 'extract', name, names: group } },
    { id: 'suppress', label: module.suppressed ? 'Unsuppress' : 'Suppress', icon: 'EyeOff', run: { type: 'module', action: module.suppressed ? 'unsuppress' : 'suppress', name } },
    { rule: true },
    { id: 'marker', label: state.marker === name ? 'Roll Marker to the End' : 'Roll History Marker Here', icon: 'History', run: { type: 'marker', name: state.marker === name ? null : name } },
    { id: 'find', label: 'Find in Browser', icon: 'ListTree', run: { type: 'module', action: 'find', name } },
    { rule: true },
    { id: 'copy', label: 'Copy', icon: 'Layers2', key: 'Ctrl+C', run: { type: 'module', action: 'copy', name } },
    { id: 'paste', label: 'Paste after', icon: 'Layers2', key: 'Ctrl+V', disabled: !state.canPaste, run: { type: 'module', action: 'paste', name } },
    { id: 'delete', label: 'Delete', icon: 'Trash2', key: 'Del', danger: true, run: { type: 'module', action: 'delete', name } },
  ]);
}

// The bodies to light for features named in the Browser (hover or selection): the bodies a feature made itself (`body:algorithm.gussetX`),
// else, for a feature whose body went on into another (a post welded into the column), the bodies whose call chain passes through it.
// `modules` (name, bindings) lets a feature with no body of its own follow its output downstream: post -> shoe -> capped, the column.
export function idsOfModules(names = [], rows = [], keysById = new Map(), selectionInfo = {}, openPath = '', modules = []) {
  const ids = new Set();
  const ownBodies = name => rows.filter(row => (keysById.get(row.id) || []).includes(`body:algorithm.${name}`));
  const readers = name => { const used = new RegExp(`(^|[^\\w.])${name}\\.`); return modules.filter(row => Object.values(row.bindings || {}).some(text => used.test(String(text)))).map(row => row.name); };
  for (const name of names || []) {
    let found = ownBodies(name);
    if (!found.length) found = rows.filter(row => bodyModules(selectionInfo[row.id]?.callChain || [], openPath).includes(name));
    for (let wave = [name], seen = new Set(wave), depth = 0; !found.length && wave.length && depth < 30; depth++) {
      wave = wave.flatMap(readers).filter(next => !seen.has(next) && seen.add(next));
      found = wave.flatMap(ownBodies);
    }
    found.forEach(row => ids.add(row.id));
  }
  return ids;
}

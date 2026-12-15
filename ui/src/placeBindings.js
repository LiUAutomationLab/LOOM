// Where a component is placed (audit AS-014, 2026-12-09; docs/proposals/COMPONENT_ONE_STATEMENT.md): four optional bindings on the part's own
// module, read by the build (mtstudio/language/mt_place.py), so an inserted part is one statement:
//
//   module Kitchen.Cup cup;
//   cup.placeDx = 100 mm; cup.placeDy = 0 mm; cup.placeDz = 5 mm; cup.placeAngle = 90 deg;
//
// Absent is 0. The move is PlaceSolid's: a turn about the vertical axis through the origin, then the shift. Files written before keep a
// PlaceSolid that reads the part (`cup_place_solid`); both are read, and new inserts and first moves write the bindings.

export const PLACE_PORTS = ['placeDx', 'placeDy', 'placeDz', 'placeAngle'];
export const PLACE_TO_KEY = { placeDx: 'dx', placeDy: 'dy', placeDz: 'dz', placeAngle: 'angle' };

export const isPlacePort = port => PLACE_PORTS.includes(port);

// The place bindings of a module as written, by PlaceSolid's names ({dx, dy, dz, angle: text}); {} when it has none.
export function placeTransform(bindings = {}) {
  const found = {};
  for (const port of PLACE_PORTS) {
    const text = bindings?.[port];
    if (text !== undefined && text !== null && String(text).trim() !== '') found[PLACE_TO_KEY[port]] = String(text).trim();
  }
  return found;
}

export const hasPlace = bindings => Object.keys(placeTransform(bindings)).length > 0;

// A placement {dx, dy, dz, angle} (the Insert panel's, a move's) as the bindings to write on the part: {placeDx: '100 mm', ...}.
export function placeBindings(placement = {}) {
  const out = {};
  for (const port of PLACE_PORTS) {
    const value = placement?.[PLACE_TO_KEY[port]];
    if (value !== undefined && value !== null && String(value).trim() !== '') out[port] = String(value).trim();
  }
  return out;
}

// Whether a class (a catalog row with `outputs`: [{name, type}]) takes the place bindings: it has a Solid or List<Solid> output. A row whose
// outputs are not known yet is given the benefit of the doubt (the build says, mt_place.check).
export const placeableRow = row => !Array.isArray(row?.outputs) || !row.outputs.some(item => item?.type)
  || row.outputs.some(item => /^(Solid|List<Solid>)$/.test(String(item?.type || '').replace(/\s+/g, '')));

// The panel rows of the place (2026-12-09, follow-up to AS-014): editing a part placed by its bindings, or a part of the library (a component),
// its own panel shows placeDx, placeDy, placeDz and placeAngle as optional rows under "Place" (panelGroups.js), so the place is typed where the
// part is edited and placeAngle gets the rotate handle (moduleCommands.js valueHandleFor, arcHandle.js ORIGIN_HINGE). No class declares them, so
// they are added to what module.describe says; a port the class declares itself stays its own (mt_place.split). Inserting has its own
// Component placement box, so an Insert panel gets none.
export const PLACE_ROWS = [
  { name: 'placeDx', type: 'Length', default: '0 mm', required: false, place: true },
  { name: 'placeDy', type: 'Length', default: '0 mm', required: false, place: true },
  { name: 'placeDz', type: 'Length', default: '0 mm', required: false, place: true },
  { name: 'placeAngle', type: 'Angle', default: '0 deg', required: false, place: true },
];
export function withPlaceRows(info, { inserting = false, bindings = {}, wanted = false } = {}) {   // wanted: the Browser's Place... asked for them
  if (inserting || !info || !Array.isArray(info.parameters) || !Array.isArray(info.outputs)) return info;
  if (!info.outputs.some(item => /^(Solid|List<Solid>)$/.test(String(item?.type || '').replace(/\s+/g, '')))) return info;
  if (!info.component && !hasPlace(bindings) && !wanted) return info;
  const declared = new Set(info.parameters.map(row => row.name));
  const extra = PLACE_ROWS.filter(row => !declared.has(row.name)).map(row => ({ ...row }));
  return extra.length ? { ...info, parameters: [...info.parameters, ...extra] } : info;
}

// The handles of the place (2026-12-09): the Insert panel holds its placement as {dx, dy, dz, angle}; its handles are the rows' (moduleCommands.js
// PLACE_ANGLE_HANDLE, PLACE_MOVE_HANDLES), so the box is read and written through the port names
export const PLACE_KEY_TO_PORT = Object.fromEntries(Object.entries(PLACE_TO_KEY).map(([port, key]) => [key, port]));
export const placeDefault = port => PLACE_ROWS.find(row => row.name === port)?.default ?? '';
export const placementPorts = (placement = {}) => Object.fromEntries(PLACE_PORTS.map(port => [port, placement?.[PLACE_TO_KEY[port]] ?? '']));
// Where a shift's arrow starts, in metres: the part's origin with that one value at 0 (so the ring at the tip is the part's origin). `toMetres`
// reads a typed length ('100 mm', a bare number in the file's units); a value it cannot read (an expression) gives no arrow.
export function placeArrowAnchor(port, values = {}, toMetres = () => null) {
  const shifts = PLACE_PORTS.slice(0, 3), axis = shifts.indexOf(port);
  if (axis < 0) return null;
  const at = shifts.map((name, index) => { const text = String(values?.[name] ?? '').trim(); return index === axis || !text ? 0 : toMetres(text); });
  return at.every(Number.isFinite) ? at : null;
}
// The Edit panel the Browser's Place... opens: the part's own, on its Place rows, with the angle's ring shown; a part placed by an older
// PlaceSolid opens that PlaceSolid on its angle (its own TG-109 handle). The rows are typed as well as dragged.
export const placeEditTarget = module => (/(?:^|\.)PlaceSolid$/.test(String(module?.class || ''))
  ? { ...module, openRow: 'angle' } : { ...module, openGroup: 'place', openRow: 'placeAngle' });

// What the rows are called and what their hints say, for any class (toolPrompts.js falls back to these)
export const PLACE_LABELS = { placeDx: 'Place X', placeDy: 'Place Y', placeDz: 'Place Z', placeAngle: 'Place angle' };
export const PLACE_PROMPTS = {
  placeDx: 'How far the part is moved along X, after it is turned. Absent is 0.',
  placeDy: 'How far the part is moved along Y, after it is turned. Absent is 0.',
  placeDz: 'How far the part is moved along Z, after it is turned. Absent is 0.',
  placeAngle: 'How far the part is turned about the vertical axis through the origin, in degrees, before it moves. Or drag the ring round the arc in the 3D view: it turns in steps of 5 degrees (hold Alt for single degrees).',
};

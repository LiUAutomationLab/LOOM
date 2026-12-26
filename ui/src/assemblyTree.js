import { isComponentModule, isMateModule } from './classPresentation.js';
import { subAssemblyParts } from './assemblyPartsPort.js';
import { hasPlace, placeTransform } from './placeBindings.js';
import { shortClass } from './moduleCommands.js';
// The Browser of an assembly: its modules sorted into Components (the parts put in, each fixed, mated, placed or free), Mates (what connects
// them, read as "cap1 -> barrel1") and a Parts list (how many of each part file), the rest staying under Features.
//
// A component is a module made from another model (a part of the project or of a library: its class is not one of the Standard Library's
// geometry tools), or a standard component (Geometry.Assembly.Component, a standard part, a fastener). A placement (PlaceSolid, MoveCopy ...)
// or a mate that takes a component's solid and gives a moved one is followed back to that component, so `mate1.solid = cap1_place.solid`
// mates cap1.
//
// A Geometry.Assembly.Component groups parts (`solids`) under a name and places them (`at`, or `grounded`). The parts it holds are shown in
// its row ("Pawn + Felt"), not again as components of their own: ChessSet listed its piece templates as 13 free components beside the 12
// components that really place them. A module written inside `for each i in range(n)` runs n times: its count says so (×8), and the parts
// list counts what is really placed (Pawn ×16, not 1).

const GROUND = /^Geometry\.Joints\.Ground(?:Solid)?$/;
const WELD = 'Geometry.Joints.WeldJoint';
const GROUPING = 'Geometry.Assembly.Component';
const NAMES = /(?<![.\w"])([A-Za-z_]\w*)(?=\s*(?:\.|\[|,|\]|$|\s))/g;

// Which modules are components and which are mates: classPresentation.js (a project's helper or weld class is not a component).
export const isComponent = module => isComponentModule(module);
export const isMate = module => isMateModule(module);

// `name.port` -> the module a binding reads its solid from.
const readsFrom = text => /^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*(?:\[[^\]]*\])?\s*$/.exec(String(text ?? ''))?.[1] || null;

// How many times each source line runs: the product of the `for each ... in range(n)` loops around it (n written as a number; any other
// range counts once). Lines are numbered from 1, as module.line is.
export function loopCounts(source = '') {
  const counts = [], open = [];   // open: [depth the loop's body starts at, n]
  let depth = 0;
  String(source).split('\n').forEach((text, index) => {
    const line = text.replace(/\/\/.*$/, '').replace(/"(?:[^"\\]|\\.)*"/g, '""');
    counts[index + 1] = open.reduce((product, [, n]) => product * n, 1);
    const loop = /\bfor\s+each\s+\w+\s+in\s+range\(\s*(\d+)\s*\)\s*\{/.exec(line);
    for (const char of line) {
      if (char === '{') depth += 1;
      else if (char === '}') { depth -= 1; while (open.length && open[open.length - 1][0] > depth) open.pop(); }
    }
    if (loop) open.push([depth, Number(loop[1])]);
  });
  return counts;
}

// A sub-assembly (a module of an assembly class) is one row; `parts` names what it holds, for the fold under the row (HA-07).
function withParts(row) {
  const parts = subAssemblyParts(row.module);
  return parts ? { ...row, parts, note: row.note || `sub-assembly · ${parts.length} part${parts.length === 1 ? '' : 's'}` } : row;
}

// One component node (Audit AS-014 round 3, 2026-12-09): a part and the PlaceSolid that places it are one row: the row says where it is
// ("at 100, 0, 0 mm, 90°") and the placement is not listed again under Features. `transform` is the PlaceSolid's dx, dy, dz, angle as written.
export function transformText(transform = {}) {
  const value = key => String(transform[key] ?? '').trim();
  const bare = text => text.replace(/\s*(mm|deg)$/, '');
  if (!['dx', 'dy', 'dz', 'angle'].some(key => value(key) && !/^0(\.0*)?\s*(mm|m|deg)?$/.test(value(key)))) return '';
  const at = ['dx', 'dy', 'dz'].map(key => bare(value(key) || '0')).join(', ');
  const turn = value('angle') && !/^0(\.0*)?\s*(deg)?$/.test(value('angle')) ? `, ${bare(value('angle'))}°` : '';
  return `at ${at} mm${turn}`;
}
const placeOf = (module, modules) => modules.find(row => row.class === 'Geometry.Operations.PlaceSolid' && !row.suppressed
  && String(row.bindings?.solid ?? '').trim().replace(/\.\w+$/, '') === module.name && /^\w+\.\w+$/.test(String(row.bindings?.solid ?? '').trim()));
// Since 2026-12-09 (AS-014) a part is placed by its own bindings (placeDx ...: placeBindings.js), read first; a PlaceSolid that reads it is the
// older form, still read. `placement` is the module that places it: the part itself for the bindings.
const withPlace = (row, modules) => {
  const own = placeTransform(row.module?.bindings);
  if (Object.keys(own).length) {
    const where = row.state === 'mated' ? '' : transformText(own);      // a mate has moved the part since: the place it was inserted at is not where it is
    return { ...row, placement: row.module.name, transform: own, note: [row.note, where].filter(Boolean).join(' · ') };
  }
  const place = placeOf(row.module, modules);
  if (!place) return row;
  const where = row.state === 'mated' ? '' : transformText(place.bindings || {});
  return { ...row, placement: place.name, transform: place.bindings || {}, note: [row.note, where].filter(Boolean).join(' · ') };
};

// The parts the file keeps fixed (`fixed ["cup"];` in its descriptor, written by Fix on a part module's row: audit AS-005 round 3).
export const fixedParts = source => namesIn(source, 'fixed');
// The parts the Parts list does not count: marked Reference only or Not in parts list (studio/component_marks.py).
export const unlistedParts = source => [...namesIn(source, 'reference_only'), ...namesIn(source, 'not_in_parts_list')];
function namesIn(source = '', key) {
  const found = new RegExp(`\\bdescriptor\\s*\\{[\\s\\S]*?\\b${key}\\s*\\[([^\\]]*)\\]`).exec(String(source));
  return found ? [...found[1].matchAll(/"([A-Za-z_]\w*)"/g)].map(match => match[1]) : [];
}

// How many copies of its part a Component pattern or mirror makes, and whether there may be more: the holes a pattern fills are counted in the
// build, not in the text (the same reading as assembly_mates.copies_made).
const COPIES = /^Geometry\.Assembly\.Component(?:Pattern|Mirror)$/;
export function copiesMade(module) {
  if (!/Pattern$/.test(module.class)) return { made: 1, more: false };
  const text = port => String(module.bindings?.[port] ?? '').trim().replace(/^"|"$/g, '');
  const entries = port => (text(port).replace(/^\[|\]$/g, '').replace(/\w*\([^()]*\)|[\w.]+/g, 'x').match(/[^,\s]/g) || []).length;
  const kind = text('kind') || 'row';
  if (kind === 'holes') return { made: 0, more: true };
  if (kind === 'points') return { made: Math.max(entries('points') - (text('from') ? 0 : 1) - entries('skip'), 0), more: !text('points').startsWith('[') };
  const count = text('count') || '3';
  return /^\d+$/.test(count) ? { made: Number(count) - 1 - entries('skip'), more: false } : { made: 0, more: true };
}

// Parts made in context: a project class that makes a solid from another part's output (Bottle's cola, from glass.inside). The server says
// `part: false` of such a class, since a solid goes into it, so the Browser counted 3 of that bottle's 4 parts (2026-12-13). The same rule as
// assembly_mates.record: not a weld, and not a body that is only the tool of a cut.
const WELDS = /Weld(?!ment|ed)|Bead/;
function madeInContext(live, byName) {
  const ports = new Map();
  for (const module of live) for (const [port, text] of Object.entries(module.bindings || {})) {
    for (const [, name] of String(text ?? '').matchAll(NAMES)) if (byName.has(name)) ports.set(name, (ports.get(name) || new Set()).add(port));
  }
  const cutter = name => ports.has(name) && [...ports.get(name)].every(port => port === 'tool' || port === 'tools');
  return new Set(live.filter(module => {
    const cls = module.class || '';
    if (/^(Geometry|Collections)\./.test(cls) || isComponentModule(module) || WELDS.test(cls.split('.').pop()) || cutter(module.name)) return false;
    if (!(module.outputs || []).some(row => /^(Solid|List<Solid)/.test(row.type || ''))) return false;
    return Object.values(module.bindings || {}).some(text => { const from = byName.get(readsFrom(text) || ''); return Boolean(from) && isComponentModule(from); });
  }).map(module => module.name));
}

// A part's name in the parts list: its file, or for a part grouped from bodies (Component, no file) the name it was given. As assembly_mates.list_key.
const listName = module => module.class !== GROUPING ? shortClass(module.class) : /^\s*"([^"]+)"\s*$/.exec(module.bindings?.name || '')?.[1] || module.name;

export function assemblyTree(modules = [], source = '') {
  const live = modules.filter(module => !module.suppressed);
  const byName = new Map(live.map(module => [module.name, module]));
  const contextual = madeInContext(live, byName);
  const isComponent = module => isComponentModule(module) || contextual.has(module.name);
  const runs = loopCounts(source);
  const repeat = module => runs[module.line] || 1;
  // the component a solid comes from: follow `solid` bindings back through placements and mates
  const componentOf = (name, seen = new Set()) => {
    const module = byName.get(name);
    if (!module || seen.has(name)) return null;
    if (isComponent(module)) return module.name;
    seen.add(name);
    const from = readsFrom(module.bindings?.solid ?? module.bindings?.solids);   // a joint on a joint's `solids`: the front wheel, spun and then steered
    return from ? componentOf(from, seen) : null;
  };
  // the parts a Component holds: what its `solids` reads, back through materials and placements, and through lists built with let / append
  const statements = String(source).replace(/\/\/[^\n]*/g, '').split(';').map(text => text.replace(/^[\s\S]*[{}]/, '').trim());
  const held = (text, seen = new Set(), groups = false) => {      // groups: a Component of plain bodies is itself the part
    const found = [];
    for (const [, name] of String(text ?? '').matchAll(NAMES)) {
      if (seen.has(name)) continue;
      seen.add(name);
      const module = byName.get(name);
      if (module) {
        if (isComponent(module) && module.class !== GROUPING) found.push(module);
        else {
          const within = [...held(module.bindings?.solid, seen, groups), ...held(module.bindings?.solids, seen, groups)];
          found.push(...(groups && !within.length && module.class === GROUPING ? [module] : within));
        }
        continue;
      }
      for (const statement of statements) {   // a list variable: what was put in it
        const made = new RegExp(`^let\\s[\\s\\S]*?\\b${name}\\s*=(?!=)([\\s\\S]*)$`).exec(statement);
        const added = new RegExp(`^append\\s([\\s\\S]*)\\sto\\s+${name}$`).exec(statement);
        if (made) found.push(...held(made[1], seen, groups));
        if (added) found.push(...held(added[1], seen, groups));
      }
    }
    return found;
  };
  const holds = new Map(live.filter(module => module.class === GROUPING).map(module => [module.name, held(module.bindings?.solids ?? module.bindings?.solid)]));
  const inside = new Set([...holds.values()].flat().map(module => module.name));
  const holder = new Map([...holds].flatMap(([name, parts]) => parts.map(part => [part.name, name])));   // a held part answers for its Component
  const ownerOf = name => (name && holder.get(name)) || name;
  const components = live.filter(module => isComponent(module) && !inside.has(module.name));
  // a mate moves `solid`, or a whole component's parts (`solids = whitePawn.parts`); its parent may be a part held by a Component (the board)
  const mates = live.filter(isMate).map(module => {
    if (module.class === WELD) {      // it names both its parts and moves neither
      const end = port => ownerOf(componentOf(readsFrom(String(module.bindings?.[port] ?? '').replace(/^\s*\[|\]\s*$/g, ''))));
      return { module, part: end('solidsA'), parent: end('solidsB'), grounds: false, weld: true };
    }
    const part = ownerOf(componentOf(readsFrom(module.bindings?.solid ?? module.bindings?.solids)));
    const parent = ownerOf(componentOf(readsFrom(module.bindings?.parent)));
    return { module, part, parent, grounds: GROUND.test(module.class) };
  });
  const mated = new Set(mates.filter(row => !row.grounds && !row.weld && row.part && row.parent).map(row => row.part));
  const setInWorld = new Set(mates.filter(row => !row.grounds && !row.weld && row.part && !row.parent).map(row => row.part));   // a mate with no parent only puts the base in the world
  const grounded = new Set(mates.filter(row => row.grounds && row.part).map(row => row.part));
  const parents = new Set(mates.filter(row => row.parent && !row.weld).map(row => row.parent));
  const fixedHere = fixedParts(source);
  const holdsFast = name => mated.has(name) || grounded.has(name) || fixedHere.includes(name) || parents.has(name);
  const welded = new Set(), seams = mates.filter(row => row.weld && row.part && row.parent);      // held by a weld to a part that is held
  for (let found = true; found;) {
    found = false;
    for (const row of seams) for (const [one, other] of [[row.part, row.parent], [row.parent, row.part]]) {
      if ((holdsFast(one) || welded.has(one)) && !holdsFast(other) && !welded.has(other)) { welded.add(other); found = true; }
    }
  }
  const state = module => {
    const name = module.name, own = module.bindings || {};
    if (grounded.has(name) || fixedHere.includes(name) || String(own.grounded).trim() === 'true') return 'fixed';
    if (mated.has(name)) return 'mated';
    if (contextual.has(name)) return 'in context';
    if (parents.has(name)) return 'fixed';
    if (welded.has(name)) return 'welded';
    return setInWorld.has(name) || (module.class === GROUPING && own.at) || hasPlace(own) ? 'placed' : 'free';
  };
  const sure = module => contextual.has(module.name) || mated.has(module.name) || grounded.has(module.name) || fixedHere.includes(module.name) || String(module.bindings?.grounded).trim() === 'true';
  // a Ground lists what it fixes; a mate names the part and what it goes onto
  const label = row => row.grounds ? (row.part ? `${row.part} fixed` : 'fixed') : row.part ? `${row.part} → ${row.parent || 'its place'}` : '';
  const short = module => shortClass(module.class);      // a configuration by its name: "Cfg · Long"
  const note = module => {
    const parts = [...new Set((holds.get(module.name) || []).map(short))];
    const times = repeat(module) > 1 ? ` ×${repeat(module)}` : '';
    return parts.length ? `${parts.join(' + ')}${times}` : times ? `${short(module)}${times}` : '';
  };
  const counts = new Map();
  const unlisted = new Set(unlistedParts(source));
  const add = (module, times) => { if (unlisted.has(module.name)) return; const part = listName(module), key = `${module.class} ${part}`; counts.set(key, { part, class: module.class, count: (counts.get(key)?.count || 0) + times }); return key; };
  for (const module of components) {
    const within = holds.get(module.name);
    if (unlisted.has(module.name)) continue;
    if (within?.length) within.forEach(part => add(part, repeat(module)));
    else add(module, repeat(module));
  }
  for (const module of live.filter(row => COPIES.test(row.class))) {      // the copies a pattern or a mirror makes are parts too
    const { made, more } = copiesMade(module);
    for (const part of held(module.bindings?.solids, new Set(), true)) { const key = add(part, made * repeat(module)); if (more && key) counts.get(key).more = true; }
  }
  const rows = components.map(module => withPlace(withParts({ module, state: state(module), sure: sure(module), count: repeat(module), note: note(module) }), live));
  return {
    components: rows,
    mates: mates.map(row => ({ module: row.module, label: label(row) })),
    partsList: [...counts.values()].sort((a, b) => a.part.localeCompare(b.part)),
    shown: new Set([...components, ...mates.map(row => row.module)].map(module => module.name).concat(rows.map(row => row.placement).filter(Boolean))),
  };
}

// The server's reading of the same assembly (studio/assembly_mates.py, command assembly.mates) as the rows above. It also follows mates
// through lists and indexing (`forkWithScrews`, `frameOnAxle.solids[0]`), knows parts made in context (the cola) and fasteners in their
// holes, so the Browser shows it when it has come back; assemblyTree() is what the Browser draws until then.
export function fromRecord(record, modules = []) {
  if (!record?.components) return null;
  const byName = new Map(modules.map(module => [module.name, module]));
  const note = row => (row.holds?.length ? row.holds.join(' + ') : '') + (row.count > 1 ? `${row.holds?.length ? '' : shortClass(row.class)} ×${row.count}` : '');
  const components = record.components.filter(row => byName.has(row.name)).map(row => withPlace(withParts({ module: byName.get(row.name), state: row.state, count: row.count, note: note(row) }), modules));
  const mates = (record.mates || []).filter(row => byName.has(row.name)).map(row => ({ module: byName.get(row.name),
    label: row.part ? `${row.part} → ${row.parent || 'its place'}${row.count > 1 ? ` ×${row.count}` : ''}` : '', target: row.target, leaves: row.leaves, parts: row.parts }));
  return { components, mates, partsList: (record.parts_list || []).map(row => ({ part: row.part, class: row.class, count: row.count, ...(row.number ? { number: row.number } : {}), ...(row.more ? { more: true } : {}) })),
    shown: new Set([...components, ...mates].map(row => row.module.name).concat(components.map(row => row.placement).filter(Boolean))), findings: record.findings || [] };
}

// What the Browser shows: the server's reading (fromRecord) when it was read from the text on screen, or when it still knows every part and mate
// the Browser's own reading finds; else the Browser's own reading (assemblyTree), until the server's reading of the new text is in. The record
// is asked for 300 ms after a change and answers later still: a part just inserted showed under Features with Components saying "No parts
// yet" until the next change (a save) asked again (hands-on HA-06, 2026-12-08). `record.forSource` is the text it was read from.
// The Browser's own reading cannot see lists, layouts, holes or parts made in context, so it called parts "free" that are not (12 of the 14
// assemblies of the library, 2026-12-13): until the server answers, only what it is sure of (grounded, mated by a joint it can follow) is said, the rest is `checking`.
export function currentAssembly(record, modules = [], source = '') {
  const own = assemblyTree(modules, source), server = fromRecord(record, modules);
  if (record?.failed) return own;                 // no answer will come: the own reading is all there is
  const known = new Map((server?.components || []).map(row => [row.module.name, row.state]));
  const unsure = { ...own, components: own.components.map(row => ({ ...row, state: known.get(row.module.name) || (row.sure ? row.state : 'checking') })) };
  if (!server) return unsure;
  if (record.forSource === undefined || record.forSource === source) return server;
  const missed = [...own.components, ...own.mates].some(row => !server.shown.has(row.module.name));
  return missed ? unsure : server;
}

// The text under an empty Components section. A file whose joints move bodies it makes itself (JointsDemo: a flap hinged to a plate, all in
// one file) has no parts inserted, but it is not waiting for any either: the header said "Assembly · 2 joints" above "No parts yet" (HA-03).
export function noComponentsText(assembly, loading = false) {
  if (loading) return 'Loading…';
  return assembly?.mates?.length ? 'No inserted parts: the joints here move bodies this file makes (under Features)'
    : 'No parts yet: + beside a part in the Model Library inserts it';
}

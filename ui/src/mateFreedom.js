// What motion a mate leaves its part, in degrees of freedom and plain words (Audit AS-013, 2026-12-08): "1 DOF left: turns about Z".
// The Browser's part tags said fixed / mated / placed / free; the class's knowledge `leaves` line said the motion in prose but was never
// shown. Now a mated part's tag and a mate's row say how many motions are left and which, as SolidWorks' (-) and Onshape's DOF readout do.
// The count is the motion the mate's type allows (a revolute joint turns, whatever its angle input is now); a MateSet works its own out
// (its freedom output), so it is named, not counted here.

import { heldFreedom } from './mateRank.js';
import { countedPart } from './countedFreedom.js';

const AXES = { '1,0,0': 'X', '-1,0,0': 'X', '0,1,0': 'Y', '0,-1,0': 'Y', '0,0,1': 'Z', '0,0,-1': 'Z' };

// The axis a mate's frame is along, when its parent axis is typed as plain numbers (toNx, toNy, toNz = 0, 0, 1 is Z); else ''.
export function axisWord(bindings = {}) {
  const parts = ['toNx', 'toNy', 'toNz'].map(port => String(bindings[port] ?? '').trim());
  if (!parts.every(text => /^-?\d+(\.\d+)?$/.test(text))) return '';
  return AXES[parts.map(Number).join(',')] || '';
}

const KINDS = {
  RigidJoint: [0, 'fixed to its parent'], Ground: [0, 'fixed where it is drawn'], GroundSolid: [0, 'fixed where it is drawn'],
  RevoluteJoint: [1, 'turns about {axis}'], RotateJoint: [1, 'turns about its axis line'], SliderJoint: [1, 'slides along {axis}'], ScrewJoint: [1, 'turns and advances along its axis'],
  CylindricalJoint: [2, 'turns about and slides along {axis}'], PinSlotJoint: [2, 'turns about the pin and slides along the slot'],
  BallJoint: [3, 'tilts and spins about the ball centre'], PlanarJoint: [3, 'slides over the plane and turns about its normal'],
  MateSolid: [2, 'turns about and slides along {axis}'], MateSolids: [2, 'turns about and slides along {axis}'], MateFaces: [3, 'slides over the face and turns about its normal'],
  GearCoupling: [1, 'turns with its driver'], RackPinion: [1, 'moves with its driver'], CamFollower: [1, 'slides with the cam'],
  UniversalJoint: [2, 'turns about two crossed axes'], PathMate: [1, 'runs along its path'],   // AS-009 round 3
};
const CONSTRAIN = { coincident: [3, 'slides over the face and turns about its normal'], distance: [3, 'slides over the face and turns about its normal, at the gap'],
  angle: [4, 'slides freely and turns about one axis'], parallel: [4, 'slides freely and turns about the face normal'], perpendicular: [4, 'slides freely and turns about one axis'],
  tangent: [4, 'rolls and slides on the round face'], concentric: [2, 'turns about and slides along the shared axis'],
  symmetric: [3, 'slides over the mirrored face and turns about its normal'], width: [3, 'slides along the slot and turns about its normal'],
  profileCentre: [1, 'turns about the face normal'], limitDistance: [3, 'slides over the face and turns, the gap within its range'],
  limitAngle: [4, 'slides freely and turns within its angle range'], insert: [1, 'turns about the shared axis'], flush: [3, 'slides over the face and turns about its normal'] };
const AS_BUILT = { revolute: [1, 'turns about its axis line'], slider: [1, 'slides along its axis line'] };
const ORIGIN = { rigid: [0, 'fixed to its parent'], revolute: [1, 'turns about {axis}'], slider: [1, 'slides along {axis}'], cylindrical: [2, 'turns about and slides along {axis}'],
  ball: [3, 'tilts and spins about the origin'], planar: [3, 'slides over the plane and turns about its normal'], pinSlot: [2, 'turns about the pin and slides along the slot'] };

const word = text => String(text ?? '').trim().replace(/^"|"$/g, '');

// The general joint: one free way for each tick (AS-063).
export const tickedWays = (bindings = {}) => ({ slides: ['X', 'Y', 'Z'].filter(way => word(bindings[`free${way}`]) === 'true'),
  turns: ['X', 'Y', 'Z'].filter(way => (word(bindings[`turn${way}`]) || (way === 'Z' ? 'true' : 'false')) === 'true') });
const ticked = bindings => {
  const { slides, turns } = tickedWays(bindings), said = [slides.length && `slides along ${slides.join(', ')}`, turns.length && `turns about ${turns.join(', ')}`].filter(Boolean);
  return [slides.length + turns.length, said.length ? `${said.join(' and ')} of the joint` : 'fixed to its parent'];
};

// { dof, text } for a mate module ({ class, bindings }), or null when its class is not a mate with a fixed count (MateSet, Motion link ...).
export function mateFreedom(module) {
  const short = String(module?.class || '').split('.').pop(), bindings = module?.bindings || {};
  let found = KINDS[short];
  if (short === 'Constrain') found = CONSTRAIN[word(bindings.kind) || 'coincident'];
  if (short === 'Constrain' && word(bindings.kind) === 'concentric' && word(bindings.lockTurn) === 'true') found = [1, 'slides along the shared axis'];
  if (short === 'AsBuiltJoint') found = AS_BUILT[word(bindings.kind) || 'revolute'];
  if (short === 'OriginJoint') found = ORIGIN[word(bindings.kind) || 'rigid'];
  if (short === 'GeneralJoint') found = ticked(bindings);
  if (!found) return null;
  const [dof, motion] = found, axis = axisWord(bindings);
  const words = motion.replace('{axis}', axis || 'its axis');
  return { dof, text: dof === 0 ? `0 DOF: ${words}` : `${dof} DOF left: ${words}` };
}

// Mates that hold a face or an edge and leave the rest alone: two of them on one part narrow each other, so their DOF cannot be added up.
const HOLDS = new Set(['Constrain', 'MateSolid', 'MateSolids', 'MateFaces', 'MateSet']);
export const holdsOnly = module => HOLDS.has(String(module?.class || '').split('.').pop());

const wordsOf = text => text.replace(/^\d+ DOF(?: left)?: /, '');
const READS = /^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*(?:\[[^\]]*\])?\s*$/;

// Which mates move a part one after the other: [[mate, mate], [mate]]. A mate that takes the solid an earlier mate gave follows it (the front
// wheel spins on its axle, then turns with the fork); two that each take the part itself stand side by side (the steerer, then the whole fork).
export function mateChains(mates = [], modules = []) {
  const byName = new Map([...modules, ...mates].map(module => [module.name, module])), names = new Set(mates.map(module => module.name));
  const before = module => {
    const seen = new Set([module.name]);
    for (let at = module; at;) {
      const name = READS.exec(String(at.bindings?.solid ?? at.bindings?.solids ?? ''))?.[1];
      if (!name || seen.has(name)) return null;
      if (names.has(name)) return byName.get(name);
      seen.add(name); at = byName.get(name);
    }
    return null;
  };
  const previous = new Map(mates.map(module => [module.name, before(module)])), followed = new Set([...previous.values()].filter(Boolean).map(module => module.name));
  return mates.filter(module => !followed.has(module.name)).map(last => {
    const chain = [];
    for (let at = last; at && !chain.includes(at); at = previous.get(at.name)) chain.unshift(at);
    return chain;
  });
}

// Two joints of one kind about the same frame are one motion (the same axis and point, as written).
const sameMotion = (a, b) => a.class === b.class && ['kind', 'toPoint', 'toNx', 'toNy', 'toNz'].every(port => String(a.bindings?.[port] ?? '').trim() === String(b.bindings?.[port] ?? '').trim());

function chainFreedom(chain) {
  const found = chain.map(module => ({ module, free: mateFreedom(module) }));
  if (found.some(row => !row.free) || (chain.length > 1 && chain.some(holdsOnly))) return { dof: null, words: '', names: chain.map(module => module.name) };
  const moving = found.filter((row, i) => row.free.dof > 0 && !found.slice(0, i).some(other => sameMotion(other.module, row.module)));
  if (!moving.length) return { dof: 0, words: wordsOf(found[found.length - 1].free.text), names: chain.map(module => module.name) };
  return { dof: Math.min(6, moving.reduce((sum, row) => sum + row.free.dof, 0)), names: moving.map(row => row.module.name),
    words: moving.length === 1 ? wordsOf(moving[0].free.text) : moving.map(row => `${wordsOf(row.free.text)} (${row.module.name})`).join('; ') };
}

// { dof, text } of a part moved by `mates` (their modules): dof is null when it cannot be told from the mates' kinds.
export function partFreedom(mates = [], modules = [], trace = null) {
  const found = freedomByKind(mates, modules, trace);
  if (!found || found.dof !== null) return found;
  return { ...found, most: Math.min(6, ...mates.map(module => mateFreedom(module)?.dof ?? 6)) };      // no mate leaves more than it leaves alone
}

function freedomByKind(mates, modules, trace) {
  if (!mates.length) return null;
  const names = mates.map(module => module.name), shorts = mates.map(module => String(module.class || '').split('.').pop());
  if (mates.length > 1 && shorts.every(short => short === 'Constrain')) {      // several face mates hold it together: counted from the build (AS-087)
    const left = heldFreedom(names, trace);
    if (left) return { dof: left.dof, text: `${left.dof} DOF${left.dof ? ' left' : ''}: ${left.text} (${names.join(', ')})` };
  }
  if (mates.length === 1 && shorts[0] === 'MateSet') {
    const row = (Array.isArray(trace) ? trace : []).find(item => String(item?.instance_path || '').split('.').slice(1).join('.') === names[0]), ways = row?.outputs?.freedom, parts = row?.outputs?.solids?.length;
    if (Number.isFinite(ways) && parts) return { dof: ways === 0 || parts === 1 ? ways : null, text: `${ways} DOF${ways ? ' left' : ''}${parts > 1 ? ` for the ${parts} parts of ${names[0]} together` : ` (${names[0]})`}` };
  }
  if (mates.length > 1 && mates.every(module => module.mate_line)) {      // mate lines on one part hold it together, so their ways to move are not added or compared
    const fixed = mates.find(module => mateFreedom(module)?.dof === 0);
    return fixed ? { dof: 0, text: `${mateFreedom(fixed).text} (${names.join(', ')})` } : { dof: null, text: `held by ${names.join(', ')} together: how far it can still move is not worked out here` };
  }
  const chains = mateChains(mates, modules).map(chainFreedom);
  if (chains.some(chain => chain.dof === null)) return { dof: null, text: `held by ${mates.map(module => module.name).join(', ')}: how far it can still move is not worked out here` };
  const dof = Math.max(...chains.map(chain => chain.dof)), head = dof ? `${dof} DOF left: ` : '0 DOF: ';
  const alike = chains.every(chain => chain.dof === dof && chain.words === chains[0].words);
  if (alike) return { dof, text: `${head}${chains[0].words}${chains[0].words.endsWith(')') ? '' : ` (${[...new Set(chains.flatMap(chain => chain.names))].join(', ')})`}` };
  return { dof, text: head + chains.map(chain => `${chain.words}${chain.words.endsWith(')') ? '' : ` (${chain.names.join(', ')})`}`).join('; ') };
}

// { part: { dof, text } } for the Browser's Components. `mates` are the assembly's mate rows ({ module, label, parts }), `partOf` names the one
// part a row without `parts` moves.
// A weld holds two parts together and places neither, so it says nothing of how far a part can move.
const holdsStill = module => /\.WeldJoint$/.test(module?.class || '');
export function partFreedoms(mates = [], partOf = () => '', modules = [], trace = null, counted = null) {
  const byPart = new Map();
  for (const row of mates) if (!holdsStill(row.module)) for (const part of row.parts?.length ? row.parts : [partOf(row)].filter(Boolean)) byPart.set(part, [...(byPart.get(part) || []), row.module]);
  return new Map([...byPart].map(([part, found]) => [part, countedPart(counted, part) || partFreedom(found, modules, trace)]));
}

// { name: text }: each mate row by its module, and each mated part by the mates that move it ("1 DOF left: turns about Z (hinge)").
export function freedomTips(mates = [], partOf = () => '', modules = [], trace = null, counted = null) {
  const tips = new Map();
  for (const row of mates) { if (holdsStill(row.module)) { tips.set(row.module.name, 'holds the two parts together, and moves neither'); continue; } const free = mateFreedom(row.module); if (free) tips.set(row.module.name, free.text); }
  for (const [part, free] of partFreedoms(mates, partOf, modules, trace, counted)) tips.set(part, free.text);
  return tips;
}

// Quick mates (audit AS-001, 2026-12-08): with one face or edge picked on each of two parts, the pick bar offers the mates that make sense for
// that pair, the likely one first, as SolidWorks' Quick Mates toolbar does. A click opens the Mate panel already filled in (the first part moves
// onto the second, both picks written as clicks), so the live preview shows it before OK.
//
// Each entity is what the 3D view publishes with `mt-entities-picked`: { kind: 'face' | 'edge' | 'vertex', facts, at, way, objectId, solid }.
// facts are entityPick.js's: a face has planar and normal; an edge has shape ('line' | 'circle' | 'curve') and direction or normal.
import { pickToken } from './moduleCommands.js';

const CONSTRAIN = 'Geometry.Joints.Constrain';
const REVOLUTE = 'Geometry.Joints.RevoluteJoint';
const NEAR = Math.sin(0.5 * Math.PI / 180);      // half a degree

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = v => { const length = Math.hypot(...v); return length > 0 ? v.map(c => c / length) : v; };
const along = (a, b) => Math.abs(Math.abs(dot(unit(a), unit(b))) - 1) < 1e-4;      // parallel, either way
const square = (a, b) => Math.abs(dot(unit(a), unit(b))) < NEAR;                    // at right angles

// What a pick is, for choosing mates: a flat face, a round (a circular edge or a curved face: a hole, a pin), a straight edge, or nothing to mate.
export function pickShape(entity) {
  const facts = entity?.facts;
  if (!facts || (entity.kind !== 'face' && entity.kind !== 'edge')) return null;
  if (entity.kind === 'face') return facts.planar && facts.normal ? 'flat' : 'round';
  return facts.shape === 'circle' ? 'round' : facts.shape === 'line' && facts.direction ? 'line' : null;
}

const LABELS = { coincident: 'Coincident', flush: 'Flush', parallel: 'Parallel', perpendicular: 'Perpendicular', distance: 'Distance', angle: 'Angle',
  tangent: 'Tangent', concentric: 'Concentric', hinge: 'Hinge' };
const TIPS = {
  coincident: 'Put the faces or edges together (flat faces against each other)', flush: 'Flat faces side by side, facing the same way',
  parallel: 'Turn the part so the two are parallel', perpendicular: 'Turn the part so the two are at right angles', distance: 'Together at a gap: type it in the panel',
  angle: 'At an angle: type it in the panel', tangent: 'Rest the round face on the other', concentric: 'Line up the two round faces or rims on one axis',
  hinge: 'A revolute joint about the two holes or pins: it can be turned (Drive joints)',
};

// The mates offered for two picks, likely first: [{ id, label, tip }], or [] when the pair has none.
export function quickMateKinds(a, b) {
  const x = pickShape(a), y = pickShape(b);
  if (!x || !y) return [];
  const pair = [x, y].sort().join('-');
  const normal = entity => entity.kind === 'face' ? entity.facts.normal : entity.facts.direction || entity.facts.normal;
  let ids;
  if (pair === 'flat-flat') {
    const [n, m] = [normal(a), normal(b)];
    ids = along(n, m) ? ['coincident', 'flush', 'distance', 'parallel', 'angle', 'perpendicular']
      : square(n, m) ? ['perpendicular', 'angle', 'coincident', 'parallel', 'distance'] : ['angle', 'coincident', 'parallel', 'perpendicular', 'distance'];
  } else if (pair === 'round-round') {
    ids = ['concentric', 'hinge', 'coincident', 'tangent'];
  } else if (pair === 'flat-round') {
    const round = x === 'round' ? a : b;
    ids = round.kind === 'face' ? ['tangent', 'coincident', 'distance'] : ['coincident', 'distance', 'parallel', 'perpendicular'];
  } else if (pair === 'line-line') {
    ids = along(normal(a), normal(b)) ? ['coincident', 'parallel', 'distance', 'perpendicular', 'angle'] : ['angle', 'perpendicular', 'parallel', 'coincident'];
  } else if (pair === 'flat-line') {
    const [face, line] = x === 'flat' ? [a, b] : [b, a];
    ids = square(face.facts.normal, line.facts.direction) ? ['coincident', 'parallel', 'distance', 'perpendicular'] : ['perpendicular', 'parallel', 'angle', 'coincident'];
  } else {      // a straight edge and a round
    ids = ['coincident', 'parallel', 'perpendicular', 'tangent'];
  }
  return ids.map(id => ({ id, label: LABELS[id], tip: TIPS[id] }));
}

// Whether the two picks can be mated at all: two faces or edges, on two different parts the model names.
export function quickMatePair(entities = []) {
  const list = (entities || []).filter(Boolean);
  if (list.length !== 2) return null;
  const [a, b] = list;
  if (!a.solid || !b.solid || a.solid === b.solid || !a.at || !b.at) return null;
  return quickMateKinds(a, b).length ? [a, b] : null;
}

// The class and bindings the Mate panel opens with for one choice. The first pick's part moves onto the second's.
// flip turns the part round (faces against each other become flush, a pin goes in from the other end); lock (Lock rotation) holds the turn about the axis
// of a concentric mate: the part may still slide along it (gap audit AS-039; it used to become a rigid joint, which held the slide too).
export function quickMateInsert(a, b, id, { flip = false, lock = false } = {}) {
  const entity = item => (item.kind === 'edge' ? '"edge"' : '"face"');
  const ends = { solid: a.solid, parent: b.solid, fromPoint: pickToken(a.at, a.way), toPoint: pickToken(b.at, b.way), fromEntity: entity(a), toEntity: entity(b) };
  if (id === 'hinge') {
    return { class: REVOLUTE, bindings: { ...ends, flip: String(Boolean(flip)), axisEnds: '"picks"' } };
  }
  const kind = id === 'flush' ? 'coincident' : id;
  const flipped = (id === 'flush') !== Boolean(flip);
  return { class: CONSTRAIN, bindings: { ...ends, kind: `"${kind}"`, flip: String(flipped), ...(id === 'concentric' && lock ? { lockTurn: 'true' } : {}), ...(pickShape(a) === 'round' && pickShape(b) === 'round' ? { axisEnds: '"picks"' } : {}) } };
}

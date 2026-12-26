// Which step made each face (construction geometry part 3). The server names the maker of every face of one body on request
// (POST /api/library/face-makers, kernel/face_provenance.py): { steps: [{ module, path, op, sketch?, entity? }], faces: [step index per face
// of the body's preview mesh, in face_ends order] }. Asked for once per body and per built text, when the window first needs it: a face
// hovered (the maker tag), a face picked (its step marked in the Browser and the history strip), a Features row lit (only its faces), or
// Colour by feature. Naming every face of a big model at once takes seconds (the Bicycle, about 7 s), one body far less.
import { useEffect, useState } from 'react';
import { api } from './model.js';
import { componentsOf } from './explodedViews.js';
import { BODIES_FOR_NUDGE, modelKind } from './modelKind.js';

let where = { path: '', source: '' };
const kept = new Map();      // mesh id -> { promise, value }

/** The model text the bodies on screen were built from: a new text forgets every answer (the faces of an edited body are other faces). */
export function setFaceMakerSource(path, source) {
  if (where.path === (path || '') && where.source === (source || '')) return;
  where = { path: path || '', source: source || '' };
  kept.clear();
  window.dispatchEvent(new CustomEvent('mt-face-makers', { detail: { reset: true } }));
}

// A body of the model's outputs (geometry_mt_outputs.<output>) that the text names no output for comes from another build: the bodies on screen
// and the text change at different moments (the roll-back bar, an edit), and the scene can ask about the new bodies before the view hands
// over their text. The server refused those (400 "No body ... in this build"); not asked, not kept, so it is asked again once the text is in.
const OUTPUTS = 'geometry_mt_outputs.';
export function builtHere(meshId, source) {
  if (String(meshId).startsWith('context:')) return false;      // a neighbour, seen while the part is edited in its place: not a body of this file
  if (!String(meshId).startsWith(OUTPUTS) || !/^\s*output\s/m.test(source)) return true;   // other ids (instances, bundles): the server decides
  const name = String(meshId).slice(OUTPUTS.length).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return new RegExp(`^\\s*output\\s+[\\w.]+\\s+${name}\\s+source\\b`, 'm').test(source);
}

/** Whether Colour by feature colours by part: the open model is an assembly, or gives several bodies under names of their own that nothing connects yet (a chair
    of 97 parts in one file). In a part it colours by feature: also in a welded frame, whose members are one list. `ids`: the ids of the bodies. */
export function coloursParts(ids, source = where.source) {
  const kind = modelKind({ source, classes: [...String(source || '').matchAll(/\bmodule\s+([A-Za-z_][\w.]*)\s+\w+\s*;/g)].map(match => match[1]), bodies: ids.length });
  return kind.kind === 'Assembly' || (!kind.declared && new Set(ids.map(id => String(id).replace(/\[\d+\]$/, ''))).size >= BODIES_FOR_NUDGE);
}

/** The part each body belongs to ({ id: name }), as the exploded views tell them apart; the copies of a pattern are one part. A body drawn in
    this file with no component of its own is named after its output (castor1), not after the first cut that shaped it. `bodies`: [{ id, chain }]. */
export function partsOfBodies(bodies) {
  return Object.fromEntries(componentsOf(bodies).map(body => {
    const output = String(body.id).split('.').pop(), steps = body.chain || [];
    const drawnHere = steps.slice(0, -1).every(link => String(link.source_path || '').startsWith('Standard Library/') && !/\/(?:\d+)?Assembly\/Component\.mt$/.test(link.source_path));
    const own = drawnHere && steps.some(link => link.instance_path === `make_output.${output}`);
    return [body.id, own ? output : body.part.split('#')[0] || output.replace(/\[\d+\]$/, '')];
  }));
}

/** `count` colours that differ: the palette, then hues a golden angle apart. */
export function partColours(count) {
  return Array.from({ length: count }, (_, index) => {
    if (index < PALETTE.length) return PALETTE[index];
    const hue = index * 137.508 % 360, light = [0.62, 0.72, 0.52][index % 3], reach = 0.55 * Math.min(light, 1 - light);
    const channel = n => { const k = (n + hue / 30) % 12; return Math.round(255 * (light - reach * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return channel(0) * 65536 + channel(8) * 256 + channel(4);
  });
}

/** The makers of a body's faces, asked for once (a promise of the reply, or of null when the server cannot say). */
export function makersOf(meshId) {
  if (!meshId || !where.path || !where.source || !builtHere(meshId, where.source)) return Promise.resolve(null);
  const found = kept.get(meshId);
  if (found) return found.promise;
  const asked = where, row = { promise: null, value: undefined };
  row.promise = api('/api/library/face-makers', { method: 'POST', body: JSON.stringify({ source_path: asked.path, source: asked.source, mesh_id: meshId }) })
    .then(reply => reply && Array.isArray(reply.faces) ? reply : null, () => null)
    .then(value => {
      if (where !== asked) return null;       // the model changed while it was asked for
      row.value = value;
      window.dispatchEvent(new CustomEvent('mt-face-makers', { detail: { meshId } }));
      return value;
    });
  kept.set(meshId, row);
  return row.promise;
}

/** The answer for a body when it is in already (undefined while it is not). */
export function knownMakers(meshId) { return kept.get(meshId)?.value; }

/** The index of the face a triangle belongs to (face_ends[k] = triangles up to and including face k). */
export function faceIndexOf(faceEnds, triangle) {
  if (!Array.isArray(faceEnds) || !faceEnds.length || !(triangle >= 0)) return -1;
  let low = 0, high = faceEnds.length - 1;
  while (low < high) { const middle = (low + high) >> 1; if (faceEnds[middle] > triangle) high = middle; else low = middle + 1; }
  return faceEnds[low] > triangle ? low : -1;
}

/** The step that made face `face` of a body, when known. */
export function makerOfFace(meshId, face) {
  const makers = knownMakers(meshId);
  const index = makers?.faces?.[face];
  return index === null || index === undefined ? null : makers.steps[index] || null;
}

/** The faces of a body made by any of `modules` (the model's own module names). */
export function facesMadeBy(meshId, modules) {
  const makers = knownMakers(meshId), wanted = new Set(modules || []);
  if (!makers || !wanted.size) return [];
  const steps = new Set(makers.steps.map((step, index) => wanted.has(step.module) ? index : -1).filter(index => index >= 0));
  return makers.faces.map((step, face) => steps.has(step) ? face : -1).filter(face => face >= 0);
}

/** The words for a step: the module, the call inside it when it is not the module itself, and the sketch entity it was swept from. */
export function makerText(step) {
  if (!step) return { title: '', detail: '' };
  const parts = String(step.path || '').split('.');
  const inner = parts.length > 2 ? parts.slice(2).join('.') : '';
  const sketch = step.sketch ? String(step.sketch).split('.').pop() : '';
  const detail = [inner && `in ${inner}`, sketch && (step.entity ? `${sketch} › ${step.entity}` : `from ${sketch}`), OP_WORDS[step.op] || ''].filter(Boolean).join(' · ');
  return { title: step.module, detail };
}

const OP_WORDS = { sketch_extrude: 'extruded face', extrude: 'extruded face', revolve: 'revolved face', edges: 'fillet or chamfer face', boolean: 'cut face', shell: 'shell face',
  hole_wizard: 'hole face', hole_series: 'hole face', tapped_hole: 'hole face', sheet_bend: 'sheet metal face', flange: 'sheet metal face', loft: 'loft face', sweep: 'sweep face', pipe: 'pipe face' };

/** A colour for each step of a model, the same every time the same steps come back (Colour by feature). */
const PALETTE = [0x6fb5ff, 0xff8f6b, 0xb18cff, 0x62d39a, 0xffd166, 0xff6fae, 0x4fd1d9, 0xc3e66e, 0xf2a65a, 0x9aa7ff, 0xe28fff, 0x7fe0b0];
export function featureColour(module) {
  let hash = 0;
  for (const char of String(module || '')) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return PALETTE[hash % PALETTE.length];
}

// The step that made the face picked last (B): the Browser marks its row and the history strip its chip, until the pick goes.
let madeBy = null;
export function setMadeBy(step) {
  const next = step ? { module: step.module, step } : null;
  if ((madeBy?.module || '') === (next?.module || '') && (madeBy?.step?.entity || '') === (next?.step?.entity || '')) return;
  madeBy = next;
  window.dispatchEvent(new CustomEvent('mt-face-made-by', { detail: madeBy }));
}
export function useMadeBy() {
  const [value, setValue] = useState(madeBy);
  useEffect(() => { const heard = event => setValue(event.detail || null); window.addEventListener('mt-face-made-by', heard); return () => window.removeEventListener('mt-face-made-by', heard); }, []);
  return value;
}

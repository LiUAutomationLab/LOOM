// The exact removed (red) and added (green) material of a feature panel's live preview (F-c), from the server's Boolean (mtstudio/kernel/preview_difference.py).
// The estimate in previewDiff.js is drawn at once; this asks the server once the preview's own build is in and replaces the estimate when the answer is exact. Any failure
// (no answer, too slow, a newer preview) leaves the estimate. Only a panel's live preview asks; OK and every other build never do.

import { angleShown, formatVolume, lengthValue } from './format.js';

// A volume in cubic metres in the document's length unit cubed, to three significant figures (whole numbers from 100 up): "1,131 mm³", "1.13 cm³", "0.0700 in³".
export function volumeText(cubicMetres, unit = 'mm') {
  const shown = Math.abs(cubicMetres) / ({ mm: 1e-9, cm: 1e-6, m: 1, in: 0.0254 ** 3, ft: 0.3048 ** 3 }[unit] || 1);
  const decimals = shown > 0 ? Math.max(0, Math.min(8, 2 - Math.floor(Math.log10(shown)))) : 0;
  return formatVolume(cubicMetres, unit, decimals);
}

// Hands-on HA-14 (2026-12-08): a Mate or joint only moves a part, so its preview says how far: "Preview: the part moves 120 mm and turns 90°". The
// Booleans of a body and its moved copy read "takes away 3,516,251 mm³ · adds 3,516,251 mm³ · 6 new faces", as if material were cut. null: nothing moved.
export function moveNote(moves, unit = 'mm') {
  const list = (moves || []).filter(move => Number.isFinite(move?.distance));
  if (!list.length) return null;
  const far = Math.max(...list.map(move => move.distance)), turn = Math.max(...list.map(move => (Number(move.angle) || 0) * 180 / Math.PI)), one = list.length === 1;
  const moved = far >= 1e-6 ? `${one ? 'moves' : 'move up to'} ${lengthValue(far, { units: unit, decimals: 1 })}` : '';
  const turned = turn >= 0.05 ? `${one ? 'turns' : 'turn up to'} ${angleShown(turn, { decimals: 1 })}` : '';
  // the part named when the server could tell it (HA-14 round 3): "Preview: cup moves 120 mm", "Preview: 2 parts (cup, lid) move up to 120 mm"
  const names = [...new Set(list.map(move => String(move.part || '').trim()).filter(Boolean))];
  const who = one ? (names[0] || 'the part') : `${list.length} parts${names.length ? ` (${names.slice(0, 3).join(', ')}${names.length > 3 ? ', …' : ''})` : ''}`;
  return `Preview: ${who} ${[moved, turned].filter(Boolean).join(' and ') || (one ? 'stays where it is' : 'stay where they are')}`;
}

// The note under the view for an exact difference (readDifference): "Preview: takes away 1,131 mm³ · adds 40,000 mm³", or null when it has no material to tell of.
export function differenceNote(difference, unit = 'mm') {
  if (!difference) return null;
  if (difference.moves?.length) return moveNote(difference.moves, unit);
  const parts = [];
  if (difference.removed && difference.removedVolume > 0) parts.push(`takes away ${volumeText(difference.removedVolume, unit)}`);
  if (difference.added && difference.addedVolume > 0) parts.push(`adds ${volumeText(difference.addedVolume, unit)}`);
  if (difference.faces && difference.faceCount > 0) parts.push(`${difference.faceCount} new ${difference.faceCount === 1 ? 'face' : 'faces'}`);
  return parts.length ? `Preview: ${parts.join(' · ')}` : null;
}

// {o: [x, y, z], g: grid, v: flat whole numbers, t: flat vertex numbers} -> { positions: Float32Array in the scene's axes (x, z, -y), index: Uint32Array }, or null.
export function decodeMesh(mesh) {
  if (!mesh || !Array.isArray(mesh.v) || !Array.isArray(mesh.t) || mesh.v.length < 9 || mesh.t.length < 3) return null;
  const { o, g } = mesh, count = Math.floor(mesh.v.length / 3), positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const x = o[0] + mesh.v[3 * i] * g, y = o[1] + mesh.v[3 * i + 1] * g, z = o[2] + mesh.v[3 * i + 2] * g;
    positions[3 * i] = x; positions[3 * i + 1] = z; positions[3 * i + 2] = -y;
  }
  const index = Uint32Array.from(mesh.t);
  for (const k of index) if (k >= count) return null;   // a vertex number that is not there: the whole mesh is not drawn
  return { positions, index };
}

// What the window draws for a reply: null when the reply is not exact (the estimate stays), else { removed, added, faces, removedVolume, addedVolume, faceCount } with each mesh decoded or null
// (`faces`: the surfaces the change makes that were not there before, such as a hole's wall).
export function readDifference(reply) {
  if (!reply || reply.exact !== true) return null;
  return {
    removed: decodeMesh(reply.removed), added: decodeMesh(reply.added), faces: decodeMesh(reply.faces), faceCount: reply.faces ? Number(reply.face_count) || 0 : 0,
    removedVolume: reply.removed ? Number(reply.removed_volume) || 0 : 0, addedVolume: reply.added ? Number(reply.added_volume) || 0 : 0,
    moves: Array.isArray(reply.moves) ? reply.moves.map(move => ({ distance: Number(move.distance), angle: Number(move.angle) || 0, part: typeof move.part === 'string' ? move.part : '' })) : [],   // a part only moved (HA-14)
  };
}

let pending = null;      // { path, before, after }: the preview the panel just asked for, until its build is in
let running = null;      // AbortController of the request under way

// A panel's live preview was made: `after` is the text it previews, `before` the text the panel started from.
export function rememberPreview(path, before, after) {
  running?.abort(); running = null;
  pending = path && typeof before === 'string' && typeof after === 'string' ? { path, before, after } : null;
}

// The window has just built `text` for the view (the preview's own build): ask for its difference if it is the preview that was remembered.
export function built(text) {
  const want = pending;
  if (!want || want.after !== text) return;
  pending = null;
  running?.abort();
  const control = running = new AbortController();
  import('./model.js').then(({ api }) => api('/api/library/preview-difference', { method: 'POST', body: JSON.stringify({ source_path: want.path, before: want.before, after: want.after }), signal: control.signal }, true))
    .then(reply => {
      if (control.signal.aborted) return;
      const difference = readDifference(reply);
      if (difference) window.dispatchEvent(new CustomEvent('mt-preview-difference', { detail: { after: want.after, ...difference } }));
    })
    .catch(() => {})     // the estimate stays
    .finally(() => { if (running === control) running = null; });
}

// A panel closed or a commit was made: nothing is waiting any more.
export function forget() { running?.abort(); running = null; pending = null; }

// The unfinished sketch kept over a reload: offered back, never put in the file by itself (sketcher audit, 2026-12-24).
import test from 'node:test';
import assert from 'node:assert/strict';
import { clearSketchDraft, draftOffer, holdSketchDraft, moveSketchDraft, readSketchDraft, releaseSketchDraft, saveSketchDraft } from './src/sketch/sketchDrafts.js';

const store = () => { const rows = new Map(); return { getItem: key => rows.get(key) ?? null, setItem: (key, text) => rows.set(key, text), removeItem: key => rows.delete(key) }; };
const session = { name: 'outline', title: 'outline', plane: { origin: [0, 0, 0], normal: [0, 0, 1] }, entities: ['point a 0 0'], dimensions: ['60 mm'], checkpoint: 'old', restoreKey: 1 };
const checkpoint = { model: { items: [{ t: 'point', name: 'a' }], dims: [] }, history: [1, 2], future: [3], opened: 'k' }, clock = () => '24 Dec, 14:02';

test('kept without its undo list, read back, cleared', () => {
  const at = store();
  assert.equal(saveSketchDraft('a.mt', session, checkpoint, at, 5), true);
  const kept = readSketchDraft('a.mt', at);
  assert.deepEqual([kept.savedAt, kept.checkpoint.history, kept.session.checkpoint, kept.checkpoint.opened], [5, [], undefined, 'k']);
  moveSketchDraft('a.mt', 'b.mt', at); assert.equal(readSketchDraft('a.mt', at), null); assert.ok(readSketchDraft('b.mt', at));
  clearSketchDraft('b.mt', at); assert.equal(readSketchDraft('b.mt', at), null);
});
test('a draft on offer is not written over before it is answered', () => {
  const at = store(); saveSketchDraft('c.mt', session, checkpoint, at, 1);
  holdSketchDraft('c.mt'); assert.equal(saveSketchDraft('c.mt', session, checkpoint, at, 2), false); assert.equal(readSketchDraft('c.mt', at).savedAt, 1);
  releaseSketchDraft('c.mt'); assert.equal(saveSketchDraft('c.mt', session, checkpoint, at, 3), true);
});
test('unreadable storage keeps nothing and breaks nothing', () => {
  const broken = { getItem: () => '{', setItem: () => { throw new Error('full'); }, removeItem: () => { throw new Error('no'); } };
  assert.equal(saveSketchDraft('d.mt', session, checkpoint, broken), false); assert.equal(readSketchDraft('d.mt', broken), null); clearSketchDraft('d.mt', broken);
});
test('the offer says when the sketch in the file changed, or is gone', () => {
  const draft = { savedAt: 0, session, checkpoint };
  const same = draftOffer(draft, { ...session, entities: ['point a  0 0'] }, clock);
  assert.equal(same.changed, false); assert.equal(same.text, 'They are from 24 Dec, 14:02.');
  const other = draftOffer(draft, { ...session, dimensions: ['70 mm'] }, clock);
  assert.equal(other.changed, true); assert.match(other.text, /outline has changed in the file since then/);
  const gone = draftOffer(draft, null, clock);
  assert.match(gone.text, /no longer in this file/); assert.equal(gone.session.name, undefined);
  assert.match(draftOffer({ ...draft, session: { ...session, name: undefined } }, null, clock).text, /new sketch you were drawing/);
});

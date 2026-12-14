import assert from 'node:assert/strict';
import test from 'node:test';
import { FILM, assembleStart, cameraAt, filmCode, filmFade, pieceState, scatterOf, seeded } from './src/homeFilm.js';

const film = { header: ['// iPhone', 'output List<Solid> a;'], steps: [0, 1, 2, 3].map(index => ({ label: `s${index}`, code: [`module X s${index};`] })) };

test('the model starts whole, falls apart, and is whole again at the end', () => {
  assert.equal(pieceState(0.5, 2, 4).scatter, 0);
  assert.ok(pieceState(FILM.drift + 0.2, 2, 4).scatter > 0.95);
  assert.equal(pieceState(FILM.assembleTo + 0.1, 2, 4).scatter, 0);
  assert.equal(pieceState(FILM.end, 0, 4).scatter, 0);
});

test('the steps are put back in order and each one glows only while it lands', () => {
  const starts = [0, 1, 2, 3].map(index => assembleStart(index, 4));
  assert.deepEqual([...starts].sort((a, b) => a - b), starts);
  assert.ok(starts[3] + FILM.piece <= FILM.assembleTo + 1e-9);
  const middle = assembleStart(1, 4) + FILM.piece / 2;
  assert.ok(pieceState(middle, 1, 4).glow > 0.9);
  assert.equal(pieceState(FILM.drift, 1, 4).glow, 0);
  assert.equal(pieceState(FILM.assembleTo + 1, 1, 4).glow, 0);
});

test('the scatter is the same every time and differs from piece to piece', () => {
  assert.deepEqual(scatterOf(3), scatterOf(3));
  assert.notDeepEqual(scatterOf(3).offset, scatterOf(4).offset);
  assert.equal(seeded(5, 2), seeded(5, 2));
});

test('the camera pulls back while the pieces are apart and the film fades at the end', () => {
  assert.ok(cameraAt(FILM.drift).distance > cameraAt(0.2).distance + 1);
  assert.ok(Math.abs(cameraAt(FILM.end).distance - cameraAt(0).distance) < 0.4);
  assert.equal(filmFade(10), 1);
  assert.ok(filmFade(FILM.end - 0.05) < 0.1);
});

test('the code is written on both sides, one step at a time, alternating sides', () => {
  assert.equal(filmCode(film, 0.5).left.length, 0);
  assert.ok(filmCode(film, FILM.drift).left.length >= 1);
  const late = filmCode(film, FILM.end - 0.3);
  assert.deepEqual(late.left.map(line => line.text).filter(text => text.startsWith('// ')), ['// iPhone', '// s0', '// s2']);
  assert.deepEqual(late.right.map(line => line.text).filter(text => text.startsWith('// ')), ['// s1', '// s3']);
  assert.equal(late.active, -1);
  assert.equal(filmCode(film, assembleStart(1, 4) + 0.1).active, 1);
});

test('apart, a piece is only its wireframe; it fills in as it lands', async () => {
  const { pieceState: state } = await import('./src/homeFilm.js');
  assert.equal(state(0.3, 1, 4).solid, 1);
  assert.ok(state(FILM.drift, 1, 4).solid < 0.05);
  assert.ok(state(assembleStart(1, 4) + FILM.piece * 0.9, 1, 4).solid > 0.7);
  assert.equal(state(FILM.assembleTo + 1, 1, 4).solid, 1);
});

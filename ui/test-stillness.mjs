// The start page's film holds still when nobody is there, and goes on with the first move of the mouse.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { active, away, AWAY_AFTER } from './src/stillness.js';

test('away after a minute without mouse or keys, back at the first move', () => {
  active(1000);
  assert.equal(away(1000 + AWAY_AFTER), false);
  assert.equal(away(1001 + AWAY_AFTER), true);
  active(2000 + AWAY_AFTER);
  assert.equal(away(2001 + AWAY_AFTER), false);
});
test('every film that draws by itself asks', () => {
  for (const name of ['HomeHero.jsx', 'HeroFilm.jsx', 'PackFilm.jsx']) assert.match(readFileSync(`src/${name}`, 'utf8'), /!document\.hidden && !away\(\)/, name);
  assert.doesNotMatch(readFileSync('src/styles.css', 'utf8'), /fresh-pulse [^;]*infinite/);
});

import assert from 'node:assert/strict';
import test from 'node:test';
import { CHAPTERS, LABEL_SECONDS, PACK, boxState, chapterAt, labelStart, libraryLift, loopRange, openPose, packCode, poseBetween, poseParameters, toolDrop, toolStart } from './src/packFilm.js';

const film = {
  box: { code: ['module ToolBox.Assemblies.CantileverToolBox box;'] },
  tools: [
    { name: 'hammer', cls: 'ClawHammer', file: 'ClawHammer.mt', comment: 'claw hammer along the middle', section: 'base bin', code: ['// claw hammer along the middle', 'module ToolBox.Parts.Made.ClawHammer hammer;', 'hammerHead.solid = hammer.head;'] },
    { name: 'wrench', cls: 'AdjustableWrench', file: 'AdjustableWrench.mt', comment: 'wrench along the front', section: 'base bin', code: ['// wrench along the front', 'module ToolBox.Parts.Made.AdjustableWrench wrench;'] },
    { name: 'level', cls: 'SpiritLevel', file: 'SpiritLevel.mt', comment: 'the level', section: 'lower back tray', code: ['module ToolBox.Parts.Made.SpiritLevel level;'] },
  ],
  poses: { s: [0, 0.5, 1], parameters: [{ openFraction: 0, lidAngle: 0 }, { openFraction: 0, lidAngle: 105 }, { openFraction: 1, lidAngle: 105 }] },
};

test('the chapters follow each other without gaps and cover the film', () => {
  assert.equal(CHAPTERS[0].from, 0);
  CHAPTERS.slice(1).forEach((chapter, index) => assert.equal(chapter.from, CHAPTERS[index].to));
  assert.equal(CHAPTERS.at(-1).to, PACK.end);
  assert.equal(chapterAt(0), 0);
  assert.equal(chapterAt(PACK.libraryFrom + 0.1), 1);
  assert.equal(chapterAt(PACK.end - 0.1), 2);
});

test('the box turns solid before the first tool drops, and each tool lands in order', () => {
  assert.equal(boxState(0).solid, 0);
  assert.equal(boxState(PACK.packFrom).solid, 1);
  assert.ok(toolStart(0, 3) < toolStart(1, 3) && toolStart(1, 3) < toolStart(2, 3));
  assert.equal(toolDrop(toolStart(1, 3) - 0.01, 1, 3).shown, false);
  const landed = toolDrop(toolStart(1, 3) + PACK.drop + 0.01, 1, 3);
  assert.ok(landed.height < 0.01 && landed.solid === 1);
  assert.ok(toolStart(2, 3) + PACK.drop <= PACK.packTo + 1e-9, 'the last tool has landed before the library chapter');
});

test('in the library chapter tools lift, show their file and settle back', () => {
  assert.equal(libraryLift(PACK.libraryFrom - 0.1, 0, 3).lift, 0);
  const middle = libraryLift((PACK.libraryFrom + PACK.libraryTo) / 2, 0, 3);
  assert.ok(middle.lift > 0.9);
  assert.equal(libraryLift(PACK.libraryTo + 0.01, 0, 3).lift, 0);
});

test('the file chips come one after another, a few at a time, all inside the chapter', () => {
  const count = 15;
  for (let index = 0; index < count; index++) {
    const peak = libraryLift(labelStart(index, count) + LABEL_SECONDS / 2, index, count).label;
    assert.ok(peak > 0.9, `chip ${index} is shown`);
    assert.ok(labelStart(index, count) + LABEL_SECONDS <= PACK.libraryTo - 1.0 + 1e-9, `chip ${index} is gone before the tools settle`);
  }
  for (let time = PACK.libraryFrom; time < PACK.libraryTo; time += 0.1) {
    const shown = Array.from({ length: count }, (_, index) => libraryLift(time, index, count).label).filter(value => value > 0.2).length;
    assert.ok(shown <= 3, `no more than 3 chips at once (t = ${time.toFixed(1)}: ${shown})`);
  }
});

test('the box closes then opens: open, closed, open', () => {
  assert.equal(openPose(PACK.closeFrom - 0.01), 1);
  assert.equal(openPose((PACK.closeTo + PACK.openFrom) / 2), 0);
  assert.equal(openPose(PACK.openTo + 0.01), 1);
});

test('a pose between two baked ones is found, and the shown numbers follow it', () => {
  assert.deepEqual(poseBetween([0, 0.5, 1], 0.75), { from: 1, to: 2, t: 0.5 });
  assert.deepEqual(poseBetween([0, 0.5, 1], 0), { from: 0, to: 1, t: 0 });
  assert.deepEqual(poseParameters(film, 0.25), { openFraction: 0, lidAngle: 52.5 });
  assert.deepEqual(poseParameters(film, 1), { openFraction: 1, lidAngle: 105 });
});

test('the code column writes the box, then each tool with its compartment heading, and the caption is the tool comment', () => {
  assert.match(packCode(film, PACK.packFrom - 0.05).lines.map(line => line.text).join('\n'), /CantileverToolBox/);
  const first = packCode(film, toolStart(0, 3) + 0.6);
  assert.equal(first.caption, 'claw hammer along the middle');
  assert.equal(first.lines[0].text, '// ---- base bin');
  const second = packCode(film, toolStart(1, 3) + 0.6);
  assert.ok(second.lines.some(line => !line.hot && /ClawHammer/.test(line.text)), 'the tool before it in the same compartment stays, dimmer');
  assert.match(packCode(film, toolStart(2, 3) + 0.6).lines[0].text, /^\/\/ ---- lower/, 'a new compartment opens with its heading (being typed)');
  assert.equal(packCode(film, PACK.packTo).lines[0].text, '// ---- lower back tray', 'and is written out in full');
});

test('the library chapter lists each tool by its module line; the open chapter shows the two numbers', () => {
  const library = packCode(film, PACK.libraryTo - 0.5);
  assert.equal(library.lines.length, 3);
  assert.ok(library.lines.every(line => /^module ToolBox\.(Parts\.\w+|Assemblies)\./.test(line.text)));
  const closed = packCode(film, (PACK.closeTo + PACK.openFrom) / 2);
  assert.equal(closed.lines[0].text, 'openFraction = 0.00;');
  assert.equal(closed.lines[1].text, 'lidAngle = 0 deg;');
});

test('a picked chapter loops over its own time; no chapter loops the whole film', () => {
  assert.deepEqual(loopRange(1), [CHAPTERS[1].from, CHAPTERS[1].to]);
  assert.deepEqual(loopRange(null), [0, PACK.end]);
});

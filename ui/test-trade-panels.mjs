// Gap audit 2026-12-14, TR-030 and TR-048: rows that wait for the choice they belong to, and the line that stays in a panel.
import test from 'node:test';
import assert from 'node:assert/strict';
import { rowNotUsed } from './src/panelRows.js';
import { nextPickAfter } from './src/constructionInputs.js';
import { TRADE_LABELS, TRADE_NOTES, TRADE_PROMPTS, needsMoreBodies } from './src/tradeTools.js';

const rows = (...names) => names.map(name => ({ name }));

test('the cage start shows once the cage is on', () => {
  const ladder = rows('at', 'height', 'cage', 'cageStart'), hidden = values => rowNotUsed('Geometry.Weldments.Ladder', 'cageStart', values, ladder);
  assert.equal(hidden({}), true);
  assert.equal(hidden({ cage: 'false' }), true);
  assert.equal(hidden({ cage: 'true' }), false);
  assert.equal(hidden({ cageStart: '2.2 m' }), true);      // its default is filled in, and not read
});

test('the landing rows show with a second flight', () => {
  const stair = rows('at', 'height', 'flights', 'turn', 'landing');
  for (const name of ['turn', 'landing']) {
    assert.equal(rowNotUsed('Geometry.Weldments.StairFlight', name, {}, stair), true);
    assert.equal(rowNotUsed('Geometry.Weldments.StairFlight', name, { flights: '2' }, stair), false);
  }
  assert.equal(rowNotUsed('Geometry.Other.Tool', 'turn', {}, rows('turn')), false);      // another tool's turn is its own
});

test('the clicks of a joint go on by themselves', () => {
  assert.equal(nextPickAfter('Geometry.Weldments.EndPlateJoint', 'endAt'), 'support');
  assert.equal(nextPickAfter('Geometry.Weldments.ClipAngleJoint', 'endAt'), 'support');
  assert.equal(needsMoreBodies('Geometry.Hardware.Rivets', 'joined', '[high.solid]'), true);      // one sheet: the next click is the other one
  assert.equal(needsMoreBodies('Geometry.Hardware.Rivets', 'joined', '[high.solid, low.solid]'), false);
  assert.equal(needsMoreBodies('Geometry.Hardware.FastenersInHoles', 'joined', '[a.solid]'), false);
});

test('written tabs and slots say that they stay where they are', () => {
  assert.match(TRADE_NOTES.TabsAndSlotsAtPoints, /do not follow later changes/);
  assert.ok(TRADE_NOTES.TabsAndSlotsAtPoints.length < 60);
  assert.match(TRADE_PROMPTS.SpliceJoint.gauge, /back of its web/);
  assert.equal(TRADE_LABELS.StairFlight.turn, 'Second flight');
});

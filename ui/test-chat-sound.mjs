// When the Chat makes its sound, and the rule that keeps a list of steps at its newest row.
import test from 'node:test';
import assert from 'node:assert/strict';
import { NOTES, isAway, wanted } from './src/chat/sound.js';
import { quietMinutes, staysAtEnd } from './src/chat/buildTimeline.js';
import { BY_ID } from './src/settings.js';

test('it sounds for work that took a while, and for every question', () => {
  assert.equal(wanted({ mode: 'always', seconds: 40 }), true);
  assert.equal(wanted({ mode: 'always', seconds: 0.4 }), false);
  assert.equal(wanted({ mode: 'always', kind: 'ask', seconds: 0.4 }), true);
});

test('off is off, and away only sounds when the window is out of sight', () => {
  assert.equal(wanted({ mode: 'off', seconds: 40 }), false);
  assert.equal(wanted({ mode: 'away', seconds: 40 }), false);
  assert.equal(wanted({ mode: 'away', seconds: 40, away: true }), true);
  assert.equal(isAway({ hidden: false, hasFocus: () => true }), false);
  assert.equal(isAway({ hidden: false, hasFocus: () => false }), true);
});

test('each sound has notes and the setting offers the three choices', () => {
  for (const kind of ['done', 'ask', 'error']) assert.ok(NOTES[kind].length);
  assert.deepEqual(BY_ID.get('assistant.chatSound').options.map(option => option.value), ['always', 'away', 'off']);
});

test('the list keeps to its newest row while it glides there, until the person scrolls up', () => {
  assert.equal(staysAtEnd({ top: 100, height: 600, view: 280 }, 60, true), true);    // gliding down, not there yet
  assert.equal(staysAtEnd({ top: 60, height: 600, view: 280 }, 100, true), false);   // scrolled up
  assert.equal(staysAtEnd({ top: 310, height: 600, view: 280 }, 200, false), true);  // back at the end
  assert.equal(staysAtEnd({ top: 150, height: 600, view: 280 }, 100, false), false);
});

test('a model that says nothing for two minutes is mentioned, not one that runs a call or waits for the person', () => {
  const minute = 60000;
  assert.equal(quietMinutes({ last: 0, now: 1.9 * minute }), 0);
  assert.equal(quietMinutes({ last: 0, now: 3.5 * minute }), 3);
  assert.equal(quietMinutes({ last: 0, now: 9 * minute, running: true }), 0);
  assert.equal(quietMinutes({ last: 0, now: 9 * minute, asking: true }), 0);
});

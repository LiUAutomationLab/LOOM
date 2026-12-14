// The empty Chat: greeting by time of day, starters that fit what is open, and the Chat look settings.
import test from 'node:test';
import assert from 'node:assert/strict';
import { greeting, starterQuestions } from './src/chat/welcome.js';
import { CHAT_SIZES, CHAT_WIDTHS } from './src/fontChoices.js';
import { BY_ID } from './src/settings.js';

const at = hour => new Date(2026, 11, 6, hour, 30);

test('the greeting follows the time of day', () => {
  assert.equal(greeting(at(8)), 'Good morning');
  assert.equal(greeting(at(14)), 'Good afternoon');
  assert.equal(greeting(at(21)), 'Good evening');
  assert.equal(greeting(at(2)), 'Good evening');
});

test('with nothing open the starters make something', () => {
  const found = starterQuestions({ source: '', sourcePath: '' });
  assert.match(found[0], /^Make /);
});

test('a model with parameters asks about them; one without offers to make some', () => {
  assert.ok(starterQuestions({ sourcePath: 'A/A.mt', source: 'MT A {\n  parameter Real width = 10;\n}' }).includes('Which parameters control its size?'));
  assert.ok(starterQuestions({ sourcePath: 'A/A.mt', source: 'MT A {\n}' }).includes('Which sizes could become parameters?'));
});

test('a model of several parts asks what they are', () => {
  const source = 'MT Set {\n  methodSignature { output List<Solid> white source algorithm.white; }\n}';
  assert.equal(starterQuestions({ sourcePath: 'Set/Set.mt', source })[0], 'Which parts make up this model?');
});

test('a selection comes first, and there are never more than four', () => {
  const found = starterQuestions({ sourcePath: 'A/A.mt', source: 'MT A {}', selectedSymbol: 'geometry.lid' });
  assert.equal(found[0], 'What does lid do?');
  assert.ok(found.length <= 4);
});

test('the documents workspace asks about documents', () => {
  assert.match(starterQuestions({ workspace: 'documents', sourcePath: 'A/A.mt' })[0], /requirements/);
});

test('every chat look choice has a value', () => {
  for (const option of BY_ID.get('assistant.chatSize').options) assert.ok(CHAT_SIZES[option.value], option.value);
  for (const option of BY_ID.get('assistant.chatWidth').options) assert.ok(CHAT_WIDTHS[option.value], option.value);
  assert.deepEqual(BY_ID.get('assistant.chatMotion').options.map(option => option.value), ['system', 'reduce', 'full']);
});

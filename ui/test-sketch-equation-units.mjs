import assert from 'node:assert/strict';
import test from 'node:test';
import { equationText } from './src/sketch/sketchP3Commands.js';

// Pass 10: the equation curve box asks in the document's units. 
test('the equation curve scales what is typed into metres by the file\'s unit', () => {
  const answers = { x: '1*cos(t)', y: 't', t0: '0', t1: '1', n: '10' };
  assert.equal(equationText('e', answers, 'in'), 'equation e 0 1 10 "(1*cos(t))*0.0254" "(t)*0.0254"');
  assert.equal(equationText('e', answers, 'm'), 'equation e 0 1 10 "1*cos(t)" "t"');
});

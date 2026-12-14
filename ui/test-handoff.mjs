import assert from 'node:assert/strict';
import test from 'node:test';
import { CHANCE, COOLDOWN, byline, handoffLine, planHandoff } from './src/help/handoff.js';
import { PERSONA_IDS } from './src/help/personas.js';
import { BY_ID, defaultValues } from './src/settings.js';

const base = { current: 'oscar', personas: PERSONA_IDS, random: () => 0, sinceLast: Infinity };
const gap = { kind: 'gap', confidence: 'none' };
const sure = confidence => ({ kind: 'answer', confidence });
const fixed = (...values) => { let index = 0; return () => values[Math.min(index++, values.length - 1)]; };

test('a reply that says "I do not know" always asks a colleague, who takes a real second look', () => {
  const plan = planHandoff({ ...base, result: gap, random: () => 0.99 });
  assert.equal(plan.handoff, true);
  assert.equal(plan.second, true);
  assert.equal(plan.why, 'unsure');
  assert.notEqual(plan.guest, 'oscar', 'a colleague, not the same helper');
  assert.ok(PERSONA_IDS.includes(plan.guest));
});

test('the colleague is never the helper in the corner, and not the one asked last time when there is another', () => {
  for (const current of PERSONA_IDS) {
    for (const lastGuest of ['', ...PERSONA_IDS]) {
      for (const roll of [0, 0.34, 0.67, 0.999]) {
        const plan = planHandoff({ ...base, current, lastGuest, result: gap, random: () => roll });
        assert.notEqual(plan.guest, current);
        assert.ok(plan.guest !== lastGuest || PERSONA_IDS.filter(id => id !== current).length < 2, `${current} ${lastGuest} ${roll}`);
      }
    }
  }
  assert.equal(planHandoff({ ...base, result: gap, personas: ['oscar'] }).handoff, false, 'nobody to ask');
});

test('never in an error explanation, an empty or failed reply, with the switch off, or twice for one question', () => {
  assert.equal(planHandoff({ ...base, result: gap, error: true }).handoff, false);
  assert.equal(planHandoff({ ...base, result: { kind: 'error' } }).handoff, false);
  assert.equal(planHandoff({ ...base, result: { kind: 'empty' } }).handoff, false);
  assert.equal(planHandoff({ ...base, result: { kind: 'failed' } }).handoff, false);
  assert.equal(planHandoff({ ...base, result: null }).handoff, false);
  assert.equal(planHandoff({ ...base, result: gap, enabled: false }).handoff, false);
  assert.equal(planHandoff({ ...base, result: gap, alreadyAsked: true }).handoff, false, 'the colleague does not pass it on again');
});

test('a low-confidence answer always asks, and takes a real second look (the same question behaves the same way each time)', () => {
  for (const roll of [0, 0.5, 0.999]) assert.equal(planHandoff({ ...base, result: sure('low'), random: fixed(roll, 0) }).handoff, true);
  assert.equal(planHandoff({ ...base, result: sure('low'), random: fixed(0, 0) }).second, true);
});

test('asking what is meant, or sending a question to the Chat panel, is never handed over', () => {
  for (const kind of ['clarify', 'route']) assert.equal(planHandoff({ ...base, result: { kind, confidence: 'medium' } }).handoff, false);
});

test('a sure answer is only sometimes handed over for company, and then only presented', () => {
  for (const confidence of ['medium', 'high']) {
    const yes = planHandoff({ ...base, result: sure(confidence), random: fixed(CHANCE[confidence] - 0.001, 0) });
    assert.equal(yes.handoff, true, confidence);
    assert.equal(yes.second, false, 'no second lookup: the answer is already good');
    assert.equal(yes.why, 'friendly');
    assert.equal(planHandoff({ ...base, result: sure(confidence), random: fixed(CHANCE[confidence] + 0.001, 0) }).handoff, false, confidence);
  }
  assert.ok(CHANCE.high < CHANCE.medium && CHANCE.medium < CHANCE.low, 'the surer the helper, the rarer the handoff');
});

test('friendly handoffs wait: not again until a few answers have passed, but an unsure one is not held back', () => {
  for (let since = 0; since < COOLDOWN; since += 1) assert.equal(planHandoff({ ...base, result: sure('high'), sinceLast: since, random: () => 0 }).handoff, false, `after ${since}`);
  assert.equal(planHandoff({ ...base, result: sure('high'), sinceLast: COOLDOWN, random: () => 0 }).handoff, true);
  assert.equal(planHandoff({ ...base, result: gap, sinceLast: 0, random: () => 0.9 }).handoff, true, 'an unsure helper asks right away');
});

test('over many sure answers a friendly handoff is rare', () => {
  let seed = 7, handed = 0;
  const random = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
  for (let n = 0; n < 4000; n += 1) if (planHandoff({ ...base, result: sure('high'), random }).handoff) handed += 1;
  assert.ok(handed > 80 && handed < 330, `${handed} of 4000 (about ${CHANCE.high * 100} percent)`);
});

test('the line names the colleague, differs by reason, and has three wordings each', () => {
  for (const why of ['unsure', 'friendly']) {
    const lines = [0, 0.4, 0.9].map(roll => handoffLine('Oscar', 'Aref', why, () => roll));
    assert.equal(new Set(lines).size, 3, why);
    for (const line of lines) assert.ok(line.includes('Aref'), line);
  }
  assert.notEqual(handoffLine('O', 'Aref', 'unsure', () => 0), handoffLine('O', 'Aref', 'friendly', () => 0));
});

test('an answer that came by handoff says who was asked by whom', () => {
  assert.equal(byline('Aref', 'Hamideh'), 'Aref, asked by Hamideh');
  assert.equal(byline('Aref', ''), '');
  assert.equal(byline('', 'Hamideh'), '');
});

test('the switch is on by default and belongs to this computer', () => {
  assert.equal(defaultValues()['assistant.helpersAsk'], true);
  assert.equal(BY_ID.get('assistant.helpersAsk').scope, 'computer');
});

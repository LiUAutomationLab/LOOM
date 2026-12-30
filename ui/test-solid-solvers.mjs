// Solid stress: the two solvers in the panel's list, and what is said when the peak stress of a fitted run has not settled.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { QUICK_RUN, usesQuick } from './src/optimize/optimizeModel.js';
import { SOLVERS, awayLife, changeText, coarseText, solidCaseFromPicks, timeText, whyNot } from './src/simulation/frameCheckModel.js';

test('Fitted comes first and is what the panel opens on, and the panel sends the choice', () => {
  assert.deepEqual(SOLVERS.map(([value]) => value), ['fitted', 'quick']);
  const panel = readFileSync('src/simulation/FrameCheck.jsx', 'utf8');
  assert.match(panel, /\[solver, setSolver\] = useState\('fitted'\)/);
  assert.equal((panel.match(/setSolver\('quick'\)/g) || []).length, 1);      // only the button Use Quick instead
  assert.match(panel, /onClick=\{toQuick\}/);
  assert.match(panel, /\.\.\.\(special \? \{\} : \{ solver \}\)/);
  assert.match(panel, /summary\.solver_name \|\| 'Quick \(cubes\)'/);      // a run from before the choice was made by the cubes
});

test('a peak that still moves, or sits at a support, is said', () => {
  assert.match(changeText({ peak_change: 0.135 }), /changed by 14 %/);
  assert.match(changeText({ peak_change: 0.01, peak_at_support: true }), /edge of a support/);
});

test('a Quick result says where its peak is rough', () => assert.match(readFileSync('src/simulation/FrameCheck.jsx', 'utf8'), /summary\.caution && /));

test('the case does not depend on the solver', () => {
  assert.deepEqual(Object.keys(solidCaseFromPicks([{ kind: 'support', at: [0, 0, 0] }], false)), ['supports', 'loads', 'gravity']);
});

test('the expected time is said before a run', () => {
  assert.equal(timeText({ least: 0.1, minutes: 0.4 }), 'Takes less than a minute.');
  assert.equal(timeText({ least: 0.9, minutes: 3.5 }), 'Takes about 1 to 4 minutes.');
  assert.equal(timeText({ least: 0.3, minutes: 1 }), 'Takes about a minute.');
});

test('why Fitted cannot run is said whole, and other words are left alone', () => {
  const said = 'It needs about 55,617 elements and 22,000 is the most, because of its many small faces. Fitted cannot solve this part as it is. Use the Quick solver for a first look, or take small details out of the model.';
  assert.equal(whyNot(said), said);
  assert.equal(whyNot('Hold more of the part.'), 'Hold more of the part.');
  const missing = 'The fitted mesh needs Gmsh (pip install gmsh==4.15.2) on this computer. Use the Quick solver, or install it (see the user guide).';
  assert.equal(whyNot(missing), missing);
});

test('an Optimise run that reads Solid stress says it used Quick, in the page and in both reports', () => {
  assert.equal(usesQuick({ objectives: [{ response: 'mass' }], constraints: [{ response: 'chk_structure_solid__max_stress' }] }), true);
  assert.equal(usesQuick({ objectives: [{ response: 'mass' }] }), false);
  assert.match(readFileSync('src/optimize/report.js', 'utf8'), /usesQuick\(study\)/);
  assert.ok(readFileSync('../mtstudio/optimization/report.py', 'utf8').includes(QUICK_RUN));
});

test('the boxes of a row share its width, so none covers the next', () => {
  assert.match(readFileSync('src/simulation/frameCheck.css', 'utf8'), /\.frame-check \.fold-body \.frame-force :is\(input, select\) \{ width: 100%/);
});

test('a peak that cannot be relied on says which kind it is, and a life from it is not used', () => {
  assert.match(changeText({ peak_change: 0.2, peak_kind: 'corner' }), /changed by 20 %.*sharp inside corner/);
  assert.match(changeText({ peak_change: 0.2, peak_kind: 'mesh' }), /too coarse/);
  const life = awayLife({ away: { mpa: 63.2, life_cycles: null, settled: true } });
  assert.match(life, /at 63\.?2? MPa: no limit/);
  assert.match(life, /does not cover the support/);
  assert.match(coarseText({ kind: 'wall', cube: 5.9, wall: 3 }), /about 3 mm thick and the cubes are 5\.9 mm/);
});

// Hands-on pass 2026-12-08, group A: inserting parts into an assembly, the Browser tree and the status bar (HA-01 .. HA-18).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { besideOffset, declaredRoleOf, defaultedPartRow, insertedSelection, openingTab } from './src/assemblyInsert.js';
import { currentAssembly, noComponentsText } from './src/assemblyTree.js';
import { emptySceneStats, sceneIsEmpty } from './src/sceneStats.js';
import { hintFromView } from './src/hints.js';
import { STARTERS } from './src/newFileStarters.js';

const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const assemblyStarter = STARTERS.find(row => row.id === 'assembly').source, partStarter = STARTERS.find(row => row.id === 'part').source;

// Hands-on HA-09 (2026-12-08)
test('the offset of a new part clears both the assembly and the part itself', () => {
  const box = [0, 0, 0, 0.2, 0.2, 0.1];                      // the 200 mm storage box
  const cup = [-0.04, -0.04, 0, 0.04, 0.04, 0.1];            // a cup drawn round its axis, radius 40
  assert.equal(besideOffset(box, cup), '260 mm');            // 200 + 20 gap + 40: the cup's left side lands 20 mm past the box
  assert.equal(besideOffset(box, [0, 0, 0, 0.1, 0.1, 0.1]), '220 mm');     // a part drawn from its corner needs only the gap
  assert.equal(besideOffset(box, null), '220 mm');           // the part's box not known yet: the assembly's extent alone, as before
  assert.equal(besideOffset(null, cup), '');
});

test('the Insert panel asks the server for the part\'s box and corrects only its own guess', () => {
  const form = read('ModuleForm.jsx');
  assert.match(form, /onCommand\?\.\('part\.bounds', \{ class: module\.class \}\)/);
  assert.match(form, /old\.dx === guess && !old\.dy && !old\.dz \? \{ \.\.\.old, dx: better \} : old/);   // a dx typed meanwhile stays
});

// Hands-on HA-04 (2026-12-08)
test('a part\'s input that has a default is not a step of its Insert panel; a feature\'s number still is', () => {
  const part = { component: true }, feature = { component: false };
  assert.equal(defaultedPartRow(part, { name: 'sizeX', type: 'Length', default: '0.2 m' }), true);
  assert.equal(defaultedPartRow(part, { name: 'sizeX', type: 'Length', default: null }), false);    // no default: the user must set it
  assert.equal(defaultedPartRow(part, { name: 'label', type: 'String', default: '' }), false);
  assert.equal(defaultedPartRow(feature, { name: 'distance', type: 'Length', default: '10 mm' }), false);
  assert.match(read('ModuleForm.jsx'), /const steps = rows\.filter\(row => !inGroup\.has\(row\.name\) && isStep\(row\) && !defaultedPartRow\(info, row\) && /);
});

// Hands-on HA-01 (2026-12-08)
test('an assembly opens on the Assemble tab, a part where the ribbon starts', () => {
  const design = ['sketch', 'model', 'assemble', 'insert'];
  assert.equal(declaredRoleOf(assemblyStarter), 'Assembly');
  assert.equal(openingTab(assemblyStarter, design), 'assemble');
  assert.equal(openingTab(partStarter, design), null);
  assert.equal(openingTab(assemblyStarter, ['optimise']), null);          // a workspace without Assemble keeps its own tab
  assert.match(read('Ribbon.jsx'), /if \(roleTab\) setTab\(roleTab\);/);
});

// Hands-on HA-10 (2026-12-08)
test('the part just inserted is selected once its bodies are drawn', () => {
  assert.equal(insertedSelection('cup_1', () => new Set()), null);       // not drawn yet: wait
  assert.deepEqual(insertedSelection('cup_1', names => (names[0] === 'cup_1' ? new Set(['mesh:cup_1']) : new Set())), ['mesh:cup_1']);
  assert.equal(insertedSelection('', () => new Set(['x'])), null);
  assert.match(read('Ribbon.jsx'), /'mt-select-feature', \{ detail: \{ name: result\?\.name \|\| name, part: Boolean\(options\?\.placement\) \} \}/);
  const view = read('ThreeWireframe.jsx');
  assert.match(view, /if \(!workspaceActive \|\| !event\.detail\?\.part \|\| !event\.detail\?\.name\) return; setInsertedPart\(event\.detail\.name\); selectedIdsRef\.current = \[\]; setSelectedObjectIds\(\[\]\);/);
  assert.match(view, /setInsertedPart\(''\); selectedIdsRef\.current = ids; setSelectedObjectIds\(ids\);/);
});

// Hands-on HA-05 (2026-12-08)
test('OK while the preview is being built waits for it, then inserts; it never fails without a word', () => {
  const form = read('ModuleForm.jsx');
  assert.match(form, /state\.flight = flight;/);
  const submit = form.slice(form.indexOf('const submit = async'), form.indexOf("useEffect(() => {   // another part inserted"));
  // the preview in flight is awaited before the token moves on, so it is not dropped as stale while OK runs beside it
  assert.ok(submit.indexOf('await Promise.resolve(state.flight)') > 0 && submit.indexOf('await Promise.resolve(state.flight)') < submit.indexOf('state.token++'), submit);
  assert.match(submit, /setError\(failure\?\.message \|\| 'This could not be applied/);
  assert.match(form, /if \(state\.submitted\) \{ if \(visible\) busyPreview\(false\); return; \}/);   // "Updating the preview..." does not stay on
});

test('a second Insert puts the open part in first instead of taking it back', () => {
  const form = read('ModuleForm.jsx'), ribbon = read('Ribbon.jsx');
  assert.match(form, /window\.addEventListener\('mt-insert-finish', finish\)/);
  assert.match(form, /if \(visible && inserting && info\?\.component && ready && !busy && event\.detail\) event\.detail\.done = submit\(/);
  assert.match(ribbon, /if \(inserting\) window\.dispatchEvent\(new CustomEvent\('mt-insert-finish', \{ detail: finishing \}\)\);/);
  assert.match(ribbon, /finishing\.done\.then\(went => \{ if \(went\) /);   // the next one opens only after the first went in
});

// Hands-on HA-06 (2026-12-08)
test('the Browser shows a part just inserted under Components before the server has read the new text', () => {
  const before = [], after = [{ name: 'storage_box_1', class: 'Table.Parts.Made.StorageBox', part: true, bindings: {} }];
  const oldRecord = { components: [], mates: [], parts_list: [], forSource: 'old text' };
  const tree = currentAssembly(oldRecord, after, 'new text');
  assert.deepEqual(tree.components.map(row => row.module.name), ['storage_box_1']);
  assert.ok(tree.shown.has('storage_box_1'));                         // so it is not listed again under Features
  assert.equal(currentAssembly(oldRecord, before, 'old text').components.length, 0);
  // the server's reading of this very text is shown as it is (it knows parts in context and fasteners the Browser's own reading does not)
  const record = { components: [{ name: 'storage_box_1', class: 'Table.Parts.Made.StorageBox', state: 'fixed', count: 1 }], mates: [], forSource: 'new text' };
  assert.equal(currentAssembly(record, after, 'new text').components[0].state, 'fixed');
  assert.match(read('BrowserTree.jsx'), /const record = found \? \{ \.\.\.found, forSource: source \} : null;[^\n]*if \(live\) setAssemblyRecord\(record\)/);
});

// Hands-on HA-03 (2026-12-08)
test('an assembly of joints between bodies of one file does not say it waits for parts', () => {
  assert.match(noComponentsText({ components: [], mates: [{ module: { name: 'flap' } }] }), /^No inserted parts: the joints here move bodies this file makes/);
  assert.match(noComponentsText({ components: [], mates: [] }), /^No parts yet: \+ beside a part/);
  assert.match(read('BrowserTree.jsx'), /<span>\{noComponentsText\(assembly, loading\)\}<\/span>/);
});

// Hands-on HA-02 (2026-12-08)
test('a model with nothing to draw tells the status bar so, instead of leaving the last model\'s counts', () => {
  assert.equal(sceneIsEmpty({ points: new Map(), segments: [], meshes: [] }), true);
  assert.equal(sceneIsEmpty({ points: new Map(), segments: [], meshes: [{ id: 'a' }] }), false);
  assert.deepEqual(emptySceneStats(false), { bodies: 0, volume: 0, size: null });
  assert.equal(emptySceneStats(true), null);                          // still loading: no counts at all
  assert.match(read('ThreeWireframe.jsx'), /if \(workspaceActive && nothingDrawn\) window\.dispatchEvent\(new CustomEvent\('mt-scene-stats', \{ detail: emptySceneStats\(loadingRecipe\) \}\)\)/);
});

// Hands-on HA-18 (2026-12-08)
test('only the Browser on screen answers a window command with "Open a model first"', () => {
  assert.equal(hintFromView(true, 'noModel'), 'noModel');
  assert.equal(hintFromView(false, 'noModel'), null);                 // a model kept open in another tab says nothing
  const tree = read('BrowserTree.jsx');
  assert.match(tree, /const onScreen = useActive\(\);/);
  const listeners = tree.slice(tree.indexOf("const hint = (kind, detail)"), tree.indexOf("window.addEventListener('mt-module-key', key);"));
  assert.doesNotMatch(listeners, /showHint\('noModel'\)/);
});

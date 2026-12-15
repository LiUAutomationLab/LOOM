import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gitCommands, gitProblems, newProjectUrl, nextTutorial, projectSlug, readProgress, remoteIsOwn, remoteUrl, resetTutorial, saveProgress, shelves, stepIds, suggestTutorial, toggleStep, tutorialEyebrow, tutorialProgress } from './src/learn/learnModel.js';
import { COMMAND_TABS } from './src/commandMap.js';
import { existsSync } from 'node:fs';

// a file a page shows lives with the project it belongs to: the fuselage, the part by hand (manual), or the sketched frames
const checkpointFile = file => ['project', 'manual', 'frames'].map(folder => new URL(`./src/learn/checkpoints/${folder}/${file}.mt`, import.meta.url)).find(url => existsSync(url)) || new URL(`./src/learn/checkpoints/project/${file}.mt`, import.meta.url);

// progress survives a round trip through storage, and bad storage starts fresh
const store = { data: {}, getItem(key) { return this.data[key] ?? null; }, setItem(key, value) { this.data[key] = value; } };
let progress = readProgress(store);
assert.deepEqual(progress.done, {});
progress = toggleStep(toggleStep(progress, 't1', 'project'), 't1', 'file');
assert.deepEqual(progress.done.t1, ['project', 'file']);
assert.deepEqual(toggleStep(progress, 't1', 'project').done.t1, ['file']);
saveProgress(store, progress);
assert.deepEqual(readProgress(store).done.t1, ['project', 'file']);
assert.deepEqual(resetTutorial(progress, 't1').done.t1, []);
assert.deepEqual(readProgress({ getItem() { return '{not json'; } }).done, {});
assert.deepEqual(readProgress({ getItem() { throw new Error('blocked'); } }).git.host, 'github.com');
assert.doesNotThrow(() => saveProgress({ setItem() { throw new Error('full'); } }, progress));

// steps come from the page; nested lists inside a step are not steps
const sample = '<ol class="steps">\n<li id="a"><div><ul>\n  <li id="x">no</li></ul></div></li>\n\n<li id="b-2"><div></div></li>\n</ol>\n<h3>After</h3>';
assert.deepEqual(stepIds(sample), ['a', 'b-2']);
assert.deepEqual(stepIds('<p>no steps</p>'), []);
assert.deepEqual(tutorialProgress({ done: { t: ['a', 'gone'] } }, 't', ['a', 'b-2']), { done: 1, total: 2, complete: false, started: true });

// every real page has steps with unique ids, and every action a page asks for is one the panel knows
const ACTIONS = new Set(['open', 'view', 'checkpoint', 'new-project', 'new-file', 'tutorial', 'git', 'all-modules']), VIEWS = new Set(['three', 'recipe', 'source', 'knowledge', 'split']);
for (const name of ['00-tour', '01-first-project', '02-sections-from-lists', '03-skin-and-solid', '04-own-classes', '05-many-frames', '06-stringers-structure', '07-part-by-hand', '08-frames-by-sketch', 'overview']) {
  const html = readFileSync(new URL(`./src/learn/content/${name}.html`, import.meta.url), 'utf8');
  const ids = stepIds(html);
  if (name !== 'overview') assert.ok(ids.length >= 4, `${name} has steps`);
  assert.equal(new Set(ids).size, ids.length, `${name}: step ids are unique`);
  for (const [, attributes] of html.matchAll(/<button ([^>]*data-act[^>]*)>/g)) {
    const act = /data-act="([^"]+)"/.exec(attributes)[1], view = /data-view="([^"]+)"/.exec(attributes)?.[1];
    assert.ok(ACTIONS.has(act), `${name}: unknown action ${act}`);
    assert.ok(/type="button"/.test(attributes), `${name}: action buttons are type=button`);
    if (view) assert.ok(VIEWS.has(view), `${name}: unknown view ${view}`);
    if (act === 'checkpoint') assert.ok(['t1', 't2', 't3', 't4', 't5', 't6', 't7', 't8'].includes(/data-id="([^"]+)"/.exec(attributes)[1]));
  }
  for (const [, file] of html.matchAll(/<!--file:(\w+)\.mt-->/g)) assert.ok(readFileSync(checkpointFile(file), 'utf8').startsWith(`MT ${file === 'MyFuselageStructureFrames' ? 'MyFuselageStructure' : file} {`), `${name}: ${file}.mt`);   // the first stage of the structure is shown under the class's own name
  assert.ok(!/coming soon|will appear/i.test(html), `${name}: nothing is promised for later`);
  assert.ok(!/MT\sStudio|Holistic view|MT source<\/b>/.test(html), `${name}: no names from the old handouts`);
  // The interface wording the tutorials must not slip back to: All modules is a button beside Search that opens a drawer (it was a ribbon tab),
  // and the Browser starts open with its sections closed, so clicking the word Browser would fold the whole panel away.
  assert.ok(!/All modules<\/b>\s+tab/i.test(html) && !/\ball modules tab\b/i.test(html), `${name}: All modules is not a tab any more`);
  assert.ok(!/(click|open) the <b class="ui">Browser<\/b> at the top left/i.test(html) && !/Click <b class="ui">Browser<\/b>/.test(html), `${name}: the Browser starts open; say which section to open`);
}

// the next tutorial: the one last read while unfinished, else the first unfinished, never one that is not written yet
const list = [{ id: 't0', steps: ['a'] }, { id: 't1', steps: ['a', 'b'] }, { id: 't4', steps: [], soon: true }];
assert.equal(nextTutorial({ done: {}, last: null }, list).id, 't0');
assert.equal(nextTutorial({ done: {}, last: 't1' }, list).id, 't1');
assert.equal(nextTutorial({ done: { t0: ['a'] }, last: 't0' }, list).id, 't1');
assert.equal(nextTutorial({ done: { t0: ['a'], t1: ['a', 'b'] }, last: 't1' }, list), null);

// GitHub page
const form = { user: 'abcde123', project: 'my-MT', host: 'gitlab.example.org' };
assert.deepEqual(gitProblems(form), []);
assert.equal(remoteUrl(form), 'https://gitlab.example.org/abcde123/my-MT.git');
assert.equal(projectSlug('  my first MT '), 'my-first-MT');
assert.equal(newProjectUrl('gitlab.example.org'), 'https://gitlab.example.org/projects/new#blank_project');
assert.equal(newProjectUrl('github.com'), 'https://github.com/new');
assert.ok(gitProblems({ ...form, user: '' }).length);
assert.ok(gitProblems({ ...form, user: 'a b; rm -rf' }).length);
assert.ok(gitProblems({ ...form, project: 'x/../y' }).length);
const commands = gitCommands(form, 'Tutorial "2" done $(whoami) `x`').map(row => row.command);
assert.deepEqual(commands, ['git remote -v', 'git remote set-url origin https://gitlab.example.org/abcde123/my-MT.git', 'git add .', 'git commit -m "Tutorial 2 done (whoami) x"', 'git branch -M main', 'git push -u origin main']);
assert.equal(gitCommands(form, '   ')[3].command, 'git commit -m "My modifications"');
assert.equal(remoteIsOwn('https://gitlab.example.org/abcde123/my-MT.git', form), true);
assert.equal(remoteIsOwn('https://gitlab.example.org/ABCDE123/other', form), true);
assert.equal(remoteIsOwn('https://github.com/LiUAutomationLab/LOOM', form), false);
assert.equal(remoteIsOwn('https://gitlab.example.org/abcde1234/my-MT.git', form), false);
assert.equal(remoteIsOwn('', form), false);
assert.equal(remoteIsOwn('https://github.com/LiUAutomationLab/LOOM', { ...form, user: '' }), false);

// the Learn ribbon offers the panel
const learn = COMMAND_TABS.find(tab => tab.id === 'learn').panels.flatMap(panel => panel.commands).map(command => command.action);
for (const action of ['learn:home', 'learn:t0', 'learn:git']) assert.ok(learn.includes(action), action);

console.log('learn: ok');

// the line above a title names no series: tutorial 12 is a bent bracket, not a fuselage
{
  const list = [{ number: 0, time: '30 min' }, { number: 12, time: '40 min' }, { number: 13, time: '40 min' }];
  assert.equal(tutorialEyebrow(list[1], list), 'Tutorial 12 of 13 · 40 min');
  const panel = readFileSync(new URL('./src/learn/LearnPanel.jsx', import.meta.url), 'utf8');
  assert.ok(!/Fuselage tutorial/.test(panel));
}

// the home in two shelves, and the workshop the open model suggests
{
  const list = [{ id: 't0', shelf: 'course', steps: ['a'] }, { id: 't7', shelf: 'workshop', steps: ['a'] }, { id: 't9', shelf: 'workshop', steps: ['a'] }, { id: 't12', shelf: 'workshop', steps: ['a', 'b'] }];
  assert.deepEqual(shelves(list).map(shelf => [shelf.id, shelf.items.map(item => item.id)]), [['course', ['t0']], ['workshop', ['t7', 't9', 't12']]]);
  const fresh = readProgress({ getItem() { return null; } });
  const sheet = 'MT Bracket {\n  steps {\n    module Geometry.Sketches.Sketch s;\n    module Geometry.SheetMetal.SheetMetalFlange flange;\n  }\n}';
  assert.equal(suggestTutorial(sheet, list, fresh)?.id, 't12');   // sheet metal wins over the sketch in it
  assert.equal(suggestTutorial('    module Geometry.Hardware.HoleWizard holes;', list, fresh)?.id, 't9');
  assert.equal(suggestTutorial('    module Geometry.Solids.Box box;', list, fresh), null);
  assert.equal(suggestTutorial('', list, fresh), null);
  const finished = { ...fresh, done: { t12: ['a', 'b'] } };
  assert.equal(suggestTutorial(sheet, list, finished), null);   // a finished workshop is not offered again
  // every workshop rule names a tutorial that exists and every checkpoint of a workshop suggests that workshop
  const checkpoints = { t7: 'manual/Plate', t8: 'frames/FrameLoft', t9: 'drilling/DrilledPlate', t10: 'piping/PumpAndTank', t11: 'weldments/WeldedPost', t12: 'sheetmetal/BentBracket', t13: 'plastic/MouldedTray' };
  const all = Object.keys(checkpoints).map(id => ({ id, shelf: 'workshop', steps: ['a'] }));
  for (const [id, file] of Object.entries(checkpoints)) assert.equal(suggestTutorial(readFileSync(new URL(`./src/learn/checkpoints/${file}.mt`, import.meta.url), 'utf8'), all, fresh)?.id, id, file);
}

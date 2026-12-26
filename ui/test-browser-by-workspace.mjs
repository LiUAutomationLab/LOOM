// The Browser is open where parts are modelled and checked (Design, Review) and in workspaces with a tab of their own (Robotics: its Robot cell tab; Simulation: Motion; Optimise: Study),
// and folded to its title elsewhere; each workspace keeps the user's choice. Run: node test-browser-by-workspace.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BROWSER_OPEN_IN, WORKSPACE_TABS, browserOpenKey, browserFolded } from './src/browserOpen.js';

const source = readFileSync('src/BrowserTree.jsx', 'utf8');
const store = entries => ({ getItem: key => (key in entries ? entries[key] : null) });

test('open in Design, Review and the workspaces with a tab, folded elsewhere, until the user chooses', () => {
  assert.deepEqual([...BROWSER_OPEN_IN], ['design', 'analysis', 'review']);
  assert.deepEqual([...WORKSPACE_TABS], ['robotics', 'simulation', 'optimise']);
  for (const space of ['design', 'analysis', 'review', 'robotics', 'simulation', 'optimise']) assert.equal(browserFolded(space, store({})), false, space);
  for (const space of ['production', 'documents', 'agentic', 'learn']) assert.equal(browserFolded(space, store({})), true, space);
});

test("each workspace keeps the user's own choice", () => {
  assert.equal(browserOpenKey('design'), 'mt-browser-open', 'Design and Review keep the key layouts.js saves');
  assert.equal(browserOpenKey('robotics'), 'mt-browser-open:robotics');
  assert.equal(browserFolded('robotics', store({ 'mt-browser-open:robotics': '0' })), true);
  assert.equal(browserFolded('design', store({ 'mt-browser-open': '0' })), true);
  assert.equal(browserFolded('production', store({ 'mt-browser-open': '1' })), true, "Design's choice is not Production's");
  assert.equal(browserFolded('optimise', store({ 'mt-browser-open': '0' })), false, "nor Optimise's");
});

test('the Browser follows a change of workspace', () => {
  assert.match(source, /addEventListener\('mt-workspace-change', follow\)/);
  assert.match(source, /localStorage\.setItem\(browserOpenKey\(space\)/);
});

test("a workspace's tab is drawn by the Browser itself: its tabs, sections, colours, eyes, menus and search", () => {
  assert.match(source, /className="browser-tabs" role="tablist"/);
  assert.match(source, /\{!collapsed && showWorkspace && workspaceBody\(\)\}/);
  assert.match(source, /\{!collapsed && !showWorkspace && <div className="browser-body">/);
  assert.match(source, /tone=\{colours\.sections && section\.tone \? KIND_COLOURS\[section\.tone\]/);
  assert.match(source, /setRowMenu\(\{ x: event\.clientX, y: event\.clientY, items: row\.menu \}\)/);
  assert.match(source, /if \(typeof item\.run === 'function'\) \{ item\.run\(\); return; \}/);
  assert.match(source, /row\.eye\.toggle\(\)/);
  assert.match(source, /`\$\{row\.label\} \$\{row\.detail \|\| ''\}`\.toLowerCase\(\)\.includes\(needle\)/);
  assert.match(source, /root\.style\.setProperty\('--browser-right'/);
});

test("the model's tab is on the left, named after what is open, and the workspace's own on the right, in every workspace", () => {
  assert.match(source, /const wsViews = \['parts', 'workspace'\];/);
  assert.match(source, /isAssembly \? t\('Assembly'\) : t\('Part'\)\}<\/>\}<\/button>/);
  for (const file of ['src/BrowserTree.jsx', 'src/checks/ChecksTab.jsx', 'src/robotics/RoboticsPanel.jsx', 'src/tryit/TryItPanel.jsx']) assert.doesNotMatch(readFileSync(file, 'utf8'), /modelFirst/, `${file}: no workspace orders its tabs by itself`);
});

test('Optimise is the 3D view with the study in the Browser and the results in a strip under it', () => {
  const page = readFileSync('src/optimize/OptimizeWorkspace.jsx', 'utf8'), space = readFileSync('src/LibraryWorkspace.jsx', 'utf8');
  assert.match(page, /if \(!active\) return undefined; publishWorkspaceTab\('optimise', \{ label: t\('Study'\)/, 'only the model on screen publishes the tab');
  assert.match(page, /\{host && createPortal\(<Setup /);
  assert.match(space, /home="optimise" \/>\}\{renderMode\('three', detached, true, optimisePage\)\}/);
  assert.match(source, /if \(home\) return home;/, 'the Browser made for Optimise does not read the workspace chosen before it');
});

test('Robotics publishes its Robot cell tab and its card stands beside the Browser', () => {
  const panel = readFileSync('src/robotics/RoboticsPanel.jsx', 'utf8'), app = readFileSync('src/App.jsx', 'utf8');
  assert.match(panel, /publishWorkspaceTab\('robotics', cellTab\(/);
  assert.match(panel, /useEffect\(\(\) => \(\) => publishWorkspaceTab\('robotics', null\), \[\]\)/);
  for (const key of ['cell', 'scene', 'targets', 'programs', 'sensors']) assert.match(panel, new RegExp(`key: '${key}'`), key);
  for (const part of ['joints', 'poses', 'arm:']) assert.ok(panel.includes('key: `${id}/' + part), `${part} is inside its robot`);
  assert.match(source, /section\.sections\.map\(drawSection\)/, 'the Browser draws a section inside a section');
  assert.match(panel, /if \(!page\) return null;/);
  assert.match(app, /onClose=\{\(\) => setRobotics\(old => old && \{ \.\.\.old, page: null \}\)\}/, 'closing the page keeps the tab');
  assert.match(readFileSync('src/robotics/robotics.css', 'utf8'), /left: max\(16px, calc\(var\(--browser-right, 0px\) \+ 8px\)\)/);
  assert.doesNotMatch(app + panel, /WorkspaceTree/);
});

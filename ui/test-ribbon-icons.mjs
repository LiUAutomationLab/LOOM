import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { buildRibbon } from './src/commandMap.js';
import { hasOwnIcon, iconFor, knownModuleIcons } from './src/moduleIcons.js';

// Every library module, as the catalog would list it.
const LIBRARY = 'model_library/Standard Library/Geometry';
const root = existsSync(`../${LIBRARY}`) ? `../${LIBRARY}` : null;
const classes = root ? readdirSync(root).filter(dir => /^\d\d/.test(dir) && !dir.includes('Interfaces')).flatMap(dir => readdirSync(`${root}/${dir}`).filter(file => file.endsWith('.mt')).map(file => `Geometry.${dir.replace(/^\d+/, '')}.${file.replace(/\.mt$/, '')}`)) : [];

// The icons Ribbon.jsx can draw: the names in its ICONS table.
const ribbonSource = readFileSync('src/Ribbon.jsx', 'utf8');
const drawable = new Set(/const ICONS = \{([^}]*)\}/s.exec(ribbonSource)[1].split(',').map(name => name.trim()).filter(Boolean));

test('the library listing was found', () => { assert.ok(classes.length > 90, `found ${classes.length} classes`); });

test('every icon a ribbon command names can be drawn', () => {
  const catalog = classes.map(cls => ({ class: cls, name: cls.split('.').pop(), summary: '', inputs: [] }));
  const missing = [];
  for (const tab of buildRibbon(catalog)) for (const panel of tab.panels) for (const command of panel.commands) if (!drawable.has(command.icon)) missing.push(`${tab.id}/${panel.label}/${command.label}: ${command.icon}`);
  assert.deepEqual(missing, []);
});

test('every module has its own icon, and each one can be drawn', () => {
  assert.deepEqual(classes.filter(cls => !hasOwnIcon(cls)), []);
  const undrawable = [...knownModuleIcons()].filter(name => !drawable.has(name));
  assert.deepEqual(undrawable, []);
});

test('a module pinned from a menu looks like the same module on the default ribbon', () => {
  const catalog = classes.map(cls => ({ class: cls, name: cls.split('.').pop(), summary: '', inputs: [] }));
  const different = [];
  for (const tab of buildRibbon(catalog)) for (const panel of tab.panels) for (const command of panel.commands) if (command.class && !Object.keys(command.bindings || {}).length && iconFor(command.class) !== command.icon)   // a preset of a class (Cut = Extrude with operation "cut") keeps its own icon different.push(`${command.label} (${command.class}): ribbon ${command.icon}, menu ${iconFor(command.class)}`);
  assert.deepEqual(different, []);
});

test('an unknown module takes its family icon, and unknown families the plain box', () => {
  assert.equal(iconFor('Geometry.Solids.Brand_New'), 'Box');
  assert.equal(iconFor('Geometry.Curves.Brand_New'), 'Spline');
  assert.equal(iconFor('Other.Thing.X'), 'Box');
  assert.equal(iconFor(undefined), 'Box');
});

test('every icon exists in the icon library that is installed, or is one of our own files', { skip: !existsSync('node_modules/lucide-react') && !existsSync('../../cadagent/ui/node_modules/lucide-react') }, async () => {
  const dir = existsSync('node_modules/lucide-react') ? 'node_modules/lucide-react' : '../../cadagent/ui/node_modules/lucide-react';
  const text = readFileSync(`${dir}/dist/lucide-react.d.ts`, 'utf8');
  const absent = [...drawable].filter(name => !(text.includes(`declare const ${name}:`) || text.includes(` as ${name},`) || existsSync(`src/${name}.jsx`)));   // a renamed icon is still exported under its old name
  assert.deepEqual(absent, []);
});

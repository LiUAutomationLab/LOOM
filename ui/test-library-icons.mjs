import assert from 'node:assert/strict';
import { existsSync, readdirSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { CATEGORY_ICONS, MECHATRONICS_ICONS, folderIconFor, isMain, libraryIconFor } from './src/libraryIcons.js';
import { TABLER_PATHS } from './src/tablerPaths.js';

const std = join(dirname(fileURLToPath(import.meta.url)), '..', 'model_library', 'Standard Library');
const entry = (source_path, extra = {}) => ({ source_path, name: source_path.split('/').at(-1).replace(/\.mt$/, ''), kind: 'Definition', ...extra });

test('every Standard Library top-level folder has its icon', () => {
  const expected = { Simulation: 'chart-line', Collections: 'stack-2', Documents: 'file-text', Engineering: 'ruler-2', Geometry: 'box', Materials: 'flask', Mechatronics: 'cpu', Optimization: 'target-arrow', Production: 'building-factory-2', Robotics: 'robot', Specs: 'ruler-measure', Systems: 'topology-star-3' };
  for (const [folder, icon] of Object.entries(expected)) {
    assert.equal(folderIconFor(`Standard Library/${folder}`), icon, folder);
    assert.equal(libraryIconFor(entry(`Standard Library/${folder}/Thing.mt`)), icon, `${folder} entry`);
    assert.equal(libraryIconFor(entry(`Standard Library/${folder}/Sub/Deeper/Thing.mt`)), icon, `${folder} deep entry inherits`);
    assert.equal(folderIconFor(`Standard Library/${folder}/03Sub/Deeper`), icon, `${folder} subfolder inherits`);
  }
});

test('guard: a real Standard Library folder without a mapping fails here, it does not fall to the default', () => {
  assert.ok(existsSync(std), `no ${std}`);
  const real = readdirSync(std).filter(name => statSync(join(std, name)).isDirectory());
  assert.ok(real.length >= 12, `found ${real.join(', ')}`);
  const missing = real.filter(name => !CATEGORY_ICONS[name]);
  assert.deepEqual(missing, [], `Standard Library folders with no icon in libraryIcons.js: ${missing.join(', ')}`);
  for (const name of Object.keys(CATEGORY_ICONS)) assert.ok(real.includes(name), `${name} is mapped but not a folder`);
});

test('every icon named exists in the Tabler data', () => {
  const names = [...Object.values(CATEGORY_ICONS), ...Object.values(MECHATRONICS_ICONS), 'plug', 'star', 'folder', 'folder-open'];
  for (const name of names) assert.ok(TABLER_PATHS[name]?.length, name);
});

test('Mechatronics subfolders have their own icons, entries inherit them', () => {
  const rows = { Sensors: 'radar-2', Actuators: 'engine', Signals: 'activity', Control: 'adjustments', Wiring: 'plug-connected' };
  const numbers = { Sensors: '02', Actuators: '03', Signals: '04', Control: '05', Wiring: '06' };
  for (const [name, icon] of Object.entries(rows)) {
    assert.equal(folderIconFor(`Standard Library/Mechatronics/${numbers[name]}${name}`), icon);
    assert.equal(folderIconFor(`Standard Library/Mechatronics/${name}`), icon);
    assert.equal(libraryIconFor(entry(`Standard Library/Mechatronics/${numbers[name]}${name}/Thing.mt`)), icon);
  }
  assert.equal(folderIconFor('Standard Library/Mechatronics'), 'cpu');
  assert.equal(folderIconFor('Standard Library/Mechatronics/07Unknown'), 'cpu');
  assert.equal(folderIconFor('Standard Library/Robotics/02Sensors'), 'robot', 'only Mechatronics has a second level');
});

test('an Interface is a plug, by kind, name or folder, in Geometry too', () => {
  assert.equal(libraryIconFor(entry('Standard Library/Geometry/01Interfaces/Plane.mt')), 'plug');
  assert.equal(libraryIconFor(entry('Standard Library/Mechatronics/01Interfaces/Pin.mt')), 'plug');
  assert.equal(libraryIconFor(entry('Standard Library/Documents/01Interfaces/DocumentInterface.mt')), 'plug');
  assert.equal(libraryIconFor(entry('Standard Library/Systems/PortInterface.mt')), 'plug');
  assert.equal(libraryIconFor(entry('Standard Library/Systems/Port.mt', { kind: 'Interface' })), 'plug');
});

test('a Document, Collection or Spec by kind overrides the folder', () => {
  assert.equal(libraryIconFor(entry('Standard Library/Engineering/Note.mt', { kind: 'Document' })), 'file-text');
  assert.equal(libraryIconFor(entry('Standard Library/Engineering/Bag.mt', { kind: 'Collection' })), 'stack-2');
  assert.equal(libraryIconFor(entry('Standard Library/Engineering/Rule.mt', { kind: 'Spec' })), 'ruler-measure');
});

test('Geometry stays the plain box', () => {
  assert.equal(folderIconFor('Standard Library/Geometry'), 'box');
  assert.equal(folderIconFor('Standard Library/Geometry/02Points'), 'box');
  for (const folder of ['02Points', '04Curves', '06Solids', '07Operations', '18Cables']) assert.equal(libraryIconFor(entry(`Standard Library/Geometry/${folder}/PointXYZ.mt`)), 'box');
  assert.equal(libraryIconFor(entry('Standard Library/Geometry/06Solids/Cylinder.mt', { kind: 'Method' })), 'box');
});

test('User Library: the main model is a star, other files the box, folders folders', () => {
  assert.equal(libraryIconFor(entry('User Library/Bicycle/Bicycle.mt')), 'star');
  assert.equal(libraryIconFor(entry('User Library/Bicycle/Wheel.mt')), 'box');
  assert.equal(libraryIconFor(entry('User Library/Bicycle/parts/Bicycle.mt')), 'box');
  assert.equal(libraryIconFor(entry('User Library/Bicycle/01Interfaces/Hub.mt')), 'plug');
  assert.equal(folderIconFor('User Library/Bicycle'), 'folder');
  assert.equal(folderIconFor('User Library/Bicycle', true), 'folder-open');
  assert.equal(folderIconFor('User Library/Bicycle/parts'), 'folder');
});

test('palette group paths and unknown input are handled', () => {
  assert.equal(folderIconFor('Standard Library / Geometry / 07Operations'), 'box');
  assert.equal(folderIconFor('Standard Library / Simulation'), 'chart-line');
  assert.equal(libraryIconFor(null), 'box');
  assert.equal(libraryIconFor({}), 'box');
  assert.equal(folderIconFor(''), 'folder');
});

test('the main model is the one the server names; an assembly has its own icon', () => {
  const mains = { Chair: 'User Library/Chair/With.mt' };
  assert.equal(isMain(entry('User Library/Chair/With.mt'), mains), true);
  assert.equal(isMain(entry('User Library/Chair/Chair.mt'), mains), false, 'another one is chosen');
  assert.equal(isMain(entry('User Library/Pen/Pen.mt'), mains), true, 'a project just made');
  assert.equal(isMain(entry('Standard Library/Chair/With.mt'), mains), false);
  assert.equal(libraryIconFor(entry('User Library/Chair/With.mt', { main: true, assembly: true })), 'star');
  assert.equal(libraryIconFor(entry('User Library/Chair/Chair.mt', { main: false, assembly: true })), 'stack-2');
  assert.equal(libraryIconFor(entry('User Library/Chair/Parts/Leg.mt', { main: false, assembly: false })), 'box');
});

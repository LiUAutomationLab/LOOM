import assert from 'node:assert/strict';
import { CATALOGUE_CLASS, groupTools, toolBindings } from './src/formingTools.js';

const tools = [
  { name: 'Dimple 8', category: 'Embosses', sizes: 'dome 8, 2 high' },
  { name: 'Counter-sink emboss M4', category: 'Embosses', sizes: 'dish 10.5, opening 4.5, 3 deep' },
  { name: 'Extruded hole M4', category: 'Extruded flanges', sizes: 'hole 3.3, collar 3 high' },
  { name: 'Louvre 24 x 8', category: 'Louvres', sizes: '24 x 8, open 30 deg' },
  { name: 'Vent 50 x 12', category: 'My tools', sizes: '50 x 12, open 25 deg' },
];

// no filter: every tool, grouped in the catalogue's order
assert.deepEqual(groupTools(tools, '').map(group => [group.category, group.tools.length]), [['Embosses', 2], ['Extruded flanges', 1], ['Louvres', 1], ['My tools', 1]]);
// a filter matches the name in any case, and every word must match
assert.deepEqual(groupTools(tools, 'M4').flatMap(group => group.tools.map(tool => tool.name)), ['Counter-sink emboss M4', 'Extruded hole M4']);
assert.deepEqual(groupTools(tools, 'm4 collar').flatMap(group => group.tools.map(tool => tool.name)), ['Extruded hole M4']);
// the kind and the sizes match too
assert.deepEqual(groupTools(tools, 'louvres').map(group => group.category), ['Louvres']);
assert.deepEqual(groupTools(tools, '30 deg').flatMap(group => group.tools.map(tool => tool.name)), ['Louvre 24 x 8']);
assert.deepEqual(groupTools(tools, 'nothing like it'), []);
assert.deepEqual(groupTools(undefined, 'x'), []);

// the feature panel gets the name as an MT string, quotes inside escaped
assert.equal(CATALOGUE_CLASS, 'Geometry.SheetMetal.FormingToolCatalogue');
assert.deepEqual(toolBindings('Extruded hole M4'), { tool: '"Extruded hole M4"' });
assert.deepEqual(toolBindings('My "big" vent'), { tool: '"My \\"big\\" vent"' });

console.log('forming tools drawer: ok');

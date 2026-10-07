import assert from 'node:assert/strict';
import { libraryBranch } from './src/libraryTree.js';

const entry = (path, usage = 'Template', kind = 'Descriptor') => ({ source_path: path,
  namespace: path.split('/').slice(0, -1).map(part => part.replace(/^\d+/, '')).join('.'), kind, geometry_descriptor: { usage } });
const component = entry('Sandbox/house/Components/RibFrame.mt', 'Instance');
const group = entry('Sandbox/house/Components/RailGroup.mt');
assert.deepEqual(libraryBranch(component), ['User classes', 'house', 'Components']);
assert.deepEqual(libraryBranch(group), ['User classes', 'house', 'Components']);
assert.deepEqual(libraryBranch(entry('03Geometry/09Examples/01PointAndLine/PointLineExample.mt', 'Instance', 'Example')), ['User classes', 'Geometry', 'PointAndLine']);
assert.deepEqual(libraryBranch(entry('03Geometry/09Examples/01PointAndLine/LocalGroup.mt')), ['User classes', 'Geometry', 'PointAndLine']);
assert.deepEqual(libraryBranch(entry('03Geometry/02Points/PointXYZ.mt')), ['MT classes', 'Geometry', 'Points']);
assert.deepEqual(libraryBranch(entry('03Geometry/02Points/PointGroup.mt')), ['MT classes', 'Geometry', 'Points']);
const customExample = entry('Custom/Example.mt', 'Instance');
assert.deepEqual(libraryBranch(entry('Custom/Group.mt'), [customExample]), ['User classes', 'Custom']);
console.log('Library routing: seven checks passed');

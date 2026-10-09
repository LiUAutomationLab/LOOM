import assert from 'node:assert/strict';
import { libraryBranch } from './src/libraryTree.js';

const entry = path => ({ source_path: path });
const component = entry('User Library/house/Components/RibFrame.mt');
const group = entry('User Library/house/Components/RailGroup.mt');
assert.deepEqual(libraryBranch(component), ['User Library', 'house', 'Components']);
assert.deepEqual(libraryBranch(group), ['User Library', 'house', 'Components']);
assert.deepEqual(libraryBranch(entry('Standard Library/Geometry/09Examples/01PointAndLine/PointLineExample.mt')), ['Standard Library', 'Geometry', 'Examples', 'PointAndLine']);
assert.deepEqual(libraryBranch(entry('Standard Library/Geometry/09Examples/01PointAndLine/LocalGroup.mt')), ['Standard Library', 'Geometry', 'Examples', 'PointAndLine']);
assert.deepEqual(libraryBranch(entry('Standard Library/Geometry/02Points/PointXYZ.mt')), ['Standard Library', 'Geometry', 'Points']);
assert.deepEqual(libraryBranch(entry('Standard Library/Geometry/02Points/PointGroup.mt')), ['Standard Library', 'Geometry', 'Points']);
assert.deepEqual(libraryBranch(entry('User Library/FlightDemo/Skeleton.mt')), ['User Library', 'FlightDemo']);
console.log('Library routing: seven checks passed');

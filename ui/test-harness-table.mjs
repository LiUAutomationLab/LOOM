// The harness as tables (gap audit 2026-12-13, TR-126 and TR-127): what is read from the MT lists is written back the same, and a mistake is named.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { connectorsOf, connectorsText, isPlainList, nodeChoices, nodesRead, problemsOf, segmentRows, segmentsText, wiresOf, wiresText, withRead } from './src/harnessTable.js';

const WIRES = '["CAN_H|ECU|S|signal 4x0.25||3|1|CAN high", "M+|ECU|B|power 3G1.5"]';

test('the lists go to rows and back unchanged', () => {
  assert.equal(wiresText(wiresOf(WIRES)), WIRES);
  assert.deepEqual(wiresOf(WIRES)[0], { label: 'CAN_H', from: 'ECU', to: 'S', type: 'signal 4x0.25', colour: '', fromPin: '3', toPin: '1', signal: 'CAN high' });
  assert.equal(segmentsText(segmentRows('["ECU>A", "A>S"]')), '["ECU>A", "A>S"]');
  assert.equal(connectorsText(connectorsOf('["ECU|AMP 8-pin|8|1-967616-1"]')), '["ECU|AMP 8-pin|8|1-967616-1"]');
  assert.equal(wiresText([{ label: 'a|b', from: 'x"', to: 'y', type: 't' }]), '["a b|x|y|t"]');
  assert.ok(isPlainList(WIRES) && isPlainList('') && !isPlainList('wireList') && !isPlainList('[a, "b"]'));
});

test('the nodes are the named points and the ports of the parts, with their pins', () => {
  const ports = [{ objectId: 1, name: 'ECU', kind: 'connector', pins: ['1', '2'] }, { objectId: 2, name: 'CLIP', kind: 'cable' }, { objectId: 2, name: 'in', kind: 'pipe' }];
  const values = { nodes: '[a.point]', nodeNames: '["J"]', parts: '[ecu.solid, clip1.solid]', partNames: '["", "C2"]', connectors: '["J|Plug|3"]' };
  assert.deepEqual(nodeChoices(values, ports, id => ({ 1: 'ecu', 2: 'clip1' })[id]), [{ name: 'J', pins: ['1', '2', '3'] }, { name: 'ECU', pins: ['1', '2'] }, { name: 'C2', pins: null }]);
});

test('mistakes are named once each', () => {
  const nodes = [{ name: 'A', pins: ['1'] }, { name: 'B', pins: null }];
  const wires = [{ label: 'w', from: 'A', to: 'B', type: 't', fromPin: '1' }, { label: 'w', from: 'A', to: 'C', type: 'x', fromPin: '1' }, { label: 'v', from: 'A', to: 'B', type: 't', fromPin: '9' }];
  assert.deepEqual(problemsOf({ wires, segments: [{ from: 'A', to: 'A' }], connectors: [{ node: 'B', pins: '0' }] }, nodes, ['t']), ['Two wires are called w.', 'w: there is no node C.',
    'w needs a type from the list.', 'A pin 1 has two wires: w and w.', 'v: A has no pin 9.', 'A segment needs two different nodes.', 'Connector B needs a node and a number of pins.']);
  assert.deepEqual(problemsOf({ wires: wiresOf(WIRES), segments: [], connectors: [] }, [], []), []);
});

test('a file adds to the tables, takes the place of a wire with the same name, and brings its points', () => {
  const tables = { wires: wiresOf(WIRES), segments: segmentRows('["ECU>A"]'), connectors: [] };
  const read = { wires: ['M+|ECU|B|FLRY-B 1.5', 'N|A|B|FLRY-B 0.5'], segments: ['A>ECU', 'A>B'], connectors: ['ECU|Plug|4'], nodes: [{ name: 'A', at: [0, 0, 0] }, { name: 'B', at: [10, 0.5, 0] }, { name: 'C', at: null }] };
  const made = withRead(tables, read);
  assert.deepEqual(made.wires.map(row => `${row.label} ${row.type}`), ['CAN_H signal 4x0.25', 'M+ FLRY-B 1.5', 'N FLRY-B 0.5']);
  assert.equal(made.segments.length, 2);
  assert.deepEqual(nodesRead({ nodes: '[a.point]', nodeNames: '["A"]' }, read, [{ name: 'A' }]), { nodes: '[a.point, Pick(10 mm, 0.5 mm, 0 mm)]', nodeNames: '["A", "B"]' });
});

test('the Harness panel opens the table on its three lists', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /\['wires', 'segments', 'connectors'\]\.includes\(row\.name\) && <HarnessTableButton/);
});

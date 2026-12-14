import assert from 'node:assert/strict';
import test from 'node:test';
import { cellStructure } from './src/documents/tableStructure.js';

// A cut-down graph as the server derives it: one cell at two members, in a group, with a footnote, a legend, a condition and a citing parameter.
const graph = {
  nodes: [
    { id: 'table:T-1', kind: 'Table', label: 'Touch' },
    { id: 'axis:Contact', kind: 'Header', label: 'Contact', role: 'axis' },
    { id: 'member:Contact/Internal', kind: 'Header', label: 'Internal', role: 'member', axis: 'Contact' },
    { id: 'axis:Type', kind: 'Header', label: 'Type', role: 'axis' },
    { id: 'member:Type/Isolated', kind: 'Header', label: 'Isolated', role: 'member', axis: 'Type' },
    { id: 'value:Max', kind: 'Header', label: 'Max', role: 'value', unit: 'mA' },
    { id: 'unit:mA', kind: 'Unit', label: 'mA' },
    { id: 'cell:2:2', kind: 'Cell', label: '0.01 mA', row: 2, column: 3, reads: 'quantity', line: 11, review: 'extracted' },
    { id: 'value:2:3', kind: 'Value', label: '0.01 mA', value: 0.01, unit: 'mA' },
    { id: 'footnote:a', kind: 'Footnote', label: 'Tested cold', marker: 'a' },
    { id: 'legend:-', kind: 'Legend', label: '"-" = none', symbol: '-', meaning: 'none' },
    { id: 'condition:wet', kind: 'Condition', label: 'when the joint is wet' },
    { id: 'group:11', kind: 'Group', label: 'line 11: 2 cells', cells: 2, line: 11 },
    { id: 'param:Plate.limit', kind: 'Parameter', label: 'Plate.limit', by: 'DOC-2@A#V-1' },
    { id: 'review:extracted', kind: 'ReviewDecision', label: 'review extracted', state: 'extracted' },
  ],
  edges: [
    { id: 'e0', source: 'cell:2:2', target: 'member:Contact/Internal', type: 'AT_MEMBER', axis: 'Contact' },
    { id: 'e1', source: 'cell:2:2', target: 'member:Type/Isolated', type: 'AT_MEMBER', axis: 'Type' },
    { id: 'e2', source: 'cell:2:2', target: 'value:Max', type: 'HAS_COLUMN_HEADER' },
    { id: 'e3', source: 'value:Max', target: 'unit:mA', type: 'HAS_UNIT' },
    { id: 'e4', source: 'cell:2:2', target: 'value:2:3', type: 'HAS_VALUE' },
    { id: 'e5', source: 'value:2:3', target: 'unit:mA', type: 'HAS_UNIT' },
    { id: 'e6', source: 'cell:2:2', target: 'footnote:a', type: 'HAS_FOOTNOTE' },
    { id: 'e7', source: 'legend:-', target: 'cell:2:2', type: 'GOVERNS' },
    { id: 'e8', source: 'condition:wet', target: 'cell:2:2', type: 'APPLIES_TO' },
    { id: 'e9', source: 'group:11', target: 'cell:2:2', type: 'CONTAINS' },
    { id: 'e10', source: 'param:Plate.limit', target: 'cell:2:2', type: 'SOURCED_FROM' },
    { id: 'e11', source: 'cell:2:2', target: 'review:extracted', type: 'REVIEWED_BY' },
  ],
};

test('a cell is described by its neighbours: the members it sits at, its column and unit, what it reads as', () => {
  const s = cellStructure(graph, 2, 3);
  assert.deepEqual(s.at, [{ axis: 'Contact', member: 'Internal' }, { axis: 'Type', member: 'Isolated' }]);
  assert.deepEqual(s.column, { name: 'Max', unit: 'mA' });
  assert.deepEqual(s.typed, { kind: 'Value', label: '0.01 mA', unit: 'mA' });
  assert.equal(s.reads, 'quantity');
});

test('footnotes, what a symbol means, conditions, the group, the source line, the review and who cites it', () => {
  const s = cellStructure(graph, 2, 3);
  assert.deepEqual(s.footnotes, [{ marker: 'a', text: 'Tested cold' }]);
  assert.deepEqual(s.means, [{ symbol: '-', meaning: 'none' }]);
  assert.deepEqual(s.conditions, ['when the joint is wet']);
  assert.deepEqual(s.group, { label: 'line 11: 2 cells', cells: 2, line: 11 });
  assert.equal(s.line, 11);
  assert.equal(s.review, 'extracted');
  assert.deepEqual(s.citedBy, [{ parameter: 'Plate.limit', by: 'DOC-2@A#V-1' }]);
});

test('a cell that is not in the graph has no structure', () => {
  assert.equal(cellStructure(graph, 9, 9), null);
  assert.equal(cellStructure(null, 0, 0), null);
});

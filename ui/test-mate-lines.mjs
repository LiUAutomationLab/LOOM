import assert from 'node:assert/strict';
import test from 'node:test';
import { StringStream } from '@codemirror/language';
import { mtStream } from './src/mtLanguage.js';
import { MATE_WORDS } from './src/mtLexicon.js';
import { mateCompletions, mateLines } from './src/mtMateLines.js';
import { declarationAt, indexSource, localDiagnostics, occurrencesOf, usesOfDeclarationAt } from './src/mtSymbols.js';
import { semanticRanges } from './src/mtSemantics.js';
import { sectionMenu } from './src/browserRowMenus.js';
import { partFreedom } from './src/mateFreedom.js';

const FILE = `MT Door {
  steps {
    module Doors.Frame frame;
    module Doors.Door door;
    module Doors.Pin top;
    hinge door.pin in frame.barrel turn inputs.open from 0 deg to 110 deg;
    mate door.bottom on frame.sill.top by 2 mm;   // the gap
    mate top.body.bottom on frame.sill.top near (10 mm, 5 mm, 0 mm) flipped as seat;
    mate top.left at 30 deg to frame.left;
    slide top.back on frame.edge along frame.rail.edge(top, front) by 5 mm;
    module Geometry.Joints.Constrain mate;
    mate.solid = top.solid;
    let x = seat.solid;
  }
}`;
const tokens = line => {
  const state = mtStream.startState(), stream = new StringStream(line, 2, 2), out = [];
  while (!stream.eol()) { const style = mtStream.token(stream, state), text = stream.current(); if (text.trim()) out.push([text, style]); stream.start = stream.pos; }
  return out;
};

test('a mate line is a step of the file: its name, its class and the two parts', () => {
  const index = indexSource(FILE), lines = index.mateLines;
  assert.deepEqual(lines.map(line => line.name), ['door_hinge', 'door_mate', 'seat', 'top_mate', 'top_slide']);
  assert.deepEqual(lines.map(line => line.parts.map(part => part.name).join('>')), ['door>frame', 'door>frame', 'top>frame', 'top>frame', 'top>frame']);
  assert.equal(index.instances.get('door_hinge').className, 'Geometry.Joints.RevoluteJoint');
  assert.equal(index.instances.get('mate').className, 'Geometry.Joints.Constrain');      // a module may still be called mate
  assert.equal(lines.length, 5);
  for (const line of lines) assert.equal(FILE[line.end], ';');
});

test('a second line of one part takes the next number, and a name in use is stepped over', () => {
  assert.deepEqual(mateLines('mate a.top on b.top;\nmate a.left on b.left;\nmate c.top on b.top;', new Set(['c_mate'])).map(line => line.name), ['a_mate', 'a_mate2', 'c_mate2']);
  assert.deepEqual(mateLines('mate.solid = x;\nfix = 3;\nslide'), []);
});

test('words of the line are not uses of a module with that name', () => {
  const index = indexSource(FILE), edge = FILE.indexOf('edge(top') + 5;
  assert.equal(declarationAt(index, edge), null);
  const uses = usesOfDeclarationAt(index, FILE.indexOf('Pin top') + 4).map(([from]) => from);
  assert.ok(!uses.includes(edge));
  assert.equal(uses.length, 5);      // the module line, three mate lines and mate.solid = top.solid
  assert.ok(!usesOfDeclarationAt(index, FILE.indexOf('Constrain mate') + 10).some(([from]) => FILE.slice(from).startsWith('mate top')));
  assert.ok(!semanticRanges(index.masked, index).some(([from]) => from === edge));
  assert.equal(usesOfDeclarationAt(index, FILE.indexOf('as seat') + 3).length, 2);
  assert.ok(occurrencesOf(index.masked, 'seat').length === 2);
});

test('the editor warns about a part that is not there and asks a mate line for no inputs', () => {
  const classes = new Map([['Geometry.Joints.Constrain', { class: 'Geometry.Joints.Constrain', name: 'Constrain', inputs: [{ name: 'solid', type: 'Solid', required: true }], outputs: [] }]]);
  const text = 'steps {\n  module Geometry.Joints.Constrain frame;\n  mate dor.top on frame.top;\n}', found = localDiagnostics(text, indexSource(text), classes).map(row => row.message);
  assert.ok(found.includes('There is no part called dor in this file'));
  assert.equal(found.filter(message => message.startsWith('Required')).length, 1);      // the module's, not the line's
});

test('the words are coloured in the line only', () => {
  const list = tokens('hinge door.pin in frame.barrel turn 30 deg; mate.solid = turn;');
  for (const word of ['hinge', 'in', 'turn']) assert.equal(list.find(([text]) => text === word)[1], 'keyword', word);
  assert.equal(list.findLast(([text]) => text === 'turn')[1], 'variableName');
  assert.equal(list.find(([text]) => text === 'mate')[1], 'variableName');
  assert.equal(list.find(([text]) => text === 'pin')[1], 'propertyName');
  assert.equal(tokens('mate a.top on b.on;').at(-2)[1], 'propertyName');
});

test('the editor offers the next word of the line', () => {
  const labels = before => mateCompletions(before, ['door', 'frame'])?.options.map(item => item.label);
  assert.deepEqual(labels('  hinge '), ['door', 'frame']);
  assert.ok(labels('  hinge door.').includes('round'));
  assert.equal(labels('  hinge door.pin ')[0], 'in');
  assert.deepEqual(labels('  hinge door.pin in fr'), ['door', 'frame']);
  assert.deepEqual(labels('  hinge door.pin in frame.barrel ').slice(0, 3), ['turn', 'from', 'to']);
  assert.ok(!labels('  fix a.top on b.top turn 3 deg ').includes('turn'));
  assert.equal(labels('  x.y = '), undefined);
  assert.deepEqual(MATE_WORDS, ['fix', 'hinge', 'slide', 'mate', 'weld']);
});

test('several mate lines on one part are not said to leave more than they do', () => {
  const line = (name, cls, bindings = {}) => ({ name, class: `Geometry.Joints.${cls}`, mate_line: 'x', bindings: { solid: 'door.solid', ...bindings } });
  assert.equal(partFreedom([line('door_hinge', 'RevoluteJoint')]).dof, 1);
  assert.equal(partFreedom([line('door_hinge', 'RevoluteJoint'), line('door_mate', 'Constrain', { kind: '"coincident"' })]).dof, null);
  assert.equal(partFreedom([line('door_fix', 'RigidJoint'), line('door_mate', 'Constrain', { kind: '"coincident"' })]).dof, 0);
});

test('the Mates heading offers to write the mates as lines, until all of them are', () => {
  const item = mates => sectionMenu('mates', { hasModel: true, mates }).find(row => row.id === 'mate-lines');
  assert.equal(item([{ name: 'a', mate_line: 'hinge a.b in c.d;' }, { name: 'b' }]).disabled, false);
  assert.equal(item([{ name: 'a', mate_line: 'hinge a.b in c.d;' }]).disabled, true);
  assert.equal(item([]), undefined);
});

test('a weld between two parts is a line of its own (weld tube to plate size 4 mm;)', async () => {
  const [line] = mateLines('    weld tube to plate size 4 mm process "TIG" as seam;');
  assert.equal(line.className, 'Geometry.Joints.WeldJoint');
  assert.equal(line.name, 'seam');
  assert.deepEqual(line.parts.map(part => part.name), ['tube', 'plate']);
  assert.equal(mateLines('weld tube to plate;')[0].name, 'tube_weld');
  assert.deepEqual(tokens('weld tube to plate size 4 mm;').filter(([, style]) => style === 'keyword').map(([text]) => text), ['weld', 'to', 'size']);
  assert.equal(mateLines('weld.size = 4 mm;').length, 0);
  assert.deepEqual(mateCompletions('  weld ', ['tube', 'plate']).options.map(row => row.label), ['tube', 'plate']);
  assert.deepEqual(mateCompletions('  weld tube ', ['tube']).options.map(row => row.label), ['to']);
  assert.deepEqual(mateCompletions('  weld tube to plate size 4 mm ', []).options.map(row => row.label), ['process', 'as']);
  const { assemblyTree } = await import('./src/assemblyTree.js');
  const part = (name, line) => ({ name, class: `Chair.${name}`, part: true, line, bindings: {}, outputs: [{ name: 'solid', type: 'Solid' }] });
  const tree = assemblyTree([part('plate', 1), part('tube', 2), part('rib', 3),
    { name: 'tube_weld', class: 'Geometry.Joints.WeldJoint', line: 4, bindings: { solidsA: '[tube.solid]', solidsB: '[plate.solid]' } }], 'descriptor { fixed ["plate"]; }');
  assert.deepEqual(tree.components.map(row => row.state), ['fixed', 'welded', 'free']);
  assert.equal(tree.mates[0].label, 'tube → plate');
});

test('Weld parts waits for its two clicks, and takes two parts selected before it', async () => {
  const { insertBindings } = await import('./src/commandMap.js');
  const entry = { class: 'Geometry.Joints.WeldJoint', inputs: ['solidsA', 'solidsB'].map(name => ({ name, type: 'List<Solid>', required: true })) };
  const offered = [{ text: 'plate.solid', type: 'Solid' }, { text: 'tube.solid', type: 'Solid' }, { text: 'seam.beads', type: 'List<Solid>' }];
  assert.deepEqual(insertBindings(entry, offered), {});
  assert.deepEqual(insertBindings(entry, offered, null, ['tube']), {});
  assert.deepEqual(insertBindings(entry, offered, null, ['tube', 'plate']), { solidsA: '[tube.solid]', solidsB: '[plate.solid]' });
});

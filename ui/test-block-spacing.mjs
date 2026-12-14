import assert from 'node:assert/strict';
import test from 'node:test';
import { formatSource, spaceTopLevelBlocks } from './src/mtSymbols.js';

const crowded = [
  'MT A {',
  '  // what this is',
  '  descriptor { usage Template; }',
  '  naturalLanguage { summary "x"; }',
  '  // inputs',
  '  configuration { }',
  '  algorithm {',
  '    module Geometry.Points.PointXYZ p;',
  '    p.x = 0 m;',
  '  }',
  '}',
].join('\n');

test('a blank line goes before each block, above its comment, and none right after the MT line', () => {
  assert.equal(spaceTopLevelBlocks(crowded), [
    'MT A {',
    '  // what this is',
    '  descriptor { usage Template; }',
    '',
    '  naturalLanguage { summary "x"; }',
    '',
    '  // inputs',
    '  configuration { }',
    '',
    '  algorithm {',
    '    module Geometry.Points.PointXYZ p;',
    '    p.x = 0 m;',
    '  }',
    '}',
  ].join('\n'));
});

test('a comment stays attached to its block: the blank line is above the comment, never between', () => {
  const spaced = spaceTopLevelBlocks(crowded).split('\n');
  assert.equal(spaced[spaced.indexOf('  // inputs') + 1], '  configuration { }');
  assert.equal(spaced[spaced.indexOf('  // inputs') - 1], '');
});

test('a run of blank lines between blocks becomes one', () => {
  const messy = crowded.replace('  naturalLanguage', '\n\n\n  naturalLanguage');
  assert.equal(spaceTopLevelBlocks(messy), spaceTopLevelBlocks(crowded));
});

test('doing it twice changes nothing', () => {
  const once = spaceTopLevelBlocks(crowded);
  assert.equal(spaceTopLevelBlocks(once), once);
});

test('nothing inside a block is touched, and a block named inside a comment or a string is not a block', () => {
  const inside = 'MT A {\n  algorithm {\n    // configuration { is only a word here\n    let Real x = 1;\n    let String s = "descriptor {";\n    check x > 0;\n  }\n}';
  assert.equal(spaceTopLevelBlocks(inside), inside);
});

test('a document block is spaced like the others', () => {
  const document = 'MT D {\n  descriptor {\n    role Document;\n  }\n  document {\n    section "1" {\n    }\n  }\n}';
  assert.equal(spaceTopLevelBlocks(document), 'MT D {\n  descriptor {\n    role Document;\n  }\n\n  document {\n    section "1" {\n    }\n  }\n}');
});

test('Format spaces the blocks when asked and leaves the old behaviour when not', () => {
  assert.ok(formatSource(crowded, { spaceBlocks: true }).includes('\n\n  naturalLanguage'));
  assert.ok(!formatSource(crowded).includes('\n\n'));
});

test('Format with spacing is stable: running it again gives the same text', () => {
  const once = formatSource(crowded, { spaceBlocks: true });
  assert.equal(formatSource(once, { spaceBlocks: true }), once);
});

test('several classes in one text are each spaced, even when an earlier one is unbalanced', () => {
  const broken = ['MT A {', '  descriptor { usage Template; }', '  algorithm {', '    (', '}', 'MT B {', '  descriptor { usage Template; }', '  algorithm {', '  }', '}'].join('\n');
  const out = spaceTopLevelBlocks(broken).split('\n');
  assert.equal(out[out.lastIndexOf('  algorithm {') - 1], '', 'the second class is spaced although the first is broken');
  const two = ['MT A {', '  descriptor { usage Template; }', '  algorithm {', '  }', '}', 'MT B {', '  descriptor { usage Template; }', '  algorithm {', '  }', '}'].join('\n');
  const spaced = spaceTopLevelBlocks(two).split('\n');
  assert.equal(spaced[spaced.lastIndexOf('  algorithm {') - 1], '');
  assert.equal(spaced[spaced.indexOf('MT B {') + 1], '  descriptor { usage Template; }', 'no blank line right after an MT line');
});

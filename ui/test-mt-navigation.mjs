import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { EditorState } from '@codemirror/state';
import { indexSource } from './src/mtSymbols.js';
import { blockScopes, longStringFolds, outlineOf, settleSticky, stickyAt } from './src/mtNavigation.js';

const SOURCE = [
  'MT Demo {',                                         // 1
  '  descriptor { version "0.1"; usage Instance; }',   // 2  one line: not a scope
  '  parameters {',                                 // 3
  '    parameter Length width domain [0.1 m, 2 m] default 0.5 m;',
  '  }',                                               // 5
  '  steps {',                                     // 6
  '    // ---- frame: the outer box',                   // 7
  '    module Geometry.Solids.Box box;',                // 8
  '    // a remark { with a brace } in a comment',      // 9
  '    for each corner in corners {',                  // 10
  '      module Geometry.Points.PointXYZ dot;',        // 11
  '      let note = "a } brace in a string";',         // 12
  '    }',                                             // 13
  '    // ---- legs',                                   // 14
  '    module Geometry.Solids.Cylinder leg;',           // 15
  '    let height = 2 m;',                              // 16
  '  }',                                               // 17
  '}',                                                 // 18
].join('\n');
const index = indexSource(SOURCE);

test('blocks come from braces in code only, not in strings or comments, and one-line blocks are not scopes', () => {
  const scopes = blockScopes(index.masked).map(scope => [scope.openLine, scope.closeLine]);
  assert.deepEqual(scopes, [[1, 18], [3, 5], [6, 17], [10, 13]]);
});

test('sticky headers: the blocks still open above the first line showing, outermost first', () => {
  const scopes = blockScopes(index.masked);
  assert.deepEqual(stickyAt(scopes, 12).map(scope => scope.openLine), [1, 6, 10]);
  assert.deepEqual(stickyAt(scopes, 14).map(scope => scope.openLine), [1, 6]);   // the loop closed on 13
  assert.deepEqual(stickyAt(scopes, 1).map(scope => scope.openLine), []);         // nothing is above the first line
  assert.deepEqual(stickyAt(scopes, 12, 2).map(scope => scope.openLine), [6, 10]);  // a limit keeps the innermost
  // pinning covers lines: two pins over line 11 make line 13 the first one really showing, where the loop still is open
  assert.deepEqual(settleSticky(scopes, rows => 9 + rows).map(scope => scope.openLine), [1, 6, 10]);
  // ... and over line 12 the loop's closing line shows: the loop header is dropped again
  assert.deepEqual(settleSticky(scopes, rows => 12 + rows).map(scope => scope.openLine), [1, 6]);
});

test('long strings fold to their first words; short strings and comments do not', () => {
  const summary = 'word '.repeat(80).trim();
  const text = `MT A {\n  about { summary "${summary}"; }\n  // "${summary}"\n  descriptor { version "0.1"; }\n}`;
  const [fold, ...rest] = longStringFolds(EditorState.create({ doc: text }));
  assert.equal(rest.length, 0);
  const shown = text.slice(text.indexOf('"') + 1, fold.from);
  assert.ok(shown.length >= 50 && shown.length <= 100, shown.length);
  assert.ok(shown.endsWith('word'));                   // cut between words
  assert.equal(text[fold.to], '"');                    // the closing quote stays visible
});

test('the outline: sections, comment-heading groups and declarations', () => {
  const outline = outlineOf(SOURCE, index);
  assert.deepEqual(outline.map(section => section.name), ['descriptor', 'parameters', 'steps']);
  assert.deepEqual(outline[1].children.map(item => `${item.kind} ${item.name}`), ['parameter width']);
  // a comment with nothing declared after it before the next one (a remark between statements) is no group
  const plain = ['MT B {', '  steps {', '    // only words here', '    box.size = 1 m;', '  }', '}'].join('\n');
  assert.deepEqual(outlineOf(plain, indexSource(plain))[0].children, []);
  const algorithm = outline[2].children;
  // every comment that starts a run opens a group (big files title their parts with plain comments); `// ----` is a strong one
  assert.deepEqual(algorithm.map(item => `${item.kind} ${item.name}`), ['heading frame: the outer box', 'heading a remark { with a brace } in a comment', 'heading legs']);
  assert.deepEqual(algorithm.map(item => item.strong), [true, false, true]);
  assert.deepEqual(algorithm[0].children.map(item => `${item.kind} ${item.name}`), ['instance box']);
  assert.deepEqual(algorithm[1].children.map(item => `${item.kind} ${item.name}`), ['instance dot', 'let note']);
  assert.deepEqual(algorithm[2].children.map(item => `${item.kind} ${item.name} ${item.detail}`), ['instance leg Cylinder', 'let height ']);
});

test('the iPhone model (over 1,000 lines) outlines by its comment headings', () => {
  const text = fs.readFileSync(new URL('../model_library/User Library/Smartphone/Smartphone.mt', import.meta.url), 'utf8');
  const outline = outlineOf(text, indexSource(text));
  const algorithm = outline.find(section => section.name === 'steps');
  const headings = algorithm.children.filter(item => item.kind === 'heading');
  assert.ok(headings.length >= 10, headings.length);
  assert.ok(headings.some(item => item.name.startsWith('camera plateau')));
  const listed = new Set(), walk = entries => entries.forEach(item => item.children ? walk(item.children) : listed.add(item.name));
  walk(algorithm.children);
  const modules = [...text.matchAll(/^\s*module\s+\S+\s+(\w+)\s*;/gm)].map(match => match[1]);      // counted in the file: a fixed number went stale when the model was tidied
  assert.ok(modules.length > 100);
  assert.deepEqual(modules.filter(name => !listed.has(name)), []);         // every module is somewhere in the outline
});

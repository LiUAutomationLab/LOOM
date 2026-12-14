// Text put into the open file's draft keeps that file's class name (draftClass.js): a Chat part `MT Small_Box` put into NewModel.mt was
// refused at every build ("Rename classes with a new library path; do not change their identity in place").
import test from 'node:test';
import assert from 'node:assert/strict';
import { asClassOf, classOf } from './src/draftClass.js';

const part = 'MT Small_Box {\n  descriptor { role Part; }\n  algorithm { module Geometry.Solids.Box box; }\n}\n';

test('a Chat part takes the open file\'s class name, and nothing else changes', () => {
  const put = asClassOf(part, 'User Library/NewModel/NewModel.mt');
  assert.equal(classOf(put), 'NewModel');
  assert.equal(put, part.replace('MT Small_Box', 'MT NewModel'));
});

test('a part file inside a project library, and comments above the header', () => {
  assert.equal(classOf(asClassOf('// made by the Chat\n// two lines\nMT Small_Box { }', 'User Library/Pen/library/Cap.mt')), 'Cap');
});

test('text already of this class, or that cannot be read, is left as it is', () => {
  const own = 'MT NewModel { }';
  assert.equal(asClassOf(own, 'User Library/NewModel/NewModel.mt'), own);
  assert.equal(asClassOf('no header here', 'User Library/NewModel/NewModel.mt'), 'no header here');
  assert.equal(asClassOf(part, ''), part);
  assert.equal(asClassOf(undefined, 'User Library/NewModel/NewModel.mt'), undefined);
  assert.equal(classOf('no header'), '');
});

test('a name inside the body that looks like the class is not touched', () => {
  const text = 'MT Small_Box {\n  // MT Small_Box is a box\n}\n';
  assert.equal(asClassOf(text, 'User Library/A/A.mt'), 'MT A {\n  // MT Small_Box is a box\n}\n');
});

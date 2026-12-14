import assert from 'node:assert/strict';
import { isTextEntry, keyBelongsToField, matchEvent } from './src/keybindings.js';

// Hand build item 51: a tool letter is a shortcut wherever focus is, except in a text box; a checkbox, select or button keeps only its own keys
const el = (tagName, type) => ({ tagName, type, getAttribute: name => (name === 'type' ? type : null) });
assert.equal(isTextEntry(el('INPUT', 'text')), true);
assert.equal(isTextEntry(el('INPUT', '')), true, 'an input with no type is a text box');
assert.equal(isTextEntry(el('TEXTAREA')), true);
assert.equal(isTextEntry({ tagName: 'DIV', isContentEditable: true }), true);
assert.equal(isTextEntry(el('INPUT', 'checkbox')), false);
assert.equal(isTextEntry(el('SELECT')), false);
assert.equal(keyBelongsToField(el('INPUT', 'checkbox'), 'o'), false, 'O on a focused checkbox is the shortcut');
assert.equal(keyBelongsToField(el('SELECT'), 'o'), false);
assert.equal(keyBelongsToField(el('BUTTON'), 'o'), false);
assert.equal(keyBelongsToField(el('INPUT', 'checkbox'), 'Enter'), true, 'Enter stays the control\'s');
assert.equal(keyBelongsToField(el('SELECT'), 'ArrowDown'), true);
assert.equal(keyBelongsToField(el('INPUT', 'text'), 'o'), true, 'a text box keeps letters');
const keymap = new Map([['E', 'insert:extrude']]);
const press = (target, key) => ({ key, target, ctrlKey: false, altKey: false, metaKey: false, shiftKey: false });
assert.equal(matchEvent(press(el('INPUT', 'checkbox'), 'e'), keymap), 'insert:extrude', 'a global letter works with a checkbox focused');
assert.equal(matchEvent(press(el('INPUT', 'text'), 'e'), keymap), null, 'but not in a text box');
console.log('key focus: ok');

// Favourite parameters (SC050): starred names are kept per model in browser storage, listed first, and can be the only ones shown.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { favouritesFirst, readFavourites, toggleFavourite } from './src/configurations.js';

const store = new Map();
const storage = { getItem: key => (store.has(key) ? store.get(key) : null), setItem: (key, value) => store.set(key, String(value)) };
const path = 'User Library/Demo/Plate.mt';
assert.deepEqual(readFavourites(path, storage), []);
assert.deepEqual(toggleFavourite(path, 'width', storage), ['width']);
assert.deepEqual(toggleFavourite(path, 'hole', storage), ['width', 'hole']);
assert.deepEqual(readFavourites('User Library/Demo/Other.mt', storage), [], 'favourites belong to one model');
const parameters = [{ name: 'length' }, { name: 'hole' }, { name: 'width' }];
assert.deepEqual(favouritesFirst(parameters, readFavourites(path, storage)).map(row => row.name), ['hole', 'width', 'length']);
assert.deepEqual(favouritesFirst(parameters, readFavourites(path, storage), true).map(row => row.name), ['hole', 'width']);
assert.deepEqual(toggleFavourite(path, 'width', storage), ['hole'], 'a second star takes it off');
store.set('mt-studio.parameter-favourites.v1:' + path, 'not json');
assert.deepEqual(readFavourites(path, storage), [], 'a broken entry reads as none');
// the dialog stars rows and filters by them
const dialog = readFileSync(new URL('./src/ParametersDialog.jsx', import.meta.url), 'utf8');
assert.ok(/toggleFavourite\(path, name\)/.test(dialog) && /Favourites only/.test(dialog) && /<ParameterTable rows=\{listed\}/.test(dialog));
console.log('parameter favourites: ok');

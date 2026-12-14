import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BY_ID, GRAPHICS_PRESETS, PAGES, SETTINGS, applyProfile, clean, defaultValues, deleteProfile, exportProfile, loadValues, parseProfile, profileValues,
  readProfiles, resetPage, saveProfile, saveValues, searchSettings, withChange } from './src/settings.js';
import { bind, buildKeymap, conflicts, effectiveKeys, eventChord, exportBindings, filterCommands, matchEvent, normalizeChord, parseBindings, resetCommand, unbind } from './src/keybindings.js';
import { formatAngle, formatLength, formatSize, formatVolume, stepValue } from './src/format.js';
import { parseTheme, themeCss } from './src/applySettings.js';
import { allCommands } from './src/commandRegistry.js';

function fakeStorage(seed = {}) {
  const map = new Map(Object.entries(seed));
  return { getItem: k => map.has(k) ? map.get(k) : null, setItem: (k, v) => { map.set(k, String(v)); }, removeItem: k => { map.delete(k); } };
}

test('schema: unique ids, valid defaults, every setting on a known page, choices contain their default', () => {
  assert.equal(new Set(SETTINGS.map(row => row.id)).size, SETTINGS.length);
  const known = new Set(PAGES.map(page => page.id));
  for (const row of SETTINGS) {
    assert.ok(known.has(row.page), `${row.id} is on an unknown page`);
    assert.notEqual(clean(row, row.default), undefined, `${row.id} default does not validate`);
    assert.ok(['profile', 'computer'].includes(row.scope));
    if (row.type === 'choice') assert.ok(row.options.some(option => option.value === row.default), `${row.id} default is not an option`);
    if (row.type === 'number' || row.type === 'slider') assert.ok(row.default >= row.min && row.default <= row.max, `${row.id} default out of range`);
  }
  for (const preset of Object.values(GRAPHICS_PRESETS)) for (const [id, value] of Object.entries(preset)) assert.notEqual(clean(BY_ID.get(id), value), undefined, `${id}=${value} is not valid`);
});

test('clean: rejects values of the wrong shape or outside the range', () => {
  const toggle = BY_ID.get('graphics.grid'), choice = BY_ID.get('appearance.theme'), number = BY_ID.get('design.lengthDecimals'), keymap = BY_ID.get('shortcuts.bindings');
  assert.equal(clean(toggle, true), true); assert.equal(clean(toggle, 'yes'), undefined);
  assert.equal(clean(choice, 'dark'), 'dark'); assert.equal(clean(choice, 'purple'), undefined);
  assert.equal(clean(number, '3'), 3); assert.equal(clean(number, 99), undefined); assert.equal(clean(number, 'x'), undefined);
  assert.deepEqual(clean(keymap, { a: ['E'] }), { a: ['E'] }); assert.equal(clean(keymap, { a: 'E' }), undefined); assert.equal(clean(keymap, [1]), undefined);
  assert.equal(clean(undefined, 1), undefined);
});

test('storage: only changed values are saved; bad or unknown stored values fall back to defaults', () => {
  const storage = fakeStorage(), values = { ...defaultValues(), 'appearance.theme': 'dark', 'graphics.fps': true };
  assert.deepEqual(saveValues(values, storage), { 'appearance.theme': 'dark', 'graphics.fps': true, 'layout.panelSide': 'left' });   // PF-030: a `was` row is always written
  const loaded = loadValues(storage);
  assert.equal(loaded['appearance.theme'], 'dark'); assert.equal(loaded['graphics.fps'], true); assert.equal(loaded['graphics.grid'], true);
  const messy = fakeStorage({ 'mt-studio.settings.v1': JSON.stringify({ values: { 'appearance.theme': 'neon', 'nope.id': 1, 'design.lengthDecimals': 4 } }) });
  const fitted = loadValues(messy);
  assert.equal(fitted['appearance.theme'], 'system'); assert.equal(fitted['design.lengthDecimals'], 4); assert.ok(!('nope.id' in fitted));
  assert.equal(loadValues(fakeStorage({ 'mt-studio.settings.v1': 'not json' }))['appearance.theme'], 'system');
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  assert.equal(loadValues(broken)['appearance.theme'], 'system');
  assert.doesNotThrow(() => saveValues(values, broken));
});

test('graphics presets set their members, and touching a member switches to Custom', () => {
  let values = defaultValues();
  values = withChange(values, 'graphics.preset', 'performance');
  assert.deepEqual([values['graphics.quality'], values['graphics.antialias'], values['graphics.visualStyle']], ['coarse', 'off', 'shaded']);
  values = withChange(values, 'graphics.quality', 'fine');
  assert.equal(values['graphics.preset'], 'custom');
  values = withChange(values, 'graphics.preset', 'quality');
  assert.equal(values['graphics.quality'], 'normal');
  assert.equal(withChange(values, 'graphics.quality', 'bogus'), values);        // invalid change is ignored
  assert.equal(withChange(values, 'no.such', 1), values);
});

test('restore page defaults resets one page only; search finds by label, section and help', () => {
  const edited = { ...defaultValues(), 'layout.statusBar': false, 'graphics.grid': false, 'select.shiftAddsOnly': true, 'design.units': 'in' };
  const reset = resetPage(edited, 'layout');
  assert.equal(reset['layout.statusBar'], true); assert.equal(reset['graphics.grid'], false);
  const design = resetPage(edited, 'design');
  assert.equal(design['design.units'], 'mm'); assert.equal(design['select.shiftAddsOnly'], false);   // Selecting lives on the Design page
  assert.ok(searchSettings('status bar').some(row => row.id === 'layout.statusBar'));
  assert.ok(searchSettings('autosave').some(row => row.id === 'general.drafts'));
  assert.ok(searchSettings('field of view').some(row => row.id === 'graphics.fov'));
  assert.deepEqual(searchSettings(''), []);
  assert.deepEqual(searchSettings('zzzzqq'), []);
  assert.ok(!searchSettings('key bindings').some(row => row.type === 'keymap'));
});

test('profiles: export keeps profile-scoped settings only; import drops unknown and invalid; save, apply, delete', () => {
  const values = { ...defaultValues(), 'appearance.theme': 'dark', 'graphics.fps': true, 'nav.wheelSpeed': 2 };
  const parsed = parseProfile(exportProfile(values, 'Studio'));
  assert.equal(parsed.name, 'Studio');
  assert.equal(parsed.values['appearance.theme'], 'dark'); assert.equal(parsed.values['nav.wheelSpeed'], 2);
  assert.ok(!('graphics.fps' in parsed.values));                                  // graphics stays with the computer
  assert.ok(Object.keys(profileValues(values)).every(id => BY_ID.get(id).scope === 'profile'));
  const hostile = JSON.stringify({ app: 'mt-studio', kind: 'profile', values: { 'appearance.theme': 'neon', 'graphics.fps': true, 'bogus': 1, 'design.units': 'ft' } });
  assert.deepEqual(parseProfile(hostile).values, { 'design.units': 'ft' });
  assert.throws(() => parseProfile('nope'), /not a valid profile/);
  assert.throws(() => parseProfile('{"app":"other"}'), /not an MT Studio profile/);
  const storage = fakeStorage();
  saveProfile('A', values, storage); saveProfile(' A ', { ...values, 'design.units': 'cm' }, storage); saveProfile('', values, storage);
  assert.deepEqual(readProfiles(storage).map(row => [row.name, row.values['design.units']]), [['A', 'cm']]);
  assert.equal(applyProfile(defaultValues(), readProfiles(storage)[0])['design.units'], 'cm');
  assert.deepEqual(deleteProfile('A', storage), []);
});

test('chords: events spell chords, symbols carry their own Shift, modifier-only presses are not chords', () => {
  const ev = (key, extra = {}) => ({ key, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...extra });
  assert.equal(eventChord(ev('e')), 'E'); assert.equal(eventChord(ev('E', { shiftKey: true })), 'Shift+E');
  assert.equal(eventChord(ev('k', { ctrlKey: true })), 'Ctrl+K'); assert.equal(eventChord(ev('k', { metaKey: true })), 'Ctrl+K');
  assert.equal(eventChord(ev('?', { shiftKey: true })), '?'); assert.equal(eventChord(ev(',', { ctrlKey: true })), 'Ctrl+,');
  assert.equal(eventChord(ev('F6')), 'F6'); assert.equal(eventChord(ev('Delete')), 'Delete'); assert.equal(eventChord(ev('ArrowUp', { altKey: true })), 'Alt+Up');
  assert.equal(eventChord(ev('Control', { ctrlKey: true })), null); assert.equal(eventChord(ev('Shift', { shiftKey: true })), null);
  assert.equal(normalizeChord('ctrl+shift+k'), 'Ctrl+Shift+K'); assert.equal(normalizeChord('cmd+,'), 'Ctrl+,'); assert.equal(normalizeChord('f6'), 'F6');
  assert.equal(normalizeChord('hyper+k'), null); assert.equal(normalizeChord(''), null);
});

const commands = [{ id: 'a', label: 'Alpha', group: 'G', defaults: ['E'] }, { id: 'b', label: 'Beta', group: 'G', defaults: ['F', 'Ctrl+B'] }, { id: 'c', label: 'Gamma', group: 'H', defaults: [] }];

test('bindings: overrides replace defaults, a clash moves the chord, reset leaves no trace', () => {
  assert.deepEqual([...buildKeymap(commands, {})], [['E', 'a'], ['F', 'b'], ['Ctrl+B', 'b']]);
  assert.deepEqual(conflicts(commands, {}, 'E', 'c').map(c => c.id), ['a']); assert.deepEqual(conflicts(commands, {}, 'E', 'a'), []);
  let overrides = bind(commands, {}, 'c', 'E');                                    // moves E from Alpha to Gamma
  assert.deepEqual(effectiveKeys(commands[0], overrides), []); assert.deepEqual(effectiveKeys(commands[2], overrides), ['E']);
  assert.equal(buildKeymap(commands, overrides).get('E'), 'c');
  overrides = bind(commands, overrides, 'c', 'X', { replace: true });
  assert.deepEqual(effectiveKeys(commands[2], overrides), ['X']);
  overrides = unbind(commands, overrides, 'b', 'F');
  assert.deepEqual(effectiveKeys(commands[1], overrides), ['Ctrl+B']);
  assert.deepEqual(bind(commands, {}, 'a', 'E'), {});                              // binding what it already has changes nothing
  for (const id of ['a', 'b', 'c']) overrides = resetCommand(commands, overrides, id);
  assert.deepEqual(overrides, {});
  assert.deepEqual(unbind(commands, {}, 'c', 'Q'), {});                            // pruned: equal to the defaults
});

test('keyboard matching: plain keys are ignored while typing, Ctrl chords work anywhere', () => {
  const keymap = buildKeymap(commands, {});
  const ev = (key, target, extra = {}) => ({ key, target, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...extra });
  assert.equal(matchEvent(ev('e', { tagName: 'DIV' }), keymap), 'a');
  assert.equal(matchEvent(ev('e', { tagName: 'INPUT' }), keymap), null);
  assert.equal(matchEvent(ev('b', { tagName: 'INPUT' }, { ctrlKey: true }), keymap), 'b');
  assert.equal(matchEvent(ev('z', { tagName: 'DIV' }), keymap), null);
  assert.equal(matchEvent(ev('Shift', { tagName: 'DIV' }, { shiftKey: true }), keymap), null);
});

test('Shortcuts page helpers: filter by name, id or key; export and import survive junk', () => {
  assert.deepEqual(filterCommands(commands, {}, 'alp').map(c => c.id), ['a']);
  assert.deepEqual(filterCommands(commands, {}, 'ctrl+b').map(c => c.id), ['b']);
  assert.deepEqual(filterCommands(commands, { c: ['Z'] }, 'z').map(c => c.id), ['c']);
  assert.equal(filterCommands(commands, {}, '').length, 3);
  const text = exportBindings({ a: ['X'] });
  assert.deepEqual(parseBindings(text, commands), { a: ['X'] });
  const messy = JSON.stringify({ app: 'mt-studio', kind: 'shortcuts', bindings: { a: ['ctrl+x', 'ctrl+x', '???+'], zzz: ['Q'], b: 'F' } });
  assert.deepEqual(parseBindings(messy, commands), { a: ['Ctrl+X'] });
  assert.throws(() => parseBindings('nope', commands), /not a valid shortcuts/);
  assert.throws(() => parseBindings('{"app":"x"}', commands), /not an MT Studio shortcuts/);
});

test('command registry: unique ids, Esc is not rebindable, default chords never clash', () => {
  const catalog = [{ class: 'Geometry.Solids.Box', name: 'Box', summary: 's', inputs: [], outputs: [] }, { class: 'Geometry.Operations.FilletEdges', name: 'FilletEdges', summary: 's', inputs: [], outputs: [] }];
  const all = allCommands(catalog);
  assert.equal(new Set(all.map(c => c.id)).size, all.length);
  assert.ok(!all.some(c => c.id === 'close'));
  assert.ok(all.some(c => c.id === 'preferences') && all.some(c => c.id === 'insert:Geometry.Operations.FilletEdges'))   // Box lives in a panel's `more` menu (a key, not a button);
  for (const scope of ['app', 'sketch']) {   // a sketch key and a 3D key may share a letter: they work in different places (audit SK-030)
    const chords = all.filter(c => (c.scope || 'app') === scope).flatMap(c => c.defaults);
    assert.equal(new Set(chords).size, chords.length, `two ${scope} commands share a default key`);
  }
  assert.deepEqual(buildKeymap(all, {}).get('F'), 'insert:Geometry.Operations.FilletEdges');
  assert.equal(buildKeymap(all, {}).get('F6'), 'fit');
  assert.equal(buildKeymap(all, { fit: ['G'] }).get('G'), 'fit');
});

test('format: display units, decimals, sizes, and arrow-key stepping of plain numbers', () => {
  assert.equal(formatLength(0.12, 'mm', 2), '120.00 mm'); assert.equal(formatLength(0.0254, 'in', 3), '1.000 in'); assert.equal(formatLength(1.5, 'm', 1), '1.5 m');
  assert.equal(formatLength(-0.0000001, 'mm', 2), '0.00 mm'); assert.equal(formatLength(NaN), '');
  assert.equal(formatVolume(0.001, 'cm', 0), '1,000 cm³'); assert.equal(formatVolume(2e-3, 'mm', 0), '2,000,000 mm³'); assert.equal(formatVolume(5, 'mm', 0), '5.00e+9 mm³'); assert.equal(formatVolume(-1e-12, 'mm', 1), '0.0 mm³');
  assert.equal(formatSize([0.12, 0.08, 0.04], 'mm', 0), '120 × 80 × 40 mm'); assert.equal(formatSize(null), '');
  assert.equal(formatAngle(12.345, 1), '12.3°');
  assert.equal(stepValue('20 mm', 1), '21 mm'); assert.equal(stepValue('2.5 mm', 1), '3.5 mm'); assert.equal(stepValue('20', -1, { shift: true }), '10');
  assert.equal(stepValue('1.0 m', 1, { alt: true }), '1.1 m'); assert.equal(stepValue(' 7 deg ', 1), ' 8 deg ');
  assert.equal(stepValue('width / 2', 1), null); assert.equal(stepValue('', 1), null); assert.equal(stepValue('5', 0), null);
});

test('imported themes accept only colour variables and become scoped CSS', () => {
  const theme = parseTheme(JSON.stringify({ name: 'Gruvbox', dark: { '--c18765c': '#b8bb26', '--scene-bg': '#1d2021', '--evil': 'red', '--c126a51': 'url(x)' }, light: { '--c18765c': 'rgba(1,2,3,.5)' } }));
  assert.deepEqual(theme.dark, { '--c18765c': '#b8bb26', '--scene-bg': '#1d2021' });
  assert.deepEqual(theme.light, { '--c18765c': 'rgba(1,2,3,.5)' });
  const css = themeCss(theme);
  assert.ok(css.includes(':root[data-theme="dark"]{--c18765c:#b8bb26;--scene-bg:#1d2021;}') && css.includes('prefers-color-scheme: dark'));
  assert.throws(() => parseTheme('nope'), /not a valid theme/);
  assert.throws(() => parseTheme('{"x":1}'), /light.*dark/);
  assert.throws(() => parseTheme('{"dark":{"--evil":"red"}}'), /no usable colours/);
});

test('code lines wrap by default, and turning wrapping off is the one value that gets saved', () => {
  const setting = BY_ID.get('appearance.codeWrap');
  assert.ok(setting, 'the setting exists');
  assert.equal(defaultValues()['appearance.codeWrap'], true, 'a long line carries on in the next row unless turned off');
  assert.deepEqual(withChange(defaultValues(), 'appearance.codeWrap', false)['appearance.codeWrap'], false);
});

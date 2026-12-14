import assert from 'node:assert/strict';
import { test } from 'node:test';

// the action runner and the settings store talk to window; give them a small stand-in
const events = [];
const storage = new Map();
globalThis.window = { dispatchEvent: event => { events.push(event); return true; }, localStorage: { getItem: k => storage.get(k) ?? null, setItem: (k, v) => storage.set(k, String(v)), removeItem: k => storage.delete(k) } };

const { propertyNotes, propertyRows, interferenceRows, parseCsv } = await import('./src/inspectReport.js');
const { runAction, exportUrl, isViewAction } = await import('./src/actions.js');
const { getSetting, setValues, defaultValues } = await import('./src/settings.js');

const report = {
  warnings: [], skipped: ['spring'],
  mass_properties: { parts: 2, parts_without_material: 1, total_volume_m3: 0.00164, total_mass_kg: 1.2345678, centre_of_mass_m: [0.1, 0.2, 0.3],
    centre_of_volume_m: [0.05, 0.1, 0.15], bounds_m: [0, 0, 0, 0.2, 0.1, 0.05], by_material: { Steel: { parts: 1, volume_m3: 0.0001, mass_kg: 0.785 } } },
  interference: { pairs_checked: 1, candidate_pairs: 3, truncated: false, interferences: [{ a: 'plate', b: 'post', overlap_m3: 2e-6 }], too_close: [{ a: 'post', b: 'rod', distance_m: 0.0004 }] },
};

test('properties use the display units and only mention mass when parts have a material', () => {
  const rows = Object.fromEntries(propertyRows(report, 'mm', 1));
  assert.equal(rows.Parts, '2'); assert.equal(rows.Volume, '1,640,000.0 mm³'); assert.equal(rows['Size (x × y × z)'], '200.0 × 100.0 × 50.0 mm');
  assert.equal(rows['Centre of volume'], '50.0, 100.0, 150.0 mm'); assert.equal(rows.Mass, '1.235 kg'); assert.equal(rows['Centre of mass'], '100.0, 200.0, 300.0 mm');
  assert.ok(rows['Material: Steel'].startsWith('0.785 kg'));
  const noMass = Object.fromEntries(propertyRows({ mass_properties: { ...report.mass_properties, total_mass_kg: 0, centre_of_mass_m: null, by_material: {} } }, 'cm', 0));
  assert.ok(!('Mass' in noMass)); assert.equal(noMass['Size (x × y × z)'], '20 × 10 × 5 cm');
  assert.deepEqual(propertyRows(null), []);
  assert.equal(propertyNotes(report).length, 2);
  assert.match(propertyNotes(report)[0], /1 part\(s\) have no material/); assert.match(propertyNotes(report)[1], /spring/);
});

test('interference rows list overlaps and near misses with a one-line summary', () => {
  const { rows, summary } = interferenceRows(report, 'mm', 1);
  assert.deepEqual(rows.map(row => [row.a, row.b, row.kind, row.amount]), [['plate', 'post', 'Overlap', '2,000.0 mm³'], ['post', 'rod', 'Too close', '0.4 mm']]);
  assert.match(summary, /2 problem\(s\) found; 1 of 3 candidate pair\(s\) checked\./);
  const clean = interferenceRows({ interference: { pairs_checked: 0, candidate_pairs: 0, interferences: [], truncated: true } });
  assert.match(clean.summary, /No interference; 0 of 0.*stopped early/);
  assert.deepEqual(interferenceRows({}), { rows: [], summary: '' });
});

test('the bill of materials CSV reader handles quotes, empty cells and note lines', () => {
  const text = 'item,group,material,total_mass_kg\r\n1,"plate, base",Steel,\r\n2,post,"Alu ""6061""",0.5\r\nTOTAL,,,0.5\r\n# 1 part has no material\r\n';
  const parsed = parseCsv(text);
  assert.deepEqual(parsed.header, ['item', 'group', 'material', 'total_mass_kg']);
  assert.deepEqual(parsed.rows, [['1', 'plate, base', 'Steel', ''], ['2', 'post', 'Alu "6061"', '0.5'], ['TOTAL', '', '', '0.5']]);
  assert.deepEqual(parsed.notes, ['1 part has no material']);
  assert.deepEqual(parseCsv(''), { header: [], rows: [], notes: [] });
});

test('actions: views, dialogs, exports, toggles and styles all go where they should', () => {
  setValues(defaultValues(), { persist: false });
  const last = () => events.at(-1);
  runAction('fit'); assert.equal(last().type, 'mt-view-command'); assert.deepEqual(last().detail, { action: 'fit' });
  runAction('view:top'); assert.deepEqual(last().detail, { action: 'view:top' });
  runAction('parameters'); assert.equal(last().type, 'mt-open-parameters'); assert.deepEqual(last().detail, { tab: 'parameters' });
  runAction('parameters:drive'); assert.deepEqual(last().detail, { tab: 'drive' });
  runAction('inspect:interference'); assert.equal(last().type, 'mt-action'); assert.deepEqual(last().detail, { action: 'inspect:interference' });
  runAction('export:step'); assert.deepEqual(last().detail, { action: 'export:step' });
  runAction('theme'); assert.deepEqual(last().detail, { action: 'theme' });
  assert.equal(getSetting('graphics.grid'), true); runAction('setting:graphics.grid'); assert.equal(getSetting('graphics.grid'), false); runAction('setting:graphics.grid'); assert.equal(getSetting('graphics.grid'), true);
  assert.equal(getSetting('graphics.projection'), 'perspective'); runAction('projection'); assert.equal(getSetting('graphics.projection'), 'orthographic'); runAction('projection'); assert.equal(getSetting('graphics.projection'), 'perspective');
  runAction('style:wireframe'); assert.equal(getSetting('graphics.visualStyle'), 'wireframe');
  runAction('style:bogus'); assert.equal(getSetting('graphics.visualStyle'), 'wireframe');          // an invalid style is ignored
  assert.ok(isViewAction('fit') && isViewAction('view:iso') && !isViewAction('theme'));
});

test('export addresses are properly encoded', () => {
  const url = exportUrl('User Library/My Part/Part&1.mt', 'analysis', { clearance: '0.5', sameGroup: 'check' });
  const parsed = new URL(url, 'http://x');
  assert.equal(parsed.pathname, '/api/library/export');
  assert.equal(parsed.searchParams.get('path'), 'User Library/My Part/Part&1.mt');
  assert.equal(parsed.searchParams.get('format'), 'analysis'); assert.equal(parsed.searchParams.get('clearance'), '0.5');
});

const { inertiaRows, propertiesText } = await import('./src/inspectReport.js');
test('bounding box corners, an inertia matrix and a copyable text come with the properties', () => {
  const report = { mass_properties: { parts: 1, total_volume_m3: 1, bounds_m: [0, 0, 0, 1, 2, 3], centre_of_volume_m: [0.5, 1, 1.5], total_mass_kg: 7850, centre_of_mass_m: [0.5, 1, 1.5], by_material: {}, inertia_kg_m2: [[1308.3333333, 0, 0], [0, 1308.3333333, 0], [0, 0, 1308.3333333]] } };
  const rows = propertyRows(report, 'm', 2);
  assert.ok(rows.some(([label, value]) => label === 'Bounding box min' && value.startsWith('0.00, 0.00, 0.00')));
  assert.ok(rows.some(([label]) => label === 'Bounding box max'));
  const inertia = inertiaRows(report);
  assert.deepEqual(inertia[0], ['1308.3', '0', '0']);
  assert.match(propertiesText(rows, inertia), /Inertia matrix[^\n]*\n1308\.3\t0\t0/);
  assert.deepEqual(inertiaRows({ mass_properties: { inertia_kg_m2: null } }), []);
});

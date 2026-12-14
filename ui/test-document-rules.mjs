import test from 'node:test';
import assert from 'node:assert/strict';
import { displayFor, formatAngleIn, formatMass } from './src/documentSettings.js';
import { prefillBindings } from './src/commandMap.js';
import { propertyRows, stabilityRows } from './src/inspectReport.js';

test('the file\'s angle and mass units win; without them angles are degrees and masses kg', () => {
  const settings = { 'design.units': 'mm', 'design.lengthDecimals': 2 };
  assert.deepEqual(displayFor({ units: 'm', precision: 3, angle_units: 'rad', mass_units: 'g' }, settings), { units: 'm', decimals: 3, angles: 'rad', mass: 'g', dual: '', fractions: 0 });   // dual, fractions: audit PF-062
  assert.deepEqual(displayFor(null, settings), { units: 'mm', decimals: 2, angles: 'deg', mass: 'kg', dual: '', fractions: 0 });
  assert.deepEqual(displayFor({ angle_units: 'grad', mass_units: 'stone' }, settings).mass, 'kg');
});

test('masses and angles are shown in the chosen unit', () => {
  assert.equal(formatMass(1.5, 'kg'), '1.5 kg');
  assert.equal(formatMass(1.5, 'g'), '1500 g');
  assert.equal(formatMass(0.45359237, 'lb'), '1 lb');
  assert.equal(formatMass(null, 'g'), '');
  assert.equal(formatAngleIn(90, 'deg'), '90°');
  assert.equal(formatAngleIn(90, 'rad'), '1.571 rad');
  const report = { mass_properties: { parts: 1, total_volume_m3: 0.001, total_mass_kg: 2.7, bounds_m: [0, 0, 0, 0.1, 0.1, 0.1], centre_of_volume_m: [0, 0, 0], centre_of_mass_m: [0, 0, 0], by_material: {} } };
  assert.deepEqual(propertyRows(report, 'mm', 1, 'g').find(([label]) => label === 'Mass'), ['Mass', '2700 g']);
  const tipping = { inside: true, tip_angle_deg: 30, footprint: [], contact_points: 3, margin_m: 0.01 };
  assert.deepEqual(stabilityRows(tipping, 'mm', 1, 'rad').find(([label]) => label === 'Tips at'), ['Tips at', '0.524 rad']);
});

test('a sheet metal feature starts with the file\'s thickness and bend radius; other classes do not', () => {
  const flange = { class: 'Geometry.SheetMetal.SheetMetalFlange', inputs: [{ name: 'origin', type: 'Point', required: true }, { name: 'thickness', type: 'Length' }, { name: 'bendRadius', type: 'Length' }] };
  const document = { sheet_thickness: '2 mm', bend_radius: '1.5 mm' };
  assert.deepEqual(prefillBindings(flange, [], document), { thickness: '2 mm', bendRadius: '1.5 mm' });
  assert.deepEqual(prefillBindings(flange, [], null), {});
  const box = { class: 'Geometry.Solids.Box', inputs: [{ name: 'thickness', type: 'Length' }] };
  assert.deepEqual(prefillBindings(box, [], document), {});
});

test('a base flange also starts with the file\'s K-factor', () => {
  const base = { class: 'Geometry.SheetMetal.BaseFlange', inputs: [{ name: 'thickness', type: 'Length' }, { name: 'bendRadius', type: 'Length' }, { name: 'kFactor', type: 'Real' }] };
  assert.deepEqual(prefillBindings(base, [], { sheet_thickness: '1.5 mm', k_factor: '0.4' }), { thickness: '1.5 mm', kFactor: '0.4' });
});

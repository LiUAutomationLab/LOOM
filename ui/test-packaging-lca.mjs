import test from 'node:test';
import assert from 'node:assert/strict';
import { factorFor, packagingLca } from './src/packagingLca.js';

test('material names map to the most specific factor', () => {
  assert.equal(factorFor('Stainless Steel 304').id, 'stainless');
  assert.equal(factorFor('ABS Plastic').id, 'abs');
  assert.equal(factorFor('Borosilicate glass').id, 'glass');
  assert.equal(factorFor('mystery').id, 'other');
});

const base = { parts: [{ name: 'jar', massKg: 0.3, factor: 1.1 }], reuses: 10, washKg: 0.02, tripKm: 0, tripFactor: 0.17, singleMassG: 20, singleFactor: 2.2, singleTripKm: 0, wasteReusableKg: 0, wasteSingleKg: 0 };

test('per-use totals and break-even for a glass jar against a PET pouch', () => {
  const r = packagingLca(base);
  assert.ok(Math.abs(r.container - 0.33) < 1e-9);
  assert.ok(Math.abs(r.reusable.total - (0.033 + 0.02)) < 1e-9);
  assert.ok(Math.abs(r.singleUse.total - 0.044) < 1e-9);
  assert.equal(r.better, 'single-use');          // 10 reuses is not enough here
  assert.equal(r.breakEven, Math.ceil(0.33 / (0.044 - 0.02)));
});

test('a long dedicated car trip means reuse never pays back', () => {
  const r = packagingLca({ ...base, reuses: 100, tripKm: 10 });
  assert.equal(r.breakEven, Infinity);
  assert.equal(r.better, 'single-use');
});

test('food waste counts against the option that wastes more', () => {
  const r = packagingLca({ ...base, reuses: 200, wasteSingleKg: 0.1 });
  assert.equal(r.better, 'reusable');
});

// Thermal stress: what the panel says and draws, and that Temperature kept its action, so old studies and links still open.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { changesText, sharesText, thermalStressOverlay, thermalStressVerdict } from './src/simulation/thermalStressModel.js';

const run = { settled: true, max_von_mises_mpa: 100, safety_factor: 2.5, peak_at_support: false, loaded: true, heat_at_peak_mpa: 80, loads_at_peak_mpa: 30, changes: { temperature: 0, movement: 0.001, stress: 0.07, away: null },
  max_temperature_c: 80, max_temperature_at: [0, 0, 0], max_von_mises_at: [1, 0, 0] };

test('the headline: yielding is a failure, and a peak at a support is said to have no true value', () => {
  assert.deepEqual(thermalStressVerdict(run), { tone: 'ok', text: 'Holds: safety factor 2.50, most stress 100.0 MPa.' });
  assert.deepEqual([{ settled: false }, { peak_at_support: true }].map(change => thermalStressVerdict({ ...run, ...change }).tone), ['close', 'close']);
  assert.equal(thermalStressVerdict({ ...run, safety_factor: 0.9 }).tone, 'bad');
  assert.match(thermalStressVerdict({ ...run, peak_at_support: true }).text, /at a support, where it has no true value/);
  assert.equal(thermalStressVerdict({ ...run, safety_factor: null }).text, 'Most stress 100.0 MPa.');
});

test('heat and loads are told apart, and the changes between meshes are listed', () => {
  assert.match(sharesText(run), /heat alone gives 80\.0 MPa and the loads alone 30\.0 MPa/);
  assert.match(sharesText({ ...run, loaded: false }), /no loads/);
  assert.equal(changesText(run), 'temperature 0.0 %, movement 0.1 %, peak stress 7.0 %');
});

test('the view shows the temperature, the stress or the moved shape, with the heat marked', () => {
  const answer = { summary: run, surface: ['s'], deformed: ['d'], warmth: ['w'], legend: { min: 20, max: 80 }, max_legend_mpa: 100, case: { temperatures: [{ at: [0, 0, 0], celsius: 80 }], heat: [] } };
  assert.deepEqual(['temperature', 'stress', 'deformed'].map(show => thermalStressOverlay(answer, show).meshes[0]), ['w', 's', 'd']);
  assert.equal(thermalStressOverlay(answer, 'temperature').legend.max, 80);
  assert.ok(thermalStressOverlay(answer, 'stress').markers.some(marker => marker.label === 'Held at 80 °C'));
  assert.equal(thermalStressOverlay(null, 'stress', [], [{ kind: 'heat', at: [0, 0, 0], watts: 5 }]).markers[0].label, 'Heat in 5 W');
});

test('the Thermal tab: Temperature under its old action, then the two on the fitted mesh', () => {
  const commands = COMMAND_TABS.find(tab => tab.id === 'an_thermal').panels[0].commands;
  assert.deepEqual(commands.map(command => [command.label, command.action]), [['Temperature', 'thermal:check'], ['Heat over time', 'heat-over-time:check'], ['Thermal stress', 'thermal-stress:check']]);
  assert.match(readFileSync('src/simulation/ThermalCheck.jsx', 'utf8'), /workspace="thermal"/);
});

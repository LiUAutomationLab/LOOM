import React, { useEffect, useMemo, useState } from 'react';
import InfoTip from './InfoTip.jsx';
import { FOOD_FACTOR, MATERIAL_FACTORS, TRAVEL_MODES, factorFor, packagingLca } from './packagingLca.js';

const grams = value => (value >= 100 ? value.toFixed(0) : value.toFixed(1));
const co2 = value => `${grams(value * 1000)} g CO2e`;

// Life cycle screening of the open container against single-use packaging, per use. Mass and material come from the model;
// reuse count, trips and food waste are the shopper's side, the part Jimenez Romanillos et al. say decides the result.
export default function LcaView({ report }) {
  const byMaterial = report?.mass_properties?.by_material || {};
  const [library, setLibrary] = useState({});   // the materials library's own CO2e per kg, so a material in the library sets its factor
  useEffect(() => {
    let cancelled = false;
    fetch('/api/materials').then(r => r.json()).then(data => { if (!cancelled) setLibrary(Object.fromEntries((data.materials || []).filter(m => m.co2_kg_kg != null).map(m => [m.name, m.co2_kg_kg]))); }).catch(() => { /* the built-in factors still apply */ });
    return () => { cancelled = true; };
  }, []);
  const rows = useMemo(() => Object.entries(byMaterial).map(([name, row]) => ({ name, massKg: row.mass_kg, auto: library[name] ?? factorFor(name).factor, fromLibrary: library[name] != null })), [byMaterial, library]);
  const [factors, setFactors] = useState({});
  const [v, setV] = useState({ reuses: '30', wash: '20', mode: 'car', tripKm: '0', singleKm: '0', singleMassG: '20', singleMaterial: 'pet', wasteR: '0', wasteS: '0' });
  const set = key => event => setV(previous => ({ ...previous, [key]: event.target.value }));
  const mode = TRAVEL_MODES.find(item => item.id === v.mode) || TRAVEL_MODES[0];
  const result = packagingLca({
    parts: rows.map(row => ({ name: row.name, massKg: row.massKg, factor: factors[row.name] ?? row.auto })),
    reuses: Number(v.reuses), washKg: Number(v.wash) / 1000, tripKm: Number(v.tripKm), singleTripKm: Number(v.singleKm), tripFactor: mode.factor,
    singleMassG: Number(v.singleMassG), singleFactor: MATERIAL_FACTORS.find(item => item.id === v.singleMaterial).factor,
    wasteReusableKg: Number(v.wasteR) / 1000, wasteSingleKg: Number(v.wasteS) / 1000,
  });
  if (!rows.length) return <p className="dialog-hint">Give the parts a material first. <InfoTip about="the materials">The assessment needs the mass of the container, so its parts need a material. Then open LCA again.</InfoTip></p>;
  const number = (key, label, props = {}) => <label>{label}<input type="number" min="0" step="any" aria-label={label} value={v[key]} onChange={set(key)} {...props} /></label>;
  return <>
    <p className="dialog-hint">Screening estimate, kg CO2e per use. <InfoTip about="the estimate">For orientation: it is not a certified LCA. The factors are typical cradle-to-gate values and you can change them. A material with a CO2e value in the Materials library uses that.</InfoTip></p>
    <table className="parameter-table"><thead><tr><th>Container part material</th><th>Mass</th><th>kg CO2e / kg</th></tr></thead><tbody>
      {rows.map(row => <tr key={row.name}><td>{row.name}{row.fromLibrary && <small> · from Materials library</small>}</td><td><code>{grams(row.massKg * 1000)} g</code></td>
        <td><input type="number" min="0" step="any" aria-label={`Emission factor for ${row.name}`} value={factors[row.name] ?? row.auto} onChange={event => setFactors(previous => ({ ...previous, [row.name]: event.target.value }))} /></td></tr>)}
    </tbody></table>
    <p className="dialog-hint">Container: <b>{co2(result.container)}</b> to make.</p>
    <form className="sweep-form" onSubmit={event => event.preventDefault()}>
      {number('reuses', 'Uses (refills) over its life', { step: '1', min: '1' })}
      {number('wash', 'Washing per use (g CO2e)')}
      <label>Travel by<select aria-label="Travel mode" value={v.mode} onChange={set('mode')}>{TRAVEL_MODES.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      {number('tripKm', 'Extra trip to refill (km)')}
      {number('wasteR', 'Food wasted per refill (g)')}
    </form>
    <p className="dialog-hint">Single-use alternative</p>
    <form className="sweep-form" onSubmit={event => event.preventDefault()}>
      {number('singleMassG', 'Packaging mass per use (g)')}
      <label>Material<select aria-label="Single-use material" value={v.singleMaterial} onChange={set('singleMaterial')}>{MATERIAL_FACTORS.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      {number('singleKm', 'Extra trip (km)')}
      {number('wasteS', 'Food wasted per purchase (g)')}
    </form>
    <table className="parameter-table"><thead><tr><th>Per use</th><th>Reusable</th><th>Single-use</th></tr></thead><tbody>
      <tr><td>Packaging</td><td><code>{co2(result.reusable.container)}</code></td><td><code>{co2(result.singleUse.packaging)}</code></td></tr>
      <tr><td>Washing</td><td><code>{co2(result.reusable.wash)}</code></td><td><code>-</code></td></tr>
      <tr><td>Extra trip</td><td><code>{co2(result.reusable.trip)}</code></td><td><code>{co2(result.singleUse.trip)}</code></td></tr>
      <tr><td>Food waste <InfoTip about="food waste">Food waste is counted at {FOOD_FACTOR} kg CO2e per kg. Washing, transport and food waste are the inputs the Linköping studies find can cancel a packaging saving.</InfoTip></td><td><code>{co2(result.reusable.food)}</code></td><td><code>{co2(result.singleUse.food)}</code></td></tr>
      <tr><td><b>Total</b></td><td><code><b>{co2(result.reusable.total)}</b></code></td><td><code><b>{co2(result.singleUse.total)}</b></code></td></tr>
    </tbody></table>
    <p role="status" className={result.better === 'reusable' ? 'dialog-hint' : 'three-group-error'}>
      {result.better === 'reusable' ? `At ${result.reuses} uses the reusable container has the lower footprint.` : `At ${result.reuses} uses single-use has the lower footprint.`}{' '}
      {Number.isFinite(result.breakEven) ? `It pays back after ${result.breakEven} use${result.breakEven === 1 ? '' : 's'}.` : 'It never pays back with these trip, washing and food-waste values: every use costs more than single-use.'}
    </p>
  </>;
}

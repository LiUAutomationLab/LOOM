import React, { useEffect, useMemo, useState } from 'react';
import InfoTip from './InfoTip.jsx';
import { FOOD_FACTOR, MATERIAL_FACTORS, TRAVEL_MODES, factorFor, packagingLca } from './packagingLca.js';
import { t } from './i18n/index.js';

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
  const bare = report?.mass_properties?.parts_without_material || 0;   // parts left out of the mass: the container would look lighter and greener (audit PRD-035)
  if (!rows.length || bare) return <p className="three-group-error" role="alert">{rows.length ? `${bare} part${bare === 1 ? ' has' : 's have'} no material, so ${bare === 1 ? 'it is' : 'they are'} not in the mass.` : t('No part has a material yet.')} {t('Give every part a material, then open LCA again.')} <InfoTip about={t('the materials')}>{t('The assessment needs the mass of the whole container, so every part needs a material.')}</InfoTip></p>;
  const uses = Number(v.reuses), usesBad = !Number.isFinite(uses) || uses < 1;
  const number = (key, label, props = {}) => <label>{label}<input type="number" min="0" step="any" aria-label={label} value={v[key]} onChange={set(key)} {...props} /></label>;
  return <>
    <p className="dialog-hint">{t('Screening estimate, kg CO2e per use.')} <InfoTip about={t('the estimate')}>{t('For orientation: it is not a certified LCA. The factors are typical cradle-to-gate values and you can change them. A material with a CO2e value in the Materials library uses that.')}</InfoTip></p>
    <table className="parameter-table"><thead><tr><th>{t('Container part material')}</th><th>{t('Mass')}</th><th>{t('kg CO2e / kg')}</th></tr></thead><tbody>
      {rows.map(row => <tr key={row.name}><td>{row.name}{row.fromLibrary ? <small> {t('· from Materials library')}</small> : factors[row.name] == null && <small>{t('· typical value for {label}, check it', { label: factorFor(row.name).label })}</small>}</td><td><code>{grams(row.massKg * 1000)} g</code></td>
        <td><input type="number" min="0" step="any" aria-label={t('Emission factor for {name}', { name: row.name })} value={factors[row.name] ?? row.auto} onChange={event => setFactors(previous => ({ ...previous, [row.name]: event.target.value }))} /></td></tr>)}
    </tbody></table>
    <p className="dialog-hint">{t('Container:')} <b>{co2(result.container)}</b> {t('to make.')}</p>
    <form className="sweep-form" onSubmit={event => event.preventDefault()}>
      {number('reuses', 'Uses (refills) over its life', { step: '1', min: '1', 'aria-invalid': usesBad || undefined })}
      {number('wash', 'Washing per use (g CO2e)')}
      <label>{t('Travel by')}<select aria-label={t('Travel mode')} value={v.mode} onChange={set('mode')}>{TRAVEL_MODES.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      {number('tripKm', 'Extra trip to refill (km)')}
      {number('wasteR', 'Food wasted per refill (g)')}
    </form>
    <p className="dialog-hint">{t('Single-use alternative')}</p>
    <form className="sweep-form" onSubmit={event => event.preventDefault()}>
      {number('singleMassG', 'Packaging mass per use (g)')}
      <label>{t('Material')}<select aria-label={t('Single-use material')} value={v.singleMaterial} onChange={set('singleMaterial')}>{MATERIAL_FACTORS.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      {number('singleKm', 'Extra trip (km)')}
      {number('wasteS', 'Food wasted per purchase (g)')}
    </form>
    <table className="parameter-table"><thead><tr><th>{t('Per use')}</th><th>{t('Reusable')}</th><th>{t('Single-use')}</th></tr></thead><tbody>
      <tr><td>{t('Packaging')}</td><td><code>{co2(result.reusable.container)}</code></td><td><code>{co2(result.singleUse.packaging)}</code></td></tr>
      <tr><td>{t('Washing')}</td><td><code>{co2(result.reusable.wash)}</code></td><td><code>-</code></td></tr>
      <tr><td>{t('Extra trip')}</td><td><code>{co2(result.reusable.trip)}</code></td><td><code>{co2(result.singleUse.trip)}</code></td></tr>
      <tr><td>{t('Food waste')} <InfoTip about={t('food waste')}>{t('Food waste is counted at {FOOD_FACTOR} kg CO2e per kg. Washing, transport and food waste are the inputs the Linköping studies find can cancel a packaging saving.', { FOOD_FACTOR: FOOD_FACTOR })}</InfoTip></td><td><code>{co2(result.reusable.food)}</code></td><td><code>{co2(result.singleUse.food)}</code></td></tr>
      <tr><td><b>{t('Total')}</b></td><td><code><b>{co2(result.reusable.total)}</b></code></td><td><code><b>{co2(result.singleUse.total)}</b></code></td></tr>
    </tbody></table>
    {usesBad ? <p role="alert" className="three-group-error">{t('Give at least 1 use.')}</p> : <p role="status" className={result.better === 'reusable' ? 'dialog-hint' : 'three-group-error'}>
      {`At ${result.reuses} use${result.reuses === 1 ? '' : 's'} ${result.better === 'reusable' ? 'the reusable container' : 'single-use'} has the lower footprint.`}{' '}
      {Number.isFinite(result.breakEven) ? `It pays back after ${result.breakEven} use${result.breakEven === 1 ? '' : 's'}.` : t('It never pays back with these trip, washing and food-waste values: every use costs more than single-use.')}
    </p>}
  </>;
}

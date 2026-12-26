// Review > What if > Gallery: the variants of a model as cards, each with a picture of its solids and its figures. A variant is one value of a swept
// parameter or one saved configuration; the Studio builds them (inspect.sweep with meshes). Pure, so test-variant-gallery.mjs covers it.

import { figureTexts, partly } from './sweepValues.js';

const round = (value, digits = 4) => Number(value.toPrecision(digits));

// The figures under a card: volume, mass (only with a material, "3 of 7 bodies" when only some have one) and the overall size. With the
// document's display units (useDisplayUnits) the same units as the compare and sweep tables; without, the units most people read them in.
export function variantFigures(row, display = null) {
  if (!row?.ok) return [];
  if (display) return figureTexts(row, display);
  const out = [];
  if (Number.isFinite(row.volume)) out.push({ id: 'volume', label: 'Volume', text: `${round(row.volume * 1e6)} cm³`, value: row.volume });
  if (Number.isFinite(row.mass)) out.push({ id: 'mass', label: 'Mass', text: `${row.mass >= 1 ? `${round(row.mass)} kg` : `${round(row.mass * 1e3)} g`}${partly(row)}`, value: row.mass });
  if (Array.isArray(row.size)) out.push({ id: 'size', label: 'Size', text: `${row.size.map(v => round(v * 1e3, 3)).join(' × ')} mm`, value: row.size });
  return out;
}

// The cards of a sweep ({ parameter, rows }) or of configurations ({ sets }): { key, title, ok, pending, refused, error, warnings, figures,
// meshes }. A row may still be coming (pending: the gallery asks for one variant at a time and draws each as it lands). `now` is the
// parameter's current value, so its card is marked.
export function galleryCards(result, display = null, now = '') {
  if (!result) return [];
  const card = (item, extra) => ({ ok: Boolean(item.ok), pending: Boolean(item.pending), refused: Boolean(item.refused), warnings: item.warnings || [], measures: item.measures || {},
    error: item.ok || item.pending ? '' : (item.refused ? `refused: ${item.error}` : item.error || 'does not build'), figures: variantFigures(item, display), meshes: item.meshes || [], ...extra });
  if (Array.isArray(result.sets)) return result.sets.map((set, index) => card(set, { key: `set:${index}:${set.name}`, title: set.name, variant: { ...(set.configuration ? { configuration: set.configuration } : {}), values: set.values || {} } }));
  return (result.rows || []).map((row, index) => card(row, { key: `row:${index}:${row.value}`, title: `${result.parameter} = ${row.value}`, now: sameValue(row.value, now), variant: { values: { [result.parameter]: row.value } } }));
}
const sameValue = (a, b) => Boolean(b) && String(a).replace(/\s+/g, ' ').trim() === String(b).replace(/\s+/g, ' ').trim();

// The cards in the order asked for: as built (''), or by a figure or measure, smallest first; cards without it (failed, refused) last (EXP-056).
export function sortCards(cards, by = '') {
  if (!by) return cards;
  const key = card => {
    const found = card.figures.find(item => item.id === by);
    const value = found ? (Array.isArray(found.value) ? Math.max(...found.value) : found.value) : card.measures?.[by]?.value;
    return Number.isFinite(value) ? value : Infinity;
  };
  return [...cards].sort((a, b) => key(a) - key(b));
}

// Picking cards to compare: at most two, in the order picked; picking a third lets go of the first. A card that did not build cannot be picked.
export function pickCard(picked, card) {
  if (!card?.ok) return picked;
  if (picked.includes(card.key)) return picked.filter(key => key !== card.key);
  return [...picked, card.key].slice(-2);
}

// The last gallery of each model, kept for this visit: reopened on the same model text it shows again at once instead of rebuilding
// every variant. Any change to the model (another value, a feature edited, Apply) makes it stale. Kept in memory only: pictures are large.
const kept = new Map();
export function keepGallery(path, source, state) { if (path && typeof source === 'string') { kept.set(path, { source, ...state }); if (kept.size > 8) kept.delete(kept.keys().next().value); } }
export function keptGallery(path, source) { const found = kept.get(path); return found && found.source === source ? found : null; }

// What Apply does for a card: the configuration made current when it is saved in the file (values, suppressions, materials in one step),
// otherwise its parameter values set. { command, params } for tools.run, or null for a card that did not build.
export function applyRequest(card, configurationsInFile = false) {
  if (!card?.ok || !card.variant) return null;
  if (card.variant.configuration && configurationsInFile) return { command: 'configuration.apply', params: { name: card.variant.configuration } };
  const values = card.variant.values || {};
  return Object.keys(values).length ? { command: 'parameter.set', params: { values } } : null;
}

// Where the figures of two picked cards differ, for the line under the 3D compare: "Volume 9.571 → 18.66 cm³".
export function compareLine(first, second) {
  const after = Object.fromEntries((second?.figures || []).map(item => [item.id, item]));
  return (first?.figures || []).filter(item => after[item.id] && after[item.id].text !== item.text).map(item => `${item.label} ${item.text} → ${after[item.id].text}`);
}

// One card's frame: centred on its own solids, at the scale shared by every card, so each sits in the middle of its picture and a bigger
// variant still looks bigger. (Centred on the box of all of them, a small variant sat low in its card.)
export function cardFrame(card, shared) {
  const own = sharedFrame([card]);
  return own && shared ? { centre: own.centre, radius: shared.radius } : own;
}

// One box around every variant, so all pictures share a scale and a bigger variant looks bigger: { centre, radius } in model metres.
export function sharedFrame(cards) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (const card of cards || []) for (const mesh of card.meshes || []) for (const point of mesh.vertices || []) for (let i = 0; i < 3; i += 1) { min[i] = Math.min(min[i], point[i]); max[i] = Math.max(max[i], point[i]); }
  if (!Number.isFinite(min[0])) return null;
  const centre = min.map((value, i) => (value + max[i]) / 2);
  const radius = Math.hypot(...max.map((value, i) => value - min[i])) / 2 || 1;
  return { centre, radius };
}

// The line under the 3D compare about the colours: what the exact difference found, or why there are none.
export function differenceNote(found) {
  if (found === undefined) return 'Working out what was added and removed…';
  if (!found || !found.exact) return `No added/removed colours: ${found?.why || 'the difference could not be made'}`;
  const parts = [found.removed && 'red is removed', found.added && 'green is added'].filter(Boolean);
  const skipped = found.not_compared ? ` (${found.not_compared} repeated ${found.not_compared === 1 ? 'body' : 'bodies'} changed but cannot be coloured)` : '';   // copies of a pattern or mirror that stayed the same are no longer named (EXP-023)
  return (parts.length ? parts.join(', ') : 'no material added or removed') + skipped;
}

// A sweep or a compare asked for one variant at a time (EXP-021): `onRow(result so far, done, total)` after each, so the screen draws each
// card or row as it lands and shows "4 of 12"; `stopped()` is asked before each, so Stop ends the run after the variant being built. The
// rows not built yet are in the result as { pending: true }. Returns the whole result ({ parameter, rows, failed, refused } or { sets }),
// with `stopped: true` when it was stopped.
export async function buildOneByOne(sweep, params, { onRow = () => {}, stopped = () => false } = {}) {
  const sets = Array.isArray(params.sets), items = sets ? params.sets : params.values || [];
  const done = items.map(item => (sets ? { name: item.name, pending: true } : { value: item, pending: true }));
  const shape = () => (sets ? { sets: done.slice() } : { parameter: params.parameter, rows: done.slice(), failed: done.filter(row => !row.ok && !row.pending && !row.refused).length, refused: done.filter(row => row.refused).length });
  let index = 0;
  for (; index < items.length; index += 1) {
    if (stopped()) break;
    const got = await sweep(sets ? { ...params, sets: [items[index]] } : { ...params, values: [items[index]] });
    done[index] = (sets ? got?.sets : got?.rows)?.[0] || { ...done[index], pending: false, ok: false, error: 'no answer' };
    onRow(shape(), index + 1, items.length);
  }
  const out = shape();
  if (index < items.length) { out.stopped = true; if (sets) out.sets = out.sets.filter(row => !row.pending); else out.rows = out.rows.filter(row => !row.pending); }
  return out;
}

// "Save as configuration" on a swept card (EXP-053): the configuration rows with a new row holding the model's values with the card's value
// in place. The name is the parameter and value ("tableLength 1.2 m"), made unique. { rows, name } or null for a card that is not a sweep.
export function configurationFrom(card, parameters = [], configs = []) {
  const values = card?.variant?.values || {};
  if (!card?.ok || card.variant?.configuration || !Object.keys(values).length) return null;
  const base = Object.fromEntries(parameters.filter(row => row.default).map(row => [row.name, row.default]));
  const [name, value] = Object.entries(values)[0];
  let label = `${name} ${value}`.slice(0, 36), n = 2;
  while (configs.some(row => row.name === label)) label = `${`${name} ${value}`.slice(0, 33)} ${n++}`;
  return { name: label, rows: [...configs, { name: label, values: { ...base, ...values } }] };
}

// Designs handed to the gallery by another page (Optimise > Show in gallery, OPT-045): the mt-open-gallery detail
// { source: 'values', variants: [{ label, values: { parameter: 'value unit' } }] }. Keeps at most `max`, drops a design with no values,
// and makes each label its own ("Design 12", "Design 12 (2)") so the cards and Compare tell them apart.
export function handedDesigns(initial, max = 12) {
  if (initial?.source !== 'values' || !Array.isArray(initial.variants)) return [];
  const seen = new Set(), out = [];
  for (const [index, row] of initial.variants.entries()) {
    const values = Object.fromEntries(Object.entries(row?.values || {}).filter(([name, value]) => /^[A-Za-z_]\w*$/.test(name) && String(value ?? '').trim()).map(([name, value]) => [name, String(value).trim()]));
    if (!Object.keys(values).length) continue;
    let label = String(row?.label || `Design ${index + 1}`).trim().slice(0, 40), n = 2;
    while (seen.has(label)) label = `${String(row?.label || 'Design').trim().slice(0, 34)} (${n++})`;
    seen.add(label); out.push({ label, values });
    if (out.length >= max) break;
  }
  return out;
}

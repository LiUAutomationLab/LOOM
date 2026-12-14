// Explore > Gallery: the variants of a model as cards, each with a picture of its solids and its figures. A variant is one value of a swept
// parameter or one saved configuration; the Studio builds them (inspect.sweep with meshes). Pure, so test-variant-gallery.mjs covers it.

const round = (value, digits = 4) => Number(value.toPrecision(digits));

// The figures under a card: volume, mass (only with a material) and the overall size, in the units most people read them in.
export function variantFigures(row) {
  if (!row?.ok) return [];
  const out = [];
  if (Number.isFinite(row.volume)) out.push({ id: 'volume', label: 'Volume', text: `${round(row.volume * 1e6)} cm³`, value: row.volume });
  if (Number.isFinite(row.mass)) out.push({ id: 'mass', label: 'Mass', text: row.mass >= 1 ? `${round(row.mass)} kg` : `${round(row.mass * 1e3)} g`, value: row.mass });
  if (Array.isArray(row.size)) out.push({ id: 'size', label: 'Size', text: `${row.size.map(v => round(v * 1e3, 3)).join(' × ')} mm`, value: row.size });
  return out;
}

// The cards of a sweep ({ parameter, rows }) or of configurations ({ sets }): { key, title, ok, error, figures, meshes }.
export function galleryCards(result) {
  if (!result) return [];
  if (Array.isArray(result.sets)) return result.sets.map((set, index) => ({ key: `set:${index}:${set.name}`, title: set.name, ok: Boolean(set.ok), error: set.ok ? '' : (set.error || 'does not build'), figures: variantFigures(set), meshes: set.meshes || [], variant: { ...(set.configuration ? { configuration: set.configuration } : {}), values: set.values || {} } }));
  return (result.rows || []).map((row, index) => ({ key: `row:${index}:${row.value}`, title: `${result.parameter} = ${row.value}`, ok: Boolean(row.ok), error: row.ok ? '' : (row.error || 'does not build'), figures: variantFigures(row), meshes: row.meshes || [], variant: { values: { [result.parameter]: row.value } } }));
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
  const skipped = found.not_compared ? ` (${found.not_compared} bodies without a recorded build not compared)` : '';
  return (parts.length ? parts.join(', ') : 'no material added or removed') + skipped;
}

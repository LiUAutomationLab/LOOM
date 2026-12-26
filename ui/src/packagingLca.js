// A screening life cycle assessment for a reusable container against single-use packaging, in kg CO2e per use.
// It follows what Jimenez Romanillos et al. (Linkoping, 2024-2026) say decides whether packaging-free is greener: how often the
// container is reused, how far the shopper travels for it, and how much food is wasted. The emission factors are typical
// cradle-to-gate values for orientation only, and every one can be overridden in the dialog; this is not a certified LCA.

// kg CO2e per kg of material (cradle to gate, typical literature values, rounded).
export const MATERIAL_FACTORS = [
  { id: 'pet', label: 'PET plastic', match: /pet\b|polyethylene terephthalate/i, factor: 2.2 },
  { id: 'petg', label: 'PETG plastic', match: /petg/i, factor: 3.0 },
  { id: 'pc', label: 'Polycarbonate (PC)', match: /polycarbonate|\bpc\b/i, factor: 5.0 },
  { id: 'nylon', label: 'Nylon (PA)', match: /nylon|polyamide|\bpa\s?\d/i, factor: 7.0 },
  { id: 'composite', label: 'Fibre composite', match: /fibre|fiber|gfrp|cfrp|composite/i, factor: 8.0 },
  { id: 'hdpe', label: 'HDPE / PE plastic', match: /hdpe|\bpe\b|polyethylene/i, factor: 1.9 },
  { id: 'pp', label: 'Polypropylene (PP)', match: /\bpp\b|polypropylene/i, factor: 1.9 },
  { id: 'abs', label: 'ABS plastic', match: /abs/i, factor: 3.8 },
  { id: 'glass', label: 'Glass', match: /glass/i, factor: 1.1 },
  { id: 'steel', label: 'Steel', match: /steel|iron/i, factor: 2.3 },
  { id: 'stainless', label: 'Stainless steel', match: /stainless/i, factor: 4.5 },
  { id: 'aluminium', label: 'Aluminium', match: /alumin/i, factor: 8.2 },
  { id: 'paper', label: 'Paper / cardboard', match: /paper|card|pulp/i, factor: 1.0 },
  { id: 'wood', label: 'Wood', match: /wood|timber|bamboo/i, factor: 0.4 },
  { id: 'other', label: 'Other material', match: /./, factor: 2.5 },
];

export const TRAVEL_MODES = [
  { id: 'car', label: 'Car', factor: 0.17 },
  { id: 'bus', label: 'Bus', factor: 0.09 },
  { id: 'bike', label: 'Bike or walking', factor: 0 },
];

export const FOOD_FACTOR = 2.5;   // kg CO2e per kg of food wasted, a mixed-grocery average

// The factor row for a model material name: stainless before steel, ABS before PP, so the more specific name wins.
export function factorFor(name) {
  // composites before glass (Glass Fibre Epoxy is not glass), PETG before PET, nylon and PC before the rest (audit PRD-033)
  const order = ['composite', 'stainless', 'abs', 'petg', 'pet', 'pc', 'nylon', 'hdpe', 'pp', 'glass', 'steel', 'aluminium', 'paper', 'wood', 'other'];
  for (const id of order) { const row = MATERIAL_FACTORS.find(item => item.id === id); if (row.match.test(String(name || ''))) return row; }
  return MATERIAL_FACTORS[MATERIAL_FACTORS.length - 1];
}

const num = value => (Number.isFinite(Number(value)) ? Number(value) : 0);

// parts: [{ name, massKg, factor }]. Everything else is a plain number in the units named.
export function packagingLca(input) {
  const parts = (input.parts || []).map(part => ({ ...part, co2e: num(part.massKg) * num(part.factor) }));
  const container = parts.reduce((sum, part) => sum + part.co2e, 0);
  const reuses = Math.max(1, Math.round(num(input.reuses)));   // the dialog refuses fewer than 1 before it gets here (LcaView)
  const trip = num(input.tripKm) * num(input.tripFactor), singleTrip = num(input.singleTripKm) * num(input.tripFactor);
  const foodReusable = num(input.wasteReusableKg) * FOOD_FACTOR, foodSingle = num(input.wasteSingleKg) * FOOD_FACTOR;
  const single = num(input.singleMassG) / 1000 * num(input.singleFactor);
  const reusable = { container: container / reuses, wash: num(input.washKg), trip, food: foodReusable };
  reusable.total = reusable.container + reusable.wash + reusable.trip + reusable.food;
  const singleUse = { packaging: single, trip: singleTrip, food: foodSingle, total: single + singleTrip + foodSingle };
  // reuses until the container's one-off footprint is paid back by what each use saves; never when a use costs more than single-use
  const saving = singleUse.total - (reusable.wash + reusable.trip + reusable.food);
  const breakEven = container <= 0 ? 1 : saving > 0 ? Math.max(1, Math.ceil(container / saving)) : Infinity;
  return { parts, container, reuses, reusable, singleUse, saving, breakEven, better: reusable.total < singleUse.total ? 'reusable' : 'single-use' };
}

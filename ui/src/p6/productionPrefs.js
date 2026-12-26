// Production choices that every Make output uses (Production audit 2026-12-18, P2): the shop profile (Specs/shop.json) and how many products
// are made, and the milling options of the G-code. Kept in this browser; sent with each export as the query the server reads.
const KEY = 'mt-studio.production.v1';
export const CAM_DEFAULTS = { post: 'generic', tool: 6, spindle: 0, stepdown: 2, stepover: 0.4, feed: 800, plunge: 200, tabs: 3, tabheight: 1, through: 0.3 };
export const POSTS = [['generic', 'Generic (ISO, T1 M6)'], ['fanuc', 'Fanuc'], ['haas', 'Haas'], ['linuxcnc', 'LinuxCNC'], ['grbl', 'GRBL (no tool change)']];
export const LCA_DEFAULTS = { distance_km: 500, mode: 'truck', eol: 'default' };   // the footprint's transport and end of life (Specs/lca.json factors)
export const MODES = [['truck', 'Truck'], ['van', 'Van'], ['rail', 'Rail'], ['sea', 'Sea'], ['air', 'Air']];
export const EOL = [['default', 'Usual for each material'], ['recycle', 'All recycled'], ['incinerate', 'All burnt'], ['landfill', 'All landfilled']];
const DEFAULTS = { shop: 'default', quantity: 1, cam: CAM_DEFAULTS, lca: LCA_DEFAULTS };

export function readProduction(storage = globalThis.localStorage) {
  try {
    const saved = JSON.parse(storage?.getItem(KEY) || '{}');
    return { ...DEFAULTS, ...saved, cam: { ...CAM_DEFAULTS, ...(saved.cam || {}) }, lca: { ...LCA_DEFAULTS, ...(saved.lca || {}) } };
  } catch { return { ...DEFAULTS, cam: { ...CAM_DEFAULTS }, lca: { ...LCA_DEFAULTS } }; }
}

export function saveProduction(value, storage = globalThis.localStorage) {
  const lca = { ...LCA_DEFAULTS, ...(value.lca || {}) };
  lca.distance_km = Math.max(0, Number(lca.distance_km) || 0);
  const clean = { shop: String(value.shop || 'default'), quantity: Math.max(1, Math.round(Number(value.quantity) || 1)), cam: { ...CAM_DEFAULTS, ...(value.cam || {}) }, lca };
  try { storage?.setItem(KEY, JSON.stringify(clean)); } catch { /* private mode: kept for this page only */ }
  return clean;
}

// The formats that read the shop and the quantity, and those that read the milling options.
const SHOP_FORMATS = new Set(['build', 'buy', 'steps', 'nestbest', 'workorders', 'traveller', 'lca', 'cost', 'cutplan', 'nest', 'nestcsv', 'kerfdxf', 'dxf', 'route', 'camgcode', 'camsim', 'camsetup']);
const BATCH_FORMATS = new Set(['build', 'buy', 'steps', 'nestbest', 'workorders', 'traveller', 'lca', 'cost', 'cutplan', 'nest', 'nestcsv', 'route']);

export const CAM_FORMATS = new Set(['camgcode', 'camsim', 'camsetup']);   // the milling outputs: all read the Milling options

export function productionQuery(format, value = readProduction()) {
  const query = {};
  if (SHOP_FORMATS.has(format) && value.shop && value.shop !== 'default') query.shop = value.shop;
  if (BATCH_FORMATS.has(format) && value.quantity > 1) query.quantity = String(value.quantity);
  if (format === 'lca') for (const [key, chosen] of Object.entries(value.lca || {})) if (chosen !== '' && chosen !== LCA_DEFAULTS[key]) query[key] = String(chosen);
  if (CAM_FORMATS.has(format)) for (const [key, number] of Object.entries(value.cam || {})) if (number !== '' && number !== CAM_DEFAULTS[key]) query[key] = String(number);
  return query;
}

// A G-code program as polylines for a top view: rapid moves apart from cutting moves, arcs (G2/G3 with I J) as short steps.
export function gcodePaths(text) {
  const cuts = [], rapids = [];
  let x = 0, y = 0, z = 0, mode = 0, line = null;
  const push = (list, points) => { if (points.length > 1) list.push(points); };
  for (const raw of String(text || '').split('\n')) {
    const code = raw.replace(/\(.*?\)/g, '').trim().toUpperCase();
    if (!code) continue;
    const word = letter => { const m = new RegExp(`${letter}(-?[0-9.]+)`).exec(code); return m ? Number(m[1]) : null; };
    const g = /\bG0?([0-3])\b/.exec(code);
    if (g) mode = Number(g[1]);
    const nx = word('X') ?? x, ny = word('Y') ?? y, nz = word('Z') ?? z;
    if (nx === x && ny === y) { z = nz; continue; }
    if (mode === 0) { if (line) { push(cuts, line); line = null; } rapids.push([[x, y], [nx, ny]]); }
    else {
      if (!line) line = [[x, y]];
      if (mode === 2 || mode === 3) {
        const cx = x + (word('I') ?? 0), cy = y + (word('J') ?? 0), r = Math.hypot(x - cx, y - cy);
        let a0 = Math.atan2(y - cy, x - cx), a1 = Math.atan2(ny - cy, nx - cx);
        if (mode === 2 && a1 >= a0) a1 -= 2 * Math.PI;
        if (mode === 3 && a1 <= a0) a1 += 2 * Math.PI;
        const steps = Math.max(4, Math.ceil(Math.abs(a1 - a0) / 0.2));
        for (let k = 1; k <= steps; k++) { const a = a0 + (a1 - a0) * k / steps; line.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); }
      } else line.push([nx, ny]);
    }
    x = nx; y = ny; z = nz;
  }
  if (line) push(cuts, line);
  return { cuts, rapids };
}

// A CSV text as rows of cells (quotes as Python's csv writes them), with the comment lines ("# ...") apart.
export function parseCsv(text) {
  const rows = [], notes = [];
  for (const raw of String(text || '').split(/\r?\n/)) {
    if (!raw.trim()) continue;
    const cells = []; let cell = '', quoted = false;
    for (let i = 0; i < raw.length; i++) {
      const c = raw[i];
      if (quoted) { if (c === '"' && raw[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c; }
      else if (c === '"') quoted = true; else if (c === ',') { cells.push(cell); cell = ''; } else cell += c;
    }
    cells.push(cell);
    if (cells[0].startsWith('#')) notes.push(cells.join(',').replace(/^#\s*/, '')); else rows.push(cells);
  }
  return { header: rows[0] || [], rows: rows.slice(1), notes };
}

// The slicer's grams, or its cm3 weighed with the part's own material when the slicer's filament has no density (PrusaSlicer's default)
export function filamentText(sliced, mass) {
  if (sliced.filament_g != null) return `${sliced.filament_g.toFixed(1)} g`;
  const density = mass?.total_mass_kg && mass?.total_volume_m3 ? mass.total_mass_kg / mass.total_volume_m3 / 1000 : null;   // g per cm3
  return density ? `${(sliced.filament_cm3 * density).toFixed(1)} g (${sliced.filament_cm3.toFixed(1)} cm3 at the part's ${density.toFixed(2)} g/cm3)` : `${sliced.filament_cm3.toFixed(1)} cm3`;
}

// The figures the milling simulation writes on its picture (data-summary), or null.
export function simSummary(svg) {
  const found = /data-summary='([^']*)'/.exec(String(svg || ''));
  try { return found ? JSON.parse(found[1]) : null; } catch { return null; }
}

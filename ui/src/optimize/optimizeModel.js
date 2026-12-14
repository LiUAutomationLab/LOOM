// Pure helpers for the Optimise workspace: default studies, table columns, statistics and chart scales.

export const DOE_METHODS = [['latin_hypercube', 'Latin hypercube'], ['sobol', 'Sobol sequence'], ['halton', 'Halton sequence'], ['random', 'Random'],
  ['full_factorial', 'Full factorial'], ['central_composite', 'Central composite (face-centred)']];
export const ALGORITHMS = [['nsga2', 'NSGA-II (single or multi-objective)'], ['surrogate', 'Response surface + verify (few evaluations)'],
  ['simplex', 'Simplex (one objective, local)'], ['random_search', 'Random search'], ['none', 'None (DOE only)']];
export const ALGORITHM_NOTES = {
  nsga2: 'A genetic algorithm. Robust, finds the whole trade-off between several objectives, needs many evaluations.',
  surrogate: 'Fits response surfaces to the designs so far, searches them, and builds only the most promising designs. Good when each design is slow to build.',
  simplex: 'Nelder-Mead from the best DOE design. Fast for one smooth objective; it can stop in a local optimum.',
  random_search: 'Random designs: the baseline any optimiser should beat.',
  none: 'The run stops after the DOE. Use it to study the design space: sensitivity, correlation and response surfaces.',
};
export const SOBOL_MAX_VARIABLES = 10;

/** How many designs the DOE builds: the grid methods fix the number themselves (the server does the same sum). */
export function doeCount(study) {
  const n = study.variables.length || 1, samples = Number(study.doe.samples) || 0;
  if (study.doe.method === 'full_factorial') return Math.max(2, Math.round(samples ** (1 / n))) ** n;
  if (study.doe.method === 'central_composite') return 2 ** n + 2 * n + 1;
  return samples;
}
export function totalDesigns(study) { return doeCount(study) + (study.algorithm.method === 'none' ? 0 : Number(study.algorithm.budget) || 0); }
export function sourceLabel(d) { return d.kind === 'doe' ? 'DOE' : d.kind === 'verify' ? 'Check' : `Gen ${d.generation}`; }

/** A first study for a model: its first three numeric parameters, minimise mass. */
export function defaultStudy(info, sourcePath) {
  const variables = (info.parameters || []).slice(0, 3).map(p => {
    let low = p.minimum, high = p.maximum;
    if (high / Math.max(low, 1e-12) > 20 || high - low > 20 * Math.abs(p.default)) { low = p.default * 0.5; high = p.default * 1.5; }   // a huge declared domain is no use as a search range
    if (p.kind === 'int') { low = Math.max(p.minimum, Math.ceil(low)); high = Math.min(p.maximum, Math.floor(high)); }
    return { name: p.label.replace(/[^A-Za-z0-9_]/g, '_'), target: p.id, low, high, kind: p.kind, baseline: p.default };
  }).filter(v => v.high > v.low);
  return {
    name: 'Study 1', model: sourcePath, variables, derived: [], constraints: [],
    objectives: [{ response: 'mass_kg', goal: 'min' }],
    doe: { method: 'latin_hypercube', samples: 20, seed: 1 },
    algorithm: { method: 'nsga2', budget: 100, population: 20, seed: 1 },
  };
}

/** Names a goal can use: the measured responses, numbers the model put on its output ports in the last run (out_*), and the calculations. */
export function responseNames(study, info, designs = []) {
  const base = (info?.responses || []).map(r => r.name);
  const ports = [...new Set(designs.flatMap(d => Object.keys(d.outputs || {}).filter(k => k.startsWith('out_'))))];
  return [...new Set([...base, ...ports, ...(study.derived || []).map(d => d.name).filter(Boolean)])];
}

/** Problems that would make the server refuse the study, phrased for the person editing it. */
export function studyProblems(study) {
  const out = [], id = /^[A-Za-z_][A-Za-z0-9_]*$/, names = new Set();
  if (!study.variables.length) out.push('Add at least one design variable.');
  for (const v of study.variables) {
    if (!id.test(v.name)) out.push(`Variable name “${v.name}” must be letters, digits and underscores.`);
    if (names.has(v.name)) out.push(`Name “${v.name}” is used twice.`);
    names.add(v.name);
    if (!(Number(v.low) < Number(v.high))) out.push(`${v.name}: the lower bound must be below the upper bound.`);
  }
  for (const d of study.derived || []) {
    if (!id.test(d.name)) out.push(`Derived response name “${d.name}” must be letters, digits and underscores.`);
    if (!d.expression?.trim()) out.push(`${d.name}: write an expression.`);
  }
  if (!study.objectives.length) out.push('Choose at least one objective.');
  if (study.algorithm.method === 'simplex' && study.objectives.length > 1) out.push('The simplex optimiser handles one objective. Use NSGA-II or Response surface + verify for several.');
  if (study.doe.method === 'sobol' && study.variables.length > SOBOL_MAX_VARIABLES) out.push(`The Sobol sequence supports up to ${SOBOL_MAX_VARIABLES} variables. Use Halton or Latin hypercube.`);
  if (doeCount(study) > 20000) out.push(`This DOE would build ${doeCount(study)} designs. Use fewer variables or a sampling method.`);
  return out;
}

export function columns(study) {
  return [
    { key: 'id', label: '#', group: 'meta' }, { key: 'kind', label: 'Source', group: 'meta' },
    ...study.variables.map(v => ({ key: 'in:' + v.name, label: v.name, group: 'input' })),
    ...(study.responses || []).map(r => ({ key: 'out:' + r, label: r, group: 'output' })),
  ];
}

export function valueOf(design, key) {
  if (key.startsWith('in:')) return design.inputs[key.slice(3)];
  if (key.startsWith('out:')) return design.outputs?.[key.slice(4)] ?? null;
  return design[key];
}

/** The class decides colour and shape, so identity never rests on colour alone. */
export function designClass(d) {
  if (d.status !== 'ok') return 'failed';
  if (d.pareto_rank === 0 && d.feasible) return 'front';
  return d.feasible ? 'feasible' : 'infeasible';
}
export const CLASS_LABEL = { front: 'Pareto front', feasible: 'Feasible', infeasible: 'Infeasible', failed: 'Failed' };

/** {parameter name: "value unit"} for a design, in the form the MT configuration editor takes. */
export function designAssignments(study, design, info) {
  const out = {};
  for (const v of study.variables) {
    const p = (info?.parameters || []).find(x => x.id === v.target);
    if (!p || !Number.isFinite(design.inputs[v.name])) continue;
    const value = v.kind === 'int' ? Math.round(design.inputs[v.name]) : Number(design.inputs[v.name].toPrecision(6));
    out[p.label] = `${value}${p.unit ? ' ' + p.unit : ''}`;
  }
  return out;
}

export function numericKeys(study) { return columns(study).filter(c => c.group !== 'meta').map(c => c.key); }

export function extent(values) {
  const v = values.filter(x => Number.isFinite(x));
  if (!v.length) return [0, 1];
  let lo = Math.min(...v), hi = Math.max(...v);
  if (lo === hi) { const pad = Math.abs(lo) * 0.05 || 1; lo -= pad; hi += pad; }
  return [lo, hi];
}

export function niceTicks(lo, hi, count = 5) {
  const span = hi - lo, raw = span / count, mag = 10 ** Math.floor(Math.log10(raw)), norm = raw / mag;
  const step = (norm >= 5 ? 5 : norm >= 2 ? 2 : 1) * mag, start = Math.ceil(lo / step) * step, out = [];
  for (let t = start; t <= hi + step * 1e-9; t += step) out.push(Math.abs(t) < step * 1e-9 ? 0 : t);
  return out;
}

export function formatNumber(x) {
  if (x === null || x === undefined || !Number.isFinite(x)) return '–';
  const a = Math.abs(x);
  if (a !== 0 && (a >= 1e5 || a < 1e-3)) return x.toExponential(2);
  return String(Number(x.toPrecision(4)));
}

export function pearson(a, b) {
  const pairs = a.map((x, i) => [x, b[i]]).filter(([x, y]) => Number.isFinite(x) && Number.isFinite(y));
  const n = pairs.length;
  if (n < 3) return null;
  const mx = pairs.reduce((s, p) => s + p[0], 0) / n, my = pairs.reduce((s, p) => s + p[1], 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (const [x, y] of pairs) { sxy += (x - mx) * (y - my); sxx += (x - mx) ** 2; syy += (y - my) ** 2; }
  return sxx && syy ? sxy / Math.sqrt(sxx * syy) : null;
}

/** Best objective so far after each design, for the convergence chart (objective in its own goal direction). */
export function bestSoFar(designs, response, goal) {
  let best = null;
  return designs.map(d => {
    const v = d.status === 'ok' && d.feasible ? d.outputs?.[response] : null;
    if (Number.isFinite(v) && (best === null || (goal === 'max' ? v > best : v < best))) best = v;
    return best;
  });
}

/** The best feasible design: for one objective its optimum; for several, the one nearest the ideal after scaling each to 0..1. */
export function bestDesign(designs, study) {
  const pool = designs.filter(d => d.status === 'ok' && d.feasible && d.objectives.every(Number.isFinite));
  if (!pool.length) return null;
  const spans = study.objectives.map((_, k) => extent(pool.map(d => d.objectives[k])));   // objectives are stored as minimisation values
  const score = d => d.objectives.reduce((sum, v, k) => sum + ((v - spans[k][0]) / ((spans[k][1] - spans[k][0]) || 1)) ** 2, 0);
  return pool.reduce((a, b) => (score(b) < score(a) ? b : a));
}

/** How much of a response's variation each variable explains on its own, and the shape of that effect.

    The designs are grouped by the variable (by value when it takes few values, else into equal-sized groups in rising order);
    `share` is the variation between the group means as a share of all variation (the correlation ratio, corrected for the
    number of groups so that pure noise scores about 0). `effect` is the group means: the main-effect curve.
    Returns null with too few designs; rows are sorted strongest first. */
export function sensitivity(study, designs, response) {
  const rows = designs.filter(d => d.status === 'ok' && Number.isFinite(d.outputs?.[response]) && study.variables.every(v => Number.isFinite(d.inputs[v.name])));
  const n = rows.length;
  if (n < 6) return null;
  const mean = rows.reduce((s, d) => s + d.outputs[response], 0) / n;
  const total = rows.reduce((s, d) => s + (d.outputs[response] - mean) ** 2, 0);
  const out = study.variables.map(v => {
    const pairs = rows.map(d => [d.inputs[v.name], d.outputs[response]]).sort((a, b) => a[0] - b[0]);
    const distinct = [...new Set(pairs.map(p => p[0]))];
    const want = Math.max(3, Math.min(6, Math.floor(n / 4)));
    let groups;
    if (distinct.length <= want) groups = distinct.map(x => pairs.filter(p => p[0] === x));
    else groups = Array.from({ length: want }, (_, g) => pairs.slice(Math.round(g * n / want), Math.round((g + 1) * n / want)));
    groups = groups.filter(g => g.length);
    const effect = groups.map(g => ({ x: g.reduce((s, p) => s + p[0], 0) / g.length, y: g.reduce((s, p) => s + p[1], 0) / g.length, n: g.length }));
    const between = effect.reduce((s, e) => s + e.n * (e.y - mean) ** 2, 0);
    const raw = total > 0 ? between / total : 0, k = groups.length;
    const share = total > 0 && n > k ? Math.max(0, 1 - (1 - raw) * (n - 1) / (n - k)) : 0;
    const change = effect.length > 1 ? effect[effect.length - 1].y - effect[0].y : 0;
    const steps = effect.slice(1).map((e, i) => e.y - effect[i].y);
    return { name: v.name, share, effect, change, steady: steps.every(s => s >= 0) || steps.every(s => s <= 0) };
  });
  return { response, count: n, rows: out.sort((a, b) => b.share - a.share) };
}

/** What a sensitivity row says in words. A weak or wavering effect is not given a direction. */
export function trendText(row) {
  if (row.share < 0.05) return 'no clear effect';
  if (!row.steady) return 'goes up and down (see the curve)';
  return `${row.change > 0 ? 'rises' : 'falls'} by about ${formatNumber(Math.abs(row.change))}`;
}

const csvCell = value => {
  if (value === null || value === undefined || (typeof value === 'number' && !Number.isFinite(value))) return '';
  const text = String(value);
  return /[",\n\r]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
};

/** The design table as CSV: every design, every input, every response the run recorded. Numbers keep full precision. */
export function designsCsv(study, designs) {
  const inputs = study.variables.map(v => v.name);
  const outputs = [...new Set([...(study.responses || []), ...designs.flatMap(d => Object.keys(d.outputs || {}))])];
  const head = ['design', 'source', 'generation', 'status', 'class', 'feasible', 'pareto_rank', ...inputs, ...outputs, 'error'];
  const lines = designs.map(d => [d.id, sourceLabel(d), d.generation, d.status, CLASS_LABEL[designClass(d)], d.feasible ? 'yes' : 'no', d.pareto_rank,
    ...inputs.map(k => d.inputs[k]), ...outputs.map(k => d.outputs?.[k]), d.error || ''].map(csvCell).join(','));
  return [head.map(csvCell).join(','), ...lines].join('\r\n') + '\r\n';
}

/** A file name stem for exports: model, study and run. */
export function exportName(sourcePath, study, runId) {
  const clean = text => String(text || '').replace(/\.mt$/i, '').replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '');
  return [clean(sourcePath.split('/').pop()), clean(study.name), runId].filter(Boolean).join('-');
}

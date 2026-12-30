// Pure helpers for the Optimise workspace: default studies, table columns, statistics and chart scales.
import { t } from '../i18n/index.js';

export const DOE_METHODS = [['latin_hypercube', 'Latin hypercube'], ['sobol', 'Sobol sequence'], ['halton', 'Halton sequence'], ['random', 'Random'],
  ['full_factorial', 'Full factorial'], ['central_composite', 'Central composite (face-centred)']];
export const ALGORITHMS = [['auto', 'Automatic (chooses for you)'], ['nsga2', 'NSGA-II (single or multi-objective)'], ['surrogate', 'Response surface + verify (few evaluations)'],
  ['simplex', 'Simplex (one objective, local)'], ['cmaes', 'CMA-ES (one objective, many variables)'], ['slsqp', 'Gradient, SLSQP (one objective, smooth)'],
  ['random_search', 'Random search'], ['none', 'None (DOE only)']];
export const ALGORITHM_NOTES = {
  auto: 'Picks after the DOE, from how many goals and variables there are and how long a design takes: a response surface for slow designs, NSGA-II for several goals, the simplex or CMA-ES for one.',
  nsga2: 'A genetic algorithm. Robust, finds the whole trade-off between several objectives, needs many evaluations. With three goals or more it keeps the front spread (NSGA-III).',
  surrogate: 'Fits response surfaces to the designs so far and builds only the most promising designs (for one goal, where a Gaussian process expects the most gain). Good when each design is slow to build.',
  simplex: 'Nelder-Mead from the best DOE design. Fast for one smooth objective; it can stop in a local optimum.',
  cmaes: 'A cloud of designs that learns which directions pay. One objective; copes with many variables and a bumpy response.',
  slsqp: 'Follows the slope, measured by building each variable 1 % further. One smooth objective, few variables; limits are kept exactly.',
  random_search: 'Random designs: the baseline any optimiser should beat.',
  none: 'The run stops after the DOE. Use it to study the design space: sensitivity, correlation and response surfaces.',
};
export const ONE_GOAL = new Set(['simplex', 'cmaes', 'slsqp']);
/** DOE methods that give the same points whatever the seed: the seed field is hidden for them (OPT-009). */
export const SEEDLESS = new Set(['halton', 'sobol', 'full_factorial', 'central_composite']);
export const MAX_DESIGNS = 5000;
/** Units a limit can be written in, by the response's SI unit (OPT-029). Factor: one of the unit in SI. */
export const LIMIT_UNITS = {
  m: [['mm', 1e-3], ['cm', 1e-2], ['m', 1]], kg: [['g', 1e-3], ['kg', 1], ['t', 1e3]], m3: [['mm3', 1e-9], ['cm3', 1e-6], ['l', 1e-3], ['m3', 1]],
  m2: [['mm2', 1e-6], ['cm2', 1e-4], ['m2', 1]], 'kg m2': [['g mm2', 1e-9], ['kg m2', 1]],
};
export function unitsFor(siUnit) { return LIMIT_UNITS[siUnit] || null; }
export function inSi(value, unit, siUnit) {
  const found = (LIMIT_UNITS[siUnit] || []).find(([name]) => name === unit);
  return found ? Number(value) * found[1] : Number(value);
}
export const SOBOL_MAX_VARIABLES = 10;

/** The values a variable can take when it has only a few (whole numbers, a set, a choice), else null (as doe.levels on the server). */
export function levels(v) {
  if (v.kind === 'int') { const out = []; for (let x = Math.ceil(Number(v.low)); x <= Math.floor(Number(v.high)); x += 1) out.push(x); return out; }
  if (v.kind === 'set') return [...(v.values || [])].map(Number).filter(Number.isFinite).sort((a, b) => a - b);
  if (v.kind === 'choice') return (v.options || []).map((_, i) => i);
  return null;
}

/** How many designs the DOE builds: the grid methods fix the number themselves (the server does the same sum). */
export function doeCount(study) {
  const n = study.variables.length || 1, samples = Number(study.doe.samples) || 0;
  if (study.doe.method === 'full_factorial') {
    const per = Math.max(2, Math.round(samples ** (1 / n)));
    return study.variables.reduce((product, v) => product * Math.min(per, levels(v)?.length ?? per), 1);
  }
  if (study.doe.method === 'central_composite') return 2 ** n + 2 * n + 1;
  if (study.variables.length && study.variables.every(v => levels(v))) return Math.min(samples, study.variables.reduce((p, v) => p * levels(v).length, 1));   // repeats are not built
  return samples;
}
export function totalDesigns(study) { return doeCount(study) + (study.algorithm.method === 'none' ? 0 : Number(study.algorithm.budget) || 0); }
export function sourceLabel(d) { return d.kind === 'doe' ? 'DOE' : d.kind === 'verify' ? 'Check' : d.kind === 'start' ? 'Start' : `Gen ${d.generation}`; }

/** A search range for a parameter: its own domain when that is narrow enough to search, else half to one and a half times the default, always
    inside the domain (OPT-010); a default of 0 or below uses a share of the domain around it, so it is not left out (OPT-011). */
export function startRange(p) {
  let low = p.minimum, high = p.maximum;
  const span = high - low, wide = high / Math.max(Math.abs(low), 1e-12) > 20 || span > 20 * Math.abs(p.default) || !Number.isFinite(span);
  if (wide) {
    if (p.default > 0) { low = p.default * 0.5; high = p.default * 1.5; }
    else { const reach = Number.isFinite(span) && span > 0 ? span / 10 : Math.max(1, Math.abs(p.default)); low = p.default - reach; high = p.default + reach; }
  }
  if (p.declared !== false) { low = Math.max(low, p.minimum); high = Math.min(high, p.maximum); }
  if (p.kind === 'int') { low = Math.ceil(low); high = Math.floor(high); }
  return [low, high];
}

/** A first study for a model: its first three numeric parameters, minimise mass. */
export function defaultStudy(info, sourcePath) {
  const variables = (info.parameters || []).map(p => {
    const [low, high] = startRange(p);
    return { name: p.label.replace(/[^A-Za-z0-9_]/g, '_'), target: p.id, low, high, kind: p.kind, baseline: Math.min(Math.max(p.default, low), high) };
  }).filter(v => v.high > v.low).slice(0, 3);
  return {
    name: 'Study 1', model: sourcePath, variables, derived: [], constraints: [],
    objectives: [{ response: 'mass_kg', goal: 'min' }],
    doe: { method: 'latin_hypercube', samples: 20, seed: 1 },
    algorithm: { method: 'nsga2', budget: 100, population: 20, seed: 1 },
  };
}

/** Names a goal can use: the measured responses, numbers the model put on its output ports in the last run (out_*), and the calculations. */
export function responseNames(study, info, designs = []) {
  return responseGroups(study, info, designs).flatMap(g => g.rows.map(r => r.name));
}

/** The responses grouped by where they come from and what they cost per design (OPT-064, P5): geometry (free once built), part against part
    (slower), the model's own outputs, calculations, and the Studio's checks with their seconds. */
export function responseGroups(study, info, designs = []) {
  const rows = info?.responses || [];
  const ports = [...new Set([...designs.flatMap(d => Object.keys(d.outputs || {}).filter(k => k.startsWith('out_'))),
    ...[...(study.objectives || []), ...(study.constraints || [])].map(g => g.response).filter(r => String(r || '').startsWith('out_'))])];
  const checks = info?.checks || [];
  const groups = [
    { label: 'Geometry: measured on every design', rows: rows.filter(r => r.group !== 'pairs').map(r => ({ name: r.name, unit: r.unit, about: r.description })) },
    { label: 'Part against part: about 10 s more a design', rows: rows.filter(r => r.group === 'pairs').map(r => ({ name: r.name, unit: r.unit, about: r.description, seconds: 10 })) },
    { label: "The model's own outputs", rows: ports.map(name => ({ name, unit: '', about: 'A number the model hands out on an output port' })) },
    { label: 'Calculated', rows: (study.derived || []).map(d => d.name).filter(Boolean).map(name => ({ name, unit: '', about: 'Your calculation' })) },
    ...Object.entries(checks.reduce((by, r) => { (by[r.group] = by[r.group] || []).push(r); return by; }, {})).map(([group, list]) => ({
      label: t('Check: {group} (about {seconds} s more a design)', { group, seconds: Math.round(Math.max(...list.map(r => r.seconds))) }),
      rows: list.map(r => ({ name: r.name, unit: r.unit, about: r.label, seconds: r.seconds })) })),
  ];
  return groups.filter(g => g.rows.length);
}
/** True when a goal or limit of the study is read from Solid stress: a run solves it on cubes (Quick) for every design, for the time. */
export const usesQuick = study => [...(study?.objectives || []), ...(study?.constraints || []), ...(study?.responses || []).map(response => ({ response })), ...(study?.derived || []).map(row => ({ response: row.expression }))]
  .some(row => String(row.response || '').includes('chk_structure_solid__'));
export const QUICK_RUN = 'The stress here comes from Quick (cubes), because a run solves it for every design. Check the design you choose with Fitted mesh in Solid stress.';
export const QUICK_TABLE = 'The table shows Quick for every design. The designs checked with Fitted are listed beside it with both numbers.';
export const QUICK_ONLY = 'Quick only, not checked';
export const CHECKED = 'Checked with Fitted';
export const FITTED_USUAL = { mode: 'best', count: 3, most: 8 };

/** How a design's stress is known: 'fitted', 'quick', 'failed' (Fitted could not solve it), or '' when the study asks for no stress. */
export function solvedBy(run, id) {
  if (!usesQuick(run?.study)) return '';
  if (run?.fitted?.mode === 'every' || (run?.study?.fitted?.mode === 'every')) return 'fitted';
  const row = (run?.fitted?.rows || []).find(item => item.design === id);
  return row ? (row.status === 'ok' ? 'fitted' : 'failed') : 'quick';
}
export const solvedText = how => (how === 'fitted' ? t(CHECKED) : how === 'failed' ? t('Fitted could not solve it') : how === 'quick' ? t(QUICK_ONLY) : '');

/** The checked designs with Fitted's numbers in place of Quick's, ranked by those (the same rules as the table's front). */
export function checkedDesigns(run) {
  const rows = (run?.fitted?.rows || []).filter(row => row.status === 'ok').map(row => ({ id: row.design, inputs: row.inputs, outputs: row.fitted, objectives: row.objectives, feasible: row.feasible, violation: row.violation, status: 'ok' }));
  const beats = (a, b) => a.objectives.every((v, k) => v <= b.objectives[k]) && a.objectives.some((v, k) => v < b.objectives[k]);
  return rows.map(row => ({ ...row, pareto_rank: row.feasible && !rows.some(other => other.feasible && beats(other, row)) ? 0 : 1 }));
}

/** The best design of a run and how sure that is: {design, by}. by: 'fitted' (named from Fitted), 'quick' (the best by Quick only), '' (no stress in
    this study), 'none' (Fitted checked designs and none holds the limits: no winner). With several goals the weights choose among the checked. */
export function bestOf(run, weights = null) {
  const designs = run?.designs || [], study = run?.study, quick = bestDesign(designs, study, weights);
  if (!usesQuick(study)) return { design: quick, by: '' };
  const f = run.fitted;
  if (!f || f.state === 'checking' || !(f.rows || []).some(row => row.status === 'ok')) return { design: quick, by: 'quick' };
  let id = f.winner;
  if (id !== null && weights && study.objectives.length > 1 && f.mode !== 'every') id = shortlist(checkedDesigns(run), study, weights)[0]?.design.id ?? id;
  if (id !== null && weights && study.objectives.length > 1 && f.mode === 'every') id = quick?.id ?? id;
  return id === null || id === undefined ? { design: null, by: 'none' } : { design: designs.find(d => d.id === id) || null, by: 'fitted' };
}

/** What the check with Fitted found, in words: the server's sentences in the language chosen. */
export const fittedSaid = found => (found?.said || []).map(row => t(row.text, Object.fromEntries(Object.entries(row.values).map(([key, value]) => [key, value]))));

/** What to say and ask before a run, from the check of the study: {lines, ask}. ask: the walls are too thin for Quick, or the time is long. */
export function beforeRun(found) {
  if (!found) return { lines: [], ask: false };
  const lines = [], walls = (found.coarse || []).filter(row => row.kind === 'wall').sort((a, b) => a.wall / a.cube - b.wall / b.cube), filled = (found.coarse || []).filter(row => row.kind === 'filled').sort((a, b) => b.percent - a.percent);
  if (found.mode !== 'every' && walls.length) lines.push(t('Quick cannot be trusted to judge these designs. The walls are about {wall} mm and its cubes {cube} mm, so stress and movement can be several times off.', walls[0]));
  else if (found.mode !== 'every' && filled.length) lines.push(t(filled[0].more ? 'The cubes of Quick fill up to {percent} % more than the part, so its numbers are rough.' : 'The cubes of Quick fill up to {percent} % less than the part, so its numbers are rough.', filled[0]));
  if (found.missing && found.mode !== 'off') lines.push(t('Fitted cannot run here, so no winner will be named: {why}', { why: found.missing }));
  else if (found.mode === 'best') lines.push(t('Then the start and the best {n} designs are solved with Fitted: about {time}.', { n: found.count, time: minutesSpan(found.least, found.minutes) }));
  else if (found.mode === 'every') lines.push(t('Every design is solved with Fitted: about {time}.', { time: minutesSpan(found.least, found.minutes) }));
  else lines.push(t('The check with Fitted is off: the best design will be by Quick only.'));
  return { lines, ask: Boolean(found.long) || (found.mode === 'best' && walls.length > 0) || Boolean(found.missing && found.mode !== 'off') };
}
export function minutesSpan(least, most) {
  const low = Math.max(1, Math.round(least)), high = Math.max(1, Math.ceil(most));
  return high <= 1 ? t('a minute') : low === high ? t('{n} minutes', { n: high }) : t('{a} to {b} minutes', { a: low, b: high });
}

export function responseInfo(info, name) {
  return [...(info?.responses || []), ...(info?.checks || [])].find(r => r.name === name) || null;
}

/** Seconds a design costs beyond its build, for the responses the study uses. */
export function extraSeconds(study, info) {
  const used = new Set([...study.objectives, ...study.constraints].map(g => g.response));
  return [...used].reduce((sum, name) => sum + (responseInfo(info, name)?.seconds || 0), 0);
}

/** Problems that would make the server refuse the study, phrased for the person editing it. With the model's parameters, ranges that leave
    a parameter's allowed values are named too (OPT-010). */
export function studyProblems(study, info = null) {
  const out = [], id = /^[A-Za-z_][A-Za-z0-9_]*$/, names = new Set();
  if (!study.variables.length) out.push(t('Add at least one design variable.'));
  for (const v of study.variables) {
    if (!id.test(v.name)) out.push(t('Variable name “{name}” must be letters, digits and underscores.', { name: v.name }));
    if (names.has(v.name)) out.push(t('Name “{name}” is used twice.', { name: v.name }));
    names.add(v.name);
    if (v.kind === 'set') { if ((levels(v) || []).length < 2) out.push(t('{name}: list at least two values to choose from.', { name: v.name })); continue; }
    if (v.kind === 'choice') { if ((v.options || []).length < 2) out.push(t('{name}: tick at least two configurations to choose from.', { name: v.name })); continue; }
    if (!(Number(v.low) < Number(v.high))) out.push(t('{name}: the lower bound must be below the upper bound.', { name: v.name }));
    const p = (info?.parameters || []).find(x => x.id === v.target);
    if (p?.declared && (Number(v.low) < p.minimum - 1e-12 || Number(v.high) > p.maximum + 1e-12))
      out.push(t('{name}: {low} to {high} {unit} leaves the model\'s allowed {min} to {max}; designs outside it would fail.', { name: v.name, low: formatNumber(Number(v.low)), high: formatNumber(Number(v.high)), unit: p.unit || '', min: formatNumber(p.minimum), max: formatNumber(p.maximum) }).replace(/ {2}/g, ' '));
  }
  for (const d of study.derived || []) {
    if (!id.test(d.name)) out.push(t('Derived response name “{name}” must be letters, digits and underscores.', { name: d.name }));
    if (!d.expression?.trim()) out.push(t('{name}: write an expression.', { name: d.name }));
  }
  if (!study.objectives.length) out.push(t('Choose at least one objective.'));
  if (ONE_GOAL.has(study.algorithm.method) && study.objectives.length > 1) out.push(t('{value} handles one objective. Use NSGA-II or Automatic for several.', { value: ALGORITHMS.find(a => a[0] === study.algorithm.method)?.[1].split(' (')[0] }));
  for (const o of study.objectives) if (o.goal === 'target' && !Number.isFinite(Number(o.entered ?? o.value))) out.push(t('{response}: give the value to come close to.', { response: o.response }));
  if (study.doe.method === 'sobol' && study.variables.length > SOBOL_MAX_VARIABLES) out.push(t('The Sobol sequence supports up to {SOBOL_MAX_VARIABLES} variables. Use Halton or Latin hypercube.', { SOBOL_MAX_VARIABLES }));
  if (totalDesigns(study) > MAX_DESIGNS) out.push(t('This study would build {study} designs; a run makes at most {MAX_DESIGNS}. Use a smaller budget, then Continue the run if you need more.', { study: totalDesigns(study), MAX_DESIGNS }));
  return out;
}

/** A run's designs after a poll that sent only the new ones (`since`) with every design's rank (OPT-022). */
export function mergeRun(previous, snap) {
  if (!snap.since || !previous || previous.id !== snap.id) return snap;
  const designs = [...(previous.designs || []).slice(0, snap.since), ...snap.designs];
  if (snap.ranks) designs.forEach((d, i) => { if (i < snap.ranks.length) designs[i] = { ...d, pareto_rank: snap.ranks[i], feasible: snap.feasible?.[i] ?? d.feasible }; });
  return { ...snap, designs };
}

/** Seconds per design (the median of those built, not reused) and seconds left, for the run bar (OPT-058). */
export function runTiming(run) {
  const seconds = (run?.designs || []).filter(d => d.status === 'ok' && !d.reused && Number.isFinite(d.seconds)).map(d => d.seconds).sort((a, b) => a - b);
  if (!seconds.length) return null;
  const each = seconds[Math.floor(seconds.length / 2)], left = Math.max(0, (run.budget - run.count) * each / (run.study?.algorithm?.parallel || 1));
  return { each, left };
}
export function formatSeconds(s) {
  if (!Number.isFinite(s)) return '';
  if (s < 10) return `${Number(s.toPrecision(2))} s`;
  if (s < 90) return `${Math.round(s)} s`;
  if (s < 5400) return `${Math.round(s / 60)} min`;
  return `${(s / 3600).toFixed(1)} h`;
}

export function columns(study) {
  return [
    { key: 'id', label: '#', group: 'meta' }, { key: 'kind', label: 'Made by', group: 'meta' },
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

/** {parameter name: "value unit"} for a design, in the form the MT configuration editor takes. A choice variable picks a configuration:
    `configurationOf` names it. */
export function designAssignments(study, design, info) {
  const out = {};
  for (const v of study.variables) {
    if (v.kind === 'choice') continue;
    const p = (info?.parameters || []).find(x => x.id === v.target);
    if (!p || !Number.isFinite(design.inputs[v.name])) continue;
    const value = v.kind === 'int' ? Math.round(design.inputs[v.name]) : Number(design.inputs[v.name].toPrecision(6));
    out[p.label] = `${value}${p.unit ? ' ' + p.unit : ''}`;
  }
  return out;
}

export function configurationOf(study, design) {
  const v = study.variables.find(x => x.kind === 'choice');
  return v ? v.options?.[Math.round(design.inputs[v.name])] || null : null;
}

/** A design's value of a variable as shown: a choice by its option's name. */
export function shownInput(v, design) {
  if (v.kind === 'choice') return design.choices?.[v.name] ?? v.options?.[Math.round(design.inputs[v.name])] ?? '–';
  return formatNumber(design.inputs[v.name]);
}

/** How far each limit is from breaking for a design: {response, op, limit, value, margin, broken, entered, unit} (OPT-051). */
export function margins(study, design) {
  return (study.constraints || []).map(c => {
    const value = design.outputs?.[c.response];
    if (!Number.isFinite(value)) return { ...c, value: null, margin: null, broken: true };
    const margin = c.op === '<=' ? c.value - value : c.op === '>=' ? value - c.value : (c.tolerance || 0) - Math.abs(value - c.value);
    return { ...c, value, margin, broken: margin < 0 };
  });
}

/** Variables of a design that sit at the end of their range: a wider range may do better (OPT-033). */
export function atRangeEnd(study, design, share = 0.02) {
  return study.variables.filter(v => v.kind !== 'choice' && v.kind !== 'set').flatMap(v => {
    const x = design.inputs[v.name], span = Number(v.high) - Number(v.low);
    if (!Number.isFinite(x) || !(span > 0)) return [];
    if (x - v.low <= share * span) return [{ name: v.name, end: 'lower' }];
    if (v.high - x <= share * span) return [{ name: v.name, end: 'upper' }];
    return [];
  });
}

/** The feasible designs of the first front ranked by distance to the ideal, each goal scaled 0..1 and weighted (the Decision panel, P2). */
export function shortlist(designs, study, weights = {}) {
  const pool = designs.filter(d => d.status === 'ok' && d.feasible && d.pareto_rank === 0 && (d.objectives || []).every(Number.isFinite));
  if (!pool.length) return [];
  const spans = study.objectives.map((_, k) => extent(pool.map(d => d.objectives[k])));
  const weight = k => Math.max(0, Number(weights[study.objectives[k].response] ?? study.objectives[k].weight ?? 1));
  const score = d => Math.sqrt(d.objectives.reduce((sum, v, k) => sum + weight(k) * ((v - spans[k][0]) / ((spans[k][1] - spans[k][0]) || 1)) ** 2, 0));
  return pool.map(d => ({ design: d, score: score(d) })).sort((a, b) => a.score - b.score);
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

/** The best feasible design: for one objective its optimum; for several, the one nearest the ideal after scaling each to 0..1 (and weighted). */
export function bestDesign(designs, study, weights = null) {
  if (weights) return shortlist(designs, study, weights)[0]?.design || null;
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
  if (row.share < 0.05) return t('no clear effect');
  if (!row.steady) return t('goes up and down (see the curve)');
  return t(row.change > 0 ? 'rises by about {amount}' : 'falls by about {amount}', { amount: formatNumber(Math.abs(row.change)) });
}

const csvCell = value => {
  if (value === null || value === undefined || (typeof value === 'number' && !Number.isFinite(value))) return '';
  const text = String(value);
  return /[",\n\r]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
};

/** The design table as CSV: every design, every input, every response the run recorded. Numbers keep full precision. */
export function designsCsv(study, designs, fitted = null) {
  const inputs = study.variables.map(v => v.name);
  const outputs = [...new Set([...(study.responses || []), ...designs.flatMap(d => Object.keys(d.outputs || {}))])];
  const stress = usesQuick(study), run = { study, fitted }, again = fitted?.mode === 'every' ? [] : stress ? outputs.filter(name => (fitted?.rows || []).some(row => row.status === 'ok' && row.fitted[name] !== undefined && row.fitted[name] !== row.quick?.[name])) : [];
  const head = ['design', 'source', 'generation', 'status', 'class', 'feasible', 'pareto_rank', ...inputs, ...outputs, ...(stress ? ['stress from', 'winner', 'meets the limits with Fitted'] : []), ...again.map(name => `${name} (Fitted)`), 'error'];
  const more = d => { if (!stress) return []; const row = (fitted?.rows || []).find(item => item.design === d.id);
    return [{ fitted: CHECKED, failed: 'Fitted could not solve it', quick: QUICK_ONLY }[solvedBy(run, d.id)], fitted?.winner === d.id ? 'yes' : '', row?.status === 'ok' ? (row.feasible ? 'yes' : 'no') : '', ...again.map(name => row?.fitted?.[name])]; };
  const lines = designs.map(d => [d.id, sourceLabel(d), d.generation, d.status, CLASS_LABEL[designClass(d)], d.feasible ? 'yes' : 'no', d.pareto_rank,
    ...inputs.map(k => d.inputs[k]), ...outputs.map(k => d.outputs?.[k]), ...more(d), d.error || ''].map(csvCell).join(','));
  return [head.map(csvCell).join(','), ...lines].join('\r\n') + '\r\n';
}

/** A file name stem for exports: model, study and run. */
export function exportName(sourcePath, study, runId) {
  const clean = text => String(text || '').replace(/\.mt$/i, '').replace(/[^A-Za-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '');
  return [clean(sourcePath.split('/').pop()), clean(study.name), runId].filter(Boolean).join('-');
}

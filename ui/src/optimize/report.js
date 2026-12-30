// A run report as one self-contained HTML page: what was asked, how it was searched, what was found. Print it to PDF from the browser.
import { ALGORITHMS, CLASS_LABEL, DOE_METHODS, bestSoFar, designClass, extent, formatNumber, sensitivity, sourceLabel, trendText, QUICK_RUN, bestOf, fittedSaid, solvedBy, solvedText, usesQuick } from './optimizeModel.js';

const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const table = (head, rows) => `<table><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const num = value => esc(formatNumber(value));
const labelOf = (list, key) => (list.find(row => row[0] === key)?.[1] || key).split(' (')[0];

function historyChart(study, designs, objective) {
  const W = 640, H = 240, M = { l: 60, r: 12, t: 10, b: 30 };
  const values = designs.map(d => (d.status === 'ok' ? d.outputs?.[objective.response] : null));
  const best = bestSoFar(designs, objective.response, objective.goal);
  const [y0, y1] = extent(values), n = Math.max(designs.length, 2);
  const fx = i => M.l + i / (n - 1) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  const dots = values.map((v, i) => (Number.isFinite(v) ? `<circle cx="${fx(i).toFixed(1)}" cy="${fy(v).toFixed(1)}" r="2.5" fill="${designs[i].feasible ? '#2a78d6' : '#fff'}" stroke="${designs[i].feasible ? '#2a78d6' : '#eb6834'}"/>` : '')).join('');
  const line = best.map((v, i) => (v === null ? null : `${fx(i).toFixed(1)},${fy(v).toFixed(1)}`)).filter(Boolean).join(' ');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(objective.response)} for every design, with the best feasible value so far">
    <line x1="${M.l}" x2="${W - M.r}" y1="${H - M.b}" y2="${H - M.b}" stroke="#999"/><line x1="${M.l}" x2="${M.l}" y1="${M.t}" y2="${H - M.b}" stroke="#999"/>
    <text x="${M.l - 6}" y="${M.t + 10}" text-anchor="end">${num(y1)}</text><text x="${M.l - 6}" y="${H - M.b}" text-anchor="end">${num(y0)}</text>
    <text x="${M.l}" y="${H - 8}">1</text><text x="${W - M.r}" y="${H - 8}" text-anchor="end">${designs.length}</text><text x="${(M.l + W - M.r) / 2}" y="${H - 8}" text-anchor="middle">design number</text>
    ${dots}${line ? `<polyline points="${line}" fill="none" stroke="#222" stroke-width="1.8" stroke-dasharray="6 3"/>` : ''}</svg>
    <p class="note">Filled points are feasible designs, open points break a constraint. The dashed line is the best feasible ${esc(objective.response)} so far.</p>`;
}

const QUICK_TABLE_REPORT = 'The tables show Quick (cubes) for every design. The designs checked with Fitted are listed first, with both numbers.';
/** The designs solved again with Fitted, beside Quick, and what that says of the winner. */
function fittedPart(study, found) {
  if (!found) return '';
  const names = (study.responses || []).filter(name => name.startsWith('chk_structure_solid__')), pair = found.mode !== 'every';
  const rows = [...found.rows].sort((a, b) => (found.order.indexOf(a.design) + 1 || 99) - (found.order.indexOf(b.design) + 1 || 99));
  return `<h3>Checked with Fitted</h3><p>${esc(fittedSaid(found).join(' '))}</p>${rows.length ? table(['Design', ...names.flatMap(name => (pair ? [`${name} (Quick)`, `${name} (Fitted)`] : [`${name} (Fitted)`])), 'Limits'],
    rows.map(row => [`${row.design}${row.start ? ' (start)' : ''}${row.design === found.winner ? ' <strong>winner</strong>' : ''}`, ...names.flatMap(name => (pair ? [num(row.quick?.[name]), num(row.fitted?.[name])] : [num(row.fitted?.[name])])),
      row.status === 'ok' ? (row.feasible ? 'holds' : `breaks ${esc(row.broken.join(', '))}`) : esc(row.error)])) : ''}`;
}

/** run: a run snapshot ({id, state, study, designs, started, finished}); info: the model's parameters (for units); modelName: the file name. */
export function runReport({ run, info, modelName, now = new Date() }) {
  const study = run.study, designs = run.designs || [];
  const unit = v => (info?.parameters || []).find(p => p.id === v.target)?.unit || '';
  const ok = designs.filter(d => d.status === 'ok'), failed = designs.length - ok.length, infeasible = ok.filter(d => !d.feasible).length;
  const front = designs.filter(d => designClass(d) === 'front'), { design: best, by } = bestOf(run), found = run.fitted;
  const responses = study.responses || [];
  const seconds = run.started && run.finished ? Math.round(run.finished - run.started) : null;
  const goalText = o => `${o.goal === 'max' ? 'Maximise' : 'Minimise'} ${o.response}`;
  const stress = usesQuick(study), designRow = d => [d.id, ...(stress ? [esc(solvedText(solvedBy(run, d.id)))] : []), esc(sourceLabel(d)), ...study.variables.map(v => num(d.inputs[v.name])), ...responses.map(r => num(d.outputs?.[r]))];
  const designHead = ['Design', ...(stress ? ['Stress from'] : []), 'Source', ...study.variables.map(v => v.name), ...responses];
  const frontRows = [...front].sort((a, b) => a.objectives[0] - b.objectives[0]);
  const sections = [];

  sections.push(`<h2>1. Problem</h2>
    ${table(['Design variable', 'Model parameter', 'Lower bound', 'Upper bound', 'Unit', 'Type'], study.variables.map(v => [esc(v.name), esc((info?.parameters || []).find(p => p.id === v.target)?.label || v.target || ''), num(v.low), num(v.high), esc(unit(v)), v.kind === 'int' ? 'whole number' : 'real']))}
    ${(study.derived || []).length ? table(['Calculated response', 'Expression'], study.derived.map(d => [esc(d.name), `<code>${esc(d.expression)}</code>`])) : ''}
    <p><strong>Objectives:</strong> ${study.objectives.map(o => esc(goalText(o))).join('; ')}.</p>
    <p><strong>Constraints:</strong> ${study.constraints.length ? study.constraints.map(c => `${esc(c.response)} ${c.op === '<=' ? '≤' : '≥'} ${num(c.value)}`).join('; ') : 'none'}.</p>`);

  sections.push(`<h2>2. Method</h2>
    <p><strong>Design of experiments:</strong> ${esc(labelOf(DOE_METHODS, study.doe.method))}, ${designs.filter(d => d.kind === 'doe').length} designs, seed ${esc(study.doe.seed)}.</p>
    <p><strong>Optimiser:</strong> ${study.algorithm.method === 'none' ? 'none (DOE only)' : `${esc(labelOf(ALGORITHMS, study.algorithm.method))}, ${designs.filter(d => d.kind === 'optimiser').length} designs, population ${esc(study.algorithm.population)}, seed ${esc(study.algorithm.seed)}`}.</p>
    ${designs.some(d => d.kind === 'verify') ? `<p><strong>Checked by hand:</strong> ${designs.filter(d => d.kind === 'verify').length} what-if design(s) from the response surface were built and added.</p>` : ''}
    <p>Every design rebuilt the model geometry and measured it.${seconds !== null ? ` The run took ${seconds} s.` : ''}${run.state !== 'done' ? ` <strong>The run did not finish (${esc(run.state)}).</strong>` : ''}</p>`);

  sections.push(`<h2>3. Results</h2>
    ${stress && found?.mode !== 'every' ? `<p><strong>${esc(found?.rows?.length ? QUICK_TABLE_REPORT : QUICK_RUN)}</strong></p>` : ''}
    ${stress ? fittedPart(study, found) : ''}
    ${table(['Designs', 'Feasible', 'Break a constraint', 'Failed to build', 'On the Pareto front'], [[designs.length, ok.length - infeasible, infeasible, failed, front.length]])}
    ${best ? `<h3>${study.objectives.length > 1 ? 'Best compromise (nearest to the ideal of all objectives)' : 'Best design'}: design ${best.id}${by === 'fitted' ? ' (winner, checked with Fitted)' : by === 'quick' ? ' (Quick only, not checked)' : ''}</h3>${table(designHead, [designRow(best)])}` : `<p><strong>${by === 'none' ? esc(fittedSaid(found).join(' ')) : 'No feasible design was found.'}</strong></p>`}
    ${study.objectives.map(o => `<h3>${esc(goalText(o))}</h3>${historyChart(study, designs, o)}`).join('')}
    ${front.length > 1 ? `<h3>Pareto front (${front.length} designs${front.length > 30 ? ', first 30 shown' : ''})</h3>${table(designHead, frontRows.slice(0, 30).map(designRow))}` : ''}`);

  const doe = designs.filter(d => d.kind === 'doe'), pool = doe.filter(d => d.status === 'ok').length >= 6 ? doe : designs;
  const ranked = study.objectives.map(o => sensitivity(study, pool, o.response)).filter(Boolean);
  if (ranked.length) sections.push(`<h2>4. Sensitivity</h2>
    <p>The share of the variation in each objective that one variable explains by itself (${pool === doe ? 'DOE designs' : 'all designs'}). The rest is interaction or noise.</p>
    ${ranked.map(s => `<h3>${esc(s.response)}</h3>${table(['Variable', 'Share of variation', '', 'As the variable rises'], s.rows.map(r => [esc(r.name), `<span class="bar" style="width:${Math.max(1, Math.round(r.share * 100))}%"></span>`, `${(r.share * 100).toFixed(0)}%`, esc(trendText(r))]))}`).join('')}`);

  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(study.name)} - optimisation report</title>
<style>body{font:14px/1.5 system-ui,Segoe UI,Arial,sans-serif;color:#20282c;background:#fff;max-width:900px;margin:0 auto;padding:24px 16px}h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid #cfd6d9;padding-bottom:4px}h3{font-size:14px;margin:18px 0 6px}
table{border-collapse:collapse;margin:6px 0 12px;font-size:12.5px;font-variant-numeric:tabular-nums}th,td{border:1px solid #cfd6d9;padding:4px 9px;text-align:right}th{background:#f3f5f5}td:first-child,th:first-child{text-align:left}
.wide{overflow-x:auto}.meta,.note{color:#5a666b;font-size:12.5px}.bar{display:inline-block;height:10px;background:#2a78d6;border-radius:2px;min-width:2px}td:has(.bar){width:180px;text-align:left}svg{width:100%;max-width:640px;height:auto;display:block}svg text{font-size:11px;fill:#5a666b}code{font-size:12px}
@media print{body{padding:0}h2{break-after:avoid}table,svg{break-inside:avoid}}</style></head><body>
<h1>${esc(study.name)}</h1>
<p class="meta">Model: ${esc(modelName)} · Run ${esc(run.id)} · Report written ${esc(now.toISOString().slice(0, 16).replace('T', ' '))} UTC · LOOM Optimise</p>
<div class="wide">${sections.join('\n')}</div>
<p class="note">Status words: ${Object.values(CLASS_LABEL).map(esc).join(', ')}. The full design table is available as CSV from Results → Export CSV.</p>
</body></html>`;
}

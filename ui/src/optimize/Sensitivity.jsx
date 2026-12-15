import React, { useMemo, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { extent, formatNumber, sensitivity, trendText } from './optimizeModel.js';

const W = 220, H = 150, M = { l: 46, r: 10, t: 10, b: 30 };

/* One small chart per variable, all on the same response scale, so a steep line means a strong effect. */
function Effect({ row, range, response }) {
  const [x0, x1] = extent(row.effect.map(e => e.x)), [y0, y1] = range;
  const fx = v => M.l + (v - x0) / (x1 - x0) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  return <figure className="opt-effect">
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Average ${response} as ${row.name} rises`}>
      <g className="opt-axes">
        <line x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} className="axis-line" /><line x1={M.l} x2={M.l} y1={M.t} y2={H - M.b} className="axis-line" />
        <text x={M.l - 6} y={M.t + 8} textAnchor="end">{formatNumber(y1)}</text><text x={M.l - 6} y={H - M.b} textAnchor="end">{formatNumber(y0)}</text>
        <text x={M.l} y={H - M.b + 14} textAnchor="start">{formatNumber(x0)}</text><text x={W - M.r} y={H - M.b + 14} textAnchor="end">{formatNumber(x1)}</text>
        <text x={(M.l + W - M.r) / 2} y={H - 3} textAnchor="middle" className="title">{row.name}</text>
      </g>
      <polyline points={row.effect.map(e => `${fx(e.x)},${fy(e.y)}`).join(' ')} className="opt-effect-line" />
      {row.effect.map((e, i) => <circle key={i} cx={fx(e.x)} cy={fy(e.y)} r="3.5" className="opt-effect-dot"><title>{`${row.name} ≈ ${formatNumber(e.x)}: average ${response} ${formatNumber(e.y)} (${e.n} designs)`}</title></circle>)}
    </svg>
  </figure>;
}

export default function Sensitivity({ study, designs }) {
  const names = study.responses || [];
  const [response, setResponse] = useState(study.objectives[0]?.response || names[0]);
  const doe = designs.filter(d => d.kind === 'doe'), enoughDoe = doe.filter(d => d.status === 'ok').length >= 6;
  const [doeOnly, setDoeOnly] = useState(true);
  const pool = doeOnly && enoughDoe ? doe : designs;
  const result = useMemo(() => sensitivity(study, pool, response), [study, pool, response]);
  const controls = <div className="opt-controls">
    <label className="opt-field"><span>Response</span><select value={response} onChange={e => setResponse(e.target.value)}>{names.map(r => <option key={r}>{r}</option>)}</select></label>
    <label className="opt-check" title="The optimiser's designs crowd around the optimum, which hides the effect of a variable over its whole range."><input type="checkbox" checked={doeOnly && enoughDoe} disabled={!enoughDoe} onChange={e => setDoeOnly(e.target.checked)} />DOE designs only</label>
    {result && <span className="opt-hint">{result.count} designs used</span>}
  </div>;
  if (!result) return <div className="opt-chart">{controls}<p className="opt-empty">Needs at least six valid designs with a value for {response}.</p></div>;
  const flat = result.rows.every(r => r.share === 0);
  const range = extent(result.rows.flatMap(r => r.effect.map(e => e.y)));
  const top = Math.max(...result.rows.map(r => r.share), 0.01);
  return <div className="opt-chart opt-sens">
    {controls}
    <p className="opt-hint">Share of the change each variable explains. <InfoTip about="the bars">The bar is the share of the variation in {response} that one variable explains by itself. What is left over is interaction between variables, or noise.</InfoTip></p>
    {flat && <p className="opt-empty">No variable has a clear effect on {response} in these designs: it is constant, or the sample is too small.</p>}
    <table className="opt-table opt-rank" aria-label={`Variables ranked by their effect on ${response}`}><thead><tr><th>Variable</th><th>Share of variation</th><th></th><th>As it rises, {response}</th></tr></thead>
      <tbody>{result.rows.map(r => <tr key={r.name}>
        <td>{r.name}</td>
        <td className="opt-bar-cell"><span className="opt-share-bar" style={{ width: `${Math.max(1, r.share / top * 100)}%` }} /></td>
        <td>{(r.share * 100).toFixed(0)}%</td>
        <td>{trendText(r)}</td></tr>)}</tbody></table>
    <h4 className="opt-subhead">Main effects: average {response} across each variable's range</h4>
    <div className="opt-effects">{result.rows.map(r => <Effect key={r.name} row={r} range={range} response={response} />)}</div>
  </div>;
}

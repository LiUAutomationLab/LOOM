import React, { useEffect, useMemo, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { extent, formatNumber, sensitivity, trendText } from './optimizeModel.js';
import { t } from '../i18n/index.js';

const W = 220, H = 150, M = { l: 46, r: 10, t: 10, b: 30 };

/* One small chart per variable, all on the same response scale, so a steep line means a strong effect. */
function Effect({ row, range, response }) {
  const [x0, x1] = extent(row.effect.map(e => e.x)), [y0, y1] = range;
  const fx = v => M.l + (v - x0) / (x1 - x0) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  return <figure className="opt-effect">
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Average {response} as {name} rises', { response: response, name: row.name })}>
      <g className="opt-axes">
        <line x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} className="axis-line" /><line x1={M.l} x2={M.l} y1={M.t} y2={H - M.b} className="axis-line" />
        <text x={M.l - 6} y={M.t + 8} textAnchor="end">{formatNumber(y1)}</text><text x={M.l - 6} y={H - M.b} textAnchor="end">{formatNumber(y0)}</text>
        <text x={M.l} y={H - M.b + 14} textAnchor="start">{formatNumber(x0)}</text><text x={W - M.r} y={H - M.b + 14} textAnchor="end">{formatNumber(x1)}</text>
        <text x={(M.l + W - M.r) / 2} y={H - 3} textAnchor="middle" className="title">{row.name}</text>
      </g>
      <polyline points={row.effect.map(e => `${fx(e.x)},${fy(e.y)}`).join(' ')} className="opt-effect-line" />
      {row.effect.map((e, i) => <circle key={i} cx={fx(e.x)} cy={fy(e.y)} r="3.5" className="opt-effect-dot"><title>{t('{name} ≈ {value}: average {response} {value2} ({n} designs)', { name: row.name, value: formatNumber(e.x), response: response, value2: formatNumber(e.y), n: e.n })}</title></circle>)}
    </svg>
  </figure>;
}

/* Sobol indices from the response surface (OPT-041): how much of the change in a response each variable causes alone (first order) and with
   the others (total). Total minus first is that variable's interaction with the rest. Read from the fitted surface, so only as good as the fit. */
function SurfaceIndices({ run, sourcePath, response }) {
  const [data, setData] = useState(null), [error, setError] = useState('');
  useEffect(() => {
    if (!run?.id || !sourcePath) return undefined;
    let alive = true;
    api('/api/optimization/surrogate', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, method: 'auto', indices: true }) })
      .then(out => { if (alive) { setData(out); setError(''); } }).catch(e => { if (alive) setError(e.message); });
    return () => { alive = false; };
  }, [run?.id, run?.count, sourcePath]);
  if (error) return <p className="opt-hint">{t('The surface indices could not be worked out: {error}', { error: error })}</p>;
  if (!data) return <p className="opt-hint">{t('Working out the surface indices…')}</p>;
  const rows = Object.entries(data.indices?.[response] || {}).sort((a, b) => b[1].total - a[1].total);
  if (!rows.length) return <p className="opt-hint">{t('No surface for {response}.', { response: response })}</p>;
  const fit = data.metrics?.[response];
  return <>
    <h4 className="opt-subhead">{t('From the response surface: alone and with the others')} <InfoTip about={t('Sobol indices')}>{t('Sobol indices from the fitted surface (')}{fit?.method}{t(', prediction error')} {fit ? fit.loo_error_pct.toFixed(1) : '–'}{t('%). "Alone" is the share a variable causes by itself; "with others" adds what it causes together with other variables. A big gap between the two is an interaction: its best value depends on the others.')}</InfoTip></h4>
    <table className="opt-table opt-rank" aria-label={t('Sobol indices for {response}', { response: response })}><thead><tr><th>{t('Variable')}</th><th>{t('Alone')}</th><th>{t('With others')}</th><th>{t('Interaction')}</th></tr></thead>
      <tbody>{rows.map(([name, v]) => <tr key={name}><td>{name}</td><td>{(Math.max(0, v.first) * 100).toFixed(0)}%</td><td>{(Math.max(0, v.total) * 100).toFixed(0)}%</td>
        <td>{v.total - Math.max(0, v.first) > 0.05 ? `${((v.total - Math.max(0, v.first)) * 100).toFixed(0)}%` : t('little')}</td></tr>)}</tbody></table>
  </>;
}

export default function Sensitivity({ study, designs, run, sourcePath }) {
  const names = study.responses || [];
  const [response, setResponse] = useState(study.objectives[0]?.response || names[0]);
  const doe = designs.filter(d => d.kind === 'doe'), enoughDoe = doe.filter(d => d.status === 'ok').length >= 6;
  const [doeOnly, setDoeOnly] = useState(true);
  const pool = doeOnly && enoughDoe ? doe : designs;
  const result = useMemo(() => sensitivity(study, pool, response), [study, pool, response]);
  const controls = <div className="opt-controls">
    <label className="opt-field"><span>{t('Response')}</span><select value={response} onChange={e => setResponse(e.target.value)}>{names.map(r => <option key={r}>{r}</option>)}</select></label>
    <label className="opt-check" title={t('The optimiser\'s designs crowd around the optimum, which hides the effect of a variable over its whole range.')}><input type="checkbox" checked={doeOnly && enoughDoe} disabled={!enoughDoe} onChange={e => setDoeOnly(e.target.checked)} />{t('DOE designs only')}</label>
    {result && <span className="opt-hint">{t('{count} designs used', { count: result.count })}</span>}
  </div>;
  if (!result) return <div className="opt-chart">{controls}<p className="opt-empty">{t('Needs at least six valid designs with a value for {response}.', { response: response })}</p></div>;
  const flat = result.rows.every(r => r.share === 0);
  const range = extent(result.rows.flatMap(r => r.effect.map(e => e.y)));
  const top = Math.max(...result.rows.map(r => r.share), 0.01);
  return <div className="opt-chart opt-sens">
    {controls}
    <p className="opt-hint">{t('Share of the change each variable explains.')} <InfoTip about={t('the bars')}>{t('The bar is the share of the variation in {response} that one variable explains by itself. What is left over is interaction between variables, or noise.', { response: response })}</InfoTip></p>
    {flat && <p className="opt-empty">{t('No variable has a clear effect on {response} in these designs: it is constant, or the sample is too small.', { response: response })}</p>}
    <table className="opt-table opt-rank" aria-label={t('Variables ranked by their effect on {response}', { response: response })}><thead><tr><th>{t('Variable')}</th><th>{t('Share of variation')}</th><th></th><th>{t('As it rises, {response}', { response: response })}</th></tr></thead>
      <tbody>{result.rows.map(r => <tr key={r.name}>
        <td>{r.name}</td>
        <td className="opt-bar-cell"><span className="opt-share-bar" style={{ width: `${Math.max(1, r.share / top * 100)}%` }} /></td>
        <td>{(r.share * 100).toFixed(0)}%</td>
        <td>{trendText(r)}</td></tr>)}</tbody></table>
    <h4 className="opt-subhead">{t('Main effects: average {response} across each variable\'s range', { response: response })}</h4>
    <div className="opt-effects">{result.rows.map(r => <Effect key={r.name} row={r} range={range} response={response} />)}</div>
    {study.variables.length > 1 && <SurfaceIndices run={run} sourcePath={sourcePath} response={response} />}
  </div>;
}

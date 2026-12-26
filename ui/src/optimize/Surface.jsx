import React, { useEffect, useMemo, useRef, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { t } from '../i18n/index.js';
import { api } from '../model.js';
import { extent, formatNumber, niceTicks } from './optimizeModel.js';

const W = 560, H = 440, M = { l: 62, r: 76, t: 12, b: 44 };

/** How much to trust a fit, from its leave-one-out error as a share of the response range. Words as well as colour. */
export function trust(metric) {
  if (!metric) return { label: 'no model', tone: 'failed' };
  if (metric.loo_error_pct < 5) return { label: 'good', tone: 'feasible' };
  if (metric.loo_error_pct < 15) return { label: 'fair', tone: 'front' };
  return { label: 'poor', tone: 'infeasible' };
}

export default function Surface({ run, sourcePath, onApplyDesign, onVerified, locked, setProblems, setNotice }) {
  const study = run.study, vars = study.variables;
  const [method, setMethod] = useState('auto'), [response, setResponse] = useState(study.objectives[0].response);
  const [xName, setX] = useState(vars[0].name), [yName, setY] = useState((vars[1] || vars[0]).name);
  const [values, setValues] = useState(() => Object.fromEntries(vars.map(v => [v.name, v.baseline ?? (v.low + v.high) / 2])));
  const [data, setData] = useState(null), [error, setError] = useState(''), [hover, setHover] = useState(null), [checking, setChecking] = useState(false), [checked, setChecked] = useState(null);
  const seq = useRef(0);
  const canMap = vars.length >= 2 && xName !== yName;

  useEffect(() => {   // refit-or-reuse on the server, then read the map and the point prediction; debounced for slider drags
    const mine = ++seq.current;
    const timer = setTimeout(async () => {
      try {
        const body = { id: run.id, path: sourcePath, method, points: [values], ...(canMap ? { slice: { x: xName, y: yName, fixed: values, size: 30 } } : {}) };
        const out = await api('/api/optimization/surrogate', { method: 'POST', body: JSON.stringify(body) });
        if (mine === seq.current) { setData(out); setError(''); }
      } catch (e) { if (mine === seq.current) { setData(null); setError(e.message); } }
    }, 150);
    return () => clearTimeout(timer);
  }, [run.id, run.count, method, xName, yName, JSON.stringify(values)]);

  const shown = data?.responses?.includes(response) ? response : data?.responses?.[0];
  const grid = data?.slice?.values?.[shown], unsure = data?.slice?.uncertainty?.[shown];
  const [lo, hi] = useMemo(() => grid ? extent(grid.flat()) : [0, 1], [grid]);
  const xv = vars.find(v => v.name === xName), yv = vars.find(v => v.name === yName);
  const fx = v => M.l + (v - xv.low) / (xv.high - xv.low) * (W - M.l - M.r), fy = v => H - M.b - (v - yv.low) / (yv.high - yv.low) * (H - M.t - M.b);
  const shade = v => `color-mix(in oklab, var(--opt-s1) ${Math.round(6 + 94 * (v - lo) / ((hi - lo) || 1))}%, var(--opt-surface))`;
  const pick = event => {
    const box = event.currentTarget.getBoundingClientRect();
    const px = (event.clientX - box.left) / box.width * W, py = (event.clientY - box.top) / box.height * H;
    const x = xv.low + (px - M.l) / (W - M.l - M.r) * (xv.high - xv.low), y = yv.low + (H - M.b - py) / (H - M.t - M.b) * (yv.high - yv.low);
    if (x >= xv.low && x <= xv.high && y >= yv.low && y <= yv.high) return { x, y };
    return null;
  };
  const objective = name => study.objectives.find(o => o.response === name);
  const set = (name, value) => setValues(v => ({ ...v, [name]: value }));
  const apply = async () => {
    try {
      const inputs = Object.fromEntries(vars.map(v => [v.name, v.kind === 'int' ? Math.round(values[v.name]) : values[v.name]]));
      await onApplyDesign(inputs);
      setNotice?.(t('Predicted design applied to the model as an unsaved change. Rebuild checks the prediction against the real geometry.'));
    } catch (e) { setProblems?.([e.message]); }
  };

  const check = async () => {   // build this point for real, add it to the run, and show how far off the surface was
    setChecking(true);
    try {
      const predicted = Object.fromEntries((data?.responses || []).map(r => [r, data.predictions?.[r]?.[0]]));
      const out = await api('/api/optimization/verify', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, inputs: values }) });
      const design = out.run.designs.find(d => d.id === out.design);
      setChecked({ design, predicted });
      onVerified?.(out.run, out.design);
      if (design.status === 'ok') setNotice?.(t('Design {id} was built and added to the run.', { id: design.id })); else setProblems?.([t('The model could not be built at this point: {error}', { error: design.error })]);
    } catch (e) { setProblems?.([e.message]); } finally { setChecking(false); }
  };

  if (error) return <p className="opt-empty">{error}</p>;
  if (!data) return <p className="opt-empty">{t('Fitting response surfaces…')}</p>;
  const cell = canMap ? (W - M.l - M.r) / data.slice.xs.length : 0, cellH = canMap ? (H - M.t - M.b) / data.slice.ys.length : 0;
  const tip = hover && canMap ? hover : null;
  return <div className="opt-surface">
    <section className="opt-fit" aria-label={t('Surrogate accuracy')}>
      <div className="opt-controls">
        <label className="opt-field"><span>{t('Model type')}</span><select value={method} onChange={e => setMethod(e.target.value)}>
          <option value="auto">{t('Automatic (best fit)')}</option><option value="quadratic">{t('Quadratic polynomial')}</option><option value="rbf">{t('Radial basis (flexible)')}</option><option value="gp">{t('Gaussian process (says where it is unsure)')}</option></select></label>
        <span className="opt-hint">{t('Fitted to {n} designs from this run.', { n: data.designs_used })}</span>
      </div>
      <table className="opt-table opt-metrics"><thead><tr><th>{t('Response')}</th><th>{t('Model')}</th><th>R²</th><th title={t('Error when each design is predicted from all the others, as a share of the response range')}>{t('Prediction error')}</th><th>{t('Trust')}</th></tr></thead>
        <tbody>{Object.entries(data.metrics).map(([name, m]) => <tr key={name} className={name === shown ? 'selected' : ''} onClick={() => setResponse(name)}>
          <td>{name}{objective(name) ? ` (${objective(name).goal})` : ''}</td><td>{m.method}</td><td>{m.r2.toFixed(3)}</td><td>{m.loo_error_pct.toFixed(1)}%</td>
          <td><span className={`opt-badge c-${trust(m).tone}`}>{t(trust(m).label)}</span></td></tr>)}</tbody></table>
    </section>

    {canMap ? <div className="opt-chart">
      <div className="opt-controls">
        <label className="opt-field"><span>{t('Show')}</span><select value={shown} onChange={e => setResponse(e.target.value)}>{data.responses.map(r => <option key={r}>{r}</option>)}</select></label>
        <label className="opt-field"><span>{t('X axis')}</span><select value={xName} onChange={e => setX(e.target.value)}>{vars.map(v => <option key={v.name}>{v.name}</option>)}</select></label>
        <label className="opt-field"><span>{t('Y axis')}</span><select value={yName} onChange={e => setY(e.target.value)}>{vars.map(v => <option key={v.name}>{v.name}</option>)}</select></label>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Predicted {shown} over {xName} and {yName}', { shown, xName, yName })} style={{ cursor: 'crosshair' }}
        onMouseMove={e => { const p = pick(e); if (!p) { setHover(null); return; } const i = Math.min(data.slice.xs.length - 1, Math.max(0, Math.round((p.x - xv.low) / (xv.high - xv.low) * (data.slice.xs.length - 1)))), j = Math.min(data.slice.ys.length - 1, Math.max(0, Math.round((p.y - yv.low) / (yv.high - yv.low) * (data.slice.ys.length - 1)))); setHover({ ...p, value: grid[j][i], unsure: unsure?.[j]?.[i] }); }}
        onMouseLeave={() => setHover(null)} onClick={e => { const p = pick(e); if (p) setValues(v => ({ ...v, [xName]: xv.kind === 'int' ? Math.round(p.x) : p.x, [yName]: yv.kind === 'int' ? Math.round(p.y) : p.y })); }}>
        {grid.map((row, j) => row.map((v, i) => <rect key={i + '_' + j} x={M.l + i * cell} y={H - M.b - (j + 1) * cellH} width={cell + 0.5} height={cellH + 0.5} fill={shade(v)} />))}
        <defs><pattern id="opt-unsure" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" className="opt-unsure-line" /></pattern></defs>
        {unsure && unsure.map((row, j) => row.map((u, i) => { const share = u / ((hi - lo) || 1); return share > 0.08 ? <rect key={'u' + i + '_' + j} x={M.l + i * cell} y={H - M.b - (j + 1) * cellH} width={cell + 0.5} height={cellH + 0.5} fill="url(#opt-unsure)" opacity={Math.min(1, share * 3)} pointerEvents="none" /> : null; }))}
        <g className="opt-axes">
          {niceTicks(xv.low, xv.high, 5).map(at => <text key={'x' + at} x={fx(at)} y={H - M.b + 16} textAnchor="middle">{formatNumber(at)}</text>)}
          {niceTicks(yv.low, yv.high, 5).map(at => <text key={'y' + at} x={M.l - 8} y={fy(at) + 4} textAnchor="end">{formatNumber(at)}</text>)}
          <text x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle" className="title">{xName}</text>
          <text transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="title">{yName}</text>
        </g>
        {run.designs.filter(d => d.status === 'ok').map(d => <circle key={d.id} cx={fx(d.inputs[xName])} cy={fy(d.inputs[yName])} r="2.6" className="opt-datum"><title>{t('Design {id}', { id: d.id })}</title></circle>)}
        <g><circle cx={fx(values[xName])} cy={fy(values[yName])} r="7" className="opt-probe" /></g>
        <g transform={`translate(${W - M.r + 18} ${M.t})`} aria-label={t('Colour scale')}>
          {Array.from({ length: 24 }, (_, k) => <rect key={k} x="0" y={k * ((H - M.t - M.b) / 24)} width="14" height={(H - M.t - M.b) / 24 + 0.5} fill={shade(hi - (hi - lo) * k / 23)} />)}
          <text x="20" y="8" className="note">{formatNumber(hi)}</text><text x="20" y={H - M.t - M.b} className="note">{formatNumber(lo)}</text></g>
      </svg>
      {tip && <div className="opt-readout">{xName} {formatNumber(tip.x)}, {yName} {formatNumber(tip.y)} {t('→ predicted')} {shown} <strong>{formatNumber(tip.value)}</strong>{Number.isFinite(tip.unsure) ? ` ± ${formatNumber(2 * tip.unsure)}` : ''}</div>}
      <div className="opt-legend"><span><svg width="14" height="14"><circle cx="7" cy="7" r="2.6" className="opt-datum" /></svg>{t('Designs the model learned from')}</span><span><svg width="16" height="16"><circle cx="8" cy="8" r="6" className="opt-probe" /></svg>{t('Slider point (click the map to move it)')}</span>
        {unsure && <span><svg width="16" height="16"><rect width="16" height="16" fill="url(#opt-unsure)" /></svg>{t('Hatched: the surface is unsure there (far from built designs); Check builds it')}</span>}</div>
    </div> : <p className="opt-empty">{t('A map needs two different variables.')}</p>}

    <section className="opt-whatif" aria-label={t('What-if explorer')}>
      <h4>{t('What if…')}</h4>
      {vars.map(v => <label key={v.name} className="opt-slider"><span>{v.name}</span>
        <input type="range" min={v.low} max={v.high} step={v.kind === 'int' ? 1 : (v.high - v.low) / 200} value={values[v.name]} onChange={e => set(v.name, Number(e.target.value))} />
        <output>{formatNumber(values[v.name])}</output></label>)}
      <table className="opt-table opt-predicted"><thead><tr><th>{t('Response')}</th><th>{t('Predicted')}</th></tr></thead>
        <tbody>{data.responses.map(r => <tr key={r}><td>{r}{objective(r) ? ` (${objective(r).goal})` : ''}</td><td>{formatNumber(data.predictions?.[r]?.[0])}{Number.isFinite(data.uncertainty?.[r]?.[0]) ? ` ± ${formatNumber(2 * data.uncertainty[r][0])}` : ''}</td></tr>)}</tbody></table>
      <button className="button primary" disabled={checking || locked} onClick={check} title={t('Build the model at this point, measure it, and add it to the run as a new design')}>{checking ? t('Building…') : t('Check on the real model')}</button>
      {checked?.design.status === 'ok' && <table className="opt-table opt-predicted" aria-label={t('Predicted against real')}><thead><tr><th>{t('Design {id}', { id: checked.design.id })}</th><th>{t('Predicted')}</th><th>{t('Real')}</th></tr></thead>
        <tbody>{Object.keys(checked.predicted).map(r => <tr key={r}><td>{r}</td><td>{formatNumber(checked.predicted[r])}</td><td>{formatNumber(checked.design.outputs?.[r])}</td></tr>)}</tbody></table>}
      <button className="button" disabled={!onApplyDesign} onClick={apply}>{t('Apply to model')}</button>
      <p className="opt-hint">{t('An estimate. Check builds the real design.')} <InfoTip about={t('the estimate')}>{t('The values come from the fitted surface. Check adds the real design to the table, which also improves the surface there.')}</InfoTip></p>
    </section>
  </div>;
}

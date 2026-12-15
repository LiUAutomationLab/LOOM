import React, { useMemo, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { CLASS_LABEL, bestSoFar, columns, designClass, extent, formatNumber, niceTicks, numericKeys, pearson, valueOf } from './optimizeModel.js';

const W = 640, H = 400, M = { l: 62, r: 16, t: 14, b: 44 };
const labelOf = (study, key) => columns(study).find(c => c.key === key)?.label || key;

function Tip({ hover, study }) {
  if (!hover) return null;
  const d = hover.design;
  return <div className="opt-tip" style={{ left: hover.x, top: hover.y }}>
    <strong>Design {d.id}</strong> · {CLASS_LABEL[designClass(d)]}
    {study.variables.map(v => <div key={v.name}><span>{v.name}</span>{formatNumber(d.inputs[v.name])}</div>)}
    {(study.objectives || []).map(o => <div key={o.response}><span>{o.response}</span>{formatNumber(d.outputs?.[o.response])}</div>)}
    {d.error && <div className="opt-tip-error">{d.error}</div>}
  </div>;
}

function Mark({ cls, x, y, selected, onEnter, onLeave, onClick }) {
  const common = { onMouseEnter: onEnter, onMouseLeave: onLeave, onClick, className: `opt-mark c-${cls}${selected ? ' selected' : ''}` };
  const hit = <circle cx={x} cy={y} r="11" className="opt-hit" onMouseEnter={onEnter} onMouseLeave={onLeave} onClick={onClick} />;
  if (cls === 'failed') return <g>{hit}<path d={`M${x - 4},${y - 4}L${x + 4},${y + 4}M${x + 4},${y - 4}L${x - 4},${y + 4}`} {...common} /></g>;
  return <g>{hit}<circle cx={x} cy={y} r={cls === 'front' ? 6 : 4.5} {...common} /></g>;
}

function Axes({ xs, ys, xl, yl, fx, fy, fmt = formatNumber }) {
  return <g className="opt-axes">
    {ys.map(t => <g key={'y' + t}><line x1={M.l} x2={W - M.r} y1={fy(t)} y2={fy(t)} className="grid" /><text x={M.l - 8} y={fy(t) + 4} textAnchor="end">{fmt(t)}</text></g>)}
    {xs.map(t => <text key={'x' + t} x={fx(t)} y={H - M.b + 18} textAnchor="middle">{fmt(t)}</text>)}
    <text x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle" className="title">{xl}</text>
    <text transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="title">{yl}</text>
  </g>;
}

function Legend({ designs }) {
  const present = ['front', 'feasible', 'infeasible', 'failed'].filter(c => designs.some(d => designClass(d) === c));
  return <div className="opt-legend">{present.map(c => <span key={c}><svg width="14" height="14"><Mark cls={c} x={7} y={7} /></svg>{CLASS_LABEL[c]}</span>)}</div>;
}

function Select({ label, value, onChange, options }) {
  return <label className="opt-field"><span>{label}</span><select value={value} onChange={e => onChange(e.target.value)}>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>;
}

export function Scatter({ study, designs, selected, onSelect }) {
  const keys = numericKeys(study), opts = keys.map(k => [k, labelOf(study, k)]);
  const objectives = study.objectives.map(o => 'out:' + o.response);
  const [xk, setX] = useState(objectives[1] || keys[0]), [yk, setY] = useState(objectives[0] || keys[1] || keys[0]);
  const [hover, setHover] = useState(null);
  const usable = designs.filter(d => Number.isFinite(valueOf(d, xk)) && Number.isFinite(valueOf(d, yk)));
  const [x0, x1] = extent(usable.map(d => valueOf(d, xk))), [y0, y1] = extent(usable.map(d => valueOf(d, yk)));
  const fx = v => M.l + (v - x0) / (x1 - x0) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  const order = { infeasible: 0, failed: 0, feasible: 1, front: 2 };
  const sorted = [...usable].sort((a, b) => order[designClass(a)] - order[designClass(b)]);   // the front draws on top
  return <div className="opt-chart">
    <div className="opt-controls"><Select label="X" value={xk} onChange={setX} options={opts} /><Select label="Y" value={yk} onChange={setY} options={opts} /></div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Scatter of ${labelOf(study, yk)} against ${labelOf(study, xk)}`}>
      <Axes xs={niceTicks(x0, x1)} ys={niceTicks(y0, y1)} xl={labelOf(study, xk)} yl={labelOf(study, yk)} fx={fx} fy={fy} />
      {sorted.map(d => <Mark key={d.id} cls={designClass(d)} x={fx(valueOf(d, xk))} y={fy(valueOf(d, yk))} selected={d.id === selected}
        onEnter={() => setHover({ design: d, x: fx(valueOf(d, xk)) / W * 100 + '%', y: fy(valueOf(d, yk)) / H * 100 + '%' })} onLeave={() => setHover(null)} onClick={() => onSelect(d.id)} />)}
    </svg>
    <Tip hover={hover} study={study} /><Legend designs={usable} />
  </div>;
}

export function Parallel({ study, designs, selected, onSelect }) {
  const keys = numericKeys(study).filter(k => designs.some(d => Number.isFinite(valueOf(d, k))));
  const ranges = useMemo(() => Object.fromEntries(keys.map(k => [k, extent(designs.map(d => valueOf(d, k)))])), [designs, keys.join()]);
  const [brush, setBrush] = useState({});   // key -> [lo, hi] as fractions of the axis; designs outside any brush fade
  const px = i => M.l + (keys.length < 2 ? 0 : i / (keys.length - 1)) * (W - M.l - M.r), py = (k, v) => H - M.b - (v - ranges[k][0]) / (ranges[k][1] - ranges[k][0]) * (H - M.t - M.b);
  const inside = d => Object.entries(brush).every(([k, [a, b]]) => { const v = valueOf(d, k); if (!Number.isFinite(v)) return false; const f = (v - ranges[k][0]) / (ranges[k][1] - ranges[k][0]); return f >= a && f <= b; });
  const [hover, setHover] = useState(null);
  const toggleBand = (k, f) => setBrush(prev => { const cur = prev[k]; const band = [Math.max(0, f - 0.15), Math.min(1, f + 0.15)]; const next = { ...prev }; if (cur && f >= cur[0] && f <= cur[1]) delete next[k]; else next[k] = band; return next; });
  const sorted = [...designs].filter(d => d.status === 'ok').sort((a, b) => (selected === a.id) - (selected === b.id) || (designClass(a) === 'front') - (designClass(b) === 'front'));
  return <div className="opt-chart">
    <p className="opt-hint">Click an axis to filter. <InfoTip about="filtering">It keeps only the designs near that point. Click the band again to clear it.</InfoTip>{Object.keys(brush).length > 0 && <button className="button" onClick={() => setBrush({})}>Clear filters</button>}</p>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Parallel coordinates of all inputs and outputs">
      {keys.map((k, i) => <g key={k} className="opt-axes">
        <line x1={px(i)} x2={px(i)} y1={M.t} y2={H - M.b} className="axis-line" />
        <rect x={px(i) - 9} y={M.t} width="18" height={H - M.t - M.b} className="opt-band-hit" onClick={e => { const r = e.currentTarget.getBoundingClientRect(); toggleBand(k, 1 - (e.clientY - r.top) / r.height); }} />
        {brush[k] && <rect x={px(i) - 5} width="10" y={H - M.b - brush[k][1] * (H - M.t - M.b)} height={(brush[k][1] - brush[k][0]) * (H - M.t - M.b)} className="opt-band" />}
        <text x={px(i)} y={H - M.b + 16} textAnchor="middle" className="title">{labelOf(study, k).slice(0, 11)}</text>
        <text x={px(i)} y={M.t - 3} textAnchor="middle">{formatNumber(ranges[k][1])}</text>
        <text x={px(i)} y={H - M.b + 30} textAnchor="middle">{formatNumber(ranges[k][0])}</text>
      </g>)}
      {sorted.map(d => {
        const pts = keys.map((k, i) => Number.isFinite(valueOf(d, k)) ? `${px(i)},${py(k, valueOf(d, k))}` : null);
        if (pts.includes(null)) return null;
        const cls = designClass(d), faded = !inside(d);
        return <polyline key={d.id} points={pts.join(' ')} className={`opt-line c-${cls}${d.id === selected ? ' selected' : ''}${faded ? ' faded' : ''}`}
          onMouseEnter={() => setHover({ design: d, x: '50%', y: '8%' })} onMouseLeave={() => setHover(null)} onClick={() => onSelect(d.id)} />;
      })}
    </svg>
    <Tip hover={hover} study={study} /><Legend designs={designs} />
  </div>;
}

export function History({ study, designs, selected, onSelect }) {
  const objectives = study.objectives;
  const [which, setWhich] = useState(0);
  const o = objectives[which] || objectives[0];
  const key = 'out:' + o.response, points = designs.map((d, i) => ({ d, v: valueOf(d, key), i }));
  const best = bestSoFar(designs, o.response, o.goal);
  const [y0, y1] = extent(points.map(p => p.v)), n = Math.max(designs.length, 2);
  const fx = i => M.l + i / (n - 1) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  const line = best.map((v, i) => v === null ? null : `${fx(i)},${fy(v)}`).filter(Boolean).join(' ');
  const doeCount = designs.filter(d => d.kind === 'doe').length;
  const [hover, setHover] = useState(null);
  return <div className="opt-chart">
    {objectives.length > 1 && <div className="opt-controls"><Select label="Objective" value={which} onChange={v => setWhich(Number(v))} options={objectives.map((x, i) => [i, `${x.goal === 'max' ? 'maximise' : 'minimise'} ${x.response}`])} /></div>}
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`History of ${o.response}`}>
      <Axes xs={niceTicks(1, n, 6)} ys={niceTicks(y0, y1)} xl="Design number" yl={`${o.response} (${o.goal === 'max' ? 'maximise' : 'minimise'})`} fx={t => fx(t - 1)} fy={fy} />
      {doeCount > 0 && doeCount < designs.length && <g><line x1={fx(doeCount - 0.5)} x2={fx(doeCount - 0.5)} y1={M.t} y2={H - M.b} className="doe-divider" /><text x={fx(doeCount - 0.5) + 6} y={M.t + 12} className="note">DOE ends · optimiser starts</text></g>}
      {points.filter(p => Number.isFinite(p.v)).map(p => <Mark key={p.d.id} cls={designClass(p.d)} x={fx(p.i)} y={fy(p.v)} selected={p.d.id === selected}
        onEnter={() => setHover({ design: p.d, x: fx(p.i) / W * 100 + '%', y: fy(p.v) / H * 100 + '%' })} onLeave={() => setHover(null)} onClick={() => onSelect(p.d.id)} />)}
      {line && <polyline points={line} className="opt-best" />}
    </svg>
    <Tip hover={hover} study={study} />
    <div className="opt-legend"><span><svg width="22" height="10"><line x1="0" x2="22" y1="5" y2="5" className="opt-best" /></svg>Best feasible so far</span></div>
    <Legend designs={designs} />
  </div>;
}

export function Correlation({ study, designs }) {
  const keys = numericKeys(study).filter(k => designs.filter(d => d.status === 'ok').some(d => Number.isFinite(valueOf(d, k))));
  const ok = designs.filter(d => d.status === 'ok');
  const cols = keys.map(k => ok.map(d => valueOf(d, k)));
  const cell = Math.min(54, 560 / Math.max(keys.length, 1)), left = 86, top = 70;
  const [hover, setHover] = useState(null);
  if (ok.length < 3) return <p className="opt-empty">Needs at least three valid designs.</p>;
  return <div className="opt-chart">
    <p className="opt-hint">Blue rises together, orange opposite. <InfoTip about="the colours">Pearson correlation between every input and output. A stronger colour is a stronger link. Grey is a column that does not change.</InfoTip></p>
    <svg viewBox={`0 0 ${left + keys.length * cell + 10} ${top + keys.length * cell + 10}`} role="img" aria-label="Correlation matrix">
      {keys.map((k, i) => <g key={k} className="opt-axes">
        <text x={left + i * cell + cell / 2} y={top - 8} transform={`rotate(-35 ${left + i * cell + cell / 2} ${top - 8})`} className="title">{labelOf(study, k).slice(0, 12)}</text>
        <text x={left - 8} y={top + i * cell + cell / 2 + 4} textAnchor="end" className="title">{labelOf(study, k).slice(0, 12)}</text>
      </g>)}
      {keys.map((rk, r) => keys.map((ck, c) => {
        const v = r === c ? 1 : pearson(cols[r], cols[c]);
        const mix = v === null ? 0 : Math.min(100, Math.abs(v) * 100);   // rounding can push a perfect correlation past 1
        const fill = v === null ? 'var(--opt-muted-fill)' : `color-mix(in oklab, var(${v >= 0 ? '--opt-s1' : '--opt-s2'}) ${mix}%, var(--opt-surface))`;
        return <g key={rk + ck} onMouseEnter={() => setHover({ r: rk, c: ck, v })} onMouseLeave={() => setHover(null)}>
          <rect x={left + c * cell + 1} y={top + r * cell + 1} width={cell - 2} height={cell - 2} rx="3" fill={fill} />
          {cell >= 36 && <text x={left + c * cell + cell / 2} y={top + r * cell + cell / 2 + 4} textAnchor="middle" className="cell-text">{v === null ? '–' : v.toFixed(2)}</text>}
        </g>;
      }))}
    </svg>
    {hover && <div className="opt-readout">{labelOf(study, hover.r)} × {labelOf(study, hover.c)}: <strong>{hover.v === null ? 'undefined (constant)' : hover.v.toFixed(3)}</strong></div>}
  </div>;
}

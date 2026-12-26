import React, { useMemo, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { t } from '../i18n/index.js';
import { frontOf } from './groups.js';
import { CLASS_LABEL, bestSoFar, columns, designClass, extent, formatNumber, niceTicks, numericKeys, pearson, valueOf } from './optimizeModel.js';

const W = 640, H = 400, M = { l: 62, r: 16, t: 14, b: 44 };
const labelOf = (study, key) => columns(study).find(c => c.key === key)?.label || key;

function Tip({ hover, study }) {
  if (!hover) return null;
  const d = hover.design;
  return <div className="opt-tip" style={{ left: hover.x, top: hover.y }}>
    <strong>{t('Design {id}', { id: d.id })}</strong> · {t(CLASS_LABEL[designClass(d)])}
    {study.variables.map(v => <div key={v.name}><span>{v.name}</span>{formatNumber(d.inputs[v.name])}</div>)}
    {(study.objectives || []).map(o => <div key={o.response}><span>{o.response}</span>{formatNumber(d.outputs?.[o.response])}</div>)}
    {d.error && <div className="opt-tip-error">{d.error}</div>}
  </div>;
}

/* A design's point. With `label` it can be reached with Tab and chosen with Enter or Space (OPT-050); the tip shows on focus as on hover. */
function Mark({ cls, x, y, selected, onEnter, onLeave, onClick, label, r: size }) {
  const common = { onMouseEnter: onEnter, onMouseLeave: onLeave, onClick, className: `opt-mark c-${cls}${selected ? ' selected' : ''}` };
  const keys = label ? { tabIndex: 0, role: 'button', 'aria-label': label, 'aria-pressed': Boolean(selected), onFocus: onEnter, onBlur: onLeave,
    onKeyDown: e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick?.(); } } } : {};
  const hit = <circle cx={x} cy={y} r={size ? size + 4 : 11} className="opt-hit" onMouseEnter={onEnter} onMouseLeave={onLeave} onClick={onClick} />;
  if (cls === 'failed') return <g className="opt-point" {...keys}>{hit}<path d={`M${x - 4},${y - 4}L${x + 4},${y + 4}M${x + 4},${y - 4}L${x - 4},${y + 4}`} {...common} /></g>;
  return <g className="opt-point" {...keys}>{hit}<circle cx={x} cy={y} r={size || (cls === 'front' ? 6 : 4.5)} {...common} /></g>;
}
const pointLabel = (d, study, keys) => `${t('Design {id}', { id: d.id })}, ${t(CLASS_LABEL[designClass(d)])}: ${keys.map(k => `${labelOf(study, k)} ${formatNumber(valueOf(d, k))}`).join(', ')}`;

function Axes({ xs, ys, xl, yl, fx, fy, fmt = formatNumber }) {
  return <g className="opt-axes">
    {ys.map(at => <g key={'y' + at}><line x1={M.l} x2={W - M.r} y1={fy(at)} y2={fy(at)} className="grid" /><text x={M.l - 8} y={fy(at) + 4} textAnchor="end">{fmt(at)}</text></g>)}
    {xs.map(at => <text key={'x' + at} x={fx(at)} y={H - M.b + 18} textAnchor="middle">{fmt(at)}</text>)}
    <text x={(M.l + W - M.r) / 2} y={H - 6} textAnchor="middle" className="title">{xl}</text>
    <text transform={`translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="title">{yl}</text>
  </g>;
}

function Legend({ designs }) {
  const present = ['front', 'feasible', 'infeasible', 'failed'].filter(c => designs.some(d => designClass(d) === c));
  return <div className="opt-legend">{present.map(c => <span key={c}><svg width="14" height="14"><Mark cls={c} x={7} y={7} /></svg>{t(CLASS_LABEL[c])}</span>)}</div>;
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
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Scatter of {study} against {study2}', { study: labelOf(study, yk), study2: labelOf(study, xk) })}>
      <Axes xs={niceTicks(x0, x1)} ys={niceTicks(y0, y1)} xl={labelOf(study, xk)} yl={labelOf(study, yk)} fx={fx} fy={fy} />
      {sorted.map(d => <Mark key={d.id} cls={designClass(d)} x={fx(valueOf(d, xk))} y={fy(valueOf(d, yk))} selected={d.id === selected} label={pointLabel(d, study, [xk, yk])}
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
  const inside = d => Object.entries({ ...brush, ...(drag ? { [drag.k]: [Math.min(drag.from, drag.to), Math.max(drag.from, drag.to)] } : {}) }).every(([k, [a, b]]) => { const v = valueOf(d, k); if (!Number.isFinite(v)) return false; const f = (v - ranges[k][0]) / (ranges[k][1] - ranges[k][0]); return f >= a && f <= b; });
  const [hover, setHover] = useState(null);
  const toggleBand = (k, f) => setBrush(prev => { const cur = prev[k]; const band = [Math.max(0, f - 0.15), Math.min(1, f + 0.15)]; const next = { ...prev }; if (cur && f >= cur[0] && f <= cur[1]) delete next[k]; else next[k] = band; return next; });
  // drag along an axis to keep a range (OPT-040); a click without a drag keeps a band around that point, or clears the band it falls in
  const [drag, setDrag] = useState(null);
  const at = (e, rect) => Math.max(0, Math.min(1, 1 - (e.clientY - rect.top) / rect.height));
  const down = (k, e) => { const rect = e.currentTarget.getBoundingClientRect(); e.currentTarget.setPointerCapture?.(e.pointerId); setDrag({ k, rect, from: at(e, rect), to: at(e, rect) }); };
  const move = e => { if (drag) setDrag(d => ({ ...d, to: at(e, d.rect) })); };
  const up = () => {
    if (!drag) return;
    if (Math.abs(drag.to - drag.from) < 0.02) toggleBand(drag.k, drag.from);
    else setBrush(prev => ({ ...prev, [drag.k]: [Math.min(drag.from, drag.to), Math.max(drag.from, drag.to)] }));
    setDrag(null);
  };
  const nudge = (k, e) => {   // keyboard: arrows move a band, Delete clears it
    const cur = brush[k] || [0.35, 0.65], step = e.shiftKey ? 0.1 : 0.03;
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); const dir = e.key === 'ArrowUp' ? step : -step; setBrush(prev => ({ ...prev, [k]: [Math.max(0, Math.min(1 - (cur[1] - cur[0]), cur[0] + dir)), Math.min(1, Math.max(cur[1] - cur[0], cur[1] + dir))] })); }
    else if (e.key === 'Delete' || e.key === 'Backspace' || e.key === 'Escape') setBrush(prev => { const next = { ...prev }; delete next[k]; return next; });
    else if (e.key === 'Enter' && !brush[k]) setBrush(prev => ({ ...prev, [k]: cur }));
  };
  const band = k => (drag?.k === k ? [Math.min(drag.from, drag.to), Math.max(drag.from, drag.to)] : brush[k]);
  const sorted = [...designs].filter(d => d.status === 'ok').sort((a, b) => (selected === a.id) - (selected === b.id) || (designClass(a) === 'front') - (designClass(b) === 'front'));
  return <div className="opt-chart">
    <p className="opt-hint">{t('Drag along an axis to keep a range.')} <InfoTip about={t('filtering')}>{t('Only the designs inside every range stay bright. A click keeps a band around that point; click the band again to clear it. With the keyboard: Tab to an axis, Enter for a band, arrows to move it, Delete to clear it.')}</InfoTip>{Object.keys(brush).length > 0 && <button className="button" onClick={() => setBrush({})}>{t('Clear filters')}</button>}</p>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Parallel coordinates of all inputs and outputs')}>
      {keys.map((k, i) => <g key={k} className="opt-axes">
        <line x1={px(i)} x2={px(i)} y1={M.t} y2={H - M.b} className="axis-line" />
        <rect x={px(i) - 9} y={M.t} width="18" height={H - M.t - M.b} className="opt-band-hit" tabIndex={0} role="slider" aria-label={t('Range kept on {study}', { study: labelOf(study, k) })}
          aria-valuetext={brush[k] ? `${formatNumber(ranges[k][0] + brush[k][0] * (ranges[k][1] - ranges[k][0]))} to ${formatNumber(ranges[k][0] + brush[k][1] * (ranges[k][1] - ranges[k][0]))}` : 'all'}
          onPointerDown={e => down(k, e)} onPointerMove={move} onPointerUp={up} onKeyDown={e => nudge(k, e)} />
        {band(k) && <rect x={px(i) - 5} width="10" y={H - M.b - band(k)[1] * (H - M.t - M.b)} height={Math.max(1, (band(k)[1] - band(k)[0]) * (H - M.t - M.b))} className="opt-band" pointerEvents="none" />}
        <text x={px(i)} y={H - M.b + 16} textAnchor="middle" className="title"><title>{labelOf(study, k)}</title>{labelOf(study, k).length > 12 ? labelOf(study, k).slice(0, 11) + '…' : labelOf(study, k)}</text>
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
    {objectives.length > 1 && <div className="opt-controls"><Select label={t('Objective')} value={which} onChange={v => setWhich(Number(v))} options={objectives.map((x, i) => [i, `${x.goal === 'max' ? 'maximise' : 'minimise'} ${x.response}`])} /></div>}
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('History of {response}', { response: o.response })}>
      <Axes xs={niceTicks(1, n, 6)} ys={niceTicks(y0, y1)} xl={t('Design number')} yl={`${o.response} (${o.goal === 'max' ? t('maximise') : t('minimise')})`} fx={at => fx(at - 1)} fy={fy} />
      {doeCount > 0 && doeCount < designs.length && <g><line x1={fx(doeCount - 0.5)} x2={fx(doeCount - 0.5)} y1={M.t} y2={H - M.b} className="doe-divider" /><text x={fx(doeCount - 0.5) + 6} y={M.t + 12} className="note">{t('DOE ends · optimiser starts')}</text></g>}
      {points.filter(p => Number.isFinite(p.v)).map(p => <Mark key={p.d.id} cls={designClass(p.d)} x={fx(p.i)} y={fy(p.v)} selected={p.d.id === selected} label={pointLabel(p.d, study, [key])}
        onEnter={() => setHover({ design: p.d, x: fx(p.i) / W * 100 + '%', y: fy(p.v) / H * 100 + '%' })} onLeave={() => setHover(null)} onClick={() => onSelect(p.d.id)} />)}
      {line && <polyline points={line} className="opt-best" />}
    </svg>
    <Tip hover={hover} study={study} />
    <div className="opt-legend"><span><svg width="22" height="10"><line x1="0" x2="22" y1="5" y2="5" className="opt-best" /></svg>{t('Best feasible so far')}</span></div>
    <Legend designs={designs} />
  </div>;
}

export function Correlation({ study, designs }) {
  const keys = numericKeys(study).filter(k => designs.filter(d => d.status === 'ok').some(d => Number.isFinite(valueOf(d, k))));
  const ok = designs.filter(d => d.status === 'ok');
  const cols = keys.map(k => ok.map(d => valueOf(d, k)));
  const cell = Math.min(54, 560 / Math.max(keys.length, 1)), left = 86, top = 70;
  const [hover, setHover] = useState(null);
  if (ok.length < 3) return <p className="opt-empty">{t('Needs at least three valid designs.')}</p>;
  return <div className="opt-chart">
    <p className="opt-hint">{t('Blue rises together, orange opposite.')} <InfoTip about={t('the colours')}>{t('Pearson correlation between every input and output. A stronger colour is a stronger link. Grey is a column that does not change.')}</InfoTip></p>
    <svg viewBox={`0 0 ${left + keys.length * cell + 10} ${top + keys.length * cell + 10}`} role="img" aria-label={t('Correlation matrix')}>
      {keys.map((k, i) => <g key={k} className="opt-axes">
        <text x={left + i * cell + cell / 2} y={top - 8} transform={`rotate(-35 ${left + i * cell + cell / 2} ${top - 8})`} className="title"><title>{labelOf(study, k)}</title>{labelOf(study, k).length > 13 ? labelOf(study, k).slice(0, 12) + '…' : labelOf(study, k)}</text>
        <text x={left - 8} y={top + i * cell + cell / 2 + 4} textAnchor="end" className="title"><title>{labelOf(study, k)}</title>{labelOf(study, k).length > 13 ? labelOf(study, k).slice(0, 12) + '…' : labelOf(study, k)}</text>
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
    {hover && <div className="opt-readout">{labelOf(study, hover.r)} × {labelOf(study, hover.c)}: <strong>{hover.v === null ? t('undefined (constant)') : hover.v.toFixed(3)}</strong></div>}
  </div>;
}

/* Every pair of the chosen columns at once (OPT-040): the variables and the goals by default, at most six. A click on a point selects its design. */
export function ScatterMatrix({ study, designs, selected, onSelect }) {
  const all = numericKeys(study).filter(k => designs.some(d => Number.isFinite(valueOf(d, k))));
  const first = [...study.variables.map(v => 'in:' + v.name), ...study.objectives.map(o => 'out:' + o.response)].filter(k => all.includes(k)).slice(0, 5);
  const [keys, setKeys] = useState(first);
  const [hover, setHover] = useState(null);
  const ok = designs.filter(d => d.status === 'ok');
  const n = keys.length, size = Math.max(90, Math.floor(600 / Math.max(n, 1))), pad = 8, left = 20, top = 8, total = left + n * size;
  const spans = Object.fromEntries(keys.map(k => [k, extent(ok.map(d => valueOf(d, k)))]));
  const pos = (k, v, flip) => { const [a, b] = spans[k], f = (v - a) / ((b - a) || 1); return pad + (flip ? 1 - f : f) * (size - 2 * pad); };
  const flipKey = k => setKeys(list => (list.includes(k) ? list.filter(x => x !== k) : [...list, k].slice(-6)));
  return <div className="opt-chart">
    <div className="opt-controls opt-matrix-pick">{all.map(k => <label key={k} className="opt-inline"><input type="checkbox" checked={keys.includes(k)} onChange={() => flipKey(k)} />{labelOf(study, k)}</label>)}</div>
    {n < 2 ? <p className="opt-empty">{t('Tick two columns or more.')}</p> : <svg viewBox={`0 0 ${total + 4} ${top + n * size + 4}`} role="img" aria-label={t('Scatter matrix of {value}', { value: keys.map(k => labelOf(study, k)).join(', ') })}>
      {keys.map((rk, r) => keys.map((ck, c) => <g key={rk + ck} transform={`translate(${left + c * size} ${top + r * size})`}>
        <rect width={size - 2} height={size - 2} className="opt-cell" />
        {r === c ? <text x={size / 2} y={size / 2} textAnchor="middle" className="title"><title>{labelOf(study, rk)}</title>{labelOf(study, rk).length > 14 ? labelOf(study, rk).slice(0, 13) + '…' : labelOf(study, rk)}</text>
          : ok.filter(d => Number.isFinite(valueOf(d, ck)) && Number.isFinite(valueOf(d, rk))).map(d => <Mark key={d.id} cls={designClass(d)} r={d.id === selected ? 4 : 2.5}
            x={pos(ck, valueOf(d, ck))} y={pos(rk, valueOf(d, rk), true)} selected={d.id === selected}
            onEnter={() => setHover({ design: d, x: (left + c * size + pos(ck, valueOf(d, ck))) / total * 100 + '%', y: (top + r * size + pos(rk, valueOf(d, rk), true)) / (top + n * size) * 100 + '%' })}
            onLeave={() => setHover(null)} onClick={() => onSelect(d.id)} />)}
      </g>))}
    </svg>}
    <Tip hover={hover} study={study} /><Legend designs={ok} />
  </div>;
}

/* Two runs on one chart (OPT-036). With two goals or more: every design of both runs on the first two goals, each run's front joined
   by a line, so it shows which run pushed the front further. With one goal: the best feasible value so far of each run against the
   design number, so it shows which run got there sooner. The runs differ by shape as well as colour (a dot and a hollow square). */
export function RunsOverlay({ a, b, aLabel = t('This run'), bLabel = t('Other run') }) {
  const goals = (a.study.objectives || []).filter(o => (b.study.objectives || []).some(x => x.response === o.response)
    || (b.designs || []).some(d => Number.isFinite(d.outputs?.[o.response])));
  const [pick, setPick] = useState([0, 1]);
  if (!goals.length) return <p className="opt-hint">{t('The two runs share no goal to draw.')}</p>;
  const runs = [{ run: a, label: aLabel, cls: 'a' }, { run: b, label: bLabel, cls: 'b' }];
  const ok = d => d.status === 'ok';
  if (goals.length === 1) {
    const g = goals[0];
    const lines = runs.map(r => ({ ...r, best: bestSoFar(r.run.designs || [], g.response, g.goal) }));
    const n = Math.max(2, ...lines.map(l => l.best.length));
    const [y0, y1] = extent(lines.flatMap(l => l.best));
    const fx = i => M.l + i / (n - 1) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
    return <div className="opt-chart opt-overlay">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Best {response} so far, two runs', { response: g.response })}>
        <Axes xs={niceTicks(1, n, 6)} ys={niceTicks(y0, y1)} xl={t('Design number')} yl={t('best {response} so far', { response: g.response })} fx={at => fx(at - 1)} fy={fy} />
        {lines.map(l => <polyline key={l.cls} className={`opt-run-line run-${l.cls}`} points={l.best.map((v, i) => v === null ? null : `${fx(i)},${fy(v)}`).filter(Boolean).join(' ')} />)}
      </svg>
      <div className="opt-legend">{lines.map(l => <span key={l.cls}><svg width="22" height="10"><line x1="0" x2="22" y1="5" y2="5" className={`opt-run-line run-${l.cls}`} /></svg>{l.label}{t(': best')} {formatNumber(l.best.filter(v => v !== null).pop())}</span>)}</div>
    </div>;
  }
  const gx = goals[pick[0]] || goals[0], gy = goals[pick[1]] || goals[1];
  const pts = runs.map(r => ({ ...r, designs: (r.run.designs || []).filter(d => ok(d) && Number.isFinite(d.outputs?.[gx.response]) && Number.isFinite(d.outputs?.[gy.response])) }));
  const all = pts.flatMap(p => p.designs);
  const [x0, x1] = extent(all.map(d => d.outputs[gx.response])), [y0, y1] = extent(all.map(d => d.outputs[gy.response]));
  const fx = v => M.l + (v - x0) / (x1 - x0) * (W - M.l - M.r), fy = v => H - M.b - (v - y0) / (y1 - y0) * (H - M.t - M.b);
  const front = designs => frontOf(designs, gx, gy).map(d => `${fx(d.outputs[gx.response])},${fy(d.outputs[gy.response])}`).join(' ');
  const opts = goals.map((g, i) => [i, `${g.goal === 'max' ? 'max' : g.goal === 'target' ? 'near' : 'min'} ${g.response}`]);
  return <div className="opt-chart opt-overlay">
    {goals.length > 2 && <div className="opt-controls"><Select label="X" value={pick[0]} onChange={v => setPick([Number(v), pick[1]])} options={opts} /><Select label="Y" value={pick[1]} onChange={v => setPick([pick[0], Number(v)])} options={opts} /></div>}
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('{response} against {response2}, two runs', { response: gy.response, response2: gx.response })}>
      <Axes xs={niceTicks(x0, x1)} ys={niceTicks(y0, y1)} xl={gx.response} yl={gy.response} fx={fx} fy={fy} />
      {pts.map(p => <g key={p.cls} className={`run-${p.cls}`}>
        {p.designs.map(d => { const x = fx(d.outputs[gx.response]), y = fy(d.outputs[gy.response]);
          return p.cls === 'a' ? <circle key={d.id} cx={x} cy={y} r={d.feasible ? 4 : 3} className={`opt-run-mark${d.feasible ? '' : ' off'}`}><title>{t('{label}, design {id}', { label: p.label, id: d.id })}</title></circle>
            : <rect key={d.id} x={x - 3.5} y={y - 3.5} width="7" height="7" className={`opt-run-mark${d.feasible ? '' : ' off'}`}><title>{t('{label}, design {id}', { label: p.label, id: d.id })}</title></rect>; })}
        <polyline points={front(p.designs)} className={`opt-run-line run-${p.cls}`} />
      </g>)}
    </svg>
    <div className="opt-legend">{pts.map(p => <span key={p.cls}><svg width="14" height="14">{p.cls === 'a' ? <circle cx="7" cy="7" r="4" className={`opt-run-mark run-${p.cls}`} /> : <rect x="3" y="3" width="8" height="8" className={`opt-run-mark run-${p.cls}`} />}</svg>
      {p.label}: {frontOf(p.designs, gx, gy).length} {t('on its front')}</span>)}<span className="opt-hint">{t('Faded: breaks a limit.')}</span></div>
  </div>;
}

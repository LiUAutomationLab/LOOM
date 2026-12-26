import React, { useMemo, useRef, useState } from 'react';
import { t } from '../i18n/index.js';
import { CLASS_LABEL, designClass, formatNumber, valueOf } from './optimizeModel.js';
import { clusters, groupStrength, scaled, som } from './groups.js';

// Three ways to see a run beyond two axes (OPT-040): designs grouped into clusters, a self-organising map with a plane per column, and the
// trade-off between three goals in 3D. Each works on the designs that built; click a design (or a map cell) to select it.

const GROUP_COLOURS = ['#2a78d6', '#eb6834', '#1baf7a', '#8e5bd0', '#c9a227', '#d6457a'];
const goalKeys = study => (study.objectives || []).map(o => 'out:' + o.response);
const varKeys = study => study.variables.filter(v => v.kind !== 'choice').map(v => 'in:' + v.name);
const keyLabel = k => k.slice(k.indexOf(':') + 1);
const builtOf = designs => designs.filter(d => d.status === 'ok');

/** The designs in groups that are alike in their variables and goals: a table of each group's size, typical values and best design, and
 *  the groups on the first two goals. */
export function Clusters({ study, designs, selected, onSelect }) {
  const [on, setOn] = useState('both');
  const built = builtOf(designs);
  const keys = on === 'inputs' ? varKeys(study) : on === 'goals' ? goalKeys(study) : [...varKeys(study), ...goalKeys(study)];
  const found = useMemo(() => clusters(scaled(built, keys, valueOf).rows, 6, 7), [built, keys.join()]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (built.length < 6) return <p className="opt-hint">{t('Grouping needs at least 6 designs that built.')}</p>;
  const groups = Array.from({ length: found.k }, (_, g) => {
    const members = built.filter((_, i) => found.labels[i] === g);
    const front = members.filter(d => designClass(d) === 'front');
    const feasible = members.filter(d => d.feasible);
    const best = [...(front.length ? front : feasible.length ? feasible : members)].sort((a, b) => (a.pareto_rank ?? 9) - (b.pareto_rank ?? 9) || (a.violation ?? 0) - (b.violation ?? 0))[0];
    const mean = k => members.reduce((s, d) => s + (valueOf(d, k) ?? 0), 0) / members.length;
    return { g, members, front: front.length, feasible: feasible.length, best, mean };
  });
  const shown = [...varKeys(study), ...goalKeys(study)];
  const [gx, gy] = goalKeys(study).length >= 2 ? goalKeys(study) : [varKeys(study)[0], goalKeys(study)[0] || varKeys(study)[1]];
  return <div className="opt-chart opt-groups">
    <div className="opt-controls"><label className="opt-field"><span>{t('Group by')}</span><select value={on} onChange={e => setOn(e.target.value)}>
      <option value="both">{t('Variables and goals')}</option><option value="inputs">{t('Variables only')}</option><option value="goals">{t('Goals only')}</option></select></label>
      <p className="opt-hint">{found.k === 1 ? t('No groups (silhouette {score}): the designs spread evenly.', { score: formatNumber(found.score) })
        : groupStrength(found.score) === 'clear' ? t('{k} clear groups (silhouette {score}; 1 = well apart).', { k: found.k, score: formatNumber(found.score) })
        : t('{k} weak groups (silhouette {score}): the designs spread fairly evenly, so these are slices of that spread rather than families.', { k: found.k, score: formatNumber(found.score) })}</p></div>
    <table className="opt-group-table"><thead><tr><th>{t('Group')}</th><th>{t('Designs')}</th><th>{t('Meet limits')}</th><th>{t('On the front')}</th>{shown.map(k => <th key={k}>{keyLabel(k)}</th>)}<th>{t('Best')}</th></tr></thead>
      <tbody>{groups.map(r => <tr key={r.g}><td><span className="opt-swatch" style={{ background: GROUP_COLOURS[r.g % 6] }} />{r.g + 1}</td><td>{r.members.length}</td><td>{r.feasible}</td><td>{r.front}</td>
        {shown.map(k => <td key={k}>{formatNumber(r.mean(k))}</td>)}
        <td>{r.best ? <button type="button" className={`link-button${r.best.id === selected ? ' selected' : ''}`} onClick={() => onSelect(r.best.id)}>{t('Design {id}', { id: r.best.id })}</button> : '–'}</td></tr>)}</tbody></table>
    {gx && gy && <GroupScatter built={built} labels={found.labels} gx={gx} gy={gy} selected={selected} onSelect={onSelect} />}
  </div>;
}

function GroupScatter({ built, labels, gx, gy, selected, onSelect }) {
  const W = 520, H = 300, M = 40;
  const xs = built.map(d => valueOf(d, gx)), ys = built.map(d => valueOf(d, gy));
  const lo = v => Math.min(...v), hi = v => Math.max(...v) || 1;
  const fx = v => M + (v - lo(xs)) / ((hi(xs) - lo(xs)) || 1) * (W - 2 * M), fy = v => H - M - (v - lo(ys)) / ((hi(ys) - lo(ys)) || 1) * (H - 2 * M);
  return <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('Groups on {gy} against {gx}', { gy: keyLabel(gy), gx: keyLabel(gx) })} className="opt-group-scatter">
    <line x1={M} x2={W - M} y1={H - M} y2={H - M} className="opt-axis-line" /><line x1={M} x2={M} y1={M / 2} y2={H - M} className="opt-axis-line" />
    <text x={W / 2} y={H - 8} textAnchor="middle" className="title">{keyLabel(gx)}</text>
    <text transform={`translate(12 ${H / 2}) rotate(-90)`} textAnchor="middle" className="title">{keyLabel(gy)}</text>
    {built.map((d, i) => <circle key={d.id} cx={fx(valueOf(d, gx))} cy={fy(valueOf(d, gy))} r={d.id === selected ? 6 : 4} fill={GROUP_COLOURS[labels[i] % 6]}
      className={`opt-group-dot${d.feasible ? '' : ' off'}${d.id === selected ? ' selected' : ''}`} onClick={() => onSelect(d.id)}><title>{t('Design {id}, group {value}', { id: d.id, value: labels[i] + 1 })}</title></circle>)}
  </svg>;
}

/** A self-organising map: the designs laid out on a grid by likeness (alike designs sit together). One small map per variable and goal shows
 *  its value across the grid, so a corner that is light in mass and dark in thickness says where thin, light designs live. */
export function SomMap({ study, designs, selected, onSelect }) {
  const built = builtOf(designs);
  const keys = [...varKeys(study), ...goalKeys(study)];
  const map = useMemo(() => { const { rows, ranges } = scaled(built, keys, valueOf); return { ...som(rows, { seed: 3 }), ranges }; }, [built, keys.join()]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [cell, setCell] = useState(null);
  if (built.length < 8) return <p className="opt-hint">{t('The map needs at least 8 designs that built.')}</p>;
  const at = j => built.filter((_, i) => map.best[i] === j);
  const pick = j => { const here = at(j); const best = [...here].sort((a, b) => (b.feasible - a.feasible) || (a.pareto_rank ?? 9) - (b.pareto_rank ?? 9))[0]; setCell(j); if (best) onSelect(best.id); };
  const chosen = built.findIndex(d => d.id === selected);
  const mark = chosen >= 0 ? map.best[chosen] : -1;
  const plane = (title, value, legend) => <figure className="opt-som-plane" key={title}>
    <svg viewBox={`0 0 ${map.w * 14} ${map.h * 14}`} role="img" aria-label={t('Map of {title}', { title })}>
      {map.nodes.map((_, j) => <rect key={j} x={(j % map.w) * 14} y={Math.floor(j / map.w) * 14} width="13" height="13" fill={shade(value(j))}
        className={`${j === mark ? 'mark' : ''}${j === cell ? ' cell' : ''}`} onClick={() => pick(j)}><title>{`${title}: ${legend(j)} · ${t(map.hits[j] === 1 ? '{n} design' : '{n} designs', { n: map.hits[j] })}`}</title></rect>)}
    </svg><figcaption>{title}</figcaption></figure>;
  const maxHits = Math.max(...map.hits, 1);
  return <div className="opt-chart opt-som">
    <p className="opt-hint">{t('{w} × {h} map of {n} designs. Light is high, dark is low. Click a cell to select its best design; the outlined cell holds the selected one.', { w: map.w, h: map.h, n: built.length })}</p>
    <div className="opt-som-grid">
      {plane(t('Designs here'), j => map.hits[j] / maxHits, j => `${map.hits[j]}`)}
      {plane(t('Meet every limit'), j => { const h = at(j); return h.length ? h.filter(d => d.feasible).length / h.length : 0; }, j => { const h = at(j); return h.length ? `${h.filter(d => d.feasible).length} of ${h.length}` : t('none'); })}
      {keys.map((k, m) => plane(keyLabel(k), j => map.nodes[j][m], j => formatNumber(map.ranges[m][0] + map.nodes[j][m] * (map.ranges[m][1] - map.ranges[m][0]))))}
    </div>
    {cell !== null && <p className="opt-hint">{t('Cell')} {cell + 1}: {at(cell).length ? at(cell).map(d => t('Design {id}{value}', { id: d.id, value: d.feasible ? '' : t(' (breaks a limit)') })).join(', ') : t('no design lands here; it lies between its neighbours')}.</p>}
  </div>;
}

const shade = part => { const v = Math.max(0, Math.min(1, part)); const l = 18 + v * 70; return `hsl(205 55% ${l}%)`; };

/** Three goals at once: drag (or use the arrow keys) to turn the view. Feasible front designs are large; the shadow lines drop each point to
 *  the floor so depth can be read. */
export function Pareto3D({ study, designs, selected, onSelect }) {
  const goals = goalKeys(study), all = [...goals, ...varKeys(study)];
  const [axes, setAxes] = useState([all[0], all[1], all[2]].filter(Boolean));
  const [turn, setTurn] = useState({ yaw: -0.7, pitch: 0.45 });
  const drag = useRef(null);
  const built = builtOf(designs);
  if (all.length < 3) return <p className="opt-hint">{t('The 3D view needs three goals or variables.')}</p>;
  const { rows } = scaled(built, axes, valueOf);
  const W = 560, H = 420, S = 150;
  const project = ([x, y, z]) => {   // a unit cube centred at 0, turned by yaw then pitch, drawn with a little perspective
    const cx = x - 0.5, cy = z - 0.5, cz = y - 0.5;   // the third axis is up
    const x1 = cx * Math.cos(turn.yaw) - cz * Math.sin(turn.yaw), z1 = cx * Math.sin(turn.yaw) + cz * Math.cos(turn.yaw);
    const y2 = cy * Math.cos(turn.pitch) - z1 * Math.sin(turn.pitch), z2 = cy * Math.sin(turn.pitch) + z1 * Math.cos(turn.pitch);
    const p = 2.6 / (2.6 + z2);
    return [W / 2 + x1 * S * 1.6 * p, H / 2 - y2 * S * 1.6 * p, z2];
  };
  const edges = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]].slice(1).map(e => [[0, 0, 0], e]);
  const box = [[[1, 0, 0], [1, 1, 0]], [[0, 1, 0], [1, 1, 0]], [[1, 0, 0], [1, 0, 1]], [[0, 1, 0], [0, 1, 1]], [[0, 0, 1], [1, 0, 1]], [[0, 0, 1], [0, 1, 1]], [[1, 1, 0], [1, 1, 1]], [[1, 0, 1], [1, 1, 1]], [[0, 1, 1], [1, 1, 1]]];
  const points = built.map((d, i) => ({ d, p: project(rows[i]), floor: project([rows[i][0], rows[i][1], 0]) })).sort((a, b) => b.p[2] - a.p[2]);
  const keys = e => { const step = 0.12; const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] }[e.key];
    if (by) { e.preventDefault(); setTurn(v => ({ yaw: v.yaw + by[0], pitch: Math.max(-1.4, Math.min(1.4, v.pitch + by[1])) })); } };
  const opts = all.map(k => <option key={k} value={k}>{keyLabel(k)}</option>);
  return <div className="opt-chart opt-3d">
    <div className="opt-controls">{['X', 'Y', t('Up')].map((name, i) => <label key={name} className="opt-field"><span>{name}</span>
      <select value={axes[i]} onChange={e => setAxes(a => a.map((v, j) => j === i ? e.target.value : v))}>{opts}</select></label>)}</div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" tabIndex={0} aria-label={t('{value}, {value2} and {value3} in 3D; arrow keys turn it', { value: keyLabel(axes[0]), value2: keyLabel(axes[1]), value3: keyLabel(axes[2]) })} onKeyDown={keys}
      onPointerDown={e => { drag.current = { x: e.clientX, y: e.clientY, ...turn }; e.currentTarget.setPointerCapture?.(e.pointerId); }}
      onPointerMove={e => { if (!drag.current) return; const s = drag.current; setTurn({ yaw: s.yaw + (e.clientX - s.x) / 120, pitch: Math.max(-1.4, Math.min(1.4, s.pitch + (e.clientY - s.y) / 120)) }); }}
      onPointerUp={() => { drag.current = null; }}>
      {box.map(([a, b], i) => { const p = project(a), q = project(b); return <line key={'b' + i} x1={p[0]} y1={p[1]} x2={q[0]} y2={q[1]} className="opt-3d-box" />; })}
      {edges.map(([a, b], i) => { const p = project(a), q = project(b); return <g key={'e' + i}><line x1={p[0]} y1={p[1]} x2={q[0]} y2={q[1]} className="opt-3d-axis" />
        <text x={q[0]} y={q[1]} className="title" dx="4" dy="-4">{keyLabel(axes[i])}</text></g>; })}
      {points.map(({ d, p, floor }) => { const cls = designClass(d);
        return <g key={d.id} className="opt-point" onClick={() => onSelect(d.id)}>
          <line x1={p[0]} y1={p[1]} x2={floor[0]} y2={floor[1]} className="opt-3d-drop" />
          <circle cx={p[0]} cy={p[1]} r={(cls === 'front' ? 6 : 4) * (d.id === selected ? 1.5 : 1)} className={`opt-mark c-${cls}${d.id === selected ? ' selected' : ''}`}>
            <title>{t('Design {id}, {value}: {value2}', { id: d.id, value: t(CLASS_LABEL[cls]), value2: axes.map(k => `${keyLabel(k)} ${formatNumber(valueOf(d, k))}`).join(', ') })}</title></circle></g>; })}
    </svg>
    <p className="opt-hint">{t('Drag to turn it, or focus it and use the arrow keys. The lines drop each design to the floor, to read its height.')}</p>
  </div>;
}

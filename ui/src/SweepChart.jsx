import React, { useState } from 'react';
import { sweepMeasures, sweepSeries } from './sweepValues.js';

// Explore > Sweep: what the model does across the range, as a line (volume, mass or a size against the swept value). A value where the
// model did not build is a red cross on the axis and breaks the line, so a gap in the range shows where it fails.
const W = 520, H = 180, L = 52, R = 12, T = 12, B = 30;
const tidy = n => (Math.abs(n) >= 100 ? Math.round(n) : Number(n.toPrecision(3)));

export default function SweepChart({ rows, parameter }) {
  const measures = sweepMeasures(rows);
  const [picked, setPicked] = useState(null);
  const measure = measures.find(item => item.id === picked) || measures.find(item => item.id === 'mass') || measures[0];
  if (!measure) return null;
  const points = sweepSeries(rows, measure.id);
  const ys = points.filter(point => point.y !== null).map(point => point.y), xs = points.map(point => point.x);
  if (points.length < 2 || !ys.length) return null;
  let [y0, y1] = [Math.min(...ys), Math.max(...ys)], [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  if (y0 === y1) { y0 -= Math.abs(y0) * 0.1 || 1; y1 += Math.abs(y1) * 0.1 || 1; }
  if (x0 === x1) { x0 -= 1; x1 += 1; }
  const px = x => L + (x - x0) / (x1 - x0) * (W - L - R), py = y => T + (1 - (y - y0) / (y1 - y0)) * (H - T - B);
  const runs = [];   // the line, broken where the model failed
  points.forEach(point => { if (point.y === null) runs.push([]); else { if (!runs.length) runs.push([]); runs[runs.length - 1].push(point); } });
  const unit = (/[A-Za-z°]+\s*$/.exec(points[0].value) || [''])[0].trim();
  return <figure className="sweep-chart">
    <div className="sweep-chart-head">
      <label>Plot<select aria-label="Sweep chart measure" value={measure.id} onChange={event => setPicked(event.target.value)}>{measures.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      <span>{measure.label} ({measure.unit}) against {parameter}{unit ? ` (${unit})` : ''}</span>
      {!measures.some(item => item.id === 'mass') && <span className="sweep-chart-note">Give the model a material to plot its mass.</span>}
    </div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${measure.label} against ${parameter}`}>
      <line className="axis" x1={L} y1={H - B} x2={W - R} y2={H - B} /><line className="axis" x1={L} y1={T} x2={L} y2={H - B} />
      {[y0, (y0 + y1) / 2, y1].map(y => <g key={y}><line className="grid" x1={L} x2={W - R} y1={py(y)} y2={py(y)} /><text className="tick" x={L - 6} y={py(y) + 4} textAnchor="end">{tidy(y)}</text></g>)}
      {[x0, x1].map(x => <text key={x} className="tick" x={px(x)} y={H - B + 16} textAnchor={x === x0 ? 'start' : 'end'}>{tidy(x)}</text>)}
      {runs.filter(run => run.length).map((run, index) => <polyline key={index} className="line" points={run.map(point => `${px(point.x)},${py(point.y)}`).join(' ')} />)}
      {points.map(point => point.y === null
        ? <g key={point.value} className="fail"><title>{point.value}: does not build</title><path d={`M${px(point.x) - 4},${H - B - 4}l8,8m0,-8l-8,8`} /></g>
        : <circle key={point.value} className="dot" cx={px(point.x)} cy={py(point.y)} r={3.5}><title>{`${point.value}: ${point.y} ${measure.unit}`}</title></circle>)}
    </svg>
  </figure>;
}

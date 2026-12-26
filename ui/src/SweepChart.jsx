import React, { useState } from 'react';
import { sweepMeasures, sweepSeries } from './sweepValues.js';
import { t } from './i18n/index.js';

// Review > Sweep: what the model does across the range, as a line (volume, mass, a size or any measure asked for, against the swept value).
// A value where the model did not build is a red cross on the axis and breaks the line; a value the parameter cannot take (outside its
// domain) is a grey cross. The value the model has now is a dashed line (EXP-025). Clicking a point calls `onPick(value)` (preview it).
// `limits`: rule lines [{ label, y }] in the measure's unit, drawn across (EXP-052).
const W = 520, H = 190, L = 56, R = 12, T = 12, B = 32;
const tidy = n => (Math.abs(n) >= 100 ? Math.round(n) : Number(n.toPrecision(3)));
const readNumber = text => { const found = /^\s*(-?\d*\.?\d+(?:[eE][-+]?\d+)?)/.exec(String(text ?? '')); return found ? Number(found[1]) : NaN; };
// Round steps for an axis from a to b: 1, 2 or 5 times a power of ten, four to six ticks.
export function niceTicks(a, b, want = 5) {
  if (!(b > a)) return [a];
  const raw = (b - a) / want, power = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(n => n * power).find(n => n >= raw) || raw;
  const out = [];
  for (let value = Math.ceil(a / step) * step; value <= b + step * 1e-9; value += step) out.push(Number(value.toPrecision(12)));
  return out.length >= 2 ? out : [a, b];
}

export default function SweepChart({ rows, parameter, current = '', extra = [], display = null, onPick = null, limits = [] }) {
  const measures = sweepMeasures(rows, display, extra);
  const [picked, setPicked] = useState(null), [limitText, setLimitText] = useState('');   // a line the person draws across: a mass not to pass
  const measure = measures.find(item => item.id === picked) || measures.find(item => item.id === 'mass') || measures[0];
  if (!measure) return null;
  const points = sweepSeries(rows, measure.id, display, extra);
  const ys = points.filter(point => point.y !== null).map(point => point.y), xs = points.map(point => point.x);
  if (points.length < 2 || !ys.length) return null;
  const typed = Number(String(limitText).replace(',', '.'));
  const lines = [...(limits || []), ...(limitText.trim() && Number.isFinite(typed) ? [{ measure: measure.id, y: typed, label: `limit ${typed}` }] : [])].filter(line => line.measure === measure.id && Number.isFinite(line.y));
  let [y0, y1] = [Math.min(...ys, ...lines.map(line => line.y)), Math.max(...ys, ...lines.map(line => line.y))], [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  if (y0 === y1) { y0 -= Math.abs(y0) * 0.1 || 1; y1 += Math.abs(y1) * 0.1 || 1; }
  if (x0 === x1) { x0 -= 1; x1 += 1; }
  const px = x => L + (x - x0) / (x1 - x0) * (W - L - R), py = y => T + (1 - (y - y0) / (y1 - y0)) * (H - T - B);
  const runs = [];   // the line, broken where the model failed
  points.forEach(point => { if (point.y === null) runs.push([]); else { if (!runs.length) runs.push([]); runs[runs.length - 1].push(point); } });
  const unit = (/[A-Za-z°]+\s*$/.exec(points[0].value) || [''])[0].trim();
  const now = readNumber(current);
  const fails = points.filter(point => point.y === null && !point.refused).length, refused = points.filter(point => point.refused).length;
  return <figure className="sweep-chart">
    <div className="sweep-chart-head">
      <label>{t('Plot')}<select aria-label={t('Sweep chart measure')} value={measure.id} onChange={event => setPicked(event.target.value)}>{measures.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      <span>{measure.label}{measure.unit ? ` (${measure.unit})` : ''} against {parameter}{unit ? ` (${unit})` : ''}</span>
      <label>{t('Limit')}<input aria-label={t('Limit line')} className="sweep-limit" inputMode="decimal" placeholder={measure.unit || 'value'} value={limitText} onChange={event => setLimitText(event.target.value)} /></label>
      {lines.length > 0 && <span className="sweep-chart-note">{t('{length} above the line', { length: points.filter(point => point.y !== null && lines.some(line => point.y > line.y)).length })}</span>}
      {!measures.some(item => item.id === 'mass') && <span className="sweep-chart-note">{t('Give the model a material to plot its mass.')}</span>}
    </div>
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('{label} against {parameter}', { label: measure.label, parameter: parameter })}>
      <line className="axis" x1={L} y1={H - B} x2={W - R} y2={H - B} /><line className="axis" x1={L} y1={T} x2={L} y2={H - B} />
      {niceTicks(y0, y1).map((y, index) => <g key={`y${index}`}><line className="grid" x1={L} x2={W - R} y1={py(y)} y2={py(y)} /><text className="tick" x={L - 6} y={py(y) + 4} textAnchor="end">{tidy(y)}</text></g>)}
      {niceTicks(x0, x1).map((x, index) => <text key={`x${index}`} className="tick" x={px(x)} y={H - B + 16} textAnchor="middle">{tidy(x)}</text>)}
      {Number.isFinite(now) && now >= x0 && now <= x1 && <g className="now"><line x1={px(now)} x2={px(now)} y1={T} y2={H - B} /><text x={px(now) + 3} y={T + 10}>now</text></g>}
      {lines.map((line, index) => <g key={`r${index}`} className="limit"><line x1={L} x2={W - R} y1={py(line.y)} y2={py(line.y)} /><text x={W - R - 2} y={py(line.y) - 3} textAnchor="end">{line.label}</text></g>)}
      {runs.filter(run => run.length).map((run, index) => <polyline key={`l${index}`} className="line" points={run.map(point => `${px(point.x)},${py(point.y)}`).join(' ')} />)}
      {points.map((point, index) => point.y === null
        ? <g key={`p${index}`} className={point.refused ? 'fail refused' : 'fail'}><title>{point.value}: {point.refused ? t('outside what the parameter takes') : t('does not build')}</title><path d={`M${px(point.x) - 4},${H - B - 4}l8,8m0,-8l-8,8`} /></g>
        : <circle key={`p${index}`} className={`dot${onPick ? ' pickable' : ''}`} cx={px(point.x)} cy={py(point.y)} r={4} onClick={onPick ? () => onPick(point.value) : undefined}><title>{`${point.value}: ${point.y} ${measure.unit}${onPick ? ' · click to preview' : ''}`}</title></circle>)}
    </svg>
    {(fails > 0 || refused > 0) && <figcaption className="sweep-chart-note">{[fails ? `${fails} value${fails > 1 ? 's do' : ' does'} not build (red)` : '', refused ? `${refused} outside what ${parameter} takes (grey)` : ''].filter(Boolean).join(' · ')}</figcaption>}
  </figure>;
}

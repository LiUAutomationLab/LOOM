import React from 'react';
import { AlertTriangle, Check } from 'lucide-react';
import { legendStops } from '../analysisOverlays.js';
import { LARGE_SHOW, largeLegend, largeVerdict, loadCurve } from './largeBendingModel.js';

const W = 260, H = 130;

/** The result of Bending and yielding: movement against load, how much has yielded, and what stays when the load is off. */
export default function LargeResult({ answer, show, setShow, small }) {
  const s = answer.summary, verdict = largeVerdict(s), curve = loadCurve(answer.curve, W, H), legend = largeLegend(answer, show);
  return <>
    <p className={`frame-verdict ${verdict.tone}`}>{verdict.text}</p>
    {!s.complete && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {s.notes[0]}</p>}
    <p><small>{s.material_note}</small></p>
    <dl className="flight-facts">
      <div><dt>Most movement</dt><dd>{small(s.max_displacement_m, 3)}</dd></div>
      <div><dt>Left with the load off</dt><dd>{s.permanent_m === null ? 'not known' : small(s.permanent_m, 3)}</dd></div>
      <div><dt>Most stress</dt><dd>{s.max_von_mises_mpa.toFixed(1)} MPa</dd></div>
      {s.yields && <div><dt>Most plastic strain</dt><dd>{(s.max_plastic_strain * 100).toFixed(2)} %</dd></div>}
      <div><dt>Elements</dt><dd>{s.cells} of {small(s.size_m, 2)}</dd></div>
    </dl>
    {curve && <figure className="large-curve"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Movement against load">
      <line x1="8" y1={H - 8} x2={W - 8} y2={H - 8} /><line x1="8" y1="8" x2="8" y2={H - 8} />
      {s.first_yield !== null && <line className="yield" x1="8" x2={W - 8} y1={curve.y(s.first_yield)} y2={curve.y(s.first_yield)} />}
      <polyline className="on" points={curve.on} />{curve.off && <polyline className="off" points={curve.off} />}
    </svg><figcaption><small>Up: share of the load, to 100 %. Across: movement of the point that moves most, to {small(curve.most, 2)}. Solid: load going on. Dashed: coming off.{s.first_yield !== null ? ' Thin line: first yielding.' : ''}</small></figcaption></figure>}
    <div className="frame-show" role="radiogroup" aria-label="Show in 3D">{LARGE_SHOW.filter(([value]) => value === 'stress' || (value === 'yielded' && s.yields) || (value === 'left' && answer.left.length > 0)).map(([value, label]) =>
      <label key={value}><input type="radio" name="large-show" checked={show === value} onChange={() => setShow(value)} />{label}</label>)}</div>
    <div className="frame-legend" aria-label={legend.unit === 'MPa' ? 'Von Mises stress, MPa' : 'Plastic strain, %'}><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops(legend).map(stop => stop.color).join(', ')})` }} /><span>0</span><span>{legend.max.toPrecision(3)} {legend.unit}</span></div>
    <small>{s.shape_scale === 1 ? 'The shape is drawn as it really is, not enlarged.' : `Shape drawn ${s.shape_scale.toPrecision(2)} times larger than it moves, so it can be seen.`} Solved by {s.solver_name}.</small>
    <details className="frame-hand"><summary>Checks you can make by hand</summary>
      <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table></details>
    {s.notes.length > 0 && <details><summary>{s.notes.length} note{s.notes.length === 1 ? '' : 's'}</summary><ul>{s.notes.map(note => <li key={note}>{note}</li>)}</ul></details>}
  </>;
}

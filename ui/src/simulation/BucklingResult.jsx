import React from 'react';
import { AlertTriangle, Check } from 'lucide-react';
import { legendStops } from '../analysisOverlays.js';
import { bucklingVerdict, firstText, times } from './bucklingModel.js';

/** The result of Buckling: the factor in words, what comes first, and the first shapes the part folds to. */
export default function BucklingResult({ answer, show, setShow, small }) {
  const s = answer.summary, verdict = bucklingVerdict(s), at = Number(show) || 0;
  return <>
    <p className={`frame-verdict ${verdict.tone}`}>{verdict.text}</p>
    {!s.settled && <p className="motion-warning" role="alert"><AlertTriangle size={12} /> {s.notes[0]}</p>}
    <p>{firstText(s)}</p>
    {s.factor !== null && <p><small>This is for a perfect part. Real parts fold below this load, because of small imperfections. How far below is not known here.</small></p>}
    <dl className="flight-facts">
      {s.change !== null && <div><dt>Change between two meshes</dt><dd>{(s.change * 100).toFixed(1)} %</dd></div>}
      <div><dt>Most stress at this load</dt><dd>{s.max_von_mises_mpa.toFixed(1)} MPa</dd></div>
      {s.reversed_factor !== null && <div><dt>Load turned round</dt><dd>{times(-s.reversed_factor)} x</dd></div>}
      <div><dt>Elements</dt><dd>{s.cells} of {small(s.size_m, 2)}</dd></div>
    </dl>
    {s.reversed_factor !== null && <small>Written as {'−'}{times(-s.reversed_factor)}: that buckling happens only if the load is turned round.</small>}
    {s.factors.length > 0 && <>
      <div className="frame-show" role="radiogroup" aria-label="Show in 3D">{s.factors.map((factor, i) =>
        <label key={i}><input type="radio" name="buckling-show" checked={at === i} onChange={() => setShow(String(i))} />Shape {i + 1}, at {times(factor)} x</label>)}</div>
      <div className="frame-legend" aria-label="Movement, share of the most"><div className="frame-ramp" style={{ background: `linear-gradient(90deg, ${legendStops({ type: 'range', min: 0, max: 1 }).map(stop => stop.color).join(', ')})` }} /><span>still</span><span>moves most</span></div>
      <small>Only the shape is known, not how far it moves. The first shape is the one that happens.</small></>}
    <small>Solved by {s.solver_name}.</small>
    <details className="frame-hand"><summary>Checks you can make by hand</summary>
      <table><tbody>{answer.hand_checks.map(row => <tr key={row.check}><td>{row.check}</td><td>Hand: {row.hand}</td><td>Solver: {row.solver}</td><td>{row.ok ? <Check size={12} /> : <AlertTriangle size={12} />}</td></tr>)}</tbody></table></details>
    {s.notes.length > 0 && <details><summary>{s.notes.length} note{s.notes.length === 1 ? '' : 's'}</summary><ul>{s.notes.map(note => <li key={note}>{note}</li>)}</ul></details>}
  </>;
}

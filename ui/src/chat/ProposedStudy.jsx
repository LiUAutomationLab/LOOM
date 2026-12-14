import React, { useEffect, useState } from 'react';
import { Check, Target, TriangleAlert } from 'lucide-react';
import { api } from '../model.js';
import { setOptimiseTarget } from '../optimize/optimizeTarget.js';
import './proposedStudy.css';

const number = value => String(Number(Number(value).toPrecision(5)));
const symbol = { '<=': '≤', '>=': '≥' };

/** The optimisation the assistant set up, for you to read before anything is saved. Saving is this card's button, never the model's. */
export default function ProposedStudy({ result, sourcePath, stale }) {
  const [existing, setExisting] = useState(null), [busy, setBusy] = useState(false), [saved, setSaved] = useState(false), [error, setError] = useState('');
  useEffect(() => {
    if (!result.ok) return;
    api(`/api/optimization/study?path=${encodeURIComponent(sourcePath)}`).then(reply => setExisting(reply.study)).catch(() => {});
  }, [sourcePath, result.ok]);

  if (!result.ok) return <section className="proposal proposal-bad" aria-label="Optimisation setup problems">
    <header><TriangleAlert size={15} /><strong>The study could not be set up</strong></header>
    <ul>{result.problems.map(problem => <li key={problem}>{problem}</li>)}</ul></section>;

  const study = result.study;
  const unit = variable => result.valid.parameters.find(p => p.name.replace(/[^A-Za-z0-9_]/g, '_') === variable.name)?.unit || '';
  const save = async open => {
    setBusy(true); setError('');
    try {
      await api('/api/optimization/study', { method: 'POST', body: JSON.stringify({ path: sourcePath, study }) });
      setSaved(true);
      window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text: `Saved the optimisation study “${study.name}” for this model.` } }));
      if (open) { setOptimiseTarget(sourcePath); window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'optimise' } })); }   // opening the saved study is an explicit choice of this model
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  return <section className="proposal" aria-label="Proposed optimisation">
    <header><Target size={15} /><strong>{study.name}</strong><span className="proposal-chip">{result.summary.evaluations} designs</span></header>
    <div className="proposal-body">
      <h5>Vary</h5>
      <ul className="proposal-rows">{study.variables.map(variable => <li key={variable.name}>
        <span>{variable.name}</span>
        <span className="proposal-pill">{number(variable.low)} → {number(variable.high)}{unit(variable) ? ` ${unit(variable)}` : ''}{variable.kind === 'int' ? ' · whole' : ''}</span></li>)}</ul>
      <h5>Goals</h5>
      <ul className="proposal-rows">
        {study.objectives.map(goal => <li key={goal.response}><span>{goal.response}</span><span className={`proposal-pill ${goal.goal}`}>{goal.goal === 'min' ? 'minimise' : 'maximise'}</span></li>)}
        {study.constraints.map((limit, i) => <li key={i}><span>{limit.response}</span><span className="proposal-pill limit">{symbol[limit.op]} {number(limit.value)}</span></li>)}
        {(study.derived || []).map(row => <li key={row.name}><span>{row.name}</span><span className="proposal-pill calc">{row.expression}</span></li>)}</ul>
      <p className="proposal-line">{result.summary.sampling} designs sampled across the space, then {result.summary.search} searched with NSGA-II.</p>
      {result.notes.length > 0 && <ul className="proposal-notes">{result.notes.map(note => <li key={note}>{note}</li>)}</ul>}
      {existing && !saved && <p className="proposal-warn">Saving replaces the study already saved for this model{existing.name ? ` (“${existing.name}”)` : ''}.</p>}
      {error && <p className="proposal-error" role="alert">{error}</p>}
    </div>
    <footer>
      {saved ? <span className="proposal-saved" role="status"><Check size={14} /> Saved. Open the Optimise workspace to run it.</span> : <>
        <button type="button" className="button primary" disabled={busy || stale} onClick={() => save(true)} title={stale ? 'The model changed: ask again' : 'Save this study and open the Optimise workspace'}>Save and open Optimise</button>
        <button type="button" className="button" disabled={busy || stale} onClick={() => save(false)}>Save only</button></>}
    </footer>
  </section>;
}

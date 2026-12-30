import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, LayoutGrid, Play, RotateCcw, Scale, Square, Trash2, Timer } from 'lucide-react';
import { api } from '../model.js';
import { t } from '../i18n/index.js';
import { RunsOverlay } from './Charts.jsx';
import { CLASS_LABEL, atRangeEnd, beforeRun, bestOf, designAssignments, designClass, formatNumber, formatSeconds, margins, runTiming, shortlist, solvedBy, solvedText, usesQuick } from './optimizeModel.js';

const isLow = row => row.end === 'lower';

/** The run bar (P1, OPT-058): Run or Stop on the page itself, how far the run is, the time a design takes and the time left, and "Stopping"
    while the design being built finishes. */
export function RunBar({ run, running, busy, problems, onRun, onStop }) {
  const timing = runTiming(run);
  const stopping = run?.stopping || run?.state === 'cancelling';
  return <div className="opt-runbar" role="group" aria-label={t('Run')}>
    {running
      ? <button type="button" className="button danger" onClick={onStop} disabled={stopping}><Square size={14} aria-hidden="true" />{stopping ? t('Stopping…') : t('Stop')}</button>
      : <button type="button" className="button primary" onClick={onRun} disabled={busy} title={problems.length ? problems.join('\n') : t('Build the designs of this study')}><Play size={14} aria-hidden="true" />{t('Run')}</button>}
    {run && <span className={`opt-state s-${run.state}`} role="status">
      {running && run.phase === 'checking' && !stopping ? t('Checking the best designs with Fitted') : running ? (stopping ? t('Stopping after design {value}…', { value: run.count + 1 }) : t('Design {count} of {budget}', { count: run.count, budget: run.budget }))
        : run.state === 'done' ? t('Done · {count} designs', { count: run.count }) : run.state === 'stopped' ? t('Stopped · {count} designs', { count: run.count }) : run.state === 'cancelled' ? t('Stopped by you · {count} designs', { count: run.count }) : t(run.state)}
    </span>}
    {timing && <span className="opt-timing"><Timer size={13} aria-hidden="true" />{formatSeconds(timing.each)} {t('a design')}{running && run.phase !== 'checking' && timing.left > 0 ? t(' · about {left} left', { left: formatSeconds(timing.left) }) : ''}</span>}
    {run?.chosen && <span className="opt-hint" title={t('What Automatic chose after the DOE')}>{t('Automatic chose {method}', { method: run.chosen })}</span>}
    {!running && run?.message && run.state !== 'failed' && /time limit|nothing better|repeat/i.test(run.message) && <span className="opt-hint">{run.message}</span>}
  </div>;
}

/** A run that ended early, or that the Studio lost in a restart (P3, OPT-001/035): its designs are kept; continue it, keep it, or delete it. */
export function StoppedBanner({ run, onContinue, onDelete, onKeep }) {
  const [extra, setExtra] = useState(Math.max(10, (run.budget || 0) - (run.count || 0)));
  return <div className="opt-banner" role="alert">
    <AlertTriangle size={16} aria-hidden="true" />
    <span>{run.message || t('This run stopped after {count} of {budget} designs. The designs it made are kept.', { count: run.count, budget: run.budget })}</span>
    <label className="opt-inline">{t('More designs')} <input type="number" min="1" max="5000" value={extra} onChange={e => setExtra(e.target.value)} /></label>
    <button type="button" className="button primary" onClick={() => onContinue(Number(extra))}><RotateCcw size={14} aria-hidden="true" />{t('Continue')}</button>
    <button type="button" className="button" onClick={onKeep}>{t('Keep as it is')}</button>
    <button type="button" className="button" onClick={onDelete}><Trash2 size={14} aria-hidden="true" />{t('Delete')}</button>
  </div>;
}

/** The decision panel (P2, OPT-033/034): how much each goal matters, the best few designs for those weights, and a flag on a design that sits at
    the end of its range (a wider range may do better). */
/** The shortlist as the variant gallery's designs (OPT-045): values keyed by the model's parameter names, in the parameter's unit. A choice of
 *  configuration is not sent (the gallery builds values on the open model). */
export function galleryDesigns(study, ranked, info) {
  return ranked.map(({ design }) => ({ label: `Design ${design.id}`, values: designAssignments(study, design, info) })).filter(row => Object.keys(row.values).length);
}

export function DecisionPanel({ run = null, study, designs, weights, setWeights, selected, onSelect, info = null, galleryOpen = false }) {
  const ranked = shortlist(designs, study, weights).slice(0, 5);
  if (!designs.some(d => d.status === 'ok')) return null;
  const { design: best, by } = run ? bestOf(run, weights) : { design: ranked[0]?.design, by: '' };
  if (by === 'fitted' && best) { const at = ranked.findIndex(row => row.design.id === best.id); ranked.unshift(at >= 0 ? ranked.splice(at, 1)[0] : { design: best, score: null }); }   // the winner first, also where Quick left it out
  const several = study.objectives.length > 1;
  return <section className="opt-decision" aria-label={t('Choose a design')}>
    <h3><Scale size={14} aria-hidden="true" />{t('Choose a design')}</h3>
    {several && <div className="opt-weights">{study.objectives.map(o => <label key={o.response} className="opt-weight">
      <span>{o.response}</span>
      <input type="range" min="0" max="3" step="0.25" value={weights[o.response] ?? o.weight ?? 1} aria-label={t('How much {response} matters', { response: o.response })}
        onChange={e => setWeights(w => ({ ...w, [o.response]: Number(e.target.value) }))} />
      <em>{formatNumber(Number(weights[o.response] ?? o.weight ?? 1))}×</em></label>)}</div>}
    {!ranked.length ? <p className="opt-hint">{t('No design meets every limit yet.')} {study.constraints.length ? t('Look at the limits that break most (the design table, Infeasible), or widen the ranges.') : ''}</p>
      : <ol className="opt-shortlist">{ranked.map(({ design, score }, i) => {
        const ends = atRangeEnd(study, design);
        return <li key={design.id}><button type="button" className={design.id === selected ? 'selected' : ''} onClick={() => onSelect(design.id)}>
          <b>{by === 'fitted' && design.id === best?.id ? t('Winner') : i === 0 && by !== 'none' && by !== 'fitted' ? t('Best') : `#${i + 1}`}</b> <span>{t('Design {id}', { id: design.id })}</span>
          <small>{study.objectives.map(o => `${o.response} ${formatNumber(design.outputs?.[o.response])}`).join(' · ')}{several && score !== null ? t(' · distance {score}', { score: formatNumber(score) }) : ''}</small>
          {by && <small className="opt-by">{solvedText(solvedBy(run, design.id))}</small>}
          {ends.length > 0 && <small className="opt-edge" title={t('This design sits at the end of a range: a wider range may do better')}>{t('at the')} {ends.map(e => t(isLow(e) ? 'lower end of {name}' : 'upper end of {name}', { name: e.name })).join(', ')}</small>}
        </button></li>;
      })}</ol>}
    {ranked.length > 1 && info && <button type="button" className="button" disabled={!galleryOpen}
      title={galleryOpen ? t('See these designs side by side as pictures, and compare two in 3D') : t('Open this study\'s model to see its designs in the gallery')}
      onClick={() => {   // the gallery lives with the Browser of the Design workspace: go there, then hand it the designs (the study stays as it is)
        const detail = { source: 'values', variants: galleryDesigns(study, ranked, info) };
        window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'design' } }));
        window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-open-gallery', { detail })), 400);
      }}>
      <LayoutGrid size={14} aria-hidden="true" />{t('Show in gallery')}</button>}
  </section>;
}

/** A limit's own unit: a value in SI shown in the unit the limit was written in (the factor is the limit's SI value over what was entered). */
export function inLimitUnit(c, si) {
  if (!c?.unit || !Number.isFinite(si)) return formatNumber(si);
  const factor = Number(c.entered) ? c.value / c.entered : 1;
  return `${formatNumber(si / factor)} ${c.unit}`;
}

/** How far each limit is from breaking for the selected design (OPT-051), in the unit the limit was written in. */
export function Margins({ study, design }) {
  const rows = margins(study, design);
  if (!rows.length) return null;
  return <span className="opt-margins">{rows.map(r => <span key={r.response + r.op} className={r.broken ? 'err' : ''}
    title={r.broken ? t('This limit is broken') : t('How much room is left before the limit breaks')}>
    {r.response} {r.op === '<=' ? '≤' : r.op === '>=' ? '≥' : '='} {formatNumber(r.entered ?? r.value)}{r.unit ? ' ' + r.unit : ''}: {r.value === null ? t('not measured') : r.broken ? t('over by {r}', { r: inLimitUnit(r, Math.abs(r.margin)) }) : t('{r} to spare', { r: inLimitUnit(r, r.margin) })}
  </span>)}</span>;
}

/** "Check the study" (OPT-057): ranges against the model's values, then one build for the time a design takes and the whole run's estimate,
    and each range end built once. */
export function CheckPanel({ sourcePath, study, setProblems }) {
  const [check, setCheck] = useState(null);
  useEffect(() => {
    if (!check || check.state !== 'running') return undefined;
    const timer = setTimeout(() => api(`/api/optimization/check?id=${check.id}`).then(setCheck).catch(e => setCheck({ state: 'failed', error: e.message })), 800);
    return () => clearTimeout(timer);
  }, [check]);
  const start = ends => api('/api/optimization/check', { method: 'POST', body: JSON.stringify({ path: sourcePath, study: { ...study, model: sourcePath }, ends }) })
    .then(setCheck).catch(e => setProblems?.([e.message]));
  return <div className="opt-check-study">
    <button type="button" className="button" onClick={() => start(false)} disabled={check?.state === 'running'}><CheckCircle2 size={14} aria-hidden="true" />{t('Check the study')}</button>
    <button type="button" className="button" onClick={() => start(true)} disabled={check?.state === 'running'} title={t('Also build each variable at both ends of its range')}>{t('Check with range ends')}</button>
    {check && <div className="opt-check-result" role="status">
      {check.problems?.length > 0 && <ul className="opt-problems">{check.problems.map(p => <li key={p}>{p}</li>)}</ul>}
      {check.state === 'running' && <span>{t('Building the start design…')}</span>}
      {check.state === 'failed' && <span className="err">{check.error}</span>}
      {check.state === 'done' && <span>{t('One design takes {each}: {n} designs take about {total}.', { each: formatSeconds(check.seconds), n: check.designs, total: formatSeconds(check.estimate_seconds) })}</span>}
      {check.state === 'done' && beforeRun(check.fitted).lines.map(line => <span key={line}>{line}</span>)}
      {(check.ends || []).filter(e => !e.ok).map(e => <span key={e.variable + e.end} className="err">{t(isLow(e) ? '{name} at its lower end ({value}) does not build: {error}' : '{name} at its upper end ({value}) does not build: {error}', { name: e.variable, value: formatNumber(e.value), error: e.error })}</span>)}
      {check.state === 'done' && (check.ends || []).length > 0 && (check.ends || []).every(e => e.ok) && <span>{t('Every range end builds.')}</span>}
    </div>}
  </div>;
}

/** "How sure?" (OPT-039): a few designs scattered around the chosen one; the share that still meets every limit. */
export function HowSure({ sourcePath, run, design, setProblems }) {
  const [sure, setSure] = useState(null), [share, setShare] = useState(2);
  useEffect(() => {
    if (!sure?.id || sure.done) return undefined;
    const timer = setTimeout(() => api(`/api/optimization/run?id=${sure.id}&path=${encodeURIComponent(sourcePath)}`).then(snap => setSure({
      id: sure.id, count: snap.count, budget: snap.budget, done: !['pending', 'running'].includes(snap.state), summary: snap.robust, state: snap.state,
    })).catch(e => setSure({ done: true, error: e.message })), 900);
    return () => clearTimeout(timer);
  }, [sure]);
  useEffect(() => setSure(null), [design?.id]);
  if (!run.study.constraints?.length) return null;
  const go = () => api('/api/optimization/robust', { method: 'POST', body: JSON.stringify({ id: run.id, path: sourcePath, design: design.id, samples: 12, share: share / 100 }) })
    .then(r => setSure({ id: r.id, count: 0, budget: 12 })).catch(e => setProblems?.([e.message]));
  const s = sure?.summary;
  return <span className="opt-sure">
    <button type="button" className="button" onClick={go} disabled={Boolean(sure && !sure.done)} title={t('Build 12 designs scattered around this one and count how many still meet every limit')}>{t('How sure?')}</button>
    <label className="opt-inline">± <input type="number" min="0.5" max="20" step="0.5" value={share} onChange={e => setShare(e.target.value)} aria-label={t('Scatter, per cent of each range')} />{t('% of each range')}</label>
    {sure && !sure.done && <span role="status">{t('Building {count} of {budget}…', { count: sure.count, budget: sure.budget })}</span>}
    {sure?.error && <span className="err">{sure.error}</span>}
    {sure?.done && s?.samples > 0 && <span role="status" className={s.share < 0.8 ? 'err' : ''}>{t('{share}% of {n} nearby designs meet every limit', { share: Math.round(s.share * 100), n: s.samples })}{usesQuick(run.study) ? ` (${solvedText('quick')})` : ''}
      {Object.entries(s.worst || {}).map(([k, v]) => <span key={k}> {t('· worst')} {k} {inLimitUnit((run.study.constraints || []).find(c => c.response === k), v)}</span>)}</span>}
  </span>;
}

/** Compare this run with another of the same model (OPT-036): counts, designs on the front, and the best value of each goal. */
export function CompareRuns({ sourcePath, run, runs }) {
  const others = runs.filter(r => r.id !== run.id && r.purpose !== 'robust');
  const [other, setOther] = useState(''), [snap, setSnap] = useState(null);
  useEffect(() => {
    if (!other) { setSnap(null); return; }
    api(`/api/optimization/run?id=${other}&path=${encodeURIComponent(sourcePath)}`).then(setSnap).catch(() => setSnap(null));
  }, [other, sourcePath]);
  if (!others.length) return null;
  const line = r => {
    const designs = r.designs || [], { design: best, by } = bestOf(r);
    return { count: designs.length, feasible: designs.filter(d => d.feasible && d.status === 'ok').length, front: designs.filter(d => designClass(d) === 'front').length,
      best: Object.fromEntries((r.study.objectives || []).map(o => [o.response, ((by === 'fitted' && r.fitted?.rows?.find(row => row.design === best?.id)?.fitted) || best?.outputs)?.[o.response]])), id: best?.id, by };
  };
  const a = line(run), b = snap ? line(snap) : null;
  const goals = [...new Set([...(run.study.objectives || []).map(o => o.response), ...((snap?.study?.objectives) || []).map(o => o.response)])];
  return <section className="opt-compare-runs" aria-label={t('Compare runs')}>
    <label className="opt-inline">{t('Compare with')} <select value={other} onChange={e => setOther(e.target.value)}><option value="">{t('another run…')}</option>
      {others.map(r => <option key={r.id} value={r.id}>{t('{name} · {id} · {n} designs', { name: r.name || t('Run'), id: r.id, n: r.count })}</option>)}</select></label>
    {b && <table className="opt-compare"><thead><tr><th></th><th>{t('This run ({id})', { id: run.id })}</th><th>{t('Run {id}', { id: snap.id })}</th></tr></thead><tbody>
      <tr><td>{t('Designs')}</td><td>{a.count}</td><td>{b.count}</td></tr>
      <tr><td>{t('Meet every limit')}</td><td>{a.feasible}</td><td>{b.feasible}</td></tr>
      <tr><td>{t(CLASS_LABEL.front)}</td><td>{a.front}</td><td>{b.front}</td></tr>
      {goals.map(g => <tr key={g}><td>{t('Best {goal}', { goal: g })}</td><td>{formatNumber(a.best[g])}</td><td>{formatNumber(b.best[g])}</td></tr>)}
      <tr><td>{t('Best design')}</td><td>{a.id ?? '–'}{a.by && a.id ? <small> {solvedText(a.by)}</small> : null}</td><td>{b.id ?? '–'}{b.by && b.id ? <small> {solvedText(b.by)}</small> : null}</td></tr>
    </tbody></table>}
    {b && <RunsOverlay a={run} b={snap} aLabel={t('This run ({id})', { id: run.id })} bLabel={t('Run {id}', { id: snap.id })} />}
  </section>;
}

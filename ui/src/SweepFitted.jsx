import React, { useEffect, useRef, useState } from 'react';
import { ShieldCheck, Square } from 'lucide-react';
import { t } from './i18n/index.js';
import InfoTip from './InfoTip.jsx';
import { FittedTable } from './optimize/FittedResult.jsx';
import { minutesSpan } from './optimize/optimizeModel.js';
import './optimize/optimize.css';

const SOLID = 'structure.solid:';
/** The rows of a sweep or a gallery as the check takes them: what makes each variant and what was measured on it, without its pictures. */
export const checkRows = items => items.map(item => ({ variant: item.variant, ok: Boolean(item.ok), now: Boolean(item.now), mass: item.mass, volume: item.volume, measures: item.measures || {} }));
/** Solid stress is among what was measured, so there is something to check. */
export const hasStress = (rows, limits = []) => rows.some(row => row.ok && Object.keys(row.measures || {}).some(key => key.startsWith(SOLID))) || limits.some(limit => String(limit.measure).startsWith(SOLID));

/** "Check the best with Fitted" under a sweep or a gallery whose stresses are by Quick: the best variants for a goal, within the Brief's limits, solved
    again, and the winner named from those (studio/sweep_fitted.py; the same table as Optimise). `rows`: checkRows(); `names`: what each is called. */
export default function SweepFitted({ tools, rows, names, limits = [], measures = [] }) {
  const mass = rows.some(row => Number.isFinite(row.mass));
  const [goal, setGoal] = useState(limits.length ? (mass ? 'min mass' : 'min volume') : `min ${SOLID}max_von_mises`), [count, setCount] = useState(3);
  const [job, setJob] = useState(null), [ask, setAsk] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const key = JSON.stringify(rows.map(row => row.variant));
  useEffect(() => { setJob(null); setAsk(null); setError(''); }, [key]);
  useEffect(() => {
    if (job?.state !== 'running') return undefined;
    const timer = setTimeout(() => tools.fitted({ do: 'status', id: job.id }).then(next => { if (live.current) setJob(next); }).catch(failure => { setError(failure.message); setJob(null); }), 1000);
    return () => clearTimeout(timer);
  }, [job]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!tools.fitted || !hasStress(rows, limits)) return null;
  const goals = [...(mass ? [['min mass', 'Smallest mass']] : []), ['min volume', 'Smallest volume'], [`min ${SOLID}max_von_mises`, 'Lowest stress'], [`min ${SOLID}max_displacement`, 'Least movement'], [`max ${SOLID}safety_factor`, 'Highest safety factor']]
    .filter(([id]) => !id.includes(SOLID) || measures.includes(id.split(' ')[1]) || limits.some(limit => limit.measure === id.split(' ')[1]));
  const picked = goals.some(([id]) => id === goal) ? goal : goals[0][0];
  const start = async (long = false) => {
    setBusy(true); setError('');
    const [way, response] = picked.split(' ');
    try { const answer = await tools.fitted({ do: 'start', rows, limits, goal: { goal: way, response }, count: Number(count) || 3, long }); if (answer.ask) setAsk(answer.ask); else { setAsk(null); setJob(answer); } }
    catch (failure) { setError(failure.message || String(failure)); } finally { setBusy(false); }
  };
  const running = job?.state === 'running', walls = (job?.about?.coarse || ask?.coarse || []).find(row => row.kind === 'wall');
  return <section className="pw-card opt-fitted-sweep" aria-label={t('Check the best with Fitted')}>
    <div className="gallery-tools"><strong>{t('Quick only, not checked')}</strong>
      <label>{t('Best is')}<select aria-label={t('What the best variant is')} value={picked} disabled={busy || running} onChange={event => setGoal(event.target.value)}>{goals.map(([id, label]) => <option key={id} value={id}>{t(label)}</option>)}</select></label>
      <label>{t('How many')}<input type="number" min="1" max="20" value={count} disabled={busy || running} onChange={event => setCount(event.target.value)} /></label>
      {running ? <button type="button" className="button" onClick={() => tools.fitted({ do: 'stop', id: job.id }).then(setJob).catch(failure => setError(failure.message))}><Square size={13} />{t('Stop')}</button>
        : <button type="button" className="button" disabled={busy} onClick={() => start()}><ShieldCheck size={14} />{busy ? t('Preparing…') : t('Check the best with Fitted')}</button>}
      <InfoTip about={t('the check with Fitted')}>{t('The stresses above are by Quick. This solves the current value and the best variants again with Fitted, against the limits of the Brief, and names the winner from those answers only.')}</InfoTip></div>
    {ask && <p className="dialog-hint" role="status">{t('This takes about {time}.', { time: minutesSpan(ask.least, ask.minutes) })} <button type="button" className="button" disabled={busy} onClick={() => start(true)}>{t('Run it anyway')}</button> <button type="button" className="button" onClick={() => setAsk(null)}>{t('Cancel')}</button></p>}
    {walls && <p className="dialog-hint gallery-warn">{t('Quick cannot be trusted to judge these designs. The walls are about {wall} mm and its cubes {cube} mm, so stress and movement can be several times off.', walls)}</p>}
    {error && <p role="alert" className="three-group-error">{error}</p>}
    {job && <FittedTable found={job.found || { state: 'checking', rows: [], order: [], said: [], winner: null }} names={job.names} title={id => names[id - 1] || `${id}`} />}
  </section>;
}

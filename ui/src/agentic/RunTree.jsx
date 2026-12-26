import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CornerDownRight, Square } from 'lucide-react';
import { api } from '../model.js';
import { follow, isOpen, pollInterval, watchOpen } from '../runEvents.js';
import { LIVE, OUTCOME, RUN_STATUS, missionMatches, modelRollup } from './runLists.js';
import { t } from '../i18n/index.js';

// The tree view of the runs on Proposals (it was the Missions page until 2026-12-13): one entry per ask, with its variants side by side, a continued or
// handed-over run under the one it continued, and helpers under the run that asked them. Choosing a run shows it beside the tree, as in the list.
const LINK = { 'handed over': 'Handed over to a bigger model', continued: 'Continued by a person', asked: 'Asked a helper' };
const when = text => { const at = new Date(text || ''); return Number.isNaN(at.getTime()) ? text || '' : at.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); };
const duration = seconds => seconds >= 90 ? `${Math.round(seconds / 60)} min` : `${Math.round(seconds || 0)} s`;
const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;
const worked = node => node.kind === 'agent' ? `${plural(node.usage.edit_steps, 'edit')}, ${plural(node.usage.tool_calls, 'call')}, ${duration(node.usage.seconds)}` : '';

function StopButton({ node, stopping, onStop }) {
  return LIVE.has(node.status) && node.kind === 'agent' && <button type="button" className="button pr-stop" disabled={stopping === node.id} onClick={() => onStop(node)} title={t('Stop it after the model turn it is in')}><Square size={11} /> {t('Stop')}</button>;
}

function RunNode({ node, selected, onSelect, stopping, onStop }) {
  const facts = [worked(node), node.mode === 'safe' && 'safe moves', node.kind === 'chat' && 'from the Chat', node.kind === 'step-build' && 'built in the Chat', node.kind === 'automation' && 'from an automation'].filter(Boolean).join(' · ');
  const said = node.angle || ((LIVE.has(node.status) || ['failed', 'cancelled', 'planned'].includes(node.status)) && node.message) || '';
  return <li>
    {node.link && <span className="pr-run-link"><CornerDownRight size={12} aria-hidden="true" />{LINK[node.link]}</span>}
    {node.kind === 'helper' ? <div className="pr-run helper" title={t('A read-only sub-agent another agent asked one question; it changes nothing')}>
        <span className="pr-run-line"><span className={`pr-status ${node.status}`}>{RUN_STATUS[node.status] || node.status}</span><code>{node.model || t('no model')}</code></span>
        <small>{node.task} · {plural(node.usage.tool_calls, 'step')}, {duration(node.usage.seconds)}</small>
        {node.answer && <small>{t('The helper\'s answer: {answer}', { answer: node.answer })}</small>}</div>
      : <><button type="button" className={`pr-run ${selected === node.id ? 'selected' : ''}`} aria-current={selected === node.id || undefined} onClick={() => onSelect(node.id)}>
          <span className="pr-run-line"><span className={`pr-status ${node.status}`}>{node.undone ? t('Undone') : RUN_STATUS[node.status] || node.status}</span>{node.variant > 0 && <b>{t('Variant {variant}', { variant: node.variant })}</b>}<code>{node.model || t('no model')}</code></span>
          {facts && <small>{facts}</small>}{said && <small className="pr-run-said">{said}</small>}</button>
        <StopButton node={node} stopping={stopping} onStop={onStop} /></>}
    {node.children.length > 0 && <ul>{node.children.map(child => <RunNode key={child.id} node={child} selected={selected} onSelect={onSelect} stopping={stopping} onStop={onStop} />)}</ul>}
  </li>;
}

export default function RunTree({ project, filters, selected, onSelect, setNotice, setProblems }) {
  const [data, setData] = useState(null), [stopping, setStopping] = useState('');
  const alive = useRef(true), latest = useRef({ project });
  latest.current.project = project;   // a slower reply for the previous project must not replace this one's tree
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const load = useCallback(() => api(`/api/harness/missions?project=${encodeURIComponent(project)}`).then(result => { if (alive.current && latest.current.project === project) setData(result); })
    .catch(error => { if (alive.current && latest.current.project === project) setData({ missions: [], error: error.message }); }), [project]);
  useEffect(() => { setData(null); load(); }, [load]);
  const [streaming, setStreaming] = useState(isOpen);
  useEffect(() => watchOpen(setStreaming), []);
  useEffect(() => follow(load, { match: event => event.project === project && !('activity' in event) }), [project, load]);   // live run updates (runEvents.js)
  useEffect(() => {   // every 2 s while something works (a slow fallback with the live stream), every 10 s otherwise: a run started elsewhere shows up too
    const timer = window.setInterval(() => { if (!document.hidden) load(); }, data?.live ? pollInterval(2000) : pollInterval(10000, 20000));
    return () => window.clearInterval(timer);
  }, [data?.live, load, streaming]);
  const stop = async node => {   // the same cancel as beside the run: it stops after the model turn it is in (audit AW-021)
    setStopping(node.id);
    try { await api('/api/harness/runs/cancel', { method: 'POST', body: JSON.stringify({ project, id: node.id }) }); setNotice?.('Cancel requested: it stops after the model turn it is in.'); await load(); }
    catch (failure) { setProblems?.([failure.message]); }
    finally { setStopping(''); }
  };
  if (!data) return <p className="ag-muted">{t('Reading the runs…')}</p>;
  if (data.error) return <p className="ag-warning">{data.error}</p>;
  const shown = data.missions.filter(mission => missionMatches(mission, filters)), rollup = modelRollup(data.missions);
  const node = { selected, onSelect, stopping, onStop: stop };
  return <>
    {data.missions.length > 0 && !shown.length && <p className="ag-muted">{t('No run matches what you are looking for.')}</p>}
    <ol className="pr-tree" aria-label={t('Runs as a tree')}>{shown.map(mission => { const only = mission.runs === 1 ? mission.tree[0] : null; return <li key={mission.id} className="pr-ask">
      {only ? <><button type="button" className={`pr-run ${selected === only.id ? 'selected' : ''}`} aria-current={selected === only.id || undefined} onClick={() => onSelect(only.id)}>
          <span className="pr-run-line"><span className={`pr-status ${only.status}`}>{only.undone ? t('Undone') : RUN_STATUS[only.status] || only.status}</span><small>{when(mission.created)}</small></span>
          <b>{mission.task}</b><small>{[mission.source_path.split('/').pop(), only.model, worked(only), mission.from_chat && 'from the Chat'].filter(Boolean).join(' · ')}</small></button>
          <StopButton node={only} stopping={stopping} onStop={stop} /></>
        : <><div className="pr-ask-head"><span className="pr-run-line"><span className={`pr-status ${mission.outcome === 'working' ? 'running' : mission.outcome}`}>{OUTCOME[mission.outcome] || RUN_STATUS[mission.outcome] || mission.outcome}</span><small>{when(mission.created)}</small>
              {mission.kind === 'variants' && new Set(mission.tree.map(row => row.model)).size > 1 && <span className="ag-badge scope" title={t('Each variant worked on its own model: the model is beside each variant below')}>{t('Arena')}</span>}</span>
            <b>{mission.task}</b><small>{[mission.source_path.split('/').pop(), mission.kind === 'variants' ? plural(mission.tree.length, 'variant') : plural(mission.runs, 'run'),
              !mission.from_chat && `${plural(mission.used.edit_steps, 'edit')}, ${plural(mission.used.tool_calls, 'call')}, ${duration(mission.used.seconds)}${mission.budget_seconds ? ` of ${duration(mission.budget_seconds)}` : ''}`].filter(Boolean).join(' · ')}</small></div>
          <ul>{mission.tree.map(row => <RunNode key={row.id} node={row} {...node} />)}</ul></>}</li>; })}</ol>
    {rollup.length > 1 && <details className="ag-rollup"><summary>{t('By model')} <small className="ag-muted">{t('how often each reached a proposal, and what you did with it')}</small></summary>
      <table className="pr-table"><thead><tr><th>{t('Model')}</th><th>{t('Runs')}</th><th>{t('Proposed')}</th><th>{t('Applied')}</th><th>{t('Rejected')}</th><th title={t('Not proposed or cancelled')}>{t('Failed')}</th><th title={t('Minutes')}>{t('Min')}</th></tr></thead>
        <tbody>{rollup.map(row => <tr key={row.model}><td><code>{row.model}</code></td><td>{row.runs}</td><td>{row.proposed}</td><td>{row.merged}</td><td>{row.rejected}</td><td>{row.failed}</td><td>{Math.round(row.seconds / 6) / 10}</td></tr>)}</tbody></table></details>}
  </>;
}

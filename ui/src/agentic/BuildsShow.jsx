import React, { useEffect, useState } from 'react';
import { Check, Copy, RotateCcw } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { t } from '../i18n/index.js';

const times = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

function Evidence({ row }) {
  return <details><summary>{times(row.evidence.length, 'run')}{row.models.length ? `, ${row.models.join(', ')}` : ''}</summary>
    <ul className="ag-evidence">{row.evidence.map(item => <li key={item.run}><b>{item.project}</b> {item.task} <small className="ag-muted">{item.date}</small>{item.where?.length > 0 && <> <code>{item.where.slice(0, 5).join(', ')}</code></>}</li>)}</ul></details>;
}

// Agentic > Skills: what agents' builds keep getting wrong, with the skill or tool to improve (harness/quality_report.py). Suggestions only.
export default function BuildsShow({ setNotice }) {
  const [data, setData] = useState(null), [problem, setProblem] = useState(''), [copied, setCopied] = useState(false);
  const load = () => { setProblem(''); api('/api/harness/quality-report').then(setData, failure => setProblem(failure.message)); };
  useEffect(load, []);
  const copy = () => navigator.clipboard.writeText(data.markdown).then(() => { setCopied(true); window.setTimeout(() => setCopied(false), 1500); }, () => setNotice?.('The report could not be copied.'));
  const found = data && (data.faults.length > 0 || data.refusals.length > 0);
  return <section className="ag-builds">
    <h3>{t('What the builds show')}</h3>
    <p className="ag-muted">{t('Faults seen in more than one build.')} <InfoTip about={t('the list')}>{t('Faults that more than one build had, and calls a tool refused more than once, in every project. Each names the skill or tool to improve. Nothing is changed by itself.')}</InfoTip></p>
    {problem && <p className="ag-warning">{problem} <button type="button" className="button" onClick={load}>{t('Retry')}</button></p>}
    {!data ? !problem && <p className="ag-muted">{t('Reading the runs…')}</p> : <>
      <div className="ag-toolbar"><span className="ag-muted">{times(data.runs, 'run')} {t('read,')} {data.judged} {t('with a build quality score')}{data.mean_score != null ? t(', {mean_score} of 100 on average', { mean_score: data.mean_score }) : ''}{data.once ? `. ${times(data.once, 'other finding')} seen only once` : ''}.</span>
        <button type="button" className="button" onClick={load}><RotateCcw size={13} aria-hidden="true" /> {t('Read again')}</button>
        {found && <button type="button" className="button" title={t('Copy it as text, for a task or an issue')} onClick={copy}>{copied ? <Check size={13} aria-hidden="true" /> : <Copy size={13} aria-hidden="true" />} {copied ? t('Copied') : t('Copy report')}</button>}</div>
      {data.judged === 0 && <p className="ag-muted">{t('No build has a score yet: each one gets it from now on, when it ends.')}</p>}
      {data.faults.length > 0 && <><h4 className="ag-group">{t('Skills to improve')} <small className="ag-muted">{data.faults.length}</small></h4>
        <ul className="ag-findings">{data.faults.map(row => <li key={row.kind} data-level={row.level}><b>{row.title}</b> <small className="ag-muted">{times(row.builds, 'build')}{row.mended ? t(', {mended} mended it when told', { mended: row.mended }) : ''} {t('· skill')} <code>{row.skill}</code></small>
          <p>{row.suggestion}</p><Evidence row={row} /></li>)}</ul></>}
      {data.refusals.length > 0 && <><h4 className="ag-group">{t('Tools to improve')} <small className="ag-muted">{data.refusals.length}</small></h4>
        <ul className="ag-findings">{data.refusals.map(row => <li key={`${row.tool} ${row.said}`} data-level="medium"><b><code>{row.tool}</code></b> <small className="ag-muted">refused {times(row.times, 'time')} in {times(row.builds, 'run')}</small>
          <p className="ag-said">{row.example}</p><p>{row.suggestion}</p><Evidence row={row} /></li>)}</ul></>}
      {!found && <p className="ag-muted">{t('Nothing happened more than once yet.')}</p>}</>}
  </section>;
}

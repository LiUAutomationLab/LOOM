import React, { useEffect, useState } from 'react';
import { AlertTriangle, BookOpen, ExternalLink, FileText, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { openStudy } from './studyOpen.js';
import './StudiesDialog.css';
import { plainName } from './plainWords.js';
import { t } from './i18n/index.js';   // class names in words (Audit X-004)

// The saved studies of one project (User Library/<project>/Studies): pick one to see what was run and what came out, and open it
// again in its workspace with the same settings. Server: GET /api/studies and /api/studies/read (mtstudio/studio/studio_studies.py).
async function getJson(url) {
  const response = await fetch(url);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

const shortClass = name => String(name || '').split('.').slice(-1)[0];
const shown = (value, unit) => value && typeof value === 'object' && 'value' in value ? `${value.value} ${value.unit || ''}`.trim() : typeof value === 'number' ? `${+value.toPrecision(6)}${unit ? ` ${unit}` : ''}` : String(value);
const when = text => { const date = new Date(text); return Number.isNaN(date.getTime()) ? text || '' : date.toLocaleString(); };

function Values({ values, units = {} }) {
  const rows = Object.entries(values || {});
  if (!rows.length) return null;
  return <dl className="study-values">{rows.map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{key === 'quantities' ? String(value).split('; ').map(line => <div key={line}>{line}</div>) : shown(value, units[key])}</dd></React.Fragment>)}</dl>;
}

function Parts({ parts }) {
  const rows = Object.entries(parts || {});
  if (!rows.length) return null;
  return <div className="study-parts">{rows.map(([member, part]) => {
    const items = Array.isArray(part) ? part : [part];
    return <section key={member}><h4>{member} <small>{items.length > 1 ? `${items.length} × ` : ''}{plainName(shortClass(items[0]?.class))}</small></h4>
      {items.map((item, index) => <Values key={index} values={item.values} />)}</section>;
  })}</div>;
}

export default function StudiesDialog({ project, onClose }) {
  const [list, setList] = useState(null), [picked, setPicked] = useState(''), [study, setStudy] = useState(null), [error, setError] = useState('');
  const [report, setReport] = useState(null);   // the SimulationReport made from this study (audit SIM-031)
  const makeReport = async () => {
    setReport({ busy: true });
    try {
      const response = await fetch('/api/studies/report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ project, name: picked.split('/').pop() }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
      setReport({ path: data.report });
    } catch (problem) { setReport({ error: problem.message }); }
  };
  useEffect(() => {
    getJson(`/api/studies?project=${encodeURIComponent(project)}`).then(data => { setList(data.studies); if (data.studies[0]) setPicked(data.studies[0].path); })
      .catch(problem => setError(problem.message));
  }, [project]);
  useEffect(() => {
    if (!picked) { setStudy(null); return; }
    setStudy(null);
    setReport(null);
    getJson(`/api/studies/read?project=${encodeURIComponent(project)}&name=${encodeURIComponent(picked)}`).then(setStudy).catch(problem => setError(problem.message));
  }, [project, picked]);
  const record = study?.record;
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal studies-dialog" role="dialog" aria-modal="true" aria-labelledby="studies-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="studies-title"><BookOpen size={16} /> {t('Studies')} <small>{project}</small></h2>
        <button type="button" className="icon-button" aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="modal-body studies-body">
        {error && <p role="alert" className="three-group-error">{error}</p>}
        {list && !list.length && <p className="dialog-hint">{t('No studies yet. Press Save as study after a run.')} <InfoTip about="studies">{t('You can save a run of Optimise, Motion, Flight, Forming or the robot twin, on a model of this project.')}</InfoTip></p>}
        {list?.length > 0 && <>
          <ul className="studies-list" role="listbox" aria-label={t('Saved studies')}>{list.map(row =>
            <li key={row.path} role="option" aria-selected={row.path === picked} className={row.path === picked ? 'active' : ''} onClick={() => setPicked(row.path)}
              onKeyDown={event => { if (event.key === 'Enter') setPicked(row.path); }} tabIndex={0}>
              <strong>{row.title || row.id}</strong><span>{plainName(shortClass(row.class))} · {when(row.created)}</span></li>)}</ul>
          <div className="study-detail">
            {!record && !error && <p className="dialog-hint">{t('Reading…')}</p>}
            {record && <>
              <h3>{record.title}</h3>
              <p className="study-class" title={record.class}>{record.class}</p>
              {record.about?.model && <p className="study-model">{t('Model')} {record.about.model}{study.model_changed === true && <span className="study-warning"><AlertTriangle size={13} /> {t('changed since this study was saved')}</span>}
                {study.model_changed === 'missing' && <span className="study-warning"><AlertTriangle size={13} /> {t('no longer there')}</span>}</p>}
              {record.data?.summary?.from_run && <p className="study-model">{t('From Joint forces run {run}: {part} at {time} s', { run: record.data.summary.from_run.run_id, part: record.data.summary.from_run.label, time: Number(record.data.summary.from_run.time_s).toFixed(4) })}
                {study.run_changed && <span className="study-warning" role="alert"><AlertTriangle size={13} /> {t(study.run_changed === 'run' ? 'Out of date: Joint forces was run again with other settings' : 'Out of date: the part or its model changed after that run')}</span>}</p>}
              {study.problems?.length > 0 && <div className="study-warning" role="alert"><AlertTriangle size={13} /> {t('It no longer fits its class as the library is now:')} {study.problems.slice(0, 3).join('; ')}</div>}
              <Values values={record.values} units={study.units} />
              <Parts parts={record.parts} />
              <div className="study-actions">
                {study.opens_in ? <button type="button" className="primary" onClick={() => { openStudy(record); onClose(); }}><ExternalLink size={14} /> {t('Open in')} {study.opens_in}</button>
                  : <span className="dialog-hint">{t('This study has no workspace to open in; what it holds is shown above.')}</span>}
                <button type="button" onClick={makeReport} disabled={report?.busy} title={t('Write a report document from this study: set-up, assumptions, results with units, hand checks and the run\'s verdict, as a draft for you to finish')}><FileText size={14} /> {t('Make report')}</button>
                {report?.path && <button type="button" className="link-button" onClick={() => { window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: report.path } })); onClose(); }}>{t('Open')} {report.path.split('/').pop()}</button>}
                {report?.error && <span className="study-warning" role="alert"><AlertTriangle size={13} /> {report.error}</span>}
                <span className="dialog-hint">{study.path}</span>
              </div>
            </>}
          </div>
        </>}
      </div>
    </div>
  </div>;
}

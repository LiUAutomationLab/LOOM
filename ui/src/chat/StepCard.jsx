import React, { useSyncExternalStore } from 'react';
import { FileBox, Loader2, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import * as store from './stepRebuild.js';
import { t } from '../i18n/index.js';

const open = path => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path, created: true } }));

/** How close the rebuilt part is to the STEP solid, in words, from the converter's report. */
export function closeness(report) {
  if (!report) return '';
  if (report.warnings?.length) return `Built with a warning: ${report.warnings[0]}`;
  const volume = report.mt_vs_step_pct, box = report.box_error_mm;
  if (volume == null) return '';
  return [`volume ${volume >= 0 ? '+' : ''}${volume.toFixed(Math.abs(volume) < 0.1 ? 3 : 1)}% against the STEP`,
    box != null && `outer size within ${box < 0.01 ? '0.01' : box.toFixed(2)} mm`].filter(Boolean).join(', ');
}

function Part({ job, part, many }) {
  const off = part.report && (part.report.warnings?.length || Math.abs(part.report.mt_vs_step_pct ?? 0) > 1 || (part.report.box_error_mm ?? 0) > 0.5);
  return <li>
    <div className="mtc-step-row">{many && <strong title={part.original && part.original !== part.slug ? t('{original} in the STEP file', { original: part.original }) : part.slug}>{part.slug}</strong>}<span className="mtc-grow" />
      <button type="button" className="button mtc-link" onClick={() => open(part.made || part.path)}>{part.made ? t('Open MT') : t('Open exact')}</button>
      {part.state !== 'done' && <button type="button" className="button mtc-link" disabled={part.state === 'working'} onClick={() => store.convert(job.id, part.slug)}>
        {part.state === 'failed' ? t('Try again') : t('Convert')}</button>}
      <button type="button" className="button mtc-link" disabled={part.measuring} title={t('Measure the part and let the assistant model it afresh, with its own features and parameters')}
        onClick={() => store.rebuild(job.id, part.slug)}>{part.measuring ? t('Measuring…') : t('Rebuild')}</button></div>
    {part.measured && <p className="mtc-dim">{t('Attached to your next message.')}{part.measured.solids > 1 || part.measured.faces > 60
      ? ' Complex part: the rebuild may not be faithful.' : ''} <InfoTip about={t('the measurements')}>{t('Open the chip to check the measurements, then send. The part has')} {part.measured.solids} solid{part.measured.solids === 1 ? '' : 's'} and {part.measured.faces} {t('faces.')}</InfoTip></p>}
    {part.rebuildError && <p className="chat-error">{part.rebuildError}</p>}
    {part.state === 'working' && <p className="mtc-dim"><Loader2 size={12} className="spin" /> {part.message}</p>}
    {part.state === 'done' && <p className={off ? 'chat-error' : 'mtc-dim'} title={part.message}>{part.message.split(' (')[0]}: {closeness(part.report) || t('not measured')}{off ? '. This is not a faithful copy: check it before using it.' : ''}</p>}
    {part.state === 'failed' && <p className="chat-error">{part.error}</p>}
  </li>;
}

export default function StepCards() {
  const jobs = useSyncExternalStore(store.subscribe, store.getJobs);
  return jobs.map(job => <article className="mtc-step" key={job.id} aria-label={t('STEP file {name}', { name: job.name })} data-task={job.id}>
    <header><FileBox size={15} aria-hidden="true" /><strong title={job.name}>{job.name}</strong>
      {job.state !== 'working' && <button type="button" className="mtc-tool" title={t('Remove this card')} aria-label={t('Remove this card')} onClick={() => store.dismiss(job.id)}><X size={13} /></button>}</header>
    {job.state === 'working' && <p className="mtc-dim"><Loader2 size={12} className="spin" /> {job.message}</p>}
    {job.state === 'failed' && <p className="chat-error" role="alert">{job.error}</p>}
    {job.state === 'done' && <>
      <p>{t('Imported into')} <strong>{job.result.project}</strong>: {job.result.parts} part{job.result.parts === 1 ? '' : 's'}, {job.result.instances} placed{job.result.assemblies ? `, ${job.result.assemblies} sub-assembl${job.result.assemblies === 1 ? 'y' : 'ies'}` : ''}{job.result.fasteners ? t(', and the fasteners') : ''}.
        {job.parts.length > 1 && <>{t('Each part is exact.')} <InfoTip about={t('Convert and Rebuild')}>{t('Convert traces a part into sketches and extrusions. Rebuild models it afresh. The assembly keeps using the exact bodies.')}</InfoTip></>}</p>
      {(job.result.notes || []).map(note => <p className="mtc-dim" key={note}>{note}</p>)}
      <div className="mtc-step-row"><button type="button" className="button mtc-link" onClick={() => open(job.result.source_path)}>{t('Open')} {job.result.instances > 1 ? 'assembly' : t('imported model')}</button>
        {job.result.instances > 1 && <button type="button" className="button mtc-link" title={t('Looks for the mates that hold the parts where they stand. You tick the ones to add.')} onClick={() => window.dispatchEvent(new CustomEvent('mt-find-mates', { detail: { path: job.result.source_path } }))}>{t('Find mates')}</button>}
        {job.parts.length > 1 && <button type="button" className="button mtc-link" disabled={job.parts.some(part => part.state === 'working')} onClick={() => store.convertAll(job.id)}>{t('Convert all')}</button>}</div>
      <ul>{job.parts.map(part => <Part key={part.slug} job={job} part={part} many={job.parts.length > 1} />)}</ul>
    </>}
  </article>);
}

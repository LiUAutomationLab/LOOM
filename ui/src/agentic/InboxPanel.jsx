// What needs the person now, across every project (LD-006): proposals and plans to decide, questions, runs that failed lately,
// reports agents drafted, automations that failed today. Each row opens where it is decided; Dismiss hides it until its state changes.
import React, { useCallback, useEffect, useState } from 'react';
import { Inbox, X } from 'lucide-react';
import { api } from '../model.js';
import { pollInterval } from '../runEvents.js';
import { t } from '../i18n/index.js';

export const INBOX_KINDS = { proposal: 'Proposal to apply or reject', plan: 'Plan to build or discard', question: 'Question for you', failed: 'Run failed',
  report: 'Report an agent drafted', automation: 'Automation failed' };

export function inboxOpen(row) {   // the page, project and command that show the row
  const open = row.open || {};
  const command = open.run ? `run=${open.run}` : '';
  return { tab: open.page || 'proposals', project: open.project || undefined, ...(command ? { command } : {}), at: Date.now() };
}

export default function InboxPanel({ setProblems }) {
  const [data, setData] = useState(null);
  const load = useCallback(() => api('/api/harness/inbox').then(setData).catch(() => setData(current => current)), []);
  useEffect(() => { load(); const timer = window.setInterval(() => { if (!document.hidden) load(); }, pollInterval(15000, 60000)); return () => window.clearInterval(timer); }, [load]);
  if (!data || !data.count) return null;
  const dismiss = id => api('/api/harness/inbox/dismiss', { method: 'POST', body: JSON.stringify({ id }) }).then(setData).catch(failure => setProblems?.([failure.message]));
  return <details className="pr-inbox" open={data.count <= 5}><summary><Inbox size={14} /> {t('Waiting for you:')} {data.count} {t('across projects')}</summary>
    <ul>{data.items.map(row => <li key={row.id} className={`pr-inbox-row ${row.kind}`}>
      <button type="button" className="mtc-link-btn" onClick={() => window.dispatchEvent(new CustomEvent('mt-agentic', { detail: inboxOpen(row) }))}>
        <em>{INBOX_KINDS[row.kind] || row.kind}</em>{row.project ? <> · <b>{row.project}</b></> : null} · {row.title || t('(no title)')}
        {row.at ? <small className="ag-muted"> · {String(row.at).replace('T', ' ').slice(0, 16)}</small> : null}</button>
      {row.detail ? <small> {row.detail}</small> : null}
      <button type="button" className="icon-button" title={t('Dismiss: hidden until it changes')} aria-label={t('Dismiss')} onClick={() => dismiss(row.id)}><X size={12} /></button></li>)}</ul>
  </details>;
}

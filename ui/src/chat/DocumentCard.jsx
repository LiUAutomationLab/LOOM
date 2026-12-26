import React, { useState } from 'react';
import { Check, FileText } from 'lucide-react';
import { api } from '../model.js';
import { t } from '../i18n/index.js';

/** What the assistant read in the documents, with the references, and a button when it made a plan. Applying a plan is this card's button, never the model's. */
export default function DocumentCard({ skill, result, label }) {
  const [busy, setBusy] = useState(false), [done, setDone] = useState(''), [error, setError] = useState('');
  const sources = (result.sources || []).filter((row, index, all) => all.findIndex(other => other.ref === row.ref) === index).slice(0, 6);
  const apply = async () => {
    setBusy(true); setError('');
    try {
      const reply = await api(result.apply.route, { method: 'POST', body: JSON.stringify(result.apply.body) });
      setDone(skill === 'doc_plan_brief' ? `Put in the Brief: ${(reply.added || []).length} added, ${(reply.updated || []).length} updated, ${(reply.reopened || []).length} reopened.` : `Recorded as ${reply.unit}.`);
      window.dispatchEvent(new CustomEvent('mt-docs-changed'));
    } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  };
  if (!sources.length && !result.apply) return null;
  return <section className="chat-doc" aria-label={label || t('Documents read')}>
    {sources.length > 0 && <p className="chat-hint"><FileText size={12} /> {t('From:')} {sources.map(row => row.ref).join(' · ')}</p>}
    {result.apply && <div className="chat-doc-plan">
      <p>{skill === 'doc_plan_brief' ? t('Plan: {length} requirements to add, {length2} to update, {length3} to reopen. Nothing was changed.', { length: (result.added || []).length, length2: (result.updated || []).length, length3: (result.reopened || []).length })
        : `Plan: ${result.element} would cite ${result.receipt}${result.suggested_edit ? `; the model would then be set to ${result.suggested_edit.value}` : ''}. Nothing was written.`}</p>
      {done ? <p className="chat-ok"><Check size={14} /> {done}</p>
        : <button type="button" className="button" disabled={busy} onClick={apply}>{busy ? t('Applying…') : skill === 'doc_plan_brief' ? t('Put in the Brief') : t('Record this cited value')}</button>}
      {error && <p className="chat-error" role="alert">{error}</p>}</div>}
  </section>;
}

import React, { useEffect, useState } from 'react';
import { Brain } from 'lucide-react';
import { runAction } from '../actions.js';
import { t } from '../i18n/index.js';

// After a Chat change is applied the server may suggest up to 3 facts to remember (harness/fact_proposals.py); the card then shows a small
// link to review them on Project memory. The count is kept per run here, so a card drawn after the (automatic) apply still finds it.
const proposed = new Map();

export function noteFactsProposed(run, value) {
  const count = Number(value?.facts_proposed) || 0;
  if (!run?.id || !count) return;
  proposed.set(run.id, count);
  window.dispatchEvent(new CustomEvent('mt-facts-proposed', { detail: { id: run.id, count } }));
}

export default function FactsToRemember({ run }) {
  const [count, setCount] = useState(() => (run?.id && proposed.get(run.id)) || 0);
  useEffect(() => {
    if (!run?.id) return undefined;
    const heard = event => { if (event.detail?.id === run.id) setCount(event.detail.count); };
    window.addEventListener('mt-facts-proposed', heard);
    return () => window.removeEventListener('mt-facts-proposed', heard);
  }, [run?.id]);
  if (!count) return null;
  return <p className="mtc-remembered"><Brain size={13} aria-hidden="true" /><span>{count} fact{count === 1 ? '' : 's'} {t('to remember?')}</span>
    <button type="button" className="mtc-link-btn" title={t('See the suggested facts on Project memory and accept or dismiss each')} onClick={() => runAction('agentic:project')}>{t('Review')}</button></p>;
}

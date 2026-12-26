import React, { useState } from 'react';
import { Check, History, Loader2 } from 'lucide-react';
import { api } from '../model.js';
import { restoreRequest, restoreStep, restoredLabel } from './rewindSaves.js';
import { t } from '../i18n/index.js';

// On a Chat change card whose change was saved since: the version saved just before it, what restoring would undo, and Restore,
// which puts that version in the editor as a new unsaved draft (the saved file is not touched; the person saves). See rewindSaves.js.
export default function RestoreBeforeChange({ project, path, versionBefore, appliedAt, label, onRestore, state: given, onState }) {
  const [own, setOwn] = useState({ step: 'idle' });
  const state = given || own;
  const set = onState || setOwn;
  const ask = confirm => api('/api/versions/before-change', { method: 'POST', body: JSON.stringify(restoreRequest({ project, path, versionBefore, appliedAt }, confirm)) });
  const check = async () => {
    const checking = restoreStep(state, { type: 'check' });
    set(checking);
    try { set(restoreStep(checking, { type: 'answer', answer: await ask(false) })); }
    catch (failure) { set(restoreStep(checking, { type: 'fail', message: failure.message })); }
  };
  const restore = async () => {
    const restoring = restoreStep(state, { type: 'confirm' });
    set(restoring);
    try {
      const answer = await ask(true);
      if (!answer.found || answer.source == null) { set(restoreStep(restoring, { type: 'answer', answer })); return; }
      if (await onRestore?.(answer.source, restoredLabel(answer.version, label)) === false) throw new Error('The editor did not take the restored version.');
      set(restoreStep(restoring, { type: 'restored' }));
    } catch (failure) { set(restoreStep(restoring, { type: 'fail', message: failure.message })); }
  };
  if (state.step === 'restored') return <p className="chat-hint mtc-restored" role="status"><Check size={13} aria-hidden="true" /> {t('Restored: version')} {state.version} {t('is in the editor as an unsaved draft. Save to keep it.')}</p>;
  if (state.step === 'idle' || state.step === 'checking') return <div className="mtc-proposal-actions">
    <button type="button" className="button" disabled={state.step === 'checking'} onClick={check}
      title={t('This change was saved since, so the draft cannot take it back: open the version saved just before it as a new draft')}>
      {state.step === 'checking' ? <Loader2 size={14} className="mtc-spin" /> : <History size={14} />} {t('Restore the version before this change')}</button>
  </div>;
  if (state.step === 'none') return <p className="chat-hint" role="note">{state.message}</p>;
  if (state.step === 'error') return <div><p className="chat-error" role="alert">{state.message}</p>
    {state.back && <button type="button" className="button" onClick={() => set(state.back)}>{t('Back')}</button>}</div>;
  return <div className="mtc-restore" role="group" aria-label={t('Restore the version before this change')}>
    <p className="chat-hint"><strong>{t('Version {version}', { version: state.version })}</strong>{state.ago ? t(', saved {ago}', { ago: state.ago }) : ''}{state.subject ? ` (${state.subject})` : ''}.
      {state.savedSince ? ` ${state.savedSince} save${state.savedSince === 1 ? '' : 's'} since.` : ''} {t('Restoring it:')}</p>
    {state.undoes.length ? <ul className="mtc-proposal-steps">{state.undoes.map((line, i) => <li key={i}>{line}</li>)}</ul>
      : <p className="chat-hint">{state.summary || t('No change to objects, parameters or bindings.')}</p>}
    <p className="chat-hint">{t('Opens as a draft.')}</p>
    <div className="mtc-proposal-actions">
      <button type="button" className="button primary" disabled={state.step === 'restoring'} onClick={restore}>
        {state.step === 'restoring' ? t('Restoring…') : t('Restore version {version} as a draft', { version: state.version })}</button>
      <button type="button" className="button" disabled={state.step === 'restoring'} onClick={() => set(restoreStep(state, { type: 'cancel' }))}>{t('Cancel')}</button>
    </div>
  </div>;
}

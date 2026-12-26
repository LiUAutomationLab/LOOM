import React, { useState } from 'react';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import { t } from './i18n/index.js';

// Save on a file a script writes (descriptor generatedBy): carry the edit into the script, save this file only, or cancel. The server asks the
// chat model how to change the script, runs the changed script on a scratch copy and says whether it writes the person's edit; nothing is
// written until Keep (mtstudio/studio/studio_generator.py).
export default function GeneratedCarry({ script, sourcePath, text, onSaveHere, onKept, onClose }) {
  const [state, setState] = useState({ phase: 'ask' });
  const scriptName = script.split('/').pop();
  const propose = async () => {
    setState({ phase: 'working' });
    try {
      const proposal = await api('/api/library/generator/propose', { method: 'POST', body: JSON.stringify({ source_path: sourcePath, source: text }) });
      setState({ phase: 'proposal', proposal });
    } catch (failure) { setState({ phase: 'error', message: failure.message || String(failure) }); }
  };
  const keep = async () => {
    const { proposal } = state;
    setState({ phase: 'keeping', proposal });
    try {
      await api('/api/library/generator/keep', { method: 'POST', body: JSON.stringify({ script: proposal.script, script_text: proposal.script_text, base: proposal.base }) });
      onKept(`Changed ${scriptName} and ran it: the file now comes from the script${proposal.other_files?.length ? `, with ${proposal.other_files.length} other file(s)` : ''}.`);
    } catch (failure) { setState({ phase: 'error', message: failure.message || String(failure) }); }
  };
  const { phase, proposal, message } = state;
  return <div className="generated-carry" role="dialog" aria-label={t('Save a file written by {scriptName}', { scriptName: scriptName })}>
    {phase === 'ask' && <>
      <p>{t('This file is written by')} <code>{script}</code>. The next run of the script writes it again, so an edit saved only here is lost.</p>
      <div className="generated-carry-actions">
        <button type="button" className="primary" onClick={propose}>{t('Change the script too')}</button> <InfoTip about={t('changing the script')}>{t('The chat model proposes a change to {scriptName}. It is run on a scratch copy, and you see the change and whether it writes your edit before anything is kept.', { scriptName: scriptName })}</InfoTip>
        <button type="button" onClick={onSaveHere}>{t('Save this file only')}</button>
        <button type="button" onClick={onClose}>{t('Cancel')}</button>
      </div>
    </>}
    {(phase === 'working' || phase === 'keeping') && <p role="status">{phase === 'working' ? t('Asking the chat model how to change {scriptName}, then running it on a scratch copy...', { scriptName: scriptName }) : t('Changing {scriptName} and running it...', { scriptName: scriptName })}</p>}
    {phase === 'error' && <>
      <p role="alert">{message}</p>
      <div className="generated-carry-actions"><button type="button" onClick={onSaveHere}>{t('Save this file only')}</button><button type="button" onClick={onClose}>{t('Close')}</button></div>
    </>}
    {(phase === 'proposal' || phase === 'keeping') && proposal && <>
      <p className={proposal.matches ? 'generated-carry-ok' : 'generated-carry-warn'}>
        {!proposal.ran ? t('The changed script did not run: {run_output}', { run_output: proposal.run_output })
          : proposal.matches ? `The changed script writes your edit.${proposal.note ? ' ' + proposal.note : ''}`
            : `The changed script does not write exactly your edit.${proposal.note ? ' ' + proposal.note : ''} What it changes instead:`}
      </p>
      {proposal.ran && !proposal.matches && proposal.difference && <pre className="generated-carry-diff">{proposal.difference}</pre>}
      <p>{t('The change to')} <code>{proposal.script}</code>:</p>
      <pre className="generated-carry-diff">{proposal.script_diff}</pre>
      {proposal.other_files?.length > 0 && <p className="generated-carry-warn">{t('It also changes')} {proposal.other_files.join(', ')}.</p>}
      {proposal.drops_edits_in?.length > 0 && <p className="generated-carry-warn">{t('Keeping runs the script, so these files lose edits the script does not make:')} {proposal.drops_edits_in.join(', ')}.</p>}
      <div className="generated-carry-actions">
        <button type="button" className="primary" disabled={!proposal.ran || phase === 'keeping'} onClick={keep}>{t('Keep: change the script and run it')}</button>
        <button type="button" disabled={phase === 'keeping'} onClick={onSaveHere}>{t('Save this file only')}</button>
        <button type="button" disabled={phase === 'keeping'} onClick={onClose}>{t('Cancel')}</button>
      </div>
    </>}
  </div>;
}

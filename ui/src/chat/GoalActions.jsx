import React, { useState } from 'react';
import { Check, Hammer, Loader2, Play, Target } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { runAction } from '../actions.js';
import { getSetting } from '../settings.js';
import { goalRunBody } from './slashCommands.js';
import { t } from '../i18n/index.js';

// The buttons under a /goal card (chat/slashCommands.js, mtstudio/studio/chat/slash.py goal). The Chat never writes the Brief: the person
// adds the requirement with Add to the Brief (/api/harness/requirement, agreed by them). Then Start a run until this passes starts a
// design-agent run on the open model whose goal is that requirement (/api/harness/runs/start with `goal`): the run stops when it passes, and
// its result is a proposal on Agents > Proposals, applied by the person as always. `state` ({ id, run, planFirst }) is kept on the turn.
export default function GoalActions({ card, state = {}, onChange, onLive, liveWith = '' }) {
  const [busy, setBusy] = useState(''), [error, setError] = useState(''), [planFirst, setPlanFirst] = useState(false);
  const onBrief = state.id || card.existing;   // the requirement's id once it is on the Brief
  const keep = change => onChange?.({ ...state, ...change });
  const add = async () => {
    setBusy('add'); setError('');
    try {
      const result = await api('/api/harness/requirement', { method: 'POST', body: JSON.stringify({ project: card.project, requirement: card.requirement }) });
      keep({ id: result?.brief?.requirements?.at(-1)?.id || card.id });   // a new requirement goes last (harness/brief.py upsert)
    } catch (failure) { setError(failure.message); } finally { setBusy(''); }
  };
  const start = async () => {
    setBusy('start'); setError('');
    try {
      const run = await api('/api/harness/runs/start', { method: 'POST', body: JSON.stringify(goalRunBody(card, { id: onBrief, sourcePath: card.source_path, model: getSetting('assistant.agentModel') || '', planFirst })) });
      keep({ id: onBrief, run: run.id, planFirst });
    } catch (failure) { setError(failure.message); } finally { setBusy(''); }
  };
  const spinner = name => busy === name ? <Loader2 size={14} className="mtc-spin" aria-hidden="true" /> : null;
  return <div className="mtc-goal" role="group" aria-label={t('Goal')}>
    {!onBrief && <div className="mtc-proposal-actions">
      <button type="button" className="button primary" disabled={Boolean(busy)} onClick={add} title={t('Save this requirement on the project\'s Brief, agreed by you')}>{spinner('add') || <Target size={14} aria-hidden="true" />} {t('Add to the Brief')}</button>
    </div>}
    {onBrief && !state.run && !state.live && <>
      <p className="chat-hint"><Check size={13} aria-hidden="true" /> {onBrief} {t('is on the Brief.')}{card.verdict === 'pass' ? ' It already passes on the draft.' : ''}</p>
      {card.verdict !== 'pass' && <div className="mtc-proposal-actions">
        <button type="button" className="button primary" disabled={Boolean(busy)} onClick={start}
          title={t('A design agent works on a copy of the saved file and stops as soon as {onBrief} passes; its result comes back as a proposal you apply', { onBrief: onBrief })}>{spinner('start') || <Play size={14} aria-hidden="true" />} {t('Start a run until this passes')}</button>
        {onLive && <button type="button" className="button" disabled={Boolean(busy)} onClick={async () => { setBusy('live'); setError(''); try { if (await onLive(onBrief)) keep({ id: onBrief, live: true }); } catch (failure) { setError(failure.message); } finally { setBusy(''); } }}
          title={t('The design agent builds in your unsaved draft, step by step as you watch, and stops as soon as {onBrief} passes; Stop or Undo any time, no proposal', { onBrief: onBrief })}>{spinner('live') || <Hammer size={14} aria-hidden="true" />} {t('Build it live until it passes')}</button>}
        <label className="chat-hint" title="The agent writes its plan first and waits for you to build it on Agents > Proposals"><input type="checkbox" checked={planFirst} onChange={event => setPlanFirst(event.target.checked)} /> {t('Plan first')}</label>
      </div>}
      {card.verdict !== 'pass' && liveWith && <p className="chat-hint">{t('Live:')} {liveWith} <InfoTip about={t('the models')}>{t('Build it live uses the model picked in this Chat. Start a run uses the agent model from Preferences.')}</InfoTip></p>}
    </>}
    {state.run && <>
      <p className="chat-hint">{t('An agent is working on it.')}{state.planFirst ? ' Its plan comes first, for you.' : ''} <InfoTip about={t('the run')}>{t('It stops when {onBrief} passes and comes back as a proposal. Nothing changes until you apply it. Agent runs use the GPUs, one at a time.', { onBrief: onBrief })}</InfoTip></p>
      <div className="mtc-proposal-actions"><button type="button" className="button" onClick={() => runAction(`agentic:proposals:run=${state.run}`)}>{t('Open the run')}</button></div>
    </>}
    {error && <p className="chat-hint" role="alert">{error}</p>}
  </div>;
}

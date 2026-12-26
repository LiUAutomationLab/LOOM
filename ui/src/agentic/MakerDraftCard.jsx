import React from 'react';
import { BookOpen, Plug } from 'lucide-react';
import { runAction } from '../actions.js';
import { MAKERS } from './makerModel.js';
import { t } from '../i18n/index.js';

/** A skill or plugin an agent drafted (tools skill.draft and plugin.draft): no agent uses it until a person opens it, reads it and saves it. */
export default function MakerDraftCard({ draft }) {
  const Icon = draft.kind === 'skill' ? BookOpen : Plug;
  return <div className="chat-methods" role="group" aria-label={t('Draft {kind}', { kind: draft.kind })}>
    <p className="mtc-web-head"><Icon size={13} aria-hidden="true" /><strong>{t('Draft {kind}: {name}', { kind: draft.kind, name: draft.name })}</strong></p>
    <p className="chat-hint">{t('Not in use. Read it, try it and save it yourself.')}{draft.problems?.length ? ` ${draft.problems.length} thing${draft.problems.length === 1 ? '' : 's'} to fix.` : ''}</p>
    <div className="mtc-proposal-actions"><button type="button" className="button primary" onClick={() => runAction(`${MAKERS[draft.kind].page}:draft=${draft.id}`)}>{t('Open the draft')}</button></div></div>;
}

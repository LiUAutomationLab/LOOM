import React, { useState } from 'react';
import { Bug, Check, Wrench } from 'lucide-react';
import { runAction } from '../actions.js';
import ReportForm from '../help/ReportForm.jsx';
import { currentSource } from '../help/sourceProvider.js';
import '../help/helpbot.css';
import { t } from '../i18n/index.js';

/** A bug report, or a note of a missing tool (draft.kind 'tool'), an agent drafted (skill report-a-bug, harness/feedback_tools.py). Nothing is saved until the person presses Save report here, and a
 *  saved one stays on this computer. What became of a draft is kept in this browser, so a reload does not offer to save it twice. */
export default function BugReportCard({ draft }) {
  const tool = draft.kind === 'tool';
  const key = `mt-bug-draft:${draft.title}:${String(draft.happened).slice(0, 80)}`;
  const [state, setState] = useState(() => localStorage.getItem(key) || '');
  const keep = value => { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); setState(value); };
  if (state === 'dropped') return <p className="chat-hint">{t('Report dropped: nothing was saved.')} <button type="button" className="mtc-link-btn" onClick={() => keep('')}>{t('Bring it back')}</button></p>;
  if (state) return <p className="chat-hint"><Check size={13} aria-hidden="true" /> {t('Saved as report')} {state} {t('on this computer. Not sent.')}{tool ? ' It is listed in Agentic, Skills, to make a skill for it later.' : ''} <button type="button" className="mtc-link-btn" onClick={() => runAction('feedback')}>{t('Open Feedback')}</button></p>;
  return <div className="chat-methods chat-bug-report" role="group" aria-label={tool ? t('Missing tool, draft') : t('Draft bug report')}>
    <p className="mtc-web-head">{tool ? <Wrench size={13} aria-hidden="true" /> : <Bug size={13} aria-hidden="true" />}<strong>{tool ? t('Missing tool') : t('Draft bug report')}</strong>{draft.same_as && <small>{t('about the same thing as {same_as}', { same_as: draft.same_as })}</small>}</p>
    <ReportForm kind={tool ? 'tool' : 'bug'} draft={draft} getSource={currentSource} cancelLabel={t('Drop it')} onCancel={() => keep('dropped')} onDone={report => keep(report.id)} />
  </div>;
}

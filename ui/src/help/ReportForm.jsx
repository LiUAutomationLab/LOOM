import React, { useEffect, useState } from 'react';
import { Bug, Lightbulb, Send, Wrench } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { currentPick, lastError, recentErrors, recentTrail } from './recorder.js';
import { captureViewSnapshot } from './snapshot.js';
import { t } from '../i18n/index.js';

// The bug report form: in the helper's window (HelpBot.jsx), and under a Chat answer with a draft filled in (chat/BugReportCard.jsx).
let appCommit = '';   // which build of LOOM a report came from
api('/api/about').then(info => { appCommit = [info.branch, info.commit].filter(Boolean).join('@'); }).catch(() => {});

export function context() {
  // file: the tab in front (with two open, the first one's, a hidden tab, was reported)
  const pick = currentPick();
  return { commit: appCommit, picked: pick?.label || '', made_by: (pick?.made || []).join(' < '), workspace: document.querySelector('.ribbon[data-space]')?.dataset.space || '', view: document.querySelector('[aria-pressed="true"].view-tab, .view-tabs [aria-selected="true"]')?.textContent?.trim() || '',
    file: ([...document.querySelectorAll('[data-source-path]')].find(el => el.getClientRects().length > 0) || document.querySelector('[data-source-path]'))?.dataset.sourcePath || '', browser: navigator.userAgent.replace(/\s+\S+\/[\d.]+\s*$/, '').slice(0, 120), screen: `${window.innerWidth}x${window.innerHeight}` };
}

/** A title that needs no typing: the error if there is one, else where you are right now. Always short, never guessed from what you typed. */
function autoTitle(kind, error) {
  const firstLine = (error || lastError() || '').split('\n')[0].trim();
  if (firstLine) return firstLine.slice(0, 120);
  const here = context();
  return ({ idea: 'An idea from ', tool: 'A missing tool in ' }[kind] || 'A problem in ') + (here.workspace || 'LOOM') + (here.view ? ` / ${here.view}` : '');
}

/** `draft` fills the form in (an agent's bug report, chat/BugReportCard.jsx): { title, happened, expected, steps, same_as }. Such a report is kept
 *  on this computer even when sharing is automatic, and the model's MT is attached only when ticked. */
export default function ReportForm({ kind: initialKind = 'bug', error, onDone, onCancel, getSource, draft = null, cancelLabel = 'Cancel' }) {
  const [kind, setKind] = useState(initialKind), [title, setTitle] = useState(draft?.title || ''), [description, setDescription] = useState(draft?.happened || '');
  const [expected, setExpected] = useState(draft?.expected || ''), [withTrail, setWithTrail] = useState(true), [withSource, setWithSource] = useState(!draft);
  const [steps, setSteps] = useState((draft?.steps || []).join('\n'));
  const [shot, setShot] = useState(''), [withShot, setWithShot] = useState(true), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const trail = recentTrail(), toolErrors = draft?.tool_errors || [], errors = [...toolErrors, ...recentErrors()];
  useEffect(() => { if (kind === 'bug') captureViewSnapshot().then(setShot); }, []);   // taken once, right away: whatever the 3D view showed when you clicked Report
  const save = async event => {
    event.preventDefault();
    setBusy(true);
    try {
      const source = withSource ? getSource() : '';
      const report = await api('/api/feedback/create', { method: 'POST', body: JSON.stringify({ kind, title: title.trim() || autoTitle(kind, error), description, expected,
        errors: kind === 'bug' ? errors.slice(0, 5) : [], trail: withTrail ? trail : [], context: { ...context(), ...(draft?.file ? { file: draft.file, picked: '', made_by: '' } : {}) }, include_source: Boolean(source), source,
        screenshot: withShot ? shot : '', ...(draft ? { steps: steps.split('\n').map(step => step.replace(/^\s*\d+[.)]\s*/, '').trim()).filter(Boolean), same_as: draft.same_as || '', keep_here: true } : {}) }) });
      onDone(report);
      window.dispatchEvent(new CustomEvent('mt-feedback-changed'));
    } catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  return <form className="hb-form" onSubmit={save}>
    <div className="hb-kinds" role="radiogroup" aria-label={t('Kind of report')}>
      {[['bug', Bug, 'Problem'], ['idea', Lightbulb, 'Idea'], ['tool', Wrench, 'Missing tool']].map(([value, Icon, label]) => <button key={value} type="button" role="radio" aria-checked={kind === value} className={kind === value ? 'on' : ''} onClick={() => setKind(value)}><Icon size={14} /> {label}</button>)}
    </div>
    <label>{t('Title (optional — left blank, it\'s named for you)')}<input value={title} onChange={event => setTitle(event.target.value)} placeholder={autoTitle(kind, error)} /></label>
    {problem && <p className="hb-problem" role="alert">{problem}</p>}
    <label>{{ bug: 'What happened (optional)', tool: 'What you needed to do' }[kind] || t('What would help, and why')}<textarea rows={draft ? 4 : 2} value={description} onChange={event => setDescription(event.target.value)} placeholder={kind === 'bug' ? t('Only if you can say more than what\'s attached below') : ''} /></label>
    {kind === 'bug' && <label>{t('What you expected (optional)')}<textarea rows={1} value={expected} onChange={event => setExpected(event.target.value)} /></label>}
    {kind === 'tool' && <label>{t('What the tool should take, and give back')}<textarea rows={2} value={expected} onChange={event => setExpected(event.target.value)} /></label>}
    {draft && kind !== 'idea' && (kind === 'bug' || steps) && <label>{kind === 'tool' ? t('How it was done without, one step per line') : t('Steps that bring it back, one per line')}<textarea rows={Math.min(6, Math.max(2, steps.split('\n').length))} value={steps} onChange={event => setSteps(event.target.value)} /></label>}
    {kind === 'bug' && trail.length > 0 && <details className="hb-attach"><summary><input type="checkbox" checked={withTrail} onChange={event => setWithTrail(event.target.checked)} onClick={event => event.stopPropagation()} aria-label={t('Include the recent steps')} /> {t('Include the last')} {trail.length} steps{errors.length ? ` and ${Math.min(errors.length, 5)} error${errors.length === 1 ? '' : 's'}` : ''}</summary>
      <ol>{trail.slice(-12).map((row, index) => <li key={index}><code>{row.t}</code> {row.kind}: {row.what}</li>)}</ol></details>}
    {kind === 'bug' && toolErrors.length > 0 && <p className="hb-fine">{t('Attached, what the agent\'s tools answered:')} {toolErrors.map((text, index) => <code key={index}>{text}</code>)}</p>}
    {kind === 'bug' && context().picked && <p className="hb-fine">{t('Attached: what is picked,')} {context().picked}{context().made_by && t(', made by {made_by}', { made_by: context().made_by })}.</p>}
    {kind === 'bug' && <label className="hb-check"><input type="checkbox" checked={withSource} onChange={event => setWithSource(event.target.checked)} /> {t('Attach the open model\'s MT text')}</label>}
    {kind === 'bug' && shot && <label className="hb-check hb-shot-check"><input type="checkbox" checked={withShot} onChange={event => setWithShot(event.target.checked)} /> {t('Include a picture of the 3D view, as it looked just now')} <img className="hb-shot-preview" src={shot} alt="" /></label>}
    <p className="hb-fine">{t('Saved on this computer, names removed.')} <InfoTip about={t('the report')}>{t('Paths are removed too. Nothing you did not check above is attached.')} {draft ? t('It is not sent anywhere: share it yourself from Agentic › Feedback.') : t('It is shared only if that is set up in Agentic › Feedback.')}</InfoTip></p>
    <div className="hb-row"><button type="button" className="button" onClick={onCancel}>{cancelLabel}</button><button type="submit" className="button primary" disabled={busy}><Send size={14} /> {t('Save report')}</button></div>
  </form>;
}

/** What an agent may know about this window when the person reports a bug: the version, the errors shown and the last steps (harness/feedback_tools.py). */
export const recentTrouble = () => ({ version: appCommit, where: [context().workspace, context().view].filter(Boolean).join(' / '), errors: recentErrors().slice(0, 5).reverse(), picked: context().picked, made_by: context().made_by,
  steps: recentTrail().slice(-12).map(row => `${row.t} ${row.kind}: ${row.what}`) });
export const ABOUT_A_BUG = /\b(bugs?|report|broken|crash\w*|glitch\w*)\b/i;

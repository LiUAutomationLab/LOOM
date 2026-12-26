import React from 'react';
import { Check, Circle, X } from 'lucide-react';
import { STEPS } from './walkthrough.js';
import { t } from './i18n/index.js';
import './ideas.css';

// "Get started" on the Start page: seven things to do, ticked as you do them. A step's button opens the tutorial that teaches it.
export default function Walkthrough({ walk, onLearn }) {
  if (!walk || walk.dismissed) return null;
  const { state, done, total, finished, next } = walk;
  return <section className="walkthrough" aria-label={t('Get started')}>
    <header><h2>{t(finished ? 'You have done the basics' : 'Get started')}</h2><span className="walk-count" aria-label={t('{done} of {total} done', { done, total })}>{t('{done} of {total}', { done, total })}</span>
      <div className="walk-bar" aria-hidden="true"><i style={{ width: `${(done / total) * 100}%` }} /></div>
      <button type="button" className="icon-button" title={t(finished ? 'Hide this' : 'Hide this. Ctrl+K, Get started brings it back')} aria-label={t('Hide Get started')} onClick={walk.dismiss}><X size={15} /></button></header>
    <ol>{STEPS.map(step => {
      const ticked = Boolean(state.done[step.id]), isNext = next?.id === step.id;
      return <li key={step.id} className={`${ticked ? 'done' : ''}${isNext ? ' next' : ''}`}>
        {ticked ? <Check size={16} className="walk-tick" aria-label={t('Done')} /> : <Circle size={16} className="walk-tick" aria-label={t('Not done yet')} />}
        <span className="walk-text"><strong>{t(step.title)}</strong><small>{t(step.hint)}</small></span>
        {step.tutorial && !ticked && <button type="button" className="walk-show" onClick={() => onLearn?.(step.tutorial)} title={t('Open the tutorial that shows this')}>{t('Show me')}</button>}
      </li>;
    })}</ol>
    {finished && <p className="walk-done">{t('The Learn panel (the cap in the top bar) has longer tutorials for the next steps.')}</p>}
  </section>;
}

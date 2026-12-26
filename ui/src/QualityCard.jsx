import React from 'react';
import { Check, Wrench } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { runAction } from './actions.js';
import { LEVELS, TONES, cardTone, freshFaults, mendText, overlapText, qualityParts, triedText, unfinished } from './qualityCard.js';
import { publishStep } from './selectedStep.js';
import './analysisPanel.css';
import { t } from './i18n/index.js';

const OF_SIZES = ['breaks', 'reshapes', 'stays-behind', 'limit', 'redrawn', 'unused-parameter'];   // these name a parameter, not a step

// The faults of a quality card, worst first. A step's name opens the code beside the 3D view at that step and a size's name the Parameters
// window (`path`: the open file; without it the names are plain).
export function FaultList({ card, path }) {
  const show = module => { if (!document.querySelector('.split-view')) window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'app:view:split' } })); publishStep({ path, module, from: 'open' }); };
  const sizes = () => runAction('parameters');      // the Browser opens the window: an mt-action of that name reaches nobody
  return <ul className="find-list quality-list" aria-label={t('Findings')}>{(card.faults || []).map((row, index) => <li key={index} className={`find-card ${TONES[row.level] || ''}`}>
    <div className="find-name"><span>{row.title}</span> <i className="quality-level">{row.old ? t('Was there before') : LEVELS[row.level]}</i></div>
    {row.where?.length > 0 && <p className="find-facts quality-where">{row.where.slice(0, 8).map(name => path
      ? <button key={name} type="button" className="quality-name" title={OF_SIZES.includes(row.kind) ? t('Open the parameters') : t('Show it in the code')} onClick={() => (OF_SIZES.includes(row.kind) ? sizes() : show(name))}>{name}</button>
      : <code key={name} className="quality-name">{name}</code>)}{row.where.length > 8 && <span>and {row.where.length - 8} more</span>}</p>}
    {row.detail && <p className="find-facts">{row.detail.replaceAll('->', '→')}</p>}
    {row.fix && <p className="find-facts quality-fix"><Wrench size={11} aria-hidden="true" /><span>{row.fix}</span></p>}
    {path && !row.old && <button type="button" className="mtc-link-btn" title={t('Writes the request in the Chat; you send it')} onClick={() => runAction(`agent:draft:${mendText(row)}`)}>{t('Ask the Chat to mend it')}</button>}</li>)}</ul>;
}

// Review > Model check > Build quality
export function QualityResult({ result, path }) {
  return <><div className="quality-head"><strong className={`quality-score is-${cardTone(result)}`}>{result.score}<small> {t('of 100')}{unfinished(result) ? t(', not all checked') : ''}</small></strong> <InfoTip about={t('the score')}>{t('The score puts the worst first: 25 off for what breaks the model, 10 for what makes it hard to change, 3 for small things.')}</InfoTip><span>{triedText(result)} {overlapText(result)}</span></div>
    {result.faults.length ? <FaultList card={result} path={path} /> : <p className="find-clear" role="status"><Check size={14} /> {['unchecked', 'partly'].includes(result.overlaps?.state) ? t('Nothing found in what was checked.') : t('Nothing found that makes it hard to change.')}</p>}
    </>;
}

// On a finished build and on a proposal: one line, the findings behind it
export function QualityLine({ card, path, className = '' }) {
  if (!card) return null;
  const line = qualityParts(card).map(part => <span key={part.kind} className={`quality-part ${part.kind === 'score' ? 'quality-badge' : ''} ${part.tone ? `is-${part.tone}` : ''}`}>
    {part.kind === 'mended' && part.tone === 'good' && <Check size={11} aria-hidden="true" />}{part.text}</span>);
  return freshFaults(card).length ? <details className={`quality-line ${className}`}><summary title={t('LOOM changed the sizes on a copy and read the steps')}>{line}</summary><FaultList card={{ ...card, faults: freshFaults(card) }} path={path} /></details>
    : <p className={`quality-line ${className}`} title={t('LOOM changed the sizes on a copy and read the steps')}>{line}</p>;
}

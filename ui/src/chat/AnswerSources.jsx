import React, { useEffect, useRef } from 'react';
import { BookOpen, Code2, X } from 'lucide-react';
import { resultSummary } from './citations.js';
import { t } from '../i18n/index.js';
import { reveal } from '../reveal.js';

/** Live references in an answer: [n] opens the n-th tool result under the answer; a module or parameter name goes to its line in the code (and,
 * for a module, lights it in 3D). `sources` from sourcesOf(turn), `names` from sourceNames(source). */
export function answerLinks({ sources, names, onCite, onName }) {
  return {
    cite: (numbers, key) => {
      const found = numbers.map(n => sources[n - 1]).filter(Boolean);
      if (!found.length) return null;
      return <span key={key} className="mtc-cites">{found.map(source =>
        <button key={source.n} type="button" className="mtc-cite" title={source.label} aria-label={t('Source {n}: {label}', { n: source.n, label: source.label })} onClick={() => onCite(source.n)}>{source.n}</button>)}</span>;
    },
    code: (text, key) => {
      const name = names?.get(text);
      if (!name) return null;
      return <button key={key} type="button" className="mtc-name-link" title={name.kind === 'module' ? t('Show {text} in 3D and in the code', { text: text }) : t('Show the parameter {text} in the code', { text: text })}
        onClick={() => onName(text, name)}><code>{text}</code></button>;
    },
  };
}

/** Go to a name of the open file: a module lights in 3D and its declaration is selected in the code; a parameter's line is selected. */
export function goToName(text, name, sourcePath) {
  if (name.kind === 'module') window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: text } }));
  window.dispatchEvent(new CustomEvent('mt-code-goto', { detail: name.kind === 'module' ? { path: sourcePath, module: text } : { path: sourcePath, from: name.from } }));
}

/** The sources under an answer: the cited ones first, as numbered chips; one open shows what that tool returned. */
export default function AnswerSources({ sources, open, onOpen }) {
  const cited = sources.filter(source => source.cited).sort((a, b) => a.order - b.order);
  const view = useRef(null);
  useEffect(() => { if (open) reveal(view.current, { block: 'nearest', behavior: 'smooth' }); }, [open]);   // a citation in the text was clicked
  if (!cited.length) return null;
  const shown = sources.find(source => source.n === open);
  const rows = shown ? resultSummary(shown.observation.result) : [];
  const args = shown ? Object.entries(shown.observation.args || {}).filter(([, value]) => value !== '' && value !== null && value !== undefined) : [];
  return <div className="mtc-sources">
    <div className="mtc-sources-row" role="group" aria-label={t('Sources of this answer')}><BookOpen size={12} aria-hidden="true" /><span className="mtc-dim">{t('Sources')}</span>
      {cited.map(source => <button key={source.n} type="button" className={`mtc-source-chip ${open === source.n ? 'on' : ''}`} aria-expanded={open === source.n}
        onClick={() => onOpen(open === source.n ? null : source.n)}><b>{source.n}</b>{source.label}</button>)}</div>
    {shown && <div ref={view} className="mtc-source-view" role="region" aria-label={t('Source {n}: {label}', { n: shown.n, label: shown.label })}>
      <div className="mtc-source-head"><b>{shown.n}</b><strong>{shown.label}</strong>
        <button type="button" className="mtc-tool" aria-label={t('Close the source')} onClick={() => onOpen(null)}><X size={12} /></button></div>
      {args.length > 0 && <p className="mtc-dim mtc-small"><Code2 size={11} aria-hidden="true" /> {t('Asked with')} {args.map(([key, value]) => `${key.replace(/_/g, ' ')}: ${typeof value === 'string' ? value.slice(0, 80) : JSON.stringify(value).slice(0, 80)}`).join(' · ')}</p>}
      {rows.length > 0 && <dl>{rows.map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{value}</dd></React.Fragment>)}</dl>}
      <details><summary>{t('Everything it returned')}</summary><pre>{JSON.stringify(shown.observation.result, null, 2).slice(0, 6000)}</pre></details>
    </div>}
  </div>;
}

import React, { useMemo, useState } from 'react';
import { CircleX, Info, Lightbulb, TriangleAlert } from 'lucide-react';
import { countProblems } from './mtProblems.js';
import { errorLine } from './kernelErrors.js';
import { plainText } from './plainWords.js';
import './ideas.css';
import { t } from './i18n/index.js';

const ICON = { error: CircleX, warning: TriangleAlert, info: Info, hint: Info };
const SOURCE = { syntax: 'MT', check: 'Check', build: 'Build', efficiency: 'Tidy', assembly: 'Assembly' };

// The Problems tab of the right-hand dock: every error and warning of the open model in one list (the MT error, the checks
// while typing, what failed to build, unused code). A click goes to the place in the code and selects the feature; the
// lightbulb offers the fixes (change to the name that was meant, add the missing input, suppress the feature that failed,
// ask the helper).
export default function ProblemsPanel({ problems = [], onGo, onFix }) {
  const [show, setShow] = useState({ error: true, warning: true, info: false });
  const counts = useMemo(() => countProblems(problems), [problems]);
  const rows = problems.filter(item => item.kind === 'not mated' || show[item.severity === 'hint' ? 'info' : item.severity]);      // the one quiet line always shows
  const [open, setOpen] = useState('');
  const toggle = key => setShow(previous => ({ ...previous, [key]: !previous[key] }));
  return <div className="problems-panel" aria-label={t('Problems')}>
    <div className="problems-filters" role="group" aria-label={t('Show')}>
      <button type="button" className={show.error ? 'on error' : 'error'} aria-pressed={show.error} onClick={() => toggle('error')} title={t('Problems that stop the build')} aria-label={t('{errors} problems that stop the build', { errors: counts.errors })}><CircleX size={13} />{counts.errors} {t('to fix')}</button>
      <button type="button" className={show.warning ? 'on warning' : 'warning'} aria-pressed={show.warning} onClick={() => toggle('warning')} title={t('Problems in a model that builds')} aria-label={t('{warnings} problems to check', { warnings: counts.warnings })}><TriangleAlert size={13} />{counts.warnings} {t('to check')}</button>
      <button type="button" className={show.info ? 'on info' : 'info'} aria-pressed={show.info} onClick={() => toggle('info')} title={t('Notes: unused code, repeated calls, modules not built')}><Info size={13} />{counts.infos}</button>
    </div>
    {!rows.length && <p className="problems-empty">{problems.length ? t('Nothing at this level. The filters above show the rest.') : t('No problems in this model.')}</p>}
    <ul className="problems-list">{rows.map(item => {
      const Icon = ICON[item.severity] || Info, fixes = item.fixes || [], isOpen = open === item.id;
      return <li key={item.id} className={`problem ${item.severity}`}>
        <button type="button" className="problem-main" onClick={() => onGo?.(item)} title={item.line ? t('Go to line {line}', { line: item.line }) : t('Go to the feature')}>
          <Icon size={14} className="problem-icon" aria-hidden="true" />
          {/* a build error in plain words, the kernel's own text after it (Audit PF-012); any other message with its picks and input names in words, the MT text in the tooltip (X-004) */}
          <span className="problem-text">{(line => line ? <><span className="problem-message" title={line.raw}>{line.text}</span><small className="problem-raw">{t('Details: {raw}', { raw: line.raw })}</small></> : <span className="problem-message" title={plainText(item.message) === item.message ? undefined : t('In MT: {message}', { message: item.message })}>{plainText(item.message)}</span>)(errorLine(item.message))}
            <small>{SOURCE[item.source] || item.source}{item.module ? ` · ${item.module}` : ''}{item.line ? ` · line ${item.line}` : ''}</small></span>
        </button>
        {fixes.length > 0 && <button type="button" className={`problem-fix${isOpen ? ' open' : ''}`} aria-expanded={isOpen} aria-label={t('Fixes for: {message}', { message: item.message })} title={fixes.length === 1 ? fixes[0].label : t('Quick fixes')} onClick={() => setOpen(isOpen ? '' : item.id)}><Lightbulb size={14} /></button>}
        {isOpen && <div className="problem-fixes" role="menu">{fixes.map(fix => <button type="button" role="menuitem" key={fix.id} onClick={() => { setOpen(''); onFix?.(item, fix); }}><Lightbulb size={12} />{fix.label}</button>)}</div>}
      </li>;
    })}</ul>
  </div>;
}

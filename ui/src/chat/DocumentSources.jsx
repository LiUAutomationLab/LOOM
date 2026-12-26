import React from 'react';
import { Box, FileInput, FileText } from 'lucide-react';
import { runAction } from '../actions.js';
import { goToName } from './AnswerSources.jsx';
import { hasGap, openReference, parameterOf, referenceLabel } from './documentSources.js';
import { t } from '../i18n/index.js';

/** One cited line of a document, named as a person names it; a click shows the line. */
export function ReferenceChip({ row, before }) {
  const label = referenceLabel(row, before);
  return <button type="button" className="mtc-ref" title={`${row.title ? `${row.title}. ` : ''}${row.document}. Click to show it.`} aria-label={t('Open {ref}', { ref: row.ref })} onClick={() => openReference(row)}>
    <FileText size={11} aria-hidden="true" />{label}</button>;
}

/** Under an answer from documents: add the document that is missing, or go to the parameter the answer is about. */
export default function DocumentActions({ turn, names, sourcePath, onShowCode }) {
  const gap = hasGap(turn.reply), parameter = parameterOf(turn.references, names);
  if (!gap && !parameter) return null;
  const show = () => {
    window.dispatchEvent(new CustomEvent('mt-workspace-change', { detail: { space: 'design' } }));
    window.setTimeout(() => onShowCode?.(), 60);   // Split: the code beside the 3D view, once Design is on screen
    window.setTimeout(() => goToName(parameter, names.get(parameter), sourcePath), 900);   // the code editor is drawn first
  };
  return <div className="mtc-doc-actions">
    {gap && <button type="button" className="button" title={t('Open the Library page of Documents, where a file is added')} onClick={() => runAction('docs:library')}><FileInput size={14} aria-hidden="true" /> {t('Add a document')}</button>}
    {parameter && <button type="button" className="button" title={t('Show {parameter} in the model\'s code, beside the 3D view', { parameter: parameter })} onClick={show}><Box size={14} aria-hidden="true" /> {t('Show in the model')}</button>}
  </div>;
}

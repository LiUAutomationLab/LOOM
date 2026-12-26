import React from 'react';
import { EyeOff, Focus, PencilLine, X } from 'lucide-react';
import { t } from './i18n/index.js';

// The bar at the top of the 3D view while bodies are selected: what is selected and how big it is (or, for two bodies, how far apart they are), and the things
// you most often do with a selection, one click away: Hide, Isolate, Edit the feature that made it, Clear. `summary` is selectionMeasure.describeSelection.
export default function SelectionBar({ summary, canEdit, onHide, onIsolate, onEdit, onClear }) {
  if (!summary) return null;
  return <div className="selection-bar" role="toolbar" aria-label={t('Selection')}>
    <span className="sb-text" title={`${summary.title}: ${summary.text}`}><strong>{summary.title}</strong><span>{summary.text}</span></span>
    <button type="button" title={t('Hide the selection (V)')} aria-label={t('Hide')} onClick={onHide}><EyeOff size={14} />{t('Hide')}</button>
    <button type="button" title={t('Hide everything else')} aria-label={t('Isolate')} onClick={onIsolate}><Focus size={14} />{t('Isolate')}</button>
    {canEdit && <button type="button" title={t('Edit the feature that made it')} aria-label={t('Edit feature')} onClick={onEdit}><PencilLine size={14} />{t('Edit')}</button>}
    <button type="button" className="sb-clear" title={t('Clear the selection (Esc)')} aria-label={t('Clear selection')} onClick={onClear}><X size={14} /></button>
  </div>;
}

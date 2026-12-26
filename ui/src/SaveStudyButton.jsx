import React, { useState } from 'react';
import { BookmarkPlus, Check } from 'lucide-react';
import './SaveStudyButton.css';
import { t } from './i18n/index.js';

// Save a workspace's latest run as a study of the project: an instance of its library class, written to
// User Library/<project>/Studies (server: mtstudio/studio/studio_studies.py, POST /api/studies/save).
export default function SaveStudyButton({ workspace, path = '', run, project, disabled = false, className = '', compact = false }) {
  const [state, setState] = useState({ busy: false, saved: '', error: '' });
  const save = async () => {
    setState({ busy: true, saved: '', error: '' });
    try {
      const response = await fetch('/api/studies/save', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ workspace, path, run, project }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
      setState({ busy: false, saved: data.saved, error: '' });
    } catch (problem) {
      setState({ busy: false, saved: '', error: problem.message });
    }
  };
  const title = state.error || (state.saved ? t('Saved as {name}', { name: state.saved }) : t('Keep this run as a study of the project, checked against its library class'));
  const words = state.busy ? t('Saving…') : state.saved ? t('Saved') : state.error ? t('Not saved') : t('Save as study');
  return <button type="button" className={`save-study ${compact ? 'compact' : ''} ${className}`} onClick={save} disabled={disabled || state.busy} title={compact ? `${words}: ${title}` : title}
    aria-label={state.saved ? t('Saved as study') : t('Save as study')} data-state={state.error ? 'error' : state.saved ? 'saved' : ''}>
    {state.saved ? <Check size={14} /> : <BookmarkPlus size={14} />}{!compact && <span>{words}</span>}
  </button>;
}

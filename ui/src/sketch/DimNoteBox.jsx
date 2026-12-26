import React, { useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { ValueBox } from '../ValueBox.jsx';
import './dimensionBox.css';
import { noteBoxPlace, noteProblem, setNote } from './sketchDimText.js';
import { t } from '../i18n/index.js';

// Right-click a dimension > Tolerance and text (audit DM-089, DM-093, DM-095).
export function DimNoteBox({ at, size, model, unit, onDone, onCancel }) {
  const item = model.items[at.index];
  const [note, setNoteText] = useState(() => ({ tol: '', pre: '', suf: '', dec: '', name: '', dwg: '', ...(item?.note || {}) })), [problem, setProblem] = useState('');
  if (item?.t !== 'dim') return null;
  const field = (key, label, placeholder) => <label className="sk-note-field" key={key}><span>{label}</span><input type="text" spellCheck={false} aria-label={label} autoFocus={key === 'tol'} placeholder={placeholder} value={note[key]} onChange={event => setNoteText({ ...note, [key]: event.target.value })} /></label>;
  const accept = () => { const said = noteProblem(note); if (said) { setProblem(said); return; } onDone(setNote(model, at.index, note, unit)); };
  return <ValueBox title={t('Tolerance and text')} onAccept={accept} onCancel={onCancel} style={noteBoxPlace(at, size)}
    headExtra={<InfoTip about={t('Tolerances')}>{t('H7 or g6 is a fit. Also ±0.1, +0.2 -0.1, 59.9..60.1, min, max, or basic for an exact size. Drawings, stack-ups and STEP files read it. The model is still built at the size itself.')}{item.driven ? ' A name lets later steps read this size, such as sketch1.gap.' : ''}</InfoTip>}>
    {field('tol', 'Tolerance', 'H7, ±0.1, +0.2 -0.1')}{field('pre', 'Text before', '2X')}{field('suf', 'Text after', 'THRU')}{field('dec', 'Decimals', 'as the file')}{item.driven && field('name', 'Name', 'gap')}
    {!item.driven && !['angle', 'corner', 'anglepts', 'arcangle', 'doubleangle'].includes(item.kind) && <label className="sk-note-field"><span>{t('On the drawing')}</span><input type="checkbox" checked={note.dwg === 'yes'} onChange={event => setNoteText({ ...note, dwg: event.target.checked ? 'yes' : '' })} /></label>}
    {problem && <small className="sk-note-problem" role="alert">{problem}</small>}
  </ValueBox>;
}

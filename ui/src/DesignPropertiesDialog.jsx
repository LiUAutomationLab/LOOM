import React, { useState } from 'react';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { PROPERTY_FIELDS, changedProperties } from './documentSettings.js';
import DialogCard, { joinSummary } from './DialogCard.jsx';
import { t } from './i18n/index.js';

// Design Properties: who made the model and what it is. They are kept in the file (descriptor, and the class summary for the
// description), so they travel with it. OK sends only the fields that changed as one command, so Undo takes them back at once;
// empty text removes a property. The server checks every key and length.
// Laid out as three cards that can be folded shut (Identity, People, Description), with short fields paired on one line.
const LABELS = Object.fromEntries(PROPERTY_FIELDS);

export default function DesignPropertiesDialog({ properties = {}, onApply, onClose }) {
  const [values, setValues] = useState(() => Object.fromEntries(PROPERTY_FIELDS.map(([key]) => [key, properties[key] ?? ''])));
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const changes = changedProperties(properties, values);
  const changed = Object.keys(changes).length;
  const submit = async event => {
    event.preventDefault();
    if (!changed) { onClose(); return; }
    setBusy(true); setError('');
    try { await onApply(changes); onClose(); } catch (failure) { setError(failure.message); setBusy(false); }
  };
  const set = (key, value) => setValues(previous => ({ ...previous, [key]: value }));
  const cell = (key, first) => <label className="field" key={key}><span>{LABELS[key]}</span>
    <input aria-label={LABELS[key]} maxLength={4096} autoFocus={first} value={values[key]} spellCheck={false} onChange={event => set(key, event.target.value)} /></label>;
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose(); }}>
    <form className="modal design-properties" role="dialog" aria-modal="true" aria-labelledby="design-properties-title" onSubmit={submit}
      onKeyDown={event => { if (event.key === 'Escape' && !busy) onClose(); }}>
      <div className="modal-heading"><h2 id="design-properties-title">{t('Design Properties')}</h2> <InfoTip about={t('design properties')}>{t('Kept in this model\'s file. Description is the class summary shown in the library.')}</InfoTip>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} disabled={busy} onClick={onClose}><X size={16} /></button></div>
      <div className="modal-body">
        <DialogCard title={t('Identity')} remember="design-identity" summary={joinSummary(values.project, values.part_number, values.revision)}>
          {cell('project', true)}
          <div className="dlg-pair">{cell('part_number')}{cell('revision')}</div>
        </DialogCard>
        <DialogCard title={t('People')} remember="design-people" summary={joinSummary(values.author, values.organization, values.license)}>
          <div className="dlg-pair">{cell('author')}{cell('organization')}</div>
          {cell('license')}
        </DialogCard>
        <DialogCard title={t('Description')} remember="design-description" summary={values.description.length > 44 ? values.description.slice(0, 44) + '…' : values.description} className="dlg-card-grow">
          <textarea aria-label={t('Description')} rows={3} maxLength={4096} value={values.description} placeholder={t('What this model is')} onChange={event => set('description', event.target.value)} />
        </DialogCard>
        {error && <p className="three-group-error" role="alert">{error}</p>}
      </div>
      <div className="modal-actions"><span className="dlg-status" aria-live="polite">{changed ? `${changed} field${changed === 1 ? '' : 's'} changed` : ''}</span>
        <button type="button" className="button" disabled={busy} onClick={onClose}>{t('Cancel')}</button>
        <button className="button primary" disabled={busy}>{busy ? t('Applying…') : 'OK'}</button></div>
    </form>
  </div>;
}

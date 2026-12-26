import React, { useState } from 'react';
import { escCloses } from '../dialogEscape.js';
import { X } from 'lucide-react';
import { FLAT_EXPORT_CHOICES, FLAT_EXPORT_DEFAULTS, flatExportRequest } from '../flatExportModel.js';
import { t } from '../i18n/index.js';

// Sheet > Flat > Export flat pattern... (audit SM-014): the flat-pattern DXF with all its options in one place. Opened by P6Dialogs on
// sheet:flat-export; the download itself is LibraryWorkspace's export action, as for the buttons.
export default function FlatExportDialog({ onClose }) {
  const [form, setForm] = useState(FLAT_EXPORT_DEFAULTS);
  const set = (key, value) => setForm(current => ({ ...current, [key]: value }));
  const submit = event => {
    event.preventDefault();
    window.dispatchEvent(new CustomEvent('mt-action', { detail: flatExportRequest(form) }));
    onClose();
  };
  const choice = (key, label) => <label className="field"><span>{label}</span>
    <select aria-label={label} value={form[key]} onChange={event => set(key, event.target.value)}>{FLAT_EXPORT_CHOICES[key].map(([id, text]) => <option key={id} value={id}>{text}</option>)}</select></label>;
  const tick = (key, label) => <label className="check-row"><input type="checkbox" checked={form[key]} onChange={event => set(key, event.target.checked)} /> {label}</label>;
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal export-dialog" role="dialog" aria-modal="true" aria-labelledby="flat-export-title" onSubmit={submit}>
    <div className="modal-heading"><h2 id="flat-export-title">{t('Export flat pattern')}</h2><button type="button" className="icon-button" title={t('Close')} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <p className="dialog-hint">{t('Flat patterns with bend lines, in mm.')}</p>
      {choice('layers', 'Layers')}
      {choice('splines', 'Curves')}
      {choice('labels', 'Part names')}
      {tick('notes', 'A note at every bend line (UP or DOWN, angle, inside radius)')}
      {tick('forms', 'Mark where each form is pressed (FORM layer)')}
      {tick('split', 'One file per part (a zip)')}
    </div>
    <div className="modal-actions"><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button><button className="button primary">{t('Export')}</button></div>
  </form></div>;
}

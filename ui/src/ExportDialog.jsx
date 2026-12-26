import React, { useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { EXPORT_FORMATS, LENGTH_UNITS, STL_KINDS, currentSelection, exportRequest } from './exchangeModel.js';

// File > Export (and Design > Insert > Export): one dialog for every exchange format instead of nine buttons. It fires the same mt-action the buttons did, so the
// download, its name and its warnings are handled where they always were (LibraryWorkspace); this adds the format's options.
export default function ExportDialog({ onClose, initial = 'step' }) {
  const [format, setFormat] = useState(initial), [stlKind, setStlKind] = useState('stl'), [unit, setUnit] = useState('mm');
  const selection = currentSelection();
  const [scope, setScope] = useState(selection.length ? 'selection' : 'model'), [error, setError] = useState('');
  const [frame, setFrame] = useState('');
  const spec = EXPORT_FORMATS.find(item => item.id === format) || EXPORT_FORMATS[0];
  const submit = event => {
    event.preventDefault();
    const request = exportRequest({ format, stlKind, unit, scope, selection, frame });
    if (request.error) { setError(request.error); return; }
    window.dispatchEvent(new CustomEvent('mt-action', { detail: request }));
    onClose();
  };
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal export-dialog" role="dialog" aria-modal="true" aria-labelledby="export-title" onSubmit={submit}>
    <div className="modal-heading"><h2 id="export-title">Export</h2><button type="button" className="icon-button" title="Close" onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <div className="export-formats" role="radiogroup" aria-label="Format">{EXPORT_FORMATS.map(item =>
        <button key={item.id} type="button" role="radio" aria-checked={item.id === format} className={item.id === format ? 'active' : ''} onClick={() => { setFormat(item.id); setError(''); }}>{item.label}</button>)}</div>
      <p className="dialog-hint">{spec.note}{spec.about && <> <InfoTip about={spec.label}>{spec.about}</InfoTip></>}</p>
      {format === 'stl' && <>
        <label className="field"><span>STL file</span><select aria-label="STL kind" value={stlKind} onChange={event => setStlKind(event.target.value)}>{STL_KINDS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
        <label className="field"><span>Numbers in the file are</span><select aria-label="Unit of the file" value={unit} onChange={event => setUnit(event.target.value)}>{LENGTH_UNITS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
      </>}
      <label className="field" title="The name of a Coordinate system feature of the model: its origin and axes become the file's. Empty: the model origin."><span>Relative to</span>
        <input aria-label="Coordinate system" placeholder="model origin" value={frame} onChange={event => setFrame(event.target.value)} /></label>
      <fieldset className="export-scope"><legend>What to export</legend>
        <label><input type="radio" name="export-scope" checked={scope === 'model'} onChange={() => { setScope('model'); setError(''); }} /> The whole model</label>
        <label title={selection.length ? '' : 'Select parts in the 3D view first'}><input type="radio" name="export-scope" checked={scope === 'selection'} disabled={!selection.length} onChange={() => setScope('selection')} /> The selected {selection.length === 1 ? 'part' : 'parts'}{selection.length ? ` (${selection.length})` : ' (none selected)'}</label>
      </fieldset>
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" onClick={onClose}>Cancel</button><button className="button primary">Export {spec.label}</button></div>
  </form></div>;
}

import React, { useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { FILE_SUFFIXES, LENGTH_UNITS, importUnit } from './exchangeModel.js';

// Import a mesh (STL, OBJ, glTF), a point cloud, or an IGES / BREP model: the file is sent as it is and the Studio makes a project whose class
// reads it (mtstudio/studio/file_import.py). A watertight mesh and a closed IGES model come in as solids; the others as surfaces.
export default function ImportFileDialog({ onClose, onDone, file: given = null }) {   // given: the file File > Import was handed
  const [file, setFile] = useState(given), [busy, setBusy] = useState(false), [error, setError] = useState('');
  const asked = importUnit(file?.name), [picked, setUnit] = useState(null);
  const unit = asked.fixed || picked || asked.start;      // the file's own unit where it has one; else the person's pick, from a good start
  const submit = event => {
    event.preventDefault();
    if (!file) return;
    setError(''); setBusy(true);
    const request = new XMLHttpRequest();
    request.open('POST', '/api/library/import/file');
    request.setRequestHeader('X-File-Name', encodeURIComponent(file.name));
    request.setRequestHeader('X-Unit', asked.fixed ? 'mm' : unit);      // the Studio applies a file's own unit itself
    request.onerror = () => { setError('The file could not be sent'); setBusy(false); };
    request.onload = () => {
      let reply = {};
      try { reply = JSON.parse(request.responseText); } catch { /* not JSON */ }
      if (request.status !== 200 || !reply.source_path) { setError(reply.error || 'The file was refused'); setBusy(false); return; }
      onDone(reply);
    };
    request.send(file);
  };
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal" role="dialog" aria-modal="true" aria-labelledby="import-file-title" onSubmit={submit}>
    <div className="modal-heading"><h2 id="import-file-title">Import a file</h2><button type="button" className="icon-button" title="Close" disabled={busy} onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <p>A mesh, a point cloud, IGES, BREP or XBF. <InfoTip about="the files">A mesh is STL, OBJ, glTF, GLB, PLY or 3MF. A point cloud has x y z on each line. The file is kept in a new project and opened as a model: a closed shape as a solid, anything else as a surface. For a STEP file use Import STEP.</InfoTip></p>
      {given ? <p className="field"><span>File</span> <b>{given.name}</b></p> : <label className="field"><span>File</span><input type="file" accept={FILE_SUFFIXES.join(',')} aria-label="File to import" required disabled={busy} onChange={event => setFile(event.target.files?.[0] || null)} /></label>}
      {asked.fixed ? <p className="field"><span>Unit</span> <span>{asked.note}</span></p>
        : <label className="field"><span>Numbers in the file are</span><select aria-label="Unit of the file" value={unit} disabled={busy} onChange={event => setUnit(event.target.value)}>{LENGTH_UNITS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>}
      {!asked.fixed && asked.note && <p className="dialog-hint">{asked.note}</p>}
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || !file}>{busy ? 'Importing…' : 'Import'}</button></div>
  </form></div>;
}

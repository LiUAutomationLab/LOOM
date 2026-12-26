import React, { useState } from 'react';
import { escCloses } from './dialogEscape.js';
import { Upload, X } from 'lucide-react';
import { IMPORT_ACCEPT, importKind } from './exchangeModel.js';
import ImportFileDialog from './ImportFileDialog.jsx';
import ImportStepDialog from './ImportStepDialog.jsx';

// File > Import (and Design > Insert > Import): one place for any file. Pick or drop it; a STEP file goes on to the STEP import (parts split, joints kept), anything else
// to Import a file (a mesh, point cloud, IGES, BREP or XBF as a new project). Before, you had to know which of three buttons took your file.
export default function ImportAnyDialog({ onClose, onStepDone, onFileDone, file: given = null }) {   // given: a file dropped on the window
  const [file, setFile] = useState(given && importKind(given.name) ? given : null), [error, setError] = useState(''), [over, setOver] = useState(false);
  const take = picked => {
    if (!picked) return;
    if (!importKind(picked.name)) { setError(`${picked.name} is not a file LOOM reads. Choose STEP, IGES, BREP, XBF, STL, OBJ, glTF, PLY, 3MF or a point cloud. A DXF or DWG drawing goes into a sketch: Sketch > Insert DXF.`); return; }
    setError(''); setFile(picked);
  };
  if (file && importKind(file.name) === 'step') return <ImportStepDialog file={file} onClose={onClose} onDone={onStepDone} />;
  if (file) return <ImportFileDialog file={file} onClose={onClose} onDone={onFileDone} />;
  return <div className="modal-backdrop" onKeyDown={escCloses}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="import-any-title">
    <div className="modal-heading"><h2 id="import-any-title">Import</h2><button type="button" className="icon-button" title="Close" onClick={onClose}><X size={16} /></button></div>
    <div className="modal-body">
      <label className={`import-drop ${over ? 'over' : ''}`} onDragOver={event => { event.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={event => { event.preventDefault(); setOver(false); take(event.dataTransfer.files?.[0]); }}>
        <Upload size={20} /><b>Choose a file or drop it here</b>
        <small>STEP parts and assemblies · IGES · BREP · XBF · STL, OBJ, glTF, PLY, 3MF meshes · point clouds</small>
        <input type="file" accept={IMPORT_ACCEPT} aria-label="File to import" onChange={event => take(event.target.files?.[0])} />
      </label>
      {error && <p role="alert" className="three-group-error">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" onClick={onClose}>Cancel</button></div>
  </section></div>;
}

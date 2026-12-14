import React, { useRef, useState } from 'react';
import { parseDxf, parseSvg, shapesToStatements } from './sketchTools.js';

export default function SketchImportDialog({ kind, model, onInsert, onClose }) {
  const [text, setText] = useState(''), [problem, setProblem] = useState('');
  const revision = useRef(0);
  const svg = kind === 'insert-svg', format = svg ? 'SVG' : 'DXF';
  async function readFile(file) {
    if (!file) return;
    const ticket = ++revision.current;
    try {
      const data = await file.text();
      if (ticket === revision.current) { setText(data); setProblem(''); }
    } catch (error) { if (ticket === revision.current) setProblem(error.message); }
  }
  function insert(event) {
    event.preventDefault();
    const f = event.currentTarget.elements;
    try {
      const shapes = svg ? parseSvg(text) : parseDxf(text);
      if (!shapes.length) throw new Error('No supported geometry was found in the drawing.');
      const rows = shapesToStatements(model, shapes, svg ? 0.0254 / 96 : 0.001, [f.u.valueAsNumber / 1000, f.v.valueAsNumber / 1000], {
        align: f.align.value, angle: f.angle.valueAsNumber, fixed: f.fixed.checked,
        tolerance: f.tolerance.valueAsNumber / 1000, height: f.height.value ? f.height.valueAsNumber / 1000 : null,
      });
      if (!rows.some(row => !row.startsWith('point '))) throw new Error('No curves remain at this tolerance.');
      onInsert(rows);
    } catch (error) { setProblem(error.message); }
  }
  return <div className="modal-backdrop" onPointerDown={e => e.stopPropagation()} onKeyDown={e => { e.stopPropagation(); if (e.key === 'Escape') onClose(); }}>
    <form className="modal p6-dialog" role="dialog" aria-label={`Insert ${format}`} onSubmit={insert}>
      <div className="modal-heading"><h2>Insert {format}</h2></div>
      <div className="modal-body p6-form">
        <label>Drawing file<input type="file" accept={svg ? '.svg' : '.dxf'} onChange={e => readFile(e.target.files?.[0])} /></label>
        <label>{format} text<textarea value={text} onChange={e => { revision.current++; setText(e.target.value); }} /></label>
        <label>U (mm)<input name="u" type="number" step="any" required defaultValue="0" /></label>
        <label>V (mm)<input name="v" type="number" step="any" required defaultValue="0" /></label>
        <label>Height (mm)<input name="height" type="number" step="any" min="0.000001" placeholder="Use file scale" /></label>
        <label>Angle (degrees)<input name="angle" type="number" step="any" required defaultValue="0" /></label>
        <label>Alignment<select name="align"><option value="origin">File origin</option><option value="centre">Centre</option><option value="lower-left">Lower left</option></select></label>
        <label>Join tolerance (mm)<input name="tolerance" type="number" step="any" min="0" required defaultValue="0.0001" /></label>
        <label><input name="fixed" type="checkbox" />Fix imported points</label>
        {problem && <p role="alert">{problem}</p>}
        <div className="p6-buttons"><button className="button primary" disabled={!text.trim()}>Insert into sketch</button><button type="button" className="button" onClick={onClose}>Cancel</button></div>
      </div>
    </form>
  </div>;
}

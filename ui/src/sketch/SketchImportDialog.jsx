import React, { useMemo, useRef, useState } from 'react';
import { escCloses } from '../dialogEscape.js';
import { shapesToStatements } from './sketchTools.js';
import { isDwg, readDwg } from './dwgFiles.js';
import { DXF_METRES, countTypes, leftOutWords, readDxf, readSvg, shapeOutline, shapesBox } from './drawingRead.js';
import { t } from '../i18n/index.js';

// The chosen shapes, small: so the right layers are ticked before anything comes in (gap audit SK-120).
function Preview({ shapes }) {
  const [[u0, v0], [u1, v1]] = shapesBox(shapes), size = Math.max(u1 - u0, v1 - v0) || 1, edge = size * 0.04;
  const path = shapes.map(shape => `M${shapeOutline(shape, 24).map(([u, v]) => `${u - u0} ${v1 - v}`).join('L')}`).join('');
  return <svg className="sk-import-preview" role="img" aria-label={t('What comes in')} viewBox={`${-edge} ${-edge} ${u1 - u0 + 2 * edge} ${v1 - v0 + 2 * edge}`}><path d={path} /></svg>;
}

export default function SketchImportDialog({ kind, model, onInsert, onClose }) {
  const [text, setText] = useState(''), [problem, setProblem] = useState(''), [reading, setReading] = useState(false);
  const [unit, setUnit] = useState('');      // '' = as the file says
  const revision = useRef(0);
  const svg = kind === 'insert-svg', format = svg ? 'SVG' : 'DXF';
  const [layerPicks, setLayerPicks] = useState({});      // layer name -> ticked; one not named here is as the file shows it
  const facts = useMemo(() => {
    if (!text.trim()) return null;
    try { return svg ? { ...readSvg(text), layers: [] } : readDxf(text); } catch (error) { return { shapes: [], skipped: svg ? {} : [], layers: [], problem: error.message }; }
  }, [text, svg]);
  const ticked = new Set((facts?.layers || []).filter(layer => layerPicks[layer.name] ?? layer.shown).map(layer => layer.name));
  const shapes = !facts ? [] : svg ? facts.shapes : facts.shapes.filter(shape => ticked.has(shape.layer));
  const left = !facts ? [] : leftOutWords(svg ? facts.skipped : countTypes(facts.skipped.filter(row => ticked.has(row.layer))));
  async function readFile(file) {
    if (!file) return;
    const ticket = ++revision.current;
    try {
      setText(''); setProblem('');
      const dwg = !svg && isDwg(file.name, new Uint8Array(await file.slice(0, 6).arrayBuffer()));
      if (dwg) setReading(true);
      const data = dwg ? await readDwg(file) : await file.text();
      if (ticket === revision.current) { setText(data); setLayerPicks({}); setProblem(''); }
    } catch (error) { if (ticket === revision.current) setProblem(error.message); }
    finally { if (ticket === revision.current) setReading(false); }
  }
  function insert(event) {
    event.preventDefault();
    const f = event.currentTarget.elements;
    try {
      if (facts?.problem) throw new Error(facts.problem);
      if (!shapes.length) throw new Error(facts?.shapes.length ? 'No layer with shapes is ticked.' : 'No shapes that a sketch can hold were found in the drawing.');
      const rows = shapesToStatements(model, shapes, svg ? 0.0254 / 96 : DXF_METRES[unit || facts?.unit || 'mm'], [f.u.valueAsNumber / 1000, f.v.valueAsNumber / 1000], {
        align: f.align.value, angle: f.angle.valueAsNumber, fixed: f.fixed.checked,
        tolerance: f.tolerance.valueAsNumber / 1000, height: f.height.value ? f.height.valueAsNumber / 1000 : null,
      });
      if (!rows.some(row => !row.startsWith('point '))) throw new Error('No curves remain at this tolerance.');
      onInsert(rows, `${shapes.length} ${shapes.length === 1 ? 'shape' : 'shapes'} brought in${left.length ? `, ${left.reduce((sum, row) => sum + row[1], 0)} left out: ${left.map(([word, count]) => `${count} ${word}`).join(', ')}` : ''}.`);
    } catch (error) { setProblem(error.message); }
  }
  return <div className="modal-backdrop" onPointerDown={e => e.stopPropagation()} onKeyDown={e => { escCloses(e); e.stopPropagation(); }}>
    <form className="modal p6-dialog" role="dialog" aria-label={t('Insert {format}', { format: format })} onSubmit={insert}>
      <div className="modal-heading"><h2>{t('Insert {format}', { format: format })}</h2></div>
      <div className="modal-body p6-form">
        <label>{t('Drawing file')}<input type="file" autoFocus accept={svg ? '.svg' : '.dxf,.dwg'} onChange={e => readFile(e.target.files?.[0])} /></label>
        {!svg && <p role="status" style={{ gridColumn: '1 / -1', margin: 0 }}>{reading ? t('Reading the DWG file…') : t('A DXF or DWG file. A DWG is read through LibreDWG, when it is installed.')}</p>}
        <label>{format} text<textarea value={text} onChange={e => { revision.current++; setText(e.target.value); }} /></label>
        {!svg && <label>{t('Unit of the file')}<select value={unit} onChange={e => setUnit(e.target.value)}><option value="">{facts?.unit ? t('As the file says ({unit})', { unit: facts.unit }) : facts ? t('Not given: mm') : t('As the file says')}</option>{Object.keys(DXF_METRES).map(name => <option key={name} value={name}>{name}</option>)}</select></label>}
        {facts?.layers.length > 1 && <fieldset className="sk-import-layers"><legend>{t('Layers')}</legend>{facts.layers.map(layer => <label key={layer.name}>
          <input type="checkbox" checked={ticked.has(layer.name)} onChange={e => setLayerPicks({ ...layerPicks, [layer.name]: e.target.checked })} />{layer.name} ({layer.count}){layer.shown ? '' : t(', off in the file')}</label>)}</fieldset>}
        {shapes.length > 0 && <Preview shapes={shapes} />}
        {facts && !facts.problem && <p role="status" style={{ gridColumn: '1 / -1', margin: 0 }}>{shapes.length} {shapes.length === 1 ? t('shape comes') : t('shapes come')} in{left.length ? t(', {value} left out: {value2}', { value: left.reduce((sum, row) => sum + row[1], 0), value2: left.map(([word, count]) => `${count} ${word}`).join(', ') }) : ''}.{shapes.length > 400 ? ' A sketch this large is slow to edit: untick the layers you do not need.' : ''}</p>}
        <label>{t('U (mm)')}<input name="u" type="number" step="any" required defaultValue="0" /></label>
        <label>{t('V (mm)')}<input name="v" type="number" step="any" required defaultValue="0" /></label>
        <label>{t('Height (mm)')}<input name="height" type="number" step="any" min="0.000001" placeholder={t('Use file scale')} /></label>
        <label>{t('Angle (degrees)')}<input name="angle" type="number" step="any" required defaultValue="0" /></label>
        <label>{t('Alignment')}<select name="align"><option value="origin">{t('File origin')}</option><option value="centre">{t('Centre')}</option><option value="lower-left">{t('Lower left')}</option></select></label>
        <label>{t('Join tolerance (mm)')}<input name="tolerance" type="number" step="any" min="0" required defaultValue="0.0001" /></label>
        <label><input name="fixed" type="checkbox" />{t('Fix imported points')}</label>
        {(problem || facts?.problem) && <p role="alert" style={{ gridColumn: '1 / -1', margin: 0 }}>{problem || facts.problem}</p>}
        <div className="p6-buttons"><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button><button className="button primary" disabled={!text.trim()}>{t('Insert into sketch')}</button></div>
      </div>
    </form>
  </div>;
}

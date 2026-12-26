// Sizes and symbols put on the sheet by a click (audit DM-157): choose a tool, fill in what it says, click the part in a view. Each becomes a line of the
// drawing's annotations (mtstudio/studio/studio_drawing_marks.py), listed here so it can be taken off again.
import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../model.js';
import { placedLines, withoutAnnotation } from './drawingSource.js';
import { t } from '../i18n/index.js';

export const SHEET_TOOLS = [['dim', 'Size'], ['radius', 'Radius'], ['diameter', 'Diameter'], ['chamfer', 'Chamfer'], ['datum', 'Datum'], ['finish', 'Finish'], ['gdt', 'Tolerance'], ['leader', 'Note'], ['hole', 'Hole'], ['edge', 'Edge'], ['balloon', 'Balloon']];
const HINTS = { dim: ['Click the first corner or centre.', 'Click the second one.'], radius: ['Click an arc.'], diameter: ['Click a circle.'], chamfer: ['Click the edge of a chamfer.'], datum: ['Click the face, where it is seen as a line.'],
  finish: ['Click the face, where it is seen as a line.'], gdt: ['Click the face, where it is seen as a line.'], leader: ['Click where the note points.'], hole: ['Click a hole.'], edge: ['Click the edge.'], balloon: ['Click a part of the assembly.'] };
const KINDS = ['flatness', 'straightness', 'roundness', 'cylindricity', 'line profile', 'surface profile', 'parallelism', 'perpendicularity', 'angularity', 'position', 'concentricity', 'symmetry', 'runout', 'total runout'];

export default function SheetTools({ tool, onTool, spot, onSpotUsed, source, path, onSource, onMarks }) {
  const [form, setForm] = useState({ along: 'straight', letter: '', text: '', characteristic: 'flatness', value: '0.1', zone: 'width', material: 'none', datums: '' });
  const [first, setFirst] = useState(null), [said, setSaid] = useState(''), [busy, setBusy] = useState(false), ticket = useRef(0);
  const set = (key, value) => setForm(current => ({ ...current, [key]: value }));
  useEffect(() => { ticket.current += 1; setFirst(null); setSaid(''); setBusy(false); onMarks([]); setForm(current => ({ ...current, text: tool === 'finish' ? 'Ra 0.8' : tool === 'edge' ? '-0.3' : '' })); }, [tool, onMarks]);
  useEffect(() => {
    if (!spot || !tool || busy) return;
    onSpotUsed();
    const mine = ++ticket.current;
    const ask = more => api('/api/drawings/place', { method: 'POST', body: JSON.stringify({ source_path: path, source, kind: tool, ...more }) });
    setBusy(true); setSaid('');
    (async () => {
      try {
        if (tool === 'dim' && !first) {
          const found = await ask({ spots: [spot], find: true });
          if (mine === ticket.current) { setFirst(spot); onMarks(found.places); }
        } else {
          const reply = await ask({ spots: tool === 'dim' ? [first, spot] : [spot], along: form.along, letter: form.letter, text: form.text, characteristic: form.characteristic, value: Number(form.value) || 0, zone: form.zone,
            material: form.material, datums: form.datums.split(/[\s,]+/).filter(Boolean) });
          if (mine === ticket.current) { setFirst(null); onMarks([]); set('letter', ''); onSource(reply.source); }
        }
      } catch (error) { if (mine === ticket.current) setSaid(error.message); } finally { if (mine === ticket.current) setBusy(false); }
    })();
  }, [spot]);      // one click, one request: what is typed is read as it is then
  const placed = placedLines(source);
  return <div className="sheet-tools" role="toolbar" aria-label={t('Put on the sheet')}>
    <div>{SHEET_TOOLS.map(([id, label]) => <button key={id} type="button" className={tool === id ? 'active' : ''} aria-pressed={tool === id} onClick={() => onTool(tool === id ? null : id)}>{label}</button>)}</div>
    {tool && <div className="sheet-tool-form">
      {tool === 'dim' && <select aria-label={t('Direction')} value={form.along} onChange={event => set('along', event.target.value)}><option value="straight">{t('Straight')}</option><option value="across">{t('Across')}</option><option value="up">{t('Up')}</option></select>}
      {tool === 'datum' && <label>{t('Letter')} <input size="3" value={form.letter} placeholder="next" onChange={event => set('letter', event.target.value)} /></label>}
      {tool === 'finish' && <label>{t('Finish')} <input size="8" value={form.text} onChange={event => set('text', event.target.value)} /></label>}
      {tool === 'edge' && <label title={t('ISO 13715: minus for a broken edge, plus for a burr that may stay')}>{t('Edge, mm')} <input size="8" value={form.text} onChange={event => set('text', event.target.value)} /></label>}
      {tool === 'leader' && <label>{t('Note')} <input size="24" value={form.text} onChange={event => set('text', event.target.value)} /></label>}
      {tool === 'gdt' && <>
        <select aria-label={t('Kind')} value={form.characteristic} onChange={event => set('characteristic', event.target.value)}>{KINDS.map(kind => <option key={kind}>{kind}</option>)}</select>
        <label>mm <input size="5" inputMode="decimal" value={form.value} onChange={event => set('value', event.target.value.replace(',', '.'))} /></label>
        <select aria-label={t('Zone')} value={form.zone} onChange={event => set('zone', event.target.value)}><option value="width">{t('Width')}</option><option value="diameter">{t('Diameter')}</option></select>
        <select aria-label={t('Material condition')} value={form.material} onChange={event => set('material', event.target.value)}><option value="none">{t('No M or L')}</option><option>M</option><option>L</option></select>
        <label>{t('Datums')} <input size="6" placeholder="A B" value={form.datums} onChange={event => set('datums', event.target.value)} /></label></>}
      <small className={said ? 'problem' : ''} role="status">{said || (busy ? t('Looking…') : HINTS[tool][first ? 1 : 0])}</small>
    </div>}
    {placed.length > 0 && <div className="sheet-placed">{placed.map(row => <span key={row.line} title={row.line}>{row.name}<button type="button" aria-label={t('Take {name} off the sheet', { name: row.name })} onClick={() => onSource(withoutAnnotation(source, row.line))}><X size={11} /></button></span>)}</div>}
  </div>;
}

import React, { useEffect, useMemo, useState } from 'react';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { exportUrl } from './actions.js';
import { bomQuery, inertiaRows, parseCsv, propertiesText, propertyNotes, propertyRows, shownBom } from './inspectReport.js';
import { notify, showHint } from './hints.js';
import { downloadFile } from './downloadFile.js';
import { useSettings } from './useSettings.js';
import { useDisplayUnits } from './documentSettings.js';
import StabilityView from './StabilityView.jsx';
import { t } from './i18n/index.js';
async function load(url, as) {
  const response = await fetch(url, { headers: { 'X-Mesh-Quality': 'coarse' } });
  if (!response.ok) { let message = `Request failed (${response.status})`; try { message = (await response.json()).error || message; } catch { /* not JSON */ } throw new Error(message); }
  return as === 'text' ? response.text() : response.json();
}

// Inspect: properties (volume, mass, centre, size), stability and the bill of materials.
// Everything is measured from the exact shapes on the server, never from the preview mesh.
export default function InspectDialog({ path, draft = null, startTab = 'properties', onClose, onStability }) {
  const settings = useSettings(), { units, decimals, angles, mass: massUnit, dual, fractions } = useDisplayUnits(), display = useMemo(() => ({ dual, fractions }), [dual, fractions]);   // the file's units and precision, else the Preferences'; display: the second unit and inch fractions (Round 3 PF-062)
  const [tab, setTab] = useState(startTab), [report, setReport] = useState(null), [bom, setBom] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [stability, setStability] = useState(null);
  const [levels, setLevels] = useState('parts'), [groupby, setGroupby] = useState('part'), [hiddenColumns, setHiddenColumns] = useState([]);   // the column chooser (AS-023)
  useEffect(() => {
    let cancelled = false;
    setBusy(true); setError('');
    const job = tab === 'bom'
      ? load(exportUrl(path, 'bom', bomQuery({ levels, groupby })), 'text').then(text => { if (!cancelled) setBom(parseCsv(text)); })
      : tab === 'stability' ? load(exportUrl(path, 'stability')).then(data => { if (!cancelled) { setStability(data); onStability?.(data); } })
      : (draft == null ? load(exportUrl(path, 'analysis', { budget: '1' }))      // audit REV-007: unsaved edits are measured as they are on screen, like Mass properties
        : fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' }, body: JSON.stringify({ path, kind: 'properties', options: {}, source: draft }) })
          .then(async response => { const data = await response.json().catch(() => null); if (!response.ok) throw new Error(data?.error || `Request failed (${response.status})`); return data; }))
        .then(data => { if (!cancelled) setReport(data); });   // the report also looks for overlaps: as short as it can, Interference has its own panel (AnalysisPanel)
    job.catch(failure => { if (!cancelled) setError(failure.message); }).finally(() => { if (!cancelled) setBusy(false); });
    return () => { cancelled = true; };
  }, [path, tab, levels, groupby, draft]);
  const properties = useMemo(() => propertyRows(report, units, decimals, massUnit, display), [report, units, decimals, massUnit, display]);
  const inertia = useMemo(() => inertiaRows(report), [report]);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal parameters-dialog inspect-dialog" role="dialog" aria-modal="true" aria-labelledby="inspect-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="inspect-title">{t('Inspect')} <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{[['properties', 'Properties'], ['stability', 'Stability'], ['bom', 'Bill of materials']].map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body">
        {error && <p className="three-group-error" role="alert">{error}</p>}
        {busy && !error && <p className="dialog-hint" role="status">{t('Measuring…')}</p>}
        {tab === 'properties' && report && <>
          {report.measured === 'draft' && <p className="dialog-hint">{t('Measured as on screen, with your unsaved changes.')}</p>}
          <table className="parameter-table"><tbody>{properties.map(([label, value]) => <tr key={label}><td>{label}</td><td><code>{value}</code></td></tr>)}</tbody></table>
          {inertia.length > 0 && <><p className="dialog-hint">{t('Inertia matrix (kg·m², about the centre of mass, model axes)')}</p>
            <table className="parameter-table inertia-table"><tbody>{inertia.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}><code>{cell}</code></td>)}</tr>)}</tbody></table></>}
          <div className="dialog-actions-inline"><button type="button" className="button" onClick={() => navigator.clipboard?.writeText(propertiesText(properties, inertia)).then(() => showHint('copied'), () => showHint('copyFailed'))}>{t('Copy properties')}</button></div>
          {propertyNotes(report).map(note => <p key={note} className="dialog-hint">{note}</p>)}</>}
        {tab === 'stability' && stability && <StabilityView report={stability} units={units} decimals={decimals} angles={angles} mass={massUnit} display={display} />}
        {tab === 'bom' && <form className="sweep-form" onSubmit={event => event.preventDefault()}>
          <label>{t('Levels')}<select value={levels} onChange={event => setLevels(event.target.value)}><option value="parts">{t('parts only')}</option><option value="top">{t('top level only')}</option><option value="indented">indented</option></select></label>
          <label>{t('Group by')}<select value={groupby} onChange={event => setGroupby(event.target.value)}><option value="part">{t('part file (or identical parts)')}</option><option value="material">material</option><option value="none">{t('none (every body)')}</option></select></label>
        </form>}
        {tab === 'bom' && bom && <>
          <details className="bom-columns"><summary>{t('Columns')}</summary>{bom.header.filter(cell => cell !== 'item').map(cell => <label key={cell} className="check-row"><input type="checkbox" checked={!hiddenColumns.includes(cell)}
            onChange={event => setHiddenColumns(list => event.target.checked ? list.filter(name => name !== cell) : [...list, cell])} /> {cell.replace(/_/g, ' ')}</label>)}</details>
          <table className="parameter-table"><thead><tr>{shownBom(bom, hiddenColumns).header.map(cell => <th key={cell}>{cell.replace(/_/g, ' ')}</th>)}</tr></thead><tbody>
            {shownBom(bom, hiddenColumns).rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{cell}</td>)}</tr>)}</tbody></table>
          {bom.notes.map(note => <p key={note} className="dialog-hint">{note}</p>)}
          <p className="dialog-hint"><button type="button" className="link-button" onClick={() => downloadFile(exportUrl(path, 'bom', bomQuery({ levels, groupby, columns: hiddenColumns.length ? shownBom(bom, hiddenColumns).header : null })), `${path.split('/').pop().replace(/\.mt$/, '')}_bom.csv`, { notify, fail: notify })}>{t('Download as CSV')}</button> <InfoTip about={t('the CSV file')}>{t('Sizes and volumes in the file are in metres.')}</InfoTip></p></>}
      </div>
    </div>
  </div>;
}

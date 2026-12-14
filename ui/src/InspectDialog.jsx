import React, { useEffect, useMemo, useState } from 'react';
import { X } from 'lucide-react';
import { exportUrl, runAction } from './actions.js';
import { bomQuery, inertiaRows, interferenceQuery, interferenceRows, parseCsv, propertiesText, propertyNotes, propertyRows, shownBom, toggledPair } from './inspectReport.js';
import { analysisUrl } from './analysisPanelModel.js';
import { notify, showHint } from './hints.js';
import { downloadFile } from './downloadFile.js';
import { useSettings } from './useSettings.js';
import { useDisplayUnits } from './documentSettings.js';
import { LENGTH_UNITS } from './mtLexicon.js';
import StabilityView from './StabilityView.jsx';
async function load(url, as) {
  const response = await fetch(url, { headers: { 'X-Mesh-Quality': 'coarse' } });
  if (!response.ok) { let message = `Request failed (${response.status})`; try { message = (await response.json()).error || message; } catch { /* not JSON */ } throw new Error(message); }
  return as === 'text' ? response.text() : response.json();
}

// Inspect: properties (volume, mass, centre, size), interference between parts, and the bill of materials.
// Everything is measured from the exact shapes on the server, never from the preview mesh.
export default function InspectDialog({ path, startTab = 'properties', onClose }) {
  const settings = useSettings(), { units, decimals, angles, mass: massUnit, dual, fractions } = useDisplayUnits(), display = useMemo(() => ({ dual, fractions }), [dual, fractions]);   // the file's units and precision, else the Preferences'; display: the second unit and inch fractions (Round 3 PF-062)
  const [tab, setTab] = useState(startTab), [report, setReport] = useState(null), [bom, setBom] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [clearance, setClearance] = useState('0'), [sameGroup, setSameGroup] = useState(false), [stability, setStability] = useState(null);
  const [only, setOnly] = useState([]), [exclude, setExclude] = useState([]), [budget, setBudget] = useState('30'), [bodies, setBodies] = useState([]);
  const [levels, setLevels] = useState('parts'), [groupby, setGroupby] = useState('part'), [hiddenColumns, setHiddenColumns] = useState([]);   // the column chooser (AS-023)
  useEffect(() => { fetch(analysisUrl(path, 'bodies', {})).then(response => (response.ok ? response.json() : null)).then(data => setBodies(data?.bodies || []), () => {}); }, [path]);
  useEffect(() => {
    let cancelled = false;
    setBusy(true); setError('');
    const job = tab === 'bom'
      ? load(exportUrl(path, 'bom', bomQuery({ levels, groupby })), 'text').then(text => { if (!cancelled) setBom(parseCsv(text)); })
      : tab === 'stability' ? load(exportUrl(path, 'stability')).then(data => { if (!cancelled) setStability(data); })
      : load(exportUrl(path, 'analysis', interferenceQuery({ clearance, unitScale: LENGTH_UNITS[units] ?? 0.001, sameGroup, only, exclude, budget }))).then(data => { if (!cancelled) setReport(data); });
    job.catch(failure => { if (!cancelled) setError(failure.message); }).finally(() => { if (!cancelled) setBusy(false); });
    return () => { cancelled = true; };
  }, [path, tab, clearance, units, sameGroup, only, exclude, budget, levels, groupby]);
  const properties = useMemo(() => propertyRows(report, units, decimals, massUnit, display), [report, units, decimals, massUnit, display]);
  const inertia = useMemo(() => inertiaRows(report), [report]);
  const interference = useMemo(() => interferenceRows(report, units, decimals, display), [report, units, decimals, display]);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal parameters-dialog inspect-dialog" role="dialog" aria-modal="true" aria-labelledby="inspect-title" onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="inspect-title">Inspect <small>{path.split('/').pop().replace(/\.mt$/, '')}</small></h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close" onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{[['properties', 'Properties'], ['stability', 'Stability'], ['interference', 'Interference'], ['bom', 'Bill of materials']].map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body">
        {error && <p className="three-group-error" role="alert">{error}</p>}
        {busy && !error && <p className="dialog-hint" role="status">Measuring…</p>}
        {tab === 'properties' && report && <>
          <table className="parameter-table"><tbody>{properties.map(([label, value]) => <tr key={label}><td>{label}</td><td><code>{value}</code></td></tr>)}</tbody></table>
          {inertia.length > 0 && <><p className="dialog-hint">Inertia matrix (kg·m², about the centre of mass, model axes)</p>
            <table className="parameter-table inertia-table"><tbody>{inertia.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}><code>{cell}</code></td>)}</tr>)}</tbody></table></>}
          <div className="dialog-actions-inline"><button type="button" className="button" onClick={() => navigator.clipboard?.writeText(propertiesText(properties, inertia)).then(() => showHint('copied'), () => showHint('copyFailed'))}>Copy properties</button></div>
          {propertyNotes(report).map(note => <p key={note} className="dialog-hint">{note}</p>)}</>}
        {tab === 'stability' && stability && <StabilityView report={stability} units={units} decimals={decimals} angles={angles} mass={massUnit} display={display} />}
        {tab === 'interference' && <>
          <p className="dialog-hint interference-pose">Checks the pose the model is in now. <button type="button" className="link-button" title="Rebuild the model with every joint across its range and list what runs into what (Simulation > Motion > Clashes)"
            onClick={() => { onClose(); runAction('motion:clashes'); }}>Check across the range of every joint</button></p>{/* one Interference: now, or across the range (AS-021) */}
          <form className="sweep-form" onSubmit={event => event.preventDefault()}>
            <label>Clearance ({units})<input aria-label={`Clearance in ${units}`} type="number" min="0" step="any" value={clearance} onChange={event => setClearance(event.target.value)} /></label>
            <label className="pref-toggle"><input type="checkbox" checked={sameGroup} onChange={event => setSameGroup(event.target.checked)} />Also check parts of the same group</label>
            <label>Time budget (s)<input aria-label="Time budget in seconds" type="number" min="1" step="1" value={budget} onChange={event => setBudget(event.target.value)} /></label>
            {bodies.length > 1 && <label>Parts to check<select multiple aria-label="Parts to check (none chosen: all)" value={only} onChange={event => setOnly([...event.target.selectedOptions].map(option => option.value))}>
              {bodies.map(body => <option key={body.id} value={body.id}>{body.label}</option>)}</select></label>}
          </form>
          {exclude.length > 0 && <p className="dialog-hint">Skipped pairs: {exclude.map(pair => pair.join(' / ')).join('; ')} <button type="button" className="link-button" onClick={() => setExclude([])}>Check them all again</button></p>}
          {report && <><p role="status" className={interference.rows.length ? 'three-group-error' : 'dialog-hint'}>{interference.summary}</p>
            {interference.rows.length > 0 && <table className="parameter-table"><thead><tr><th>Part</th><th>Part</th><th>Problem</th><th>Amount</th></tr></thead><tbody>
              {interference.rows.map((row, index) => <tr key={index} className="sweep-fail"><td>{row.a}</td><td>{row.b}</td><td>{row.kind}</td><td><code>{row.amount}</code></td>
                <td><button type="button" className="link-button" title="Leave this pair out (a press fit, a thread on purpose)" onClick={() => setExclude(list => toggledPair(list, row.a, row.b))}>Skip pair</button></td></tr>)}</tbody></table>}</>}</>}
        {tab === 'bom' && <form className="sweep-form" onSubmit={event => event.preventDefault()}>
          <label>Levels<select value={levels} onChange={event => setLevels(event.target.value)}><option value="parts">parts only</option><option value="top">top level only</option><option value="indented">indented</option></select></label>
          <label>Group by<select value={groupby} onChange={event => setGroupby(event.target.value)}><option value="part">part file (or identical parts)</option><option value="material">material</option><option value="none">none (every body)</option></select></label>
        </form>}
        {tab === 'bom' && bom && <>
          <details className="bom-columns"><summary>Columns</summary>{bom.header.filter(cell => cell !== 'item').map(cell => <label key={cell} className="check-row"><input type="checkbox" checked={!hiddenColumns.includes(cell)}
            onChange={event => setHiddenColumns(list => event.target.checked ? list.filter(name => name !== cell) : [...list, cell])} /> {cell.replace(/_/g, ' ')}</label>)}</details>
          <table className="parameter-table"><thead><tr>{shownBom(bom, hiddenColumns).header.map(cell => <th key={cell}>{cell.replace(/_/g, ' ')}</th>)}</tr></thead><tbody>
            {shownBom(bom, hiddenColumns).rows.map((row, index) => <tr key={index}>{row.map((cell, column) => <td key={column}>{cell}</td>)}</tr>)}</tbody></table>
          {bom.notes.map(note => <p key={note} className="dialog-hint">{note}</p>)}
          <p className="dialog-hint">Sizes and volumes in the file are in metres. <button type="button" className="link-button" onClick={() => downloadFile(exportUrl(path, 'bom', bomQuery({ levels, groupby, columns: hiddenColumns.length ? shownBom(bom, hiddenColumns).header : null })), `${path.split('/').pop().replace(/\.mt$/, '')}_bom.csv`, { notify, fail: notify })}>Download as CSV</button></p></>}
      </div>
    </div>
  </div>;
}

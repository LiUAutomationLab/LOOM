import React, { useEffect, useMemo, useRef, useState } from 'react';
import { X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { t } from './i18n/index.js';

// Materials workspace: browse the built-in and imported materials, show the sustainable ones, and import a table exported
// from Granta EduPack. The imported rows stay on this machine and only add materials; the built-in defaults never change.
const FAMILIES = ['all', 'metal', 'polymer', 'elastomer', 'composite', 'ceramic', 'natural', 'hybrid'];
const COLUMNS = [['density', 'Density kg/m³', 0], ['youngs_gpa', 'E GPa', 1], ['yield_mpa', 'Yield MPa', 0], ['ultimate_mpa', 'UTS MPa', 0],
  ['max_temp_c', 'Max °C ~', 0], ['cost_usd_kg', '$/kg ~', 2], ['embodied_energy_mj_kg', 'MJ/kg', 0], ['co2_kg_kg', 'CO₂ kg/kg', 2], ['recycled_pct', 'Recycled %', 0]];
const show = (value, digits) => value === null || value === undefined ? '' : Number(value).toLocaleString(undefined, { maximumSignificantDigits: digits === 0 ? 4 : 3 });
const cell = { padding: '4px 8px', textAlign: 'right', whiteSpace: 'nowrap', borderBottom: '1px solid rgba(128,128,128,.2)' };

export default function MaterialsDialog({ command, onClose }) {
  const [rows, setRows] = useState([]), [error, setError] = useState(''), [message, setMessage] = useState('');
  const [query, setQuery] = useState(''), [family, setFamily] = useState('all'), [eco, setEco] = useState(command === 'sustainable');
  const [sort, setSort] = useState('name'), [confirmClear, setConfirmClear] = useState(command === 'clear');
  const [prices, setPrices] = useState({}), [staleDays, setStaleDays] = useState(30), [proposal, setProposal] = useState(null), [priceBusy, setPriceBusy] = useState(false), [mine, setMine] = useState(null);
  const fileInput = useRef(null);
  const load = () => fetch('/api/materials').then(r => r.json()).then(data => setRows(data.materials || [])).catch(failure => setError(failure.message));
  const loadPrices = () => fetch('/api/materials/prices').then(r => r.json()).then(data => { setPrices(data.prices || {}); setStaleDays(data.stale_days || 30); }).catch(() => { /* prices are optional */ });
  useEffect(() => { load(); loadPrices(); if (command === 'import') fileInput.current?.click(); }, []);
  const imported = rows.filter(row => row.source).length;
  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const list = rows.filter(row => (family === 'all' || row.category === family) && (!eco || row.eco) && (!needle || `${row.name} ${row.notes || ''} ${row.eco || ''}`.toLowerCase().includes(needle)));
    return sort === 'name' ? list : [...list].sort((a, b) => (a[sort] ?? Infinity) - (b[sort] ?? Infinity));
  }, [rows, query, family, eco, sort]);
  const post = async (url, body) => {
    const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
    return data;
  };
  const onFile = async event => {
    const picked = [...(event.target.files || [])];
    event.target.value = '';
    if (!picked.length) return;
    const file = { name: picked.length === 1 ? picked[0].name : `${picked.length} files` };
    setError(''); setMessage('Importing…');
    try {
      const result = await post('/api/materials/import', { files: await Promise.all(picked.map(async item => ({ name: item.name, text: await item.text() }))) });
      setMessage(`Imported ${result.added} materials from ${file.name} (${result.total} imported in all)${result.skipped_count ? `; ${result.skipped_count} had no usable density and were skipped` : ''}. Columns used: ${result.fields.join(', ')}.${result.errors?.length ? ` Could not read: ${result.errors.slice(0, 3).join('; ')}.` : ''}${result.unmapped.length ? ` Not used: ${result.unmapped.slice(0, 8).join(', ')}${result.unmapped.length > 8 ? '…' : ''}.` : ''}`);
      load();
    } catch (failure) { setMessage(''); setError(failure.message); }
  };
  const clear = async () => {
    setConfirmClear(false); setError('');
    try { const result = await post('/api/materials/clear', {}); setMessage(`Removed ${result.removed} imported materials. The built-in materials are untouched.`); load(); }
    catch (failure) { setError(failure.message); }
  };
  // Prices: Refresh only PROPOSES (old and new, with the source); nothing is stored until Approve. A price you type always wins.
  const refreshPrices = async () => {
    setError(''); setMessage(''); setPriceBusy(true);
    try { setProposal(await post('/api/materials/prices/refresh', {})); }
    catch (failure) { setError(failure.message); }
    finally { setPriceBusy(false); }
  };
  const approvePrices = async () => {
    setPriceBusy(true);
    try { const result = await post('/api/materials/prices/apply', { items: proposal.items }); setMessage(`Stored ${result.written.length} price estimates${result.skipped ? `; ${result.skipped} skipped` : ''}.`); setProposal(null); loadPrices(); }
    catch (failure) { setError(failure.message); }
    finally { setPriceBusy(false); }
  };
  const saveMine = async clearIt => {
    setError('');
    // Number('') is 0: an emptied box would save a price of 0 SEK/kg, so refuse it (Clear removes a price)
    const typed = String(mine.value ?? '').trim();
    if (!clearIt && (!typed || !Number.isFinite(Number(typed)))) { setError('Type a price, or use Clear.'); return; }
    try { await post('/api/materials/prices/mine', { name: mine.name, price_sek_kg: clearIt ? null : Number(typed) }); setMine(null); loadPrices(); }
    catch (failure) { setError(failure.message); }
  };
  const priceCell = row => {
    const entry = prices[row.name];
    if (mine?.name === row.name) return <td style={cell}><input type="number" min="0" step="any" aria-label={t('Your price for {name} in SEK per kg', { name: row.name })} autoFocus style={{ width: 70 }} value={mine.value} onChange={event => setMine({ ...mine, value: event.target.value })}
      onKeyDown={event => { if (event.key === 'Enter') saveMine(false); if (event.key === 'Escape') { event.stopPropagation(); setMine(null); } }} />{' '}
      <button type="button" className="link-button" onClick={() => saveMine(false)}>{t('Save')}</button>{entry?.kind === 'my-price' && <>{' '}<button type="button" className="link-button" onClick={() => saveMine(true)}>{t('Clear')}</button></>}</td>;
    return <td style={cell} title={entry ? `${entry.source} · ${entry.date}${entry.source_url ? ` · ${entry.source_url}` : ''}` : t('No SEK price yet. Refresh prices, or enter your own.')}>
      {entry && <>{show(entry.price_sek_kg, 2)}{entry.kind === 'my-price' && <small> yours</small>}{entry.stale && <small style={{ color: '#d98a2b' }}> stale{entry.age_days != null ? ` ${entry.age_days} d` : ''}</small>}{' '}</>}
      <button type="button" className="link-button" title={t('Enter your own SEK per kg for {name}', { name: row.name })} aria-label={t('Set your price for {name}', { name: row.name })} onClick={() => setMine({ name: row.name, value: entry?.price_sek_kg ?? '' })}>✎</button></td>;
  };
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal parameters-dialog" role="dialog" aria-modal="true" aria-labelledby="materials-title" style={{ width: 'min(1100px, 96vw)' }} onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2 id="materials-title">{t('Materials')} <small>{t('{length} in the library, {imported} imported', { length: rows.length, imported: imported })}</small></h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="modal-body">
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 8, alignItems: 'center' }}>
          <input type="search" placeholder={t('Search materials')} aria-label={t('Search materials')} value={query} onChange={event => setQuery(event.target.value)} />
          <select aria-label={t('Family')} value={family} onChange={event => setFamily(event.target.value)}>{FAMILIES.map(f => <option key={f} value={f}>{f === 'all' ? t('All families') : f}</option>)}</select>
          <label><input type="checkbox" checked={eco} onChange={event => setEco(event.target.checked)} /> {t('Sustainable only')}</label>
          <span style={{ flex: 1 }} />
          <button type="button" className="button" disabled={priceBusy} title={t('Fetch indicative SEK prices from open Swedish data (Riksbank exchange rate, SCB producer price index). Shows a proposal first; nothing is stored until you approve.')} onClick={refreshPrices}>{priceBusy ? t('Fetching…') : t('Refresh prices')}</button>
          <button type="button" className="button" onClick={() => fileInput.current?.click()}>{t('Import EduPack files…')}</button>
          <button type="button" className="button" disabled={!imported} onClick={() => setConfirmClear(true)}>{t('Remove imports')}</button>
          <input ref={fileInput} type="file" accept=".csv,.txt,.tsv,.xml,.matml,text/csv,text/plain,text/xml,application/xml" multiple hidden onChange={onFile} />
        </div>
        {confirmClear && <p className="dialog-hint" role="alert">{t('Remove all')} {imported} {t('imported materials from this machine? The built-in materials are not affected.')}{' '}
          <button type="button" className="button primary" onClick={clear}>{t('Remove')}</button>{' '}<button type="button" className="button" onClick={() => setConfirmClear(false)}>{t('Cancel')}</button></p>}
        {proposal && <div role="region" aria-label={t('Price proposal')} style={{ border: '1px solid rgba(128,128,128,.4)', borderRadius: 6, padding: 8, marginBottom: 8 }}>
          <b>{t('Price proposal')}</b> <small>{t('Estimates, not quotes. Nothing is stored until you approve.')} <InfoTip about={t('the estimates')}>{t('Worked out from the library\'s rough cost.')}{proposal.fx ? ` SEK per USD ${proposal.fx} (Riksbank, ${proposal.fx_date}); price index base month ${String(proposal.base_month).replace('M', '-')}.` : ''}</InfoTip></small>
          {proposal.errors.map(text => <p key={text} className="three-group-error" role="alert">{text}</p>)}
          {proposal.items.length > 0 && <table style={{ borderCollapse: 'collapse', fontSize: 12, margin: '6px 0' }}><thead><tr><th style={{ ...cell, textAlign: 'left' }}>{t('Material')}</th><th style={cell}>Now SEK/kg</th><th style={cell}>{t('Proposed')}</th></tr></thead>
            <tbody>{proposal.items.map(item => <tr key={item.material} title={`${item.source} · ${item.date}`}><td style={{ ...cell, textAlign: 'left' }}>{item.material}</td><td style={cell}>{item.old == null ? '-' : show(item.old, 2)}</td><td style={cell}><b>{show(item.new, 2)}</b></td></tr>)}</tbody></table>}
          {proposal.kept?.length > 0 && <p className="dialog-hint">{t('Kept your own price for:')} {proposal.kept.join(', ')}.</p>}
          <p className="dialog-hint">{t('No live estimate for')} {proposal.unsupported.join(', ')}. <InfoTip about={t('missing estimates')}>{t('Statistics Sweden publishes no usable copper series, and some materials have no price index here. Enter your own price with the pencil.')}</InfoTip></p>
          <button type="button" className="button primary" disabled={!proposal.items.length || priceBusy} onClick={approvePrices}>{t('Approve')} {proposal.items.length || ''}</button>{' '}
          <button type="button" className="button" onClick={() => setProposal(null)}>{t('Cancel')}</button>
        </div>}
        {error && <p className="three-group-error" role="alert">{error}</p>}
        {message && <p className="dialog-hint" role="status">{message}</p>}
        <p className="dialog-hint">{t('Import from EduPack: CSV, text or MatML.')} <InfoTip about={t('the import')}>{t('In EduPack, export a table of materials, one datasheet per material (CSV or text), or MatML (XML, Level 3 databases); pick several files at once. Include Density, Young\'s modulus, Yield and Tensile strength, Max service temperature, Price, Embodied energy and CO₂. It stays on this machine and never replaces a built-in material. Values are typical, for preliminary design; columns marked ~ (max temperature, cost) are rough. Hover a row for its note and reference.')}</InfoTip></p>
        <div style={{ overflow: 'auto', maxHeight: '55vh' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
            <thead><tr>
              <th style={{ ...cell, textAlign: 'left', position: 'sticky', top: 0, background: 'var(--surface, #fff)' }}><button type="button" className="link-button" onClick={() => setSort('name')}>{t('Material')}</button></th>
              {COLUMNS.map(([key, label]) => <th key={key} style={{ ...cell, position: 'sticky', top: 0, background: 'var(--surface, #fff)' }}><button type="button" className="link-button" title={t('Sort ascending')} onClick={() => setSort(key)}>{label}</button></th>)}
              <th style={{ ...cell, position: 'sticky', top: 0, background: 'var(--surface, #fff)' }} title={t('Indicative SEK per kg: a live estimate from open Swedish data, or your own price. Older than {staleDays} days is marked stale.', { staleDays: staleDays })}>SEK/kg ~</th>
            </tr></thead>
            <tbody>{shown.map(row => <tr key={row.name} title={[row.notes, row.reference].filter(Boolean).join(' · ')}>
              <td style={{ ...cell, textAlign: 'left' }}><span aria-hidden="true" style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 5, background: row.color, marginRight: 6 }} />{row.name}
                {row.eco && <small> · {row.eco}</small>}{row.source && <small> · {row.source}</small>}</td>
              {COLUMNS.map(([key, , digits]) => <td key={key} style={cell}>{show(row[key], digits)}</td>)}
              {priceCell(row)}
            </tr>)}</tbody>
          </table>
          {!shown.length && <p className="dialog-hint">{t('No materials match.')}</p>}
        </div>
      </div>
    </div>
  </div>;
}

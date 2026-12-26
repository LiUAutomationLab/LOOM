// The rows of the Parameters window and reading them from a file (dimensioning audit 2026-12-13, DM-070 to DM-072, DM-081, DM-095, DM-100).
import React, { useRef, useState } from 'react';
import { FileUp, Star, Trash2 } from 'lucide-react';
import { formatValue } from './analysisPanelModel.js';
import { toleranceWithUnit } from './toleranceText.js';
import { canTolerate, changeWord, limitsOf, tableSummary, typedValue, valueBeside } from './parameterRows.js';
import { t } from './i18n/index.js';

// A box that sends its text when it is left or Enter is pressed, and shows the file's text again when that is refused.
function Cell({ value, label, onCommit, disabled, placeholder, title, className }) {
  const [draft, setDraft] = useState(null);
  const send = async text => { if (text.trim() !== String(value ?? '').trim()) await onCommit(text.trim()); setDraft(null); };
  return <input aria-label={label} title={title} className={className} value={draft ?? value ?? ''} placeholder={placeholder} disabled={disabled} spellCheck={false}
    onChange={event => setDraft(event.target.value)} onBlur={event => draft !== null && send(event.target.value)}
    onKeyDown={event => { if (event.key === 'Enter') event.currentTarget.blur(); else if (event.key === 'Escape' && draft !== null) { event.stopPropagation(); setDraft(null); } }} />;
}

export function ParameterTable({ rows, favourites, onStar, display, busy, tools, guarded }) {
  const run = (command, params) => guarded(() => tools.run(command, params));
  return <div className="pw-scroll"><table className="parameter-table pw-params"><thead><tr><th><span className="pw-sr">{t('Star')}</span></th><th>{t('Name')}</th><th>{t('Value')}</th><th>{t('Tolerance')}</th><th>{t('Note')}</th><th>{t('Type')}</th><th>{t('Used by')}</th><th><span className="pw-sr">{t('Delete')}</span></th></tr></thead><tbody>
    {rows.map(row => { const beside = valueBeside(row, display), limits = limitsOf(row, display); return <tr key={row.name}>
      <td><button type="button" className={`icon-button pw-star${favourites.includes(row.name) ? ' active' : ''}`} aria-pressed={favourites.includes(row.name)}
        title={favourites.includes(row.name) ? t('Unstar {name}', { name: row.name }) : t('Star {name}: starred ones are listed first', { name: row.name })} aria-label={t('Favourite {name}', { name: row.name })}
        onClick={() => onStar(row.name)}><Star size={13} fill={favourites.includes(row.name) ? 'currentColor' : 'none'} /></button></td>
      <td><Cell className="pw-code pw-name" label={t('Name of {name}', { name: row.name })} title={t('Type a new name: every place that uses it follows')} value={row.name} disabled={busy} onCommit={text => guarded(async () => { await tools.run('parameter.rename', { name: row.name, new_name: text }); if (favourites.includes(row.name)) { onStar(row.name); onStar(text); } })} /></td>
      <td><Cell label={t('{name} expression', { name: row.name })} value={row.default ?? ''} placeholder={row.default ? '' : t('no default value')} disabled={busy || !row.default} onCommit={text => (text ? run('parameter.edit', { name: row.name, default: typedValue(text, row.type, row.unit || display.units) }) : undefined)} />
        {beside && <small className="pw-worth">{beside}</small>}</td>
      <td>{canTolerate(row) && <><Cell className="pw-tolerance" label={t('Tolerance of {name}', { name: row.name })} title="H7, g6, +/-0.1, +0.2 -0.1, 59.9..60.1, min, max or basic" placeholder="none" value={row.tolerance ?? ''} disabled={busy} onCommit={text => run('parameter.tolerance', { name: row.name, tolerance: row.type === 'Length' ? toleranceWithUnit(text, display?.units) : text })} />
        {limits && <small className={row.tolerance_problem ? 'pw-worth bad' : 'pw-worth'}>{limits}</small>}</>}</td>
      <td><Cell label={t('Note on {name}', { name: row.name })} value={row.note ?? ''} placeholder="note" disabled={busy} onCommit={text => run('parameter.note', { name: row.name, note: text })} /></td>
      <td className="pw-type">{row.type}</td>
      <td className="used-by" title={row.users.join(', ')}>{row.users.length ? <>{row.users.slice(0, 2).map(name => <span key={name} className="pw-tag">{name}</span>)}{row.users.length > 2 && <span className="pw-tag">+{row.users.length - 2}</span>}</> : <span className="pw-pill warn">{t('not used')}</span>}</td>
      <td><button type="button" className="icon-button" title={row.users.length ? t('{name} is used by {value}, so it cannot be deleted', { name: row.name, value: row.users.join(', ') }) : t('Delete {name}', { name: row.name })} aria-label={t('Delete {name}', { name: row.name })} disabled={busy || row.users.length > 0}
        onClick={() => run('parameter.delete', { name: row.name })}><Trash2 size={13} /></button></td></tr>; })}
  </tbody></table></div>;
}

// Read a CSV or JSON file: what would change is shown first, and Read does it in one step.
export function ReadTable({ tools, busy, guarded }) {
  const file = useRef(null), [found, setFound] = useState(null);
  const choose = async event => {
    const picked = event.target.files?.[0]; event.target.value = '';
    if (!picked) return;
    const text = await picked.text();
    guarded(async () => { const result = await tools.run('parameter.table_changes', { text }); setFound({ name: picked.name, text, rows: result.rows }); });
  };
  const use = found ? found.rows.filter(row => row.change === 'new' || row.change === 'changed') : [], refused = found ? found.rows.some(row => row.change === 'refused') : false;
  return <>
    <button type="button" className="button" title={t('Read values from a CSV or JSON file. You see what changes first.')} disabled={busy} onClick={() => file.current?.click()}><FileUp size={14} />{t('Read')}</button>
    <input ref={file} type="file" accept=".csv,.json,.txt" hidden aria-label={t('Parameter table to read')} onChange={choose} />
    {found && <section className="pw-card pw-read" role="group" aria-label={t('What {name} changes', { name: found.name })}>
      <h4 className="pw-card-title">{found.name} <small>{tableSummary(found.rows)}</small></h4>
      <div className="pw-scroll"><table className="parameter-table"><thead><tr><th>{t('Name')}</th><th>{t('Now')}</th><th>{t('In the file')}</th><th /></tr></thead><tbody>
        {found.rows.filter(row => row.change !== 'same').map((row, at) => <tr key={`${row.name}${at}`}><td><code>{row.name}</code></td><td>{row.before ?? ''}</td><td>{row.after}{row.tolerance ? ` ${row.tolerance}` : ''}</td><td>{row.why || changeWord(row.change)}</td></tr>)}
      </tbody></table></div>
      <div className="pw-bar"><span className="pw-space" /><button type="button" className="button" disabled={busy} onClick={() => setFound(null)}>{t('Cancel')}</button>
        <button type="button" className="button primary" disabled={busy || !use.length} onClick={() => guarded(async () => { await tools.run('parameter.read_table', { text: found.text, skip_refused: refused }); setFound(null); })}>{refused ? t('Read the others') : t('Read')}</button></div>
    </section>}
  </>;
}

// How a hole and a shaft go together (DM-098): the least and the most play from their classes.
export function FitCheck({ tools, display }) {
  const [form, setForm] = useState({ size: '20 mm', hole: 'H7', shaft: 'g6' }), [said, setSaid] = useState(null), ticket = useRef(0);
  const ask = async event => { event.preventDefault(); const mine = ++ticket.current; setSaid({ kind: '', text: 'Checking…' }); const answer = value => { if (mine === ticket.current) setSaid(value); }; try { const found = await tools.run('fit.check', form); answer({ kind: found.kind, text: `${shown(found.least_m)} to ${shown(found.greatest_m)} play: ${found.words}` }); } catch (error) { answer({ kind: 'bad', text: error.message }); } };
  const shown = value => formatValue(value, 'm', display?.units || 'mm', display?.units === 'mm' || !display?.units ? 3 : 4);
  const field = (key, label) => <label>{label} <input size={key === 'size' ? 7 : 4} value={form[key]} onChange={event => { ticket.current += 1; setSaid(null); setForm({ ...form, [key]: event.target.value }); }} /></label>;      // an answer is for what was typed, never beside something else
  return <details className="pw-fit"><summary>{t('Check a fit')}</summary><form onSubmit={ask}>{field('size', 'Size')} {field('hole', 'Hole')} {field('shaft', 'Shaft')} <button type="submit" className="button">{t('Check')}</button>
    {said && <small role="status" className={said.kind === 'bad' ? 'bad' : ''}>{said.text}</small>}</form></details>;
}

// The part at its limits: shown, never kept, since the tolerance stands beside the size it was made for.
export function BuildAt({ busy, onPick }) {
  return <label className="pw-buildat">{t('Show at')} <select aria-label={t('Show the part at')} value="" disabled={busy} onChange={event => event.target.value && onPick(event.target.value)}>
    <option value="">{t('its own size')}</option><option value="smallest">{t('the smallest size')}</option><option value="middle">{t('the middle size')}</option><option value="largest">{t('the largest size')}</option></select></label>;
}

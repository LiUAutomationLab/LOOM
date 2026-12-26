// Cables > Harness: its wires, segments and connectors as tables with pick lists, and the button that reads them from a file (TR-126, TR-127).
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { FileUp, Plus, Table2, Trash2 } from 'lucide-react';
import { api } from './model.js';
import { Frame } from './p6/P6Dialogs.jsx';
import { COLOURS, connectorsOf, connectorsText, isPlainList, nodeChoices, nodesRead, problemsOf, segmentRows, segmentsText, wiresOf, wiresText, withRead } from './harnessTable.js';
import { t } from './i18n/index.js';

const asData = file => new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = () => reject(new Error('The file could not be read')); reader.readAsDataURL(file); });

function Choice({ value, options, label, onChange }) {   // a pick list that keeps a value the list does not have
  return <select aria-label={label} value={value} onChange={event => onChange(event.target.value)}><option value="">-</option>
    {value && !options.some(([key]) => key === value) && <option value={value}>{t('{value} (not known)', { value: value })}</option>}
    {options.map(([key, words]) => <option key={key} value={key}>{words}</option>)}</select>;
}

function Dialog({ values, nodes, onApply, onClose }) {
  const [tables, setTables] = useState(() => ({ wires: wiresOf(values.wires), segments: segmentRows(values.segments), connectors: connectorsOf(values.connectors) }));
  const [types, setTypes] = useState([]), [notes, setNotes] = useState([]), [problem, setProblem] = useState(''), [points, setPoints] = useState({});
  const file = useRef(null);
  useEffect(() => { api('/api/p6/harness/types').then(result => setTypes(result.types || []), failure => setProblem(failure.message)); }, []);
  const all = useMemo(() => [...nodes, ...nodeChoices(points, [], () => null).filter(node => !nodes.some(have => have.name === node.name))], [nodes, points]);
  const names = all.map(node => [node.name, node.name]);
  const change = (table, at, field, value) => setTables(previous => ({ ...previous, [table]: previous[table].map((row, index) => (index === at ? { ...row, [field]: value } : row)) }));
  const add = (table, row) => setTables(previous => ({ ...previous, [table]: [...previous[table], row] }));
  const drop = (table, at) => setTables(previous => ({ ...previous, [table]: previous[table].filter((_, index) => index !== at) }));
  const remove = (table, at, words) => <td><button type="button" className="icon-button" aria-label={t('Remove {words}', { words: words })} title={t('Remove')} onClick={() => drop(table, at)}><Trash2 size={13} /></button></td>;
  const readFile = async event => {
    const chosen = event.target.files?.[0];
    event.target.value = '';
    if (!chosen) return;
    setProblem(''); setNotes([]);
    try {
      const read = await api('/api/p6/harness/read', { method: 'POST', body: JSON.stringify({ name: chosen.name, data: await asData(chosen) }) });
      setTables(previous => withRead(previous, read)); setPoints(nodesRead(values, read, nodes));
      setNotes([`${read.wires.length} wires read from ${chosen.name}.`, ...read.notes.map(note => `${note}.`)]);
    } catch (failure) { setProblem(failure.message); }
  };
  const faults = problemsOf(tables, all, types.map(row => row.name));
  const apply = () => { onApply({ ...points, wires: wiresText(tables.wires), segments: segmentsText(tables.segments), connectors: connectorsText(tables.connectors) }); onClose(); };
  const text = (table, at, field, label, list) => <input aria-label={label} value={tables[table][at][field]} list={list} spellCheck={false} onChange={event => change(table, at, field, event.target.value)} />;
  return createPortal(<Frame title={t('Harness table')} onClose={onClose} wide>
    <div className="harness-table-file"><button type="button" className="button" onClick={() => file.current?.click()}><FileUp size={14} />{t('Read a file')}</button>
      <small>{t('A from-to table (CSV, Excel) or a KBL file')}</small>
      <input ref={file} type="file" hidden accept=".csv,.txt,.tsv,.xlsx,.xls,.kbl,.xml" aria-label={t('Wire file')} onChange={readFile} /></div>
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {notes.length > 0 && <ul className="harness-table-notes" role="status">{notes.map(note => <li key={note}>{note}</li>)}</ul>}
    <div className="harness-table-scroll">
      <h3>{t('Wires')}</h3>
      <table className="parameter-table p6-table"><thead><tr><th>{t('Name')}</th><th>{t('From')}</th><th>{t('Pin')}</th><th>{t('To')}</th><th>{t('Pin')}</th><th>{t('Type')}</th><th>{t('Colour')}</th><th>{t('Signal')}</th><th /></tr></thead><tbody>
        {tables.wires.map((row, at) => <tr key={at}><td>{text('wires', at, 'label', `Wire ${at + 1} name`)}</td>
          {[['from', 'fromPin'], ['to', 'toPin']].map(([end, pin]) => { const pins = all.find(node => node.name === row[end])?.pins; return <React.Fragment key={end}>
            <td><Choice label={`Wire ${at + 1} ${end}`} value={row[end]} options={names} onChange={value => change('wires', at, end, value)} /></td>
            <td className="harness-pin">{pins ? <Choice label={`Wire ${at + 1} ${end} pin`} value={row[pin]} options={pins.map(name => [name, name])} onChange={value => change('wires', at, pin, value)} />
              : text('wires', at, pin, `Wire ${at + 1} ${end} pin`)}</td></React.Fragment>; })}
          <td className="harness-type"><Choice label={`Wire ${at + 1} type`} value={row.type} options={types.map(type => [type.name, type.name])} onChange={value => change('wires', at, 'type', value)} /></td>
          <td><Choice label={`Wire ${at + 1} colour`} value={row.colour} options={Object.entries(COLOURS)} onChange={value => change('wires', at, 'colour', value)} /></td>
          <td>{text('wires', at, 'signal', `Wire ${at + 1} signal`)}</td>{remove('wires', at, `wire ${row.label || at + 1}`)}</tr>)}
      </tbody></table>
      <button type="button" className="button" onClick={() => add('wires', { label: `W${tables.wires.length + 1}`, from: '', to: '', type: tables.wires.at(-1)?.type || '', colour: '', fromPin: '', toPin: '', signal: '' })}><Plus size={13} />{t('Add a wire')}</button>
      <h3>{t('Segments')}</h3>
      <table className="parameter-table p6-table harness-table-narrow"><thead><tr><th>{t('From')}</th><th>{t('To')}</th><th /></tr></thead><tbody>
        {tables.segments.map((row, at) => <tr key={at}>{['from', 'to'].map(end => <td key={end}><Choice label={`Segment ${at + 1} ${end}`} value={row[end]} options={names} onChange={value => change('segments', at, end, value)} /></td>)}
          {remove('segments', at, `segment ${at + 1}`)}</tr>)}
      </tbody></table>
      <button type="button" className="button" onClick={() => add('segments', { from: tables.segments.at(-1)?.to || '', to: '' })}><Plus size={13} />{t('Add a segment')}</button>
      <h3>{t('Connectors with no part')}</h3>
      <table className="parameter-table p6-table harness-table-narrow"><thead><tr><th>{t('Node')}</th><th>{t('Housing')}</th><th>{t('Pins')}</th><th>{t('Part number')}</th><th /></tr></thead><tbody>
        {tables.connectors.map((row, at) => <tr key={at}><td><Choice label={`Connector ${at + 1} node`} value={row.node} options={names} onChange={value => change('connectors', at, 'node', value)} /></td>
          <td>{text('connectors', at, 'housing', `Connector ${at + 1} housing`)}</td><td className="harness-pin">{text('connectors', at, 'pins', `Connector ${at + 1} pins`)}</td>
          <td>{text('connectors', at, 'part', `Connector ${at + 1} part number`)}</td>{remove('connectors', at, `connector ${row.node || at + 1}`)}</tr>)}
      </tbody></table>
      <button type="button" className="button" onClick={() => add('connectors', { node: '', housing: '', pins: '', part: '' })}><Plus size={13} />{t('Add a connector')}</button>
    </div>
    {faults.length > 0 && <ul className="harness-table-notes harness-table-faults" aria-label={t('To put right')}>{faults.slice(0, 6).map(fault => <li key={fault}>{fault}</li>)}{faults.length > 6 && <li>{t('And')} {faults.length - 6} {t('more.')}</li>}</ul>}
    <div className="p6-buttons"><button type="button" className="button" onClick={onClose}>{t('Cancel')}</button><button type="button" className="button primary" onClick={apply}>{t('Use these')}</button></div>
  </Frame>, document.body);
}

export default function HarnessTableButton({ values, ports, moduleOf, setValues }) {
  const [open, setOpen] = useState(false);
  const plain = ['wires', 'segments', 'connectors'].every(name => isPlainList(values[name]));
  return <><button type="button" className="module-word" disabled={!plain} title={plain ? undefined : t('A row is written as an expression: edit it in its box')} onClick={() => setOpen(true)}><Table2 size={13} style={{ verticalAlign: 'middle' }} /> {t('Open as a table')}</button>
    {open && <Dialog values={values} nodes={nodeChoices(values, ports, moduleOf)} onClose={() => setOpen(false)} onApply={filled => setValues(previous => ({ ...previous, ...filled }))} />}</>;
}

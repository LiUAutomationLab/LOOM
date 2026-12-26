import React, { useState } from 'react';
import { escCloses } from './dialogEscape.js';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import { defaultMapBindings, itemMethods, itemPort, mappableClasses } from './collectionComponents.js';

export default function CollectionCallEditor({ catalog, source, sourcePath, existing, component = 'Map', onClose, onSource }) {
  const [itemType, setItemType] = useState(existing?.item_type || 'Real');
  const [symbol, setSymbol] = useState(existing?.symbol || 'mapped');
  const [items, setItems] = useState(existing?.items || '[0, 1, 2]');
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const kind = existing?.component || component;
  // Map<T, R> (steps files): any class with its inputs named, bind(Class, {x: item, ...}, output), or a typed item class (inputs item and
  // context) with its item and result types read from it
  const typed = itemMethods(catalog), classes = mappableClasses(catalog);
  const [mode, setMode] = useState('named');
  const [itemMethod, setItemMethod] = useState(typed[0]?.qualified_class || '');
  const [context, setContext] = useState('');
  const firstClass = classes.find(m => m.qualified_class === 'Geometry.Points.PointXYZ') || classes[0];
  const [mapped, setMapped] = useState(firstClass?.qualified_class || '');
  const [named, setNamed] = useState(defaultMapBindings(firstClass, 'Real'));
  const [output, setOutput] = useState(firstClass?.method_signature?.outputs?.[0]?.name || '');
  const target = classes.find(m => m.qualified_class === mapped);
  const chosen = typed.find(m => m.qualified_class === itemMethod);
  const contextOf = itemPort(chosen, 'context')?.type || '';
  const itemOf = mode === 'named' ? itemType : itemPort(chosen, 'item')?.type || 'T';
  const resultOf = mode === 'named' ? target?.method_signature?.outputs?.find(p => p.name === output)?.type || 'R' : chosen?.method_signature?.outputs?.[0]?.type || 'R';
  const pickClass = (name, type) => {
    const next = classes.find(m => m.qualified_class === name);
    setMapped(name); setItemType(type); setNamed(defaultMapBindings(next, type)); setOutput(next?.method_signature?.outputs?.[0]?.name || '');
  };
  const submit = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const body = kind === 'Map' && mode === 'named'
        ? { source_path: sourcePath, source, component: kind, symbol, items, item_type: itemType, method: mapped, bindings: named, output }
        : kind === 'Map'
        ? { source_path: sourcePath, source, component: kind, symbol, items, method: itemMethod, context }
        : { source_path: sourcePath, source, component: kind, symbol, item_type: itemType, items, replace: Boolean(existing) };
      const result = await api('/api/library/collection', { method: 'POST', body: JSON.stringify(body) });
      onSource(result.source); onClose();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal collection-call-editor" role="dialog" aria-modal="true" aria-label={`${existing ? 'Edit' : 'Add'} collection ${kind}`} onSubmit={submit}>
    <div className="modal-heading"><h2>{existing ? 'Edit' : 'Add'} Collections.{kind === 'Count' ? 'Lists' : 'Maps'}.{kind === 'Map' ? `Map<${itemOf}, ${resultOf}>` : kind}</h2></div>
    <div className="modal-body">
      <label className="field"><span>Instance name</span><input aria-label="Collection instance name" value={symbol} disabled={Boolean(existing)} required pattern="[A-Za-z_][A-Za-z0-9_]*" onChange={e => setSymbol(e.target.value)} /></label>
      {kind === 'Map' && <label className="field"><span>The Map calls</span><select aria-label="Map method kind" value={mode} onChange={e => setMode(e.target.value)}>
        <option value="named">any class, its inputs by name</option><option value="item">an item method (inputs item and context)</option></select></label>}
      {kind === 'Map' && mode === 'named' && <>
        <label className="field"><span>Item type</span><select aria-label="Collection item type" value={itemType} onChange={e => pickClass(mapped, e.target.value)}>{['Integer', 'Real', 'Ratio', 'Length', 'Angle', 'Station', 'Point', 'Plane', 'Profile'].map(t => <option key={t}>{t}</option>)}</select></label>
        <label className="field"><span>Ordered items · List&lt;{itemType}&gt;</span><input aria-label="Collection items" value={items} required onChange={e => setItems(e.target.value)} /></label>
        <label className="field"><span>Class</span><select aria-label="Mapped MT class" value={mapped} required onChange={e => pickClass(e.target.value, itemType)}>{classes.map(m => <option key={m.id} value={m.qualified_class}>{m.qualified_class}</option>)}</select></label>
        <p>Use <code>item</code> for each item. <InfoTip about="the inputs by name">An input that uses <code>item</code> is worked out for every item; the others once, for all of them. <code>item</code> also gives the fields of an item. An input left empty keeps the class's default.</InfoTip></p>
        {[...(target?.method_signature?.value_inputs || []), ...(target?.method_signature?.geometry_inputs || [])].map(p => <label className="field" key={p.name}><span>{p.name} · {p.type}</span><input aria-label={`Map input ${p.name}`} value={named[p.name] || ''} onChange={e => setNamed(v => ({...v, [p.name]: e.target.value}))} /></label>)}
        {(target?.method_signature?.outputs || []).length > 1 && <label className="field"><span>Output to collect</span><select aria-label="Map output" value={output} onChange={e => setOutput(e.target.value)}>{target.method_signature.outputs.map(p => <option key={p.name} value={p.name}>{p.name} · {p.type}</option>)}</select></label>}
        <p>Output: results: List&lt;{resultOf}&gt;</p>
      </>}
      {kind === 'Map' && mode === 'item' && <>
        <label className="field"><span>Item method</span><select aria-label="Map item method" value={itemMethod} required onChange={e => setItemMethod(e.target.value)}>{typed.map(m => <option key={m.id} value={m.qualified_class}>{m.qualified_class}</option>)}</select></label>
        <p>The Map calls this class once per item. <InfoTip about="item methods">An item method's inputs are <code>item</code>, and <code>context</code> for what every item shares, and it has one output. Any other class is mapped with its inputs by name.</InfoTip></p>
        <label className="field"><span>Ordered items · List&lt;{itemOf}&gt;</span><input aria-label="Collection items" value={items} required onChange={e => setItems(e.target.value)} /></label>
        {contextOf && <label className="field"><span>Shared context · {contextOf}</span><input aria-label="Map context" value={context} required onChange={e => setContext(e.target.value)} /></label>}
        <p>Output: results: List&lt;{resultOf}&gt;</p>
      </>}
      {kind !== 'Map' && <label className="field"><span>Item type</span><select aria-label="Collection item type" value={itemType} onChange={e => setItemType(e.target.value)}>{['Integer', 'Real', 'Ratio', 'Length', 'Angle', 'Station', 'Point', 'Plane', 'Profile'].map(t => <option key={t}>{t}</option>)}</select></label>}
      {kind !== 'Map' && <label className="field"><span>Ordered items · List&lt;{itemType}&gt;</span><input aria-label="Collection items" value={items} required onChange={e => setItems(e.target.value)} /></label>}
      {error && <p role="alert">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={onClose}>Cancel</button><button className="button primary" disabled={busy} type="submit">Apply to MT draft</button></div>
  </form></div>;
}

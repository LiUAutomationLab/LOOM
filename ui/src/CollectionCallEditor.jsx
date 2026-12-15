import React, { useState } from 'react';
import { escCloses } from './dialogEscape.js';
import InfoTip from './InfoTip.jsx';
import { api } from './model.js';
import { collectionMethods, defaultMapBindings } from './collectionComponents.js';

export default function CollectionCallEditor({ catalog, source, sourcePath, existing, component = 'LegacyMap', onClose, onSource }) {
  const options = collectionMethods(catalog);
  const initial = options.find(m => m.qualified_class === existing?.method) || options.find(m => m.mt_name === 'ScaleLength') || options[0];
  const [method, setMethod] = useState(initial?.qualified_class || '');
  const [itemType, setItemType] = useState(existing?.item_type || 'Real');
  const [symbol, setSymbol] = useState(existing?.symbol || 'mapped');
  const [items, setItems] = useState(existing?.items || '[0, 1, 2]');
  const [bindings, setBindings] = useState(existing?.bindings || defaultMapBindings(initial, 'Real'));
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const kind = existing?.component || component;
  const selected = options.find(m => m.qualified_class === method);
  const select = (nextMethod, nextType) => {
    setMethod(nextMethod); setItemType(nextType);
    setBindings(defaultMapBindings(options.find(m => m.qualified_class === nextMethod), nextType));
  };
  const submit = async event => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const result = await api('/api/library/collection', { method: 'POST', body: JSON.stringify({
        source_path: sourcePath, source, component: kind, symbol, item_type: itemType, items,
        method, bindings, replace: Boolean(existing)
      }) });
      onSource(result.source); onClose();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return <div className="modal-backdrop" onKeyDown={escCloses}><form className="modal collection-call-editor" role="dialog" aria-modal="true" aria-label={`${existing ? 'Edit' : 'Add'} collection ${kind}`} onSubmit={submit}>
    <div className="modal-heading"><h2>{existing ? 'Edit' : 'Add'} Collections.{kind === 'Count' ? 'Lists' : 'Maps'}.{kind}</h2></div>
    <div className="modal-body">
      <label className="field"><span>Instance name</span><input aria-label="Collection instance name" value={symbol} disabled={Boolean(existing)} required pattern="[A-Za-z_][A-Za-z0-9_]*" onChange={e => setSymbol(e.target.value)} /></label>
      <label className="field"><span>Item type</span><select aria-label="Collection item type" value={itemType} onChange={e => select(method, e.target.value)}>{['Integer', 'Real', 'Ratio', 'Length', 'Angle', 'Station', 'Point', 'Plane', 'Profile'].map(t => <option key={t}>{t}</option>)}</select></label>
      <label className="field"><span>Ordered items · List&lt;{itemType}&gt;</span><input aria-label="Collection items" value={items} required onChange={e => setItems(e.target.value)} /></label>
      {kind === 'LegacyMap' && <>
        <label className="field"><span>MT method</span><select aria-label="Mapped MT method" value={method} onChange={e => select(e.target.value, itemType)}>{options.map(m => <option key={m.id} value={m.qualified_class}>{m.qualified_class}</option>)}</select></label>
        <p>Use <code>item</code> for each item. <InfoTip about="the bindings"><code>item</code> also gives the fields of an item. A binding without <code>item</code> becomes one shared input you can connect.</InfoTip></p>
        {[...(selected?.method_signature?.value_inputs || []), ...(selected?.method_signature?.geometry_inputs || [])].map(p => <label className="field" key={p.name}><span>{p.name} · {p.type}</span><input aria-label={`Map binding ${p.name}`} value={bindings[p.name] || ''} required onChange={e => setBindings(v => ({...v, [p.name]: e.target.value}))} /></label>)}
        <p>Outputs: {selected?.method_signature?.outputs.map(p => `${p.name}: List<${p.type}>`).join(' · ')}</p>
      </>}
      {error && <p role="alert">{error}</p>}
    </div>
    <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={onClose}>Cancel</button><button className="button primary" disabled={busy} type="submit">Apply to MT draft</button></div>
  </form></div>;
}

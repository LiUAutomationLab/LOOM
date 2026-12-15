import { describePlane } from './sketchProfiles.js';
import { KnowledgeList } from './KnowledgeCard.jsx';
import React, { useEffect, useState } from 'react';
import { Pencil, X } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { plainText } from './plainText.js';
import { literalDefault, restateLength, shortClass, withUnit } from './moduleCommands.js';
import { useDisplayUnits } from './documentSettings.js';
import { spaced } from './ribbonMenu.js';
import { plainName } from './plainWords.js';
import { dependentsOf, readsFrom } from './featureLinks.js';
import { hasPlace, withPlaceRows } from './placeBindings.js';   // a part's place rows (placeDx ... placeAngle), as on its Edit panel (AS-014 follow-up)
export { readsFrom, dependentsOf };

// A value written in the MT itself (0.19 m, 3, true, "Cola"), as opposed to a reference to a parameter or another feature's output.
const LITERAL = /^(-?\d+(\.\d+)?([eE][-+]?\d+)?(\s*[A-Za-z°%]+(\^?\d)?)?|true|false|"[^"]*")$/;
export const isLiteral = text => LITERAL.test(String(text ?? '').trim());

// The Inspector's card for one feature (a module of the MT): each input that holds a plain value is a field that rewrites that one line
// of the MT when it changes (Enter or leaving the field); inputs driven by a parameter or by another feature say so. Typing
// `depth = 20 mm` makes a new parameter and binds it, as in the Edit form.
// The open model's knowledge objects (kept by useKnowledge in the Browser, window.mtKnowledge), when this feature has some on it or inherited.
function useKnowledgeOf(path) {
  const [data, setData] = useState(() => window.mtKnowledge?.[path] || null);
  useEffect(() => {
    const read = () => setData(window.mtKnowledge?.[path] || null);
    read(); window.addEventListener('mt-knowledge-data', read);
    return () => window.removeEventListener('mt-knowledge-data', read);
  }, [path]);
  return data;
}

export default function FeatureValues({ module, modules = [], planes = [], path = '', describe, run, locked, onFocusModule, onClose, onError }) {
  const knowledge = useKnowledgeOf(path);
  const [info, setInfo] = useState(null), [drafts, setDrafts] = useState({}), [busy, setBusy] = useState('');
  const { units } = useDisplayUnits();
  useEffect(() => {
    let cancelled = false; setInfo(null);
    describe(module.class).then(result => { if (!cancelled) setInfo(withPlaceRows(result, { bindings: module.bindings })); }).catch(() => { if (!cancelled) setInfo({ parameters: [] }); });
    return () => { cancelled = true; };
  }, [module.class, describe, hasPlace(module.bindings)]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => setDrafts({}), [module.name, module.bindings]);
  const bindings = module.bindings || {};
  // a class default written in metres (0 m, 0.005 m) shows in the file's units, as the insert dialog does (pass 8: wall read "0 m" in a model in mm)
  const defaultShown = row => (row.type === 'Length' ? restateLength(literalDefault(row), units) : literalDefault(row));
  const rows = (info?.parameters || []).filter(row => !/^List</.test(row.type || '') || isLiteral(bindings[row.name]));
  const valueRows = rows.filter(row => (bindings[row.name] === undefined ? literalDefault(row) !== null : isLiteral(bindings[row.name])));
  const drivenRows = rows.filter(row => bindings[row.name] !== undefined && !isLiteral(bindings[row.name]) && /^inputs\./.test(String(bindings[row.name]).trim()));
  const names = new Set(modules.map(row => row.name)), upstream = readsFrom(bindings, names), downstream = dependentsOf(module.name, modules);
  // `typed` is the box's own text, given by Enter: Enter applies straight away instead of through the blur it causes, which does not
  // always come (a window without focus never sends it), so Enter left the value unapplied while Tab worked (hand build item 16)
  const commit = async (row, typed) => {
    const draft = typed ?? drafts[row.name], text = String(draft ?? '').trim(), now = String(bindings[row.name] ?? '').trim();
    if (draft === undefined || text === now || (!now && (text === literalDefault(row) || text === defaultShown(row)))) { setDrafts(previous => { const next = { ...previous }; delete next[row.name]; return next; }); return; }
    if (!text) return;
    setBusy(row.name);
    try { await run('module.edit', { name: module.name, bindings: { [row.name]: plainText(withUnit(text, row.type, units), row.type, [...names]) } }); }
    catch (failure) { (onError || (() => {}))(failure.message || String(failure)); }
    finally { setBusy(''); }
  };
  return <section className="feature-values" aria-label={`${module.name} values`}>
    <header>
      <div><strong>{module.name}</strong><small>{spaced(shortClass(module.class))}</small></div>
      {info && valueRows.length > 0 && <InfoTip about="these values">Enter applies a value. Type <code>depth = 20 mm</code> to make it a parameter.</InfoTip>}
      <button type="button" className="icon-button" title="Edit every input" aria-label={`Edit ${module.name}`} disabled={locked}
        onClick={() => window.dispatchEvent(new CustomEvent(module.class === 'Geometry.Sketches.Sketch' ? 'mt-sketch-command' : 'mt-edit-module', { detail: module.class === 'Geometry.Sketches.Sketch' ? { command: 'edit', name: module.name } : { name: module.name } }))}><Pencil size={14} /></button>
      {onClose && <button type="button" className="icon-button" title="Close" aria-label="Close feature values" onClick={onClose}><X size={14} /></button>}
    </header>
    {!info && <p className="feature-values-note">Loading inputs…</p>}
    {/* a row's name in words, fromPoint reads From point; the title keeps the MT line (Audit X-004) */}
    {info && valueRows.map(row => {
      const bound = bindings[row.name] !== undefined, shown = drafts[row.name] ?? (bound ? String(bindings[row.name]).trim() : defaultShown(row));
      return <label className={`feature-value${bound ? '' : ' is-default'}`} key={row.name} title={bound ? `${module.name}.${row.name} = ${bindings[row.name]};` : `Not written in the MT: the class default ${row.default} applies. A change writes it.`}>
        <span>{plainName(row.name)}<small>{bound ? row.type : 'default'}</small></span>
        <input aria-label={`${module.name} ${row.name}`} value={shown} spellCheck={false} disabled={locked || busy === row.name}
          onChange={event => setDrafts(previous => ({ ...previous, [row.name]: event.target.value }))}
          onBlur={event => { if (event.currentTarget.dataset.applied === event.currentTarget.value) { delete event.currentTarget.dataset.applied; return; } commit(row); }}
          onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); const box = event.currentTarget; box.dataset.applied = box.value; commit(row, box.value); box.blur(); } else if (event.key === 'Escape') { setDrafts(previous => { const next = { ...previous }; delete next[row.name]; return next; }); } }} />
      </label>;
    })}
    {info && drivenRows.map(row => <div className="feature-value is-driven" key={row.name} title={`Driven by a model parameter: change it under Dimensions. In MT: ${module.name}.${row.name} = ${bindings[row.name]};`}>
      <span>{plainName(row.name)}<small>{row.type}</small></span><code>{String(bindings[row.name]).trim()}</code></div>)}
    {info && !valueRows.length && !drivenRows.length && <p className="feature-values-note">No plain values to edit here{upstream.length ? ': it works on the features below.' : '.'}</p>}
    {bindings.plane && (label => label.name && <div className="feature-values-from feature-values-plane"><small>Plane</small>
      <button type="button" className="feature-chip" onClick={() => { if (names.has(label.name)) window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: label.name } })); }} title={names.has(label.name) ? `Select ${label.name}: it lights in 3D` : label.name}>{label.name}</button>
      {label.text && <span className="feature-values-plane-text">{label.text}</span>}</div>)(describePlane(bindings.plane, modules, planes))}
    {upstream.length > 0 && <div className="feature-values-from"><small>Made from</small>{upstream.map(name => <button type="button" key={name} className="feature-chip" onClick={() => onFocusModule?.(name)} title={`Show ${name}'s values`}>{name}</button>)}</div>}
    {downstream.length > 0 && <div className="feature-values-from"><small>Feeds</small>{downstream.map(name => <button type="button" key={name} className="feature-chip" onClick={() => onFocusModule?.(name)} title={`${name} reads ${module.name}: changing ${module.name} changes it`}>{name}</button>)}</div>}
    {knowledge && !locked && <KnowledgeList element={module.name} data={knowledge} run={run} onError={onError} onOpenPart={file => window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: file } }))} />}
  </section>;
}

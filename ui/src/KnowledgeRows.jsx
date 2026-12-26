import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Bookmark, Check, ChevronDown, ChevronRight, Pencil, Plus, X } from 'lucide-react';
import { api } from './model.js';
import { solidNameOf } from './solidName.js';
import { targetsOf } from './knowledgeMarks.js';
import { t } from './i18n/index.js';
export { knowledgeMarks } from './knowledgeMarks.js';

// The knowledge objects a model declares (docs/architecture/MT_KNOWLEDGE_OBJECTS.md): notes, flags, definitions, rationale, warnings and the other kinds written in
// its `knowledge` section, and what each part instance gets from its class. Read from the text being edited (the command `knowledge.list`), so an add or a remove shows
// at once, before the file is saved. Pointing at a row shows what it is on in the 3D view; clicking selects it (the 3D view and the Inspector follow).
const command = (name, params, source, path) => api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: name, params, source, source_path: path }) });

// The objects of the open model are also kept for the Inspector (window.mtKnowledge, `mt-knowledge-data`): its card for a feature lists what the feature carries.
// `mt-knowledge-changed` asks again without the text changing: a part's own file was edited from a card (knowledge.edit_in).
export function useKnowledge(path, source) {
  const model = /\.mt$/.test(path || '') ? path : '';
  const [data, setData] = useState(null), [again, setAgain] = useState(0);
  useEffect(() => { const on = () => setAgain(count => count + 1); window.addEventListener('mt-knowledge-changed', on); return () => window.removeEventListener('mt-knowledge-changed', on); }, []);
  useEffect(() => {
    if (!model || typeof source !== 'string') { setData(null); return undefined; }
    let live = true;
    const timer = setTimeout(() => {
      command('knowledge.list', {}, source, model).then(found => { if (live) setData(found); }).catch(() => { if (live) setData(null); });
    }, again ? 0 : 300);   // the source changes on every keystroke in the editor; ask once it settles
    return () => { live = false; clearTimeout(timer); };
  }, [model, source, again]);
  useEffect(() => {
    if (!model) return;
    (window.mtKnowledge ||= {})[model] = data;
    window.dispatchEvent(new CustomEvent('mt-knowledge-data', { detail: { path: model } }));
  }, [model, data]);
  return data;
}

export function KnowledgeMark({ mark, onOpen }) {
  const label = mark.objects.map(object => `${object.id} (${object.kind}${object.inherited ? ', inherited' : ''})`).join(', ');
  return <span role="button" tabIndex={0} className={`browser-knowledge-mark${mark.trouble ? ' trouble' : ''}`} title={`Knowledge: ${label}${mark.trouble ? '. Something on it needs a look.' : ''}`} aria-label={t('Knowledge on this feature: {label}', { label: label })}
    onClick={event => { event.stopPropagation(); onOpen(mark.objects.map(object => object.id), event.currentTarget.getBoundingClientRect()); }} onKeyDown={event => { if (event.key === 'Enter') { event.stopPropagation(); onOpen(mark.objects.map(object => object.id), event.currentTarget.getBoundingClientRect()); } }}>
    <Bookmark size={11} aria-hidden="true" />{mark.objects.length > 1 && <b>{mark.objects.length}</b>}</span>;
}

const TRUST = { written: 'written', unreviewed: 'unreviewed', reviewed: 'reviewed', trusted: 'trusted', rejected: 'rejected' };
// the entries of On: split at commas, but not the ones inside a selector (`plate.solid[top,normal:+z]` is one entry)
const list = text => { const out = []; let depth = 0, current = ''; for (const char of text) { if (char === '[') depth += 1; if (char === ']') depth = Math.max(0, depth - 1); if (char === ',' && depth === 0) { out.push(current); current = ''; } else current += char; } out.push(current); return out.map(item => item.trim()).filter(Boolean); };

// The quick form: say it, and it works out the rest. The kind and the documents it names are suggested from the sentence (and can be changed); what it is on starts as the
// feature selected in the tree. Everything else (value, the kind's own fields) appears only when the kind needs it.
// The 3D picks beside On: [mode, label, label while waiting for the click, hint]. They sit in a row of their own, equal width, so none moves when the others change.
const PICKS = [
  ['face', 'Pick face', 'Click face…', 'Click a face of a body in the 3D view: On becomes that face, named the way the kernel names faces (Esc cancels)'],
  ['edge', 'Pick edge', 'Click edge…', "Click an edge in the 3D view, the rim of a hole too: On becomes that edge, named by the two faces it joins (Esc cancels)"],
  ['corner', 'Pick corner', 'Click corner…', 'Click a corner in the 3D view: On becomes that corner, named by the three faces that meet there (Esc cancels)'],
];
// With `object` it is the edit form: the object's own words filled in, its kind fixed (the server does not change a kind), Save runs knowledge.edit.
// `fixed` is the kind it adds and nothing else (Notes): it starts on the whole model, not on what is selected.
function AddForm({ data, path, source, selection, run, onDone, object = null, facePick = null, fixed = '' }) {
  const [statement, setStatement] = useState(object?.statement || '');
  const [onto, setOnto] = useState((object ? object.onto || [] : fixed ? [] : selection || []).join(', '));
  const [ontoTyped, setOntoTyped] = useState(Boolean(object || fixed));   // once you type in On, clicks stop changing it; the Use selection button still sets it
  const picked = (selection || []).join(', ');
  const ontoTypedNow = useRef(ontoTyped); ontoTypedNow.current = ontoTyped;
  const [picking, setPicking] = useState(false), [pickNote, setPickNote] = useState('');   // picking: false, 'face', 'edge' or 'corner'
  // Pick face / edge / corner: the 3D view's picker (as the ribbon forms use it). The clicked body gives its feature and solid; the server names the face with
  // the kernel's selector word that picks that face alone (`web.solid[top]`), an edge by the two faces it joins (`web.solid[edge:top/normal:-y]`, a hole's rim
  // too) and a corner by the three faces that meet there (`web.solid[corner:top/normal:-x/normal:-y]`). With no such word a face falls back to the direction
  // word and says what that covers; an edge, a corner, and a body with no solid to name, fall back to the feature.
  useEffect(() => {
    if (!picking) return undefined;
    const mode = picking, kindWanted = mode === 'corner' ? 'vertex' : mode, aim = on => window.dispatchEvent(new CustomEvent('mt-pick-points', { detail: on ? { active: true, only: kindWanted, ...(mode === 'corner' ? { snap: 'vertex' } : {}) } : { active: false } }));
    aim(true);
    const cancel = event => { if (event.key === 'Escape') setPicking(false); };
    const got = async event => {
      const { kind, point, direction, objectId } = event.detail || {};
      if (kind !== kindWanted || !facePick || (mode === 'edge' && !facePick.edgeWords) || (mode === 'corner' && !facePick.cornerWords)) return;
      setPicking(false);
      const owner = facePick.moduleOfObject?.(objectId);
      if (!owner) { setPickNote('That body is not tied to a feature of this model. Click the feature in the tree instead.'); return; }
      // the catalog lists the outputs of library classes, not always those of a project's own parts (a part of an assembly): then the server is asked
      // about `part.solid`, the usual name, and if it cannot name a face of that the feature itself is the target
      const known = facePick.solidOf(owner), solid = known || solidNameOf(source, owner);
      let found = null;
      try { found = mode === 'edge' ? await facePick.edgeWords(solid, [{ point }]) : mode === 'corner' ? await facePick.cornerWords(solid, [{ point }]) : await facePick.words(solid, [{ point, direction }]); } catch { /* the fallback below says so */ }
      if (!known && !found?.words?.length) {
        setOnto(current => ontoTypedNow.current ? (list(current).includes(owner) ? current : [...list(current), owner].join(', ')) : owner);
        setOntoTyped(true); setPickNote(`${owner} has no single solid to name ${mode === 'edge' ? 'an edge' : mode === 'corner' ? 'a corner' : 'a face'} of (an assembly component keeps its bodies in a list), so On is the feature ${owner}.`); return;
      }
      let text, note;
      if (found?.words?.length) { text = `${solid}[${found.words.join(',')}]`; note = `${text}: ${found.words.map(word => found.meanings?.[word] || word).join('; ')}.`; }
      else if (mode === 'edge' || mode === 'corner') { text = owner; note = `No ${mode === 'edge' ? 'pair' : 'three'} of face words names that ${mode}${found?.reason ? ` (${found.reason})` : ''}, so On is the feature ${owner}.`; }
      else {
        const unit = (direction || []).map(Number), axis = unit.findIndex(value => Math.abs(value) > 0.999);
        const reason = found?.reason ? ` (${found.reason})` : '';
        if (axis >= 0) { text = `${solid}[normal:${unit[axis] > 0 ? '+' : '-'}${'xyz'[axis]}]`; note = `No word names that face alone${reason}. ${text} is every face of ${solid} facing that way.`; }
        else { text = owner; note = `No word names that face${reason}, so On is the feature ${owner}.`; }
      }
      setOnto(current => ontoTypedNow.current ? (list(current).includes(text) ? current : [...list(current), text].join(', ')) : text);
      setOntoTyped(true); setPickNote(note);
    };
    window.addEventListener('mt-point-picked', got); window.addEventListener('keydown', cancel);
    return () => { window.removeEventListener('mt-point-picked', got); window.removeEventListener('keydown', cancel); aim(false); };
  }, [picking]);
  useEffect(() => { if (!object && !ontoTyped) setOnto(picked); }, [picked]);   // a click on a feature in the tree, or on a body in 3D, fills On while the form is open
  const [kind, setKind] = useState(object?.kind || fixed);
  const [governed, setGoverned] = useState((object?.links?.governedBy || []).join(', '));
  const [governedTouched, setGovernedTouched] = useState(Boolean(object));
  const startValue = object?.value == null ? '' : `${object.value}${object.unit ? ` ${object.unit}` : ''}`;
  const [value, setValue] = useState(startValue);
  const [fields, setFields] = useState(object?.fields || {});
  const [more, setMore] = useState(Boolean(object && (object.value != null || object.fields || object.links?.governedBy?.length)));
  const [guess, setGuess] = useState({ kind: 'note', governedBy: [] });
  const [busy, setBusy] = useState(false);
  const live = useRef(true);
  useEffect(() => () => { live.current = false; }, []);
  const area = useRef(null);
  useEffect(() => { const box = area.current; if (object && box) { const end = box.value.length; box.focus(); box.setSelectionRange(end, end); } }, []);   // editing: the cursor starts after the words, ready to add to them
  useEffect(() => {
    if (object) return undefined;   // editing: the kind is fixed and the documents are as written
    if (!statement.trim()) { setGuess({ kind: onto.trim() ? 'flag' : 'note', governedBy: [] }); return undefined; }
    const timer = setTimeout(() => {
      command('knowledge.suggest', { statement, onto: list(onto) }, source, path)
        .then(found => { if (!live.current) return; setGuess(found); if (!governedTouched) setGoverned((found.governedBy || []).join(', ')); }).catch(() => {});
    }, 250);
    return () => clearTimeout(timer);
  }, [statement, onto]);
  const chosen = kind || guess.kind || 'note';
  const spec = data.kinds?.[chosen] || { fields: {}, needs_onto: false, needs_value: false, label: chosen };
  const needsMore = spec.needs_value || Object.values(spec.fields || {}).some(field => field.required);
  const submit = async event => {
    event?.preventDefault();
    if (!statement.trim() && !spec.needs_value) return;
    setBusy(true);
    const given = Object.fromEntries(Object.entries(fields).filter(([, text]) => text !== ''));
    try {
      if (object) await run('knowledge.edit', { id: object.id, statement, onto: list(onto), governedBy: list(governed), ...(value !== startValue && value !== '' ? { value } : {}), ...(Object.keys(given).length ? { fields: given } : {}) });
      else await run('knowledge.add', { statement, ...(kind ? { kind } : {}), onto: list(onto), governedBy: list(governed), ...(value !== '' ? { value } : {}), ...(Object.keys(given).length ? { fields: given } : {}) });
      onDone();
    } catch { /* the reason is shown by the caller; the form stays open to be fixed */ } finally { if (live.current) setBusy(false); }
  };
  return <form className="browser-knowledge-form" onSubmit={submit} aria-label={object ? t('Edit {id}', { id: object.id }) : fixed ? t('Add note') : t('Add knowledge')}>
    {object && <div className="browser-knowledge-editing">{object.id} · {data.kinds?.[object.kind]?.label || object.kind}</div>}
    <textarea ref={area} aria-label={t('Statement')} autoFocus rows={2} value={statement} placeholder={t('What should it say?  e.g. Countersink the fastener holes per STD 4314.')} spellCheck={false}
      onChange={event => setStatement(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) submit(event); if (event.key === 'Escape') onDone(); }} />
    <label>{t('On')}<span className="browser-knowledge-on"><input aria-label={t('On')} value={onto} onChange={event => { setOntoTyped(true); setOnto(event.target.value); }} list="kg-elements" placeholder={spec.needs_onto ? t('click a feature (needed)') : t('whole model, or click')} spellCheck={false} /></span>
      {facePick && <span className="browser-knowledge-picks" role="group" aria-label={t('Pick from the 3D view')}>
        {PICKS.filter(([mode]) => mode === 'face' || facePick[mode + 'Words']).map(([mode, label, active, hint]) => <button key={mode} type="button" className={`browser-knowledge-use browser-knowledge-pick${picking === mode ? ' on' : ''}`} aria-pressed={picking === mode} title={hint} onClick={() => { setPickNote(''); setPicking(value => value === mode ? false : mode); }}>{picking === mode ? active : label}</button>)}
      </span>}
      {(picked && picked !== onto) || onto ? <span className="browser-knowledge-on-more">
        {picked && picked !== onto && <button type="button" className="browser-knowledge-use quiet" title={`Put the selected feature${selection.length > 1 ? 's' : ''} here`} onClick={() => { setOnto(picked); setOntoTyped(false); }}>{t('Use')} {selection.length > 1 ? t('{length} selected', { length: selection.length }) : selection[0]}</button>}
        {onto && <button type="button" className="browser-knowledge-use quiet" title={t('Make it about the whole model')} aria-label={t('Clear On')} onClick={() => { setOnto(''); setOntoTyped(true); }}>{t('Clear')}</button>}
      </span> : null}
      {pickNote && <small className="browser-knowledge-pick-note" role="status">{pickNote}</small>}
      <datalist id="kg-elements">{(data.elements || []).map(row => <option key={row.name} value={row.name} />)}</datalist></label>
    {!object && !fixed && <label>{t('Kind')}<select aria-label={t('Kind')} value={kind} onChange={event => { setKind(event.target.value); setFields({}); }}>
      <option value="">{t('Auto:')} {data.kinds?.[guess.kind]?.label || guess.kind}</option>
      {Object.entries(data.kinds || {}).map(([name, row]) => <option key={name} value={name} title={row.about}>{row.label}</option>)}</select></label>}
    {(guess.governedBy?.length > 0 || governed || more) && <label>{t('Governed by')}<input aria-label={t('Governed by')} value={governed} onChange={event => { setGoverned(event.target.value); setGovernedTouched(true); }} placeholder={t('ID@REVISION, found from the sentence')} spellCheck={false} /></label>}
    {(more || needsMore) && spec.needs_value && <label>{t('Value')}<input aria-label={t('Value')} value={value} onChange={event => setValue(event.target.value)} placeholder={t('for example "Not Applicable"')} spellCheck={false} /></label>}
    {(more || needsMore) && Object.entries(spec.fields || {}).map(([name, field]) => <label key={name}>{name}{field.required ? ' *' : ''}
      <input aria-label={name} value={fields[name] || ''} list={field.allowed?.length ? `kg-${name}` : undefined} placeholder={field.type === 'length' ? t('for example 3 mm') : field.type}
        onChange={event => setFields({ ...fields, [name]: event.target.value })} spellCheck={false} />
      {field.allowed?.length > 0 && <datalist id={`kg-${name}`}>{field.allowed.map(item => <option key={item} value={item} />)}</datalist>}</label>)}
    <div className="browser-knowledge-actions">
      <button type="submit" disabled={busy || (!statement.trim() && !spec.needs_value)}>{object ? t('Save') : t('Add')}</button>
      {!more && !needsMore && <button type="button" onClick={() => setMore(true)}>{t('More')}</button>}
      <button type="button" onClick={onDone}>{t('Cancel')}</button></div>
  </form>;
}

export function KnowledgeRows({ data, run, onError, focus, onHover, onSelect, selection, path, source, facePick = null, adds = '' }) {
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState(null);
  const [showInherited, setShowInherited] = useState(false);
  const problems = new Map();
  for (const issue of data.issues || []) {
    if (issue.object && issue.level !== 'info') problems.set(issue.object, [...(problems.get(issue.object) || []), issue.message]);
  }
  const act = (name, params) => Promise.resolve(run(name, params)).catch(failure => { onError?.(failure.message); throw failure; });
  const point = names => ({ onMouseEnter: () => onHover?.(names), onMouseLeave: () => onHover?.([]), onClick: () => names[0] && onSelect?.(names[0]) });
  const inherited = data.inherited || [];
  return <>
    {data.error && <div className="browser-row browser-muted" role="alert"><AlertTriangle size={12} aria-hidden="true" /><span title={data.error}>{t('The knowledge section has an error')}</span></div>}
    {data.objects.map(object => {
      if (editing === object.id) return <AddForm key={`edit:${object.id}`} object={object} data={data} path={path} source={source} selection={selection} facePick={facePick} run={act} onDone={() => setEditing(null)} />;
      const editable = object.kind !== 'noteset';
      const trouble = problems.get(object.id), targets = targetsOf(object.onto);
      const title = [object.statement || object.ref || object.id, `${object.kind}, ${TRUST[object.trust] || object.trust}`, object.onto?.length ? `on ${object.onto.join(', ')}` : 'on the whole model', ...(trouble || [])].join('\n');
      return <div className={`browser-row browser-action${focus?.includes(object.id) ? ' browser-knowledge-focus' : ''}`} key={object.id} data-knowledge={object.id} title={editable ? t('{title} Double-click to edit', { title: title }) : title} {...point(targets)}
        onDoubleClick={editable ? () => { setAdding(false); setEditing(object.id); } : undefined}>
        {trouble && <AlertTriangle size={12} aria-hidden="true" />}
        <span>{object.id.startsWith('notes:') ? object.ref : object.id}{object.statement && !object.id.startsWith('notes:') ? ` ${object.statement}` : object.value !== undefined ? ` = ${object.value}${object.unit ? ' ' + object.unit : ''}` : ''}</span><small>{object.kind === 'noteset' ? t('note set') : object.kind}</small>
        {object.trust === 'unreviewed' && object.kind !== 'noteset' && <button type="button" className="icon-button" title={t('Mark {id} reviewed', { id: object.id })} aria-label={t('Mark {id} reviewed', { id: object.id })}
          onClick={event => { event.stopPropagation(); act('knowledge.review', { id: object.id, state: 'reviewed' }).catch(() => {}); }}><Check size={12} /></button>}
        {editable && <button type="button" className="icon-button" title={t('Edit {id}', { id: object.id })} aria-label={t('Edit {id}', { id: object.id })}
          onClick={event => { event.stopPropagation(); setAdding(false); setEditing(object.id); }}><Pencil size={12} /></button>}
        <button type="button" className="icon-button" title={t('Remove {id}', { id: object.id })} aria-label={t('Remove {id}', { id: object.id })}
          onClick={event => { event.stopPropagation(); act('knowledge.remove', { id: object.id }).catch(() => {}); }}><X size={12} /></button>
      </div>;
    })}
    {inherited.length > 0 && <>
      <button type="button" className="browser-row browser-action browser-muted" aria-expanded={showInherited} onClick={() => setShowInherited(value => !value)}>
        {showInherited ? <ChevronDown size={12} /> : <ChevronRight size={12} />}<span>{t('Inherited from parts')}</span><small>{inherited.length}</small></button>
      {showInherited && inherited.map(row => <div className="browser-row browser-action browser-inherited" key={row.element} data-inherited={row.element} {...point([row.element])}
        title={row.objects.map(object => `${object.id} (${object.kind}) from ${object.defined_in.split('/').pop().replace(/\.mt$/, '')}: ${object.statement}`).join('\n')}>
        <span>{row.element}</span><small>{t('{length} inherited', { length: row.objects.length })}</small></div>)}
    </>}
    {adding
      ? <AddForm data={data} path={path} source={source} selection={selection} facePick={facePick} run={act} fixed={adds} onDone={() => setAdding(false)} />
      : <button type="button" className="browser-row browser-action" aria-label={adds ? t('Add note') : t('Add knowledge')} onClick={() => { setEditing(null); setAdding(true); }}><Plus size={12} aria-hidden="true" /><span>{adds ? t('Add note') : t('Add knowledge')}</span></button>}
  </>;
}

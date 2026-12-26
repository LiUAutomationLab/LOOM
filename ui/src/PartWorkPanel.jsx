// Work on the parts of an assembly in one small panel (gap audit 2026-12-13): put parts in with clicks (AS-022 to AS-026), copy a part with its mates
// (AS-027), replace it and click new faces for the mates that lost theirs (AS-017), start a part on a face (AS-010), make a sub-assembly (AS-005), see
// and freeze the links between parts (AS-012), and say where a missing part is (AS-103). Opened with startPartWork (partWork.js).
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { clickOf, foundGaps, foundWords, linkWords, mateWords, partsMatching, placeDone, placeWords, startPartWork, stillFree } from './partWork.js';
import { inSmallWindow } from './dialogEscape.js';
import PartSizeInput from './PartSizeInput.jsx';
import BlockParts from './BlockParts.jsx';
import { t } from './i18n/index.js';
import { useFloatingPanel } from './floatingPanel.jsx';

const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));
const TITLES = { onto: 'Put on the layout', reach: 'Mate a part inside', place: 'Put parts in', copy: 'Copy with mates', replace: 'Replace', new: 'New part here', block: 'Make parts from the layout', sub: 'Make sub-assembly', saveout: 'Save as part file', links: 'Links between parts', missing: 'Missing parts', 'size-input': 'Make a size an input', made: 'New part here', inside: 'Move a part inside', mates: 'Find mates' };

/** The clicks of the 3D view while `on` is true; Esc calls stop. */
function useClicks(on, got, stop) {
  const latest = useRef({ got, stop }); latest.current = { got, stop };
  useEffect(() => {
    if (!on) return undefined;
    const picked = event => { const click = clickOf(event.detail); if (click) latest.current.got(click); };
    const key = event => { if (event.key === 'Escape' && !inSmallWindow(event.target)) { event.stopPropagation(); latest.current.stop(); } };
    window.addEventListener('mt-point-picked', picked); window.addEventListener('keydown', key, true);
    fire('mt-pick-points', { active: true });
    return () => { window.removeEventListener('mt-point-picked', picked); window.removeEventListener('keydown', key, true); fire('mt-pick-points', { active: false, close: true }); };
  }, [on]);
}

function PartList({ parts, chosen, onChoose, several }) {
  const [query, setQuery] = useState('');
  const rows = partsMatching(parts, query);
  return <><input type="search" aria-label={t('Find a part')} placeholder={t('Find a part')} value={query} onChange={event => setQuery(event.target.value)} />
    <div className="part-work-list" role="listbox" aria-multiselectable={several} aria-label={t('Parts')}>{rows.slice(0, 200).map(part => <label key={part.class} title={part.class}>
      <input type={several ? 'checkbox' : 'radio'} name="part-work" checked={chosen.includes(part.class)} onChange={() => onChoose(part)} /><span>{part.label}</span><small>{part.project}</small></label>)}
      {!rows.length && <p className="dialog-hint">{t('No part has that name.')}</p>}</div></>;
}

/** The mates found for the parts where they stand (AS-160): tick, add, and see what can still move. */
function FoundMates({ found, added, ticks, onTicks, busy, onAdd, onAgain, onClose, onOpen }) {
  const rows = found.mates, free = stillFree(found.parts, added?.freedom), gaps = foundGaps(found), all = ticks.size === rows.length;
  const tick = id => { const next = new Set(ticks); if (!next.delete(id)) next.add(id); onTicks(next); };
  return <>
    <p className="dialog-hint" role="status">{added ? `${added.added} ${added.added === 1 ? 'mate' : 'mates'} added. No part moved.` : rows.length ? `${rows.length} ${rows.length === 1 ? 'mate holds' : 'mates hold'} the parts where they stand. No part moves.${found.base ? ` ${found.base} is fixed in place.` : ''}` : t('No new mates were found. The parts are held already, or they do not touch on a flat or round face.')}</p>
    {!added && rows.length > 0 && <>
      <label><input type="checkbox" checked={all} onChange={() => onTicks(new Set(all ? [] : rows.map(row => row.id)))} /> {t('All')}</label>
      <div className="part-work-list" role="group" aria-label={t('Found mates')}>{rows.map(row => <label key={row.id} title={row.faces.join(' and ')}>
        <input type="checkbox" checked={ticks.has(row.id)} onChange={() => tick(row.id)} /><span>{foundWords(row)}</span><small>{row.says}</small></label>)}</div></>}
    {free.length > 0 && <details open={free.length <= 6}><summary>{free.length} {free.length === 1 ? 'part' : 'parts'} {t('can still move')}{added || !rows.length ? '' : ' with all of these'}</summary>
      <ul className="part-work-steps">{free.map(row => <li key={row.name}>{row.name}: {row.words}</li>)}</ul></details>}
    {gaps.length > 0 && <details><summary>{t('{length} not done', { length: gaps.length })}</summary><ul className="part-work-steps">{gaps.map(text => <li key={text}>{text}</li>)}</ul></details>}
    {(added || !rows.length) && found.inside.length > 0 && <p className="dialog-hint">{t('Parts inside a sub-assembly are mated in its own file:')} {found.inside.map(row => <button key={row.source_path} type="button" className="browser-link-button" onClick={() => onOpen(row.source_path)}>{row.name}</button>)}</p>}
    <div className="row-actions">{!added && rows.length > 0 ? <><button type="button" className="button primary" disabled={busy || !ticks.size} onClick={onAdd}>{ticks.size ? `Add ${ticks.size} ${ticks.size === 1 ? 'mate' : 'mates'}` : t('Add mates')}</button>
      <button type="button" className="button" disabled={busy} onClick={onAgain}>{t('Look again')}</button></> : <button type="button" className="button" onClick={onClose}>{t('Close')}</button>}</div></>;
}

export default function PartWorkPanel({ tools, onNotice = () => {} }) {
  const float = useFloatingPanel('part-work');   // moved by its header, folded to it (floatingPanel.jsx)
  const [work, setWork] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [parts, setParts] = useState([]), [found, setFound] = useState(null);
  const [queue, setQueue] = useState([]), [at, setAt] = useState(0);
  const [targets, setTargets] = useState({}), [lost, setLost] = useState([]);
  const [form, setForm] = useState({ name: '', shape: 'rectangle', width: '20', depth: '20', height: '10', part: '', turn: '0', dx: '0', dy: '0', dz: '0' }), [configuration, setConfiguration] = useState('');
  const [ticks, setTicks] = useState(new Set()), [added, setAdded] = useState(null);      // Find mates: the ids ticked, and what was written
  const running = useRef(false), run = useRef(null), asking = useRef(0);
  run.current = tools?.run;
  const close = useCallback(() => { asking.current += 1; setWork(null); setError(''); setFound(null); setQueue([]); setAt(0); setTargets({}); setLost([]); setConfiguration(''); setTicks(new Set()); setAdded(null); }, []);
  useEffect(() => { close(); }, [tools?.path, close]);   // another file: the work ends
  const mode = work?.mode;
  const load = useCallback(async detail => {
    const read = { block: 'component.blocks', place: 'component.choices', replace: 'component.choices', copy: 'component.mates_of', links: 'links.list', onto: 'component.layout_points', missing: 'component.missing', inside: 'component.pose_parts', reach: 'component.pose_parts', 'size-input': 'component.sizes', mates: 'component.find_mates' }[detail.mode];
    if (!read) return;
    const mine = ++asking.current, result = await run.current(read, detail.name ? { name: detail.name } : {});
    if (mine !== asking.current) return;      // closed, or another work was started while it was read
    if (detail.mode === 'mates') setTicks(new Set(result.mates.map(row => row.id)));
    if (detail.mode === 'inside' || detail.mode === 'reach') setForm(row => ({ ...row, part: result.parts.some(item => item.name === row.part) ? row.part : result.parts[0]?.name || '' }));
    else if (result.parts) setParts(result.parts);
    if (detail.mode === 'missing') { const choices = await run.current('component.choices', {}); if (mine === asking.current) setParts(choices.parts); }
    setFound(result); setConfiguration(result.configuration || '');
  }, []);
  useEffect(() => {
    const open = event => {
      const detail = event.detail || {};
      close(); setWork(detail); setForm(row => ({ ...row, name: '' }));
      setQueue((detail.classes || []).map(cls => ({ class: cls, label: cls.split('.').pop() })));
      load(detail).catch(failure => setError(failure.message));
      if (detail.drop) window.setTimeout(() => fire('mt-pick-at', detail.drop), 60);   // dropped from the library: the place is where it was let go
    };
    window.addEventListener('mt-part-work', open);
    return () => window.removeEventListener('mt-part-work', open);
  }, [load, close]);
  useEffect(() => { if (mode === 'inside' || mode === 'reach' || mode === 'links' || mode === 'missing') load(work).catch(failure => setError(failure.message)); }, [tools?.modules]);   // eslint-disable-line react-hooks/exhaustive-deps -- read again after a change
  const send = async (command, params, after) => {   // one at a time: a second click waits for the first to be in
    if (running.current) return null;
    running.current = true; setBusy(true); setError('');
    try {
      const result = await run.current(command, params);
      if (result?.summary) onNotice(result.summary);
      if (result?.class_path || result?.file) fire('mt-library-changed', { created_source_path: result.class_path || result.file });
      after?.(result);
      return result;
    } catch (failure) { setError(failure.message); return null; } finally { running.current = false; setBusy(false); }
  };
  const ontoKind = mode === 'onto' ? found?.targets?.find(row => row.text === form.target)?.kind : '';
  const mates = mode === 'copy' ? found?.mates || [] : [], asked = mates.filter(mate => mate.pick), nextMate = asked.find(mate => !targets[mate.name]);
  const clicking = (mode === 'place' && queue.length > 0) || (mode === 'onto' && Boolean(form.target) && ontoKind !== 'point') || (mode === 'copy' && Boolean(nextMate)) || (mode === 'replace' && lost.length > 0) || (mode === 'new' && Boolean(form.name.trim())) || (mode === 'reach' && Boolean(found?.parts?.length));
  useClicks(clicking, click => {
    if (mode === 'onto') { send('component.onto_layout', { name: work.name, target: form.target, at: click.at, way: click.way }, close); return; }
    if (mode === 'place') {
      const part = queue[at % queue.length];
      send('component.snap', { class: part.class, ...click }, () => { if (work.drop || placeDone(queue, at + 1)) close(); else setAt(at + 1); });
    } else if (mode === 'copy') {
      const next = { ...targets, [nextMate.name]: click };
      if (asked.every(mate => next[mate.name])) send('component.copy_mated', { name: work.name, targets: next }, () => setTargets({})).then(done => { if (!done) setTargets({}); });
      else setTargets(next);
    } else if (mode === 'replace') send('component.repick', { name: lost[0].mate, ...click }, () => setLost(rows => rows.slice(1)));
    else if (mode === 'reach') { if (!work.first) setWork({ ...work, first: click }); else send('component.reach', { name: work.name, part: form.part, mesh: work.first.mesh, at: work.first.at, onto: { mesh: click.mesh, at: click.at } }).then(() => setWork(row => row && { ...row, first: null })); }
    else if (mode === 'new') send('component.new_part', { ...form, name: form.name.trim(), ...click }, result => setWork({ mode: 'made', name: result.name, file: result.file }));
  }, close);
  if (!work || !tools) return null;
  const replace = () => send('component.replace', { name: work.name, class: queue[0]?.class || found.class, configuration }, result => { if (result.lost?.length) setLost(result.lost); else close(); });
  const own = queue[0] ? parts.find(part => part.class === queue[0].class)?.configurations : found?.configurations;
  const set = key => event => setForm(row => ({ ...row, [key]: event.target.value }));
  const size = (key, label) => <label>{label} <input inputMode="decimal" value={form[key]} onChange={set(key)} /> mm</label>;
  return createPortal(<div ref={float.ref} style={float.style} className={`edit-in-context part-work ${float.className}`} role="dialog" aria-label={TITLES[mode]}>
    <div className="edit-in-context-head" {...float.grip}><strong>{TITLES[mode]}{work.name && mode !== 'sub' ? `: ${work.name}` : ''}</strong>
      {float.foldButton}<button type="button" className="icon-button" title={t('Close (Esc)')} aria-label={t('Close')} onClick={close}><X size={14} /></button></div>
    {error && <p role="alert" className="three-group-error">{error}</p>}

    {mode === 'place' && <>
      <p className="dialog-hint" role="status">{placeWords(queue, at)}{queue.length > 0 && ' Esc stops.'}</p>
      {!work.classes?.length && <PartList several parts={parts} chosen={queue.map(row => row.class)} onChoose={part => { setAt(0); setQueue(rows => (rows.some(row => row.class === part.class) ? rows.filter(row => row.class !== part.class) : [...rows, part])); }} />}
      <p className="dialog-hint">{t('A pin goes in the hole you click, a block sits on the face. In empty space it is only placed. Alt-drag a part onto another to mate it later; Tab turns it round.')}</p></>}

    {mode === 'copy' && <>
      <p className="dialog-hint" role="status">{!found ? t('Reading the mates…') : nextMate ? `Click the new face for ${mateWords(nextMate)}${nextMate.face ? ` (now ${nextMate.face})` : ''}. Esc stops.` : mates.length ? t('These mates have no clicked face to change.') : t('{name} has no mates to copy.', { name: work.name })}</p>
      <ol className="part-work-steps">{mates.map(mate => <li key={mate.name} className={targets[mate.name] ? 'done' : ''}><code>{mate.name}</code> {mateWords(mate)}{targets[mate.name] ? t(', clicked') : !mate.pick ? t(', kept as it is') : ''}</li>)}</ol></>}

    {mode === 'replace' && (lost.length ? <>
      <p className="dialog-hint" role="status">{t('Click the face of')} {work.name} that {lost[0].mate} {t('now uses.')} {lost.length > 1 ? `${lost.length - 1} more after it.` : ''}</p>
      <ol className="part-work-steps">{lost.map(row => <li key={row.mate} title={row.why}><code>{row.mate}</code></li>)}</ol>
      <div className="row-actions"><button type="button" className="button" onClick={() => setLost(rows => rows.slice(1))}>{t('Leave this one off')}</button></div></> : <>
      <PartList parts={parts} chosen={[queue[0]?.class || found?.class].filter(Boolean)} onChoose={part => { setQueue([part]); setConfiguration(''); }} />
      {own?.length > 0 && <label>{t('Configuration')} <select value={configuration} onChange={event => setConfiguration(event.target.value)}><option value="">{t('As drawn')}</option>{own.map(row => <option key={row}>{row}</option>)}</select></label>}
      <div className="row-actions"><button type="button" className="button primary" disabled={busy || !found} onClick={replace}>{t('Replace')}</button></div></>)}

    {mode === 'onto' && found && (found.targets.length ? <>
      <label>{t('Place')} <select value={ontoKind ? form.target : ''} onChange={set('target')}><option value="" disabled>{t('Choose a point, line or plane')}</option>{found.targets.map(row => <option key={row.text} value={row.text}>{row.text} ({row.kind})</option>)}</select></label>
      <p className="dialog-hint" role="status">{!ontoKind ? t('{name} follows it when the layout changes.', { name: work.name }) : ontoKind === 'point' ? t('The origin of {name} goes on it.', { name: work.name }) : `Click the ${ontoKind === 'line' ? 'round' : 'flat'} face of ${work.name} that goes on it.`}</p>
      {ontoKind === 'point' && <div className="row-actions"><button type="button" className="button primary" disabled={busy} onClick={() => send('component.onto_layout', { name: work.name, target: form.target }, close)}>{t('Put it there')}</button></div>}</>
      : <p className="dialog-hint">{t('There is no layout here yet. Draw a sketch in this assembly, or put in a skeleton part.')}</p>)}

    {mode === 'inside' && found && (found.parts.length ? <form onSubmit={event => { event.preventDefault(); send('component.pose', { name: work.name, part: form.part, turn: form.turn, dx: form.dx, dy: form.dy, dz: form.dz }); }}>
      <p className="dialog-hint">{t('Only this {name} changes. The mates inside it hold.', { name: work.name })}</p>
      <label>{t('Part')} <select value={form.part} onChange={set('part')}>{found.parts.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}</select></label>
      <div className="part-work-sizes"><label>{t('Turn')} <input inputMode="decimal" value={form.turn} onChange={set('turn')} /> deg</label>{size('dx', 'X')}{size('dy', 'Y')}{size('dz', 'Z')}</div>
      <div className="row-actions"><button type="submit" className="button primary" disabled={busy}>{t('Move')}</button>
        <button type="button" className="button" disabled={busy || !found.parts.find(row => row.name === form.part)?.moved} title={t('Back to where its own file puts it')} onClick={() => send('component.pose', { name: work.name, part: form.part, reset: true })}>{t('Put back')}</button></div></form>
      : <p className="dialog-hint">{t('No mate inside {name} holds a part, so there is nothing to move along. Mate its parts in its own file first.', { name: work.name })}</p>)}

    {mode === 'reach' && found && (found.parts.length ? <>
      <label>{t('Part')} <select value={form.part} onChange={event => { set('part')(event); setWork({ ...work, first: null }); }}>{found.parts.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}</select></label>
      <p className="dialog-hint" role="status">{work.first ? t('Click the face it goes to, on a part outside.') : t('Click the face of {part} that must meet another part.', { part: form.part })} {t('Esc stops.')}</p>
      <p className="dialog-hint">{t('Only {part} moves, as far as its own mates let it. The parts it is mated to do not move to help it.', { part: form.part })}</p>
      <div className="row-actions"><button type="button" className="button" disabled={busy || !found.parts.find(row => row.name === form.part)?.reaches} title={t('Take this mate away')} onClick={() => send('component.reach', { name: work.name, part: form.part, reset: true })}>{t('Put back')}</button></div></>
      : <p className="dialog-hint">{t('No mate inside {name} holds a part, so there is nothing to move along. Mate its parts in its own file first.', { name: work.name })}</p>)}

    {mode === 'made' && <><p className="dialog-hint" role="status">{t('{name} is in its place. Its file has the first sketch.', { name: work.name })}</p>
      <div className="row-actions"><button type="button" className="button primary" onClick={() => { const { name } = work; close(); startPartWork({ mode: 'edit-here', name }); }}>{t('Edit here')}</button>
        <button type="button" className="button" onClick={() => { const { file } = work; close(); fire('mt-open-model', { path: file }); }}>{t('Open alone')}</button>
        <button type="button" className="button" onClick={() => setWork({ mode: 'new' })}>{t('Another one')}</button></div></>}

    {mode === 'new' && <>
      <p className="dialog-hint" role="status">{form.name.trim() ? t('Click the face it starts on.') : t('Name the part, then click the face it starts on.')}</p>
      <label>{t('Name')} <input autoFocus value={form.name} onChange={set('name')} /></label>
      <label>{t('First shape')} <select value={form.shape} onChange={set('shape')}><option value="rectangle">{t('Rectangle')}</option><option value="circle">{t('Circle')}</option></select></label>
      <div className="part-work-sizes">{size('width', form.shape === 'circle' ? 'Diameter' : 'Width')}{form.shape !== 'circle' && size('depth', 'Depth')}{size('height', 'Height')}</div></>}

    {mode === 'block' && found && <BlockParts rows={found.blocks.filter(row => !work.sketch || row.sketch === work.sketch)} busy={busy} onMake={params => send('component.from_block', params, close)} />}

    {(mode === 'sub' || mode === 'saveout') && <form onSubmit={event => { event.preventDefault(); send(mode === 'sub' ? 'component.make_subassembly' : 'component.save_out', { class_name: form.name.trim(), ...(mode === 'sub' ? { names: work.names } : { name: work.name }) }, close); }}>
      <p className="dialog-hint">{mode === 'sub' ? t('{value} and the mates between them go into a file of their own.', { value: work.names.join(', ') }) : t('The steps that make only this body go with it.')}</p>
      <label>{t('Name')} <input autoFocus value={form.name} onChange={set('name')} /></label>
      <div className="row-actions"><button type="submit" className="button primary" disabled={busy || !form.name.trim()}>{mode === 'sub' ? t('Make') : t('Save')}</button></div></form>}

    {mode === 'links' && found && (found.links?.length ? <>
      <table className="parameter-table"><tbody>{found.links.map(row => { const which = { name: row.name, input: row.input }; return <tr key={`${row.name}.${row.input}`}>
        <td><code>{row.name}.{row.input}</code></td><td className="used-by" title={linkWords(row)}>{row.says && row.state !== 'frozen' ? row.says : linkWords(row)}</td>
        <td className="row-actions">
          <button type="button" className="button" disabled={busy || !row.can_freeze} title={row.can_freeze ? (row.state === 'frozen' ? t('Follow the other part again') : t('Keep the value it has now')) : t('It reads a body: break it instead')}
            onClick={() => send(row.state === 'frozen' ? 'links.thaw' : 'links.freeze', which)}>{row.state === 'frozen' ? t('Unfreeze') : t('Freeze')}</button>
          <button type="button" className="button" disabled={busy || !row.can_break} title={row.can_break ? t('Take the link out; the value stays') : t('It needs a body: give another one first')} onClick={() => send('links.break', which)}>{t('Break')}</button></td></tr>; })}</tbody></table>
      <div className="row-actions"><button type="button" className="button" disabled={busy || !found.links.some(row => row.state === 'live' && row.can_freeze)} onClick={() => send('links.freeze', {})}>{t('Freeze all')}</button>
        <button type="button" className="button" disabled={busy || !found.links.some(row => row.state === 'frozen')} onClick={() => send('links.thaw', {})}>{t('Unfreeze all')}</button></div></>
      : <p className="dialog-hint">{t('No part reads a size or a point of another part.')}</p>)}

    {mode === 'size-input' && found && <PartSizeInput name={work.name} sizes={found.sizes} file={found.file} busy={busy} onMake={params => send('component.make_input', params, close)} />}
    {mode === 'mates' && !found && !error && <p className="dialog-hint" role="status">{t('Looking at the parts that touch. A large assembly takes a minute.')}</p>}
    {mode === 'mates' && found && <FoundMates found={found} added={added} ticks={ticks} onTicks={setTicks} busy={busy} onAdd={() => send('component.add_found_mates', { mates: [...ticks] }, setAdded)}
      onAgain={() => { setFound(null); setAdded(null); setError(''); load(work).catch(failure => setError(failure.message)); }} onClose={close} onOpen={path => { close(); fire('mt-open-model', { path }); }} />}
    {mode === 'missing' && found && (found.missing?.length ? found.missing.map(row => <section key={row.name}>
      <p className="dialog-hint"><strong>{row.name}</strong> {t('is left out:')} {row.why} (<code>{row.class}</code>).</p>
      {row.inside ? <p className="dialog-hint">{t('Open {inside} to put it right.', { inside: row.inside })}</p> : <><PartList parts={[...parts].sort((a, b) => row.suggestions.includes(b.class) - row.suggestions.includes(a.class))} chosen={queue.map(part => part.class)} onChoose={part => setQueue([part])} />
        <div className="row-actions"><button type="button" className="button primary" disabled={busy || !queue.length} onClick={() => send('component.find_part', { name: row.name, class: queue[0].class }, () => setQueue([]))}>{t('Use this part')}</button></div></>}</section>)
      : <p className="dialog-hint">{t('Every part file is there.')}</p>)}
    {busy && <p className="dialog-hint" role="status">{t('Working…')}</p>}
  </div>, document.body);
}

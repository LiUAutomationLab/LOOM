// Blocks in the sketch editor (audit SK-114, SK-115, SK-030, SK-139): the Insert shape list, the bar while a block is open, and what the ribbon and the
// right-click menu ask. What happens to the sketch is in sketchBlocks.js.
import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { escCloses } from '../dialogEscape.js';
import { blockParts, blocksOf, bringShape, changeCopy, closeBlock, copiesOf, copyOf, dropBlock, explodeCopy, freshBlockName, insertCopy, likelyBase, makeBlock, openBlock, ownShapes, pictureOfCopy, readCopy, shapeToSave } from './sketchBlocks.js';
import { toPlace } from './blockText.js';
import './sketchBlocks.css';
import { t } from '../i18n/index.js';

const GROUPS = ['This sketch', 'This file', 'My shapes', 'Ready shapes'];

function Picture({ shape }) {
  if (!shape.path) return <span className="sk-shape-none" title={shape.problem || ''}>{shape.problem ? t('Not usable') : t('No picture')}</span>;
  const [u, v, w, h] = shape.box, edge = (Math.max(w, h) || 1) * 0.08;
  return <svg viewBox={`${u - edge} ${v - edge} ${w + 2 * edge} ${h + 2 * edge}`} aria-hidden="true"><path d={shape.path} /></svg>;
}

// The list: pick a shape, set its sizes, then click where it goes.
export function ShapeDialog({ shapes, problem, onPlace, onDrop, onClose }) {
  const [picked, setPicked] = useState(null), [sizes, setSizes] = useState({}), [turn, setTurn] = useState('0'), [scale, setScale] = useState('1');
  const shape = shapes.find(row => row.key === picked) || null, wrong = !shape ? '' : !Number.isFinite(Number(turn)) ? 'The turn is a number of degrees.' : !(Number(scale) > 0) ? 'The scale is a number above 0.' : '';
  const place = event => { event?.preventDefault(); if (shape && !wrong && !shape.problem) onPlace(shape, { sizes, turn: Number(turn), scale: Number(scale) }); };
  return <div className="modal-backdrop" onPointerDown={event => event.stopPropagation()} onKeyDown={event => { escCloses(event); event.stopPropagation(); }}>
    <form className="modal p6-dialog" role="dialog" aria-label={t('Insert shape')} onSubmit={place}>
      <div className="modal-heading"><h2>{t('Insert shape')}</h2></div>
      <div className="modal-body p6-form">
        <div className="sk-shapes">{GROUPS.map(group => { const rows = shapes.filter(row => row.group === group); return rows.length > 0 && <section key={group} aria-label={group}>
          <h3>{group}</h3>
          <div>{rows.map(row => <button type="button" key={row.key} className="sk-shape" aria-pressed={row.key === picked} disabled={Boolean(row.problem)} title={row.problem || row.title}
            onClick={() => { setPicked(row.key); setSizes({}); }}><Picture shape={row} /><span>{row.title}</span></button>)}</div>
        </section>; })}</div>
        {problem && <p role="alert">{problem}</p>}
        {shape?.sizes.map(size => <label key={`${shape.key}:${size.name}`}>{size.name.replace(/_/g, ' ')}<input value={sizes[size.name] ?? size.value} onChange={event => setSizes({ ...sizes, [size.name]: event.target.value })} /></label>)}
        {shape && <><label>{t('Turn (degrees)')}<input value={turn} onChange={event => setTurn(event.target.value)} /></label><label>{t('Scale')}<input value={scale} onChange={event => setScale(event.target.value)} /></label></>}
        {wrong && <p role="alert">{wrong}</p>}
        <div className="p6-buttons">{shape?.copies === 0 && <button type="button" className="button" title={t('No copy uses this block')} onClick={() => onDrop(shape.name)}>{t('Delete block')}</button>}<button type="button" className="button" onClick={onClose}>{t('Cancel')}</button><button className="button primary" disabled={!shape || Boolean(wrong)}>{t('Place it')}</button></div>
      </div>
    </form>
  </div>;
}

export function BlockBar({ editing, copies, onDone, onCancel }) {
  return <div className="sk-block-bar" role="status" aria-label={t('Block open')}><span>{t('Block')} <b>{editing.name}</b>: {copies} {copies === 1 ? t('copy follows') : t('copies follow')}</span>
    <button type="button" className="sk-pill" onClick={onCancel}>{t('Cancel')}</button><button type="button" className="sk-pill done" onClick={onDone}>{t('Done')}</button></div>;
}

// The right-click items for a copy (`target`: what was clicked), or for a selection that can be a block.
export function blockMenu(model, target, edges = []) {
  const copy = target && copyOf(model, target.name), run = (name, arg) => ({ type: 'action', name: 'block', arg: { name, copy: arg } });
  if (!copy) return edges.length > 1 && !edges.some(edge => model.items.find(item => item.name === edge.name)?.linkedStatement) ? [{ id: 'make-block', label: 'Make block', icon: 'Component', run: run('make') }] : [];
  const row = readCopy(copy.text), linked = Boolean(copy.linkedStatement);
  return [{ id: 'block', label: linked ? 'Derived sketch' : `Block ${row.block}`, icon: 'Component', children: [
    ...(linked ? [{ id: 'block-unlink', label: 'Unlink from its sketch', run: run('unlink', row.name) }] : [
      { id: 'block-edit', label: 'Edit block', run: run('edit', row.name) }, { id: 'block-another', label: 'Insert another', run: run('another', row.name) }]),
    { id: 'block-place', label: 'Turn and scale', run: run('place', row.name) },
    { id: 'block-hold', label: row.fixed ? 'Let it move' : 'Hold it in place', run: run('hold', row.name) },
    ...(linked ? [] : [{ id: 'block-explode', label: 'Explode this copy', run: run('explode', row.name) }, { id: 'block-save', label: 'Save as my shape', run: run('save', row.name) }])] }];
}

// What the editor needs of all this. `ctx`: its state and setters, as they are when a command runs.
export function useBlocks(ctx) {
  const { live, commit, setAsk, setProblem, setInferred, setTool, setSelection, api, values, unlink } = ctx;
  const [open, setOpen] = useState(false), [known, setKnown] = useState({ rows: [], problem: '' });
  const request = (command, params) => api('/api/library/command', { method: 'POST', body: JSON.stringify({ command, params, source: ctx.modelSource || '', source_path: ctx.sourcePath || '' }) });
  useEffect(() => {
    if (!open) return undefined;
    let active = true;
    request('sketch.shapes', ctx.session.name ? { sketch: ctx.session.name } : {}).then(data => active && setKnown({ rows: data.shapes, problem: '' })).catch(failure => active && setKnown({ rows: [], problem: failure.message }));
    return () => { active = false; };
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shapes = useMemo(() => !open ? [] : [...ownShapes(live.current.model, pictureOfCopy(live.current.model, live.current.solved?.samples || {})).filter(row => row.name !== live.current.model.editing?.name), ...known.rows].map((row, at) => ({ ...row, key: `${row.group}:${at}:${row.name}` })), [open, known]);   // eslint-disable-line react-hooks/exhaustive-deps
  // The next clicks each put one copy in. The shape comes into the sketch with the first; undoing that one brings it again.
  const startPlacing = (shape, { sizes = {}, turn = 0, scale = 1 }) => {
    let name = null;
    toPlace.now = (model, at) => {
      const there = name && blocksOf(model).some(row => row.name === name), brought = there ? { model, name } : bringShape(model, shape, sizes);
      name = brought.name;
      return insertCopy(brought.model, name, at.world, { turn, scale, on: at.point }).model;
    };
    setOpen(false); setProblem(''); setTool('place-block');
  };
  const boxAt = () => ({ x: Math.max(20, ctx.size.w / 2 - 130), y: 120 });
  const make = () => {
    const model = live.current.model, keys = [...ctx.selection], names = keys.filter(key => /^[ep]:/.test(key)).map(key => key.slice(2)), parts = blockParts(model, names);
    if (!names.length || parts.error) { setProblem(parts.error && names.length ? parts.error : 'Select the lines of the block first: choose Select, then drag a box round them.'); return; }
    const points = [...new Set(parts.points)], chosen = keys.filter(key => key.startsWith('p:')).map(key => key.slice(2)).filter(name => points.includes(name));
    const fields = [{ key: 'name', label: 'Name', value: freshBlockName(model, 'block_1') }, ...(parts.base || !points.length ? [] : [{ key: 'base', label: 'Base point', type: 'select', value: chosen.length === 1 && names.length > 1 ? chosen[0] : likelyBase(model, parts), options: points.map(name => [name, name]) }])];
    setAsk({ ...boxAt(), title: 'Make block', fields, finish: (now, answers) => {
      const made = makeBlock(now, names, String(answers.name).trim(), answers.base || null);
      if (made.error) return made;
      setSelection(new Set()); setInferred(`Made block ${String(answers.name).trim()}. Insert shape puts in more copies; right-click a copy to edit the block.`);
      return made.model;
    } });
  };
  const edit = name => {
    const before = live.current.model, next = openBlock(before, name);
    if (!next) return;
    setSelection(new Set()); setTool('select'); commit({ ...next, editing: { ...next.editing, before } }); ctx.fitSoon();
  };
  const done = () => {
    const model = live.current.model;
    if (live.current.solved && !live.current.solved.solved) { setProblem('Fix the conflicting relations in the block first.'); return; }
    const closed = closeBlock(model);
    if (closed.error) { setProblem(closed.error); return; }
    setSelection(new Set()); setTool('select'); commit(closed.model); ctx.fitSoon();
    setInferred(closed.copies === 1 ? 'The copy is changed.' : `${closed.copies} copies are changed.`);
  };
  const cancel = () => { const before = live.current.model.editing?.before; if (before) { setSelection(new Set()); setTool('select'); commit(before); ctx.fitSoon(); } };
  const selectedCopy = () => { const names = [...ctx.selection].map(key => key.slice(2)), found = new Set(names.map(name => copyOf(live.current.model, name)).filter(Boolean)); return found.size === 1 ? readCopy([...found][0].text).name : null; };
  const save = async block => {
    const model = live.current.model;
    try { const made = await request('sketch.save_shape', shapeToSave(model, block, values)); setInferred(`Saved ${block} as your shape: ${made.path}.`); } catch (failure) { setProblem(failure.message); }
  };
  const act = (name, copy = selectedCopy()) => {
    const model = live.current.model, item = copy && copyOf(model, copy), row = item && readCopy(item.text);
    if (name === 'make') { make(); return true; }
    if (name === 'insert') { setOpen(true); return true; }
    if (!row) { setProblem('Click a copy of a block first.'); return true; }
    if (item.linkedStatement && ['edit', 'explode', 'save', 'another'].includes(name)) { setProblem('This is a derived sketch: it follows its source. Unlink it first, or change the source.'); return true; }
    if (name === 'edit') { if (model.editing) setProblem('A block is open. Press Done first.'); else edit(row.block); }
    else if (name === 'another') startPlacing({ name: row.block, group: 'This sketch', sizes: [], statements: [] }, { turn: row.turn, scale: row.scale });
    else if (name === 'explode') {
      const next = explodeCopy(model, copy);
      if (next === model) setProblem('This copy cannot be written out yet: the sketch has to solve first.');
      else { commit(next); setSelection(new Set()); setInferred(`${copy} is plain lines now: ${copiesOf(next, row.block).length} other ${copiesOf(next, row.block).length === 1 ? 'copy stays' : 'copies stay'}. Sizes and rules of the block it could not keep are left out.`); }
    } else if (name === 'hold') { commit(changeCopy(model, copy, { fixed: !row.fixed })); setInferred(row.fixed ? `${copy} can move now.` : `${copy} is held where it is.`); }
    else if (name === 'place') setAsk({ ...boxAt(), title: `Copy ${copy}`, fields: [{ key: 'turn', label: 'Turn (degrees)', value: String(Number(row.turn.toFixed(4))) }, { key: 'scale', label: 'Scale', value: String(row.scale) }],
      finish: (now, answers) => { const turn = Number(answers.turn), scale = Number(answers.scale); return Number.isFinite(turn) && scale > 0 ? changeCopy(now, copy, { turn, scale }) : { error: 'The turn is a number of degrees and the scale a number above 0.' }; } });
    else if (name === 'save') save(row.block);
    else if (name === 'unlink') unlink(copy);
    return true;
  };
  const commands = { 'make-block': 'make', 'insert-shape': 'insert', 'edit-block': 'edit', 'explode-block': 'explode' };
  const editing = live.current?.model?.editing || ctx.model.editing;
  return { act, done, cancel, editing, command: name => (commands[name] ? act(commands[name]) : false),
    view: <>{editing && <BlockBar editing={editing} copies={copiesOf({ items: editing.outer }, editing.name).length} onDone={done} onCancel={cancel} />}
      {open && createPortal(<ShapeDialog shapes={shapes} problem={known.problem} onPlace={startPlacing} onDrop={name => { const out = dropBlock(live.current.model, name); setOpen(false); if (out.error) setProblem(out.error); else { commit(out.model); setInferred(`Deleted block ${name}.`); } }} onClose={() => setOpen(false)} />, document.body)}</> };
}

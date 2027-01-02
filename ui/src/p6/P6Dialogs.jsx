import React, { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, Check, Link2, Plus, RotateCcw, Save, Trash2, Unlink, X } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { solidNameOf } from '../solidName.js';
import { FACE_FINISHES } from '../faceFinish.js';
import { exportUrl } from '../actions.js';
import { downloadFile } from '../downloadFile.js';
import './p6.css';
import { paintBindings, paintableModules } from './paintBindings.js';
import { runAtMarker } from '../historyMarker.js';
import { amountText, explodeFrames, explodeStepRows, reorderedSteps } from './explodePlay.js';
import FlatExportDialog from './FlatExportDialog.jsx';
import SheetFlatPanel from '../SheetFlatPanel.jsx';
import LineListDialog from '../LineListDialog.jsx';
import ExplodedPanel from './ExplodedPanel.jsx';
import { CopyDesignDialog, OpenPartsDialog, PackDialog, UsedInDialog } from './ModelFiles.jsx';
import { drawFabrication } from '../drawingStage.js';
import { BuildDialog, StepsDialog, CamDialog, PackagingDialog, PreviewDialog, PrintDialog, ShopDialog } from './ProductionDialogs.jsx';

const PLAY_PAUSE_MS = 700;   // how long each frame of an exploded view's Play stays on screen

// The Manage, Sheet, Plastic and Make ribbon dialogs that are not a feature panel (work package P6). Each opens on an `mt-action`:
//   rules:profiles                         the sizes Structural member offers, the company's own with them (User Library/Specs/frame_profiles.json)
//   rules:sheet, rules:plastic             view, edit, add and delete the sheet metal or plastic rules (User Library/Specs/<pack>.json)
//   manage:checkpoint, manage:restore      save a version of the open model's project; open an older version of the model as a draft
//   manage:links                           the files the model reads: update (rebuild) or break (read a frozen copy) a link
//   manage:pack, manage:copy-design, manage:used-in   the files behind a model (ModelFiles.jsx): target {path}, or the open model
//   manage:appearance, manage:material     a colour for a face (or the whole part), a material for a part: target {module, point} from the
//                                          right-click menu, or the part picked in the dialog
//   manage:validate-materials, manage:export-library   the materials check and the design library zip (no model needed)
//   make:slicer                            the model as 3MF, opened in the slicer on this machine (or downloaded)
//   make:shop, rules:shop                  the shop and the number of products the outputs are for; the shop profiles (Specs/shop.json)
//   make:steps                             the work steps: each part made, then how the parts go together, with the tools
//   make:build                             the product table: every part, made or bought, its process and stock
//   make:cam, make:preview, make:print     milling options with the toolpath; an output shown before it is saved; the 3D print file and figures
//   packaging:container                    capacity, pallet count and portions of a container (target {focus})
//   sheet:flat-export                      the flat-pattern DXF with its options (layers, curves, names, bend notes, form marks, a file per part)
//   pipes:lines                            the line list of a P&ID read from a spreadsheet and compared with the pipes
//   sheet:flat-view                        the parts drawn flat beside the 3D view, with the bend list (audit SM-012)
const MODEL_ACTIONS = new Set(['make:build', 'make:steps', 'make:cam', 'make:preview', 'make:print', 'packaging:container', 'pipes:lines', 'manage:checkpoint', 'manage:restore', 'manage:links', 'manage:exploded', 'manage:pcb-sketch', 'manage:appearance', 'manage:material', 'make:slicer', 'sheet:flat-export', 'sheet:flat-view']);
const FILE_ACTIONS = { 'manage:pack': PackDialog, 'manage:copy-design': CopyDesignDialog, 'manage:used-in': UsedInDialog, 'manage:open-parts': OpenPartsDialog };
const OWN = new Set([...Object.keys(FILE_ACTIONS), 'make:shop', 'rules:shop', 'rules:sheet', 'rules:plastic', 'rules:profiles', 'manage:validate-materials', 'manage:export-library', ...MODEL_ACTIONS]);
const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body) });
const projectOf = path => (/^User Library\/([^/]+)\//.exec(path || '') || [])[1] || '';
const mm = value => `${Math.round(value * 1e9) / 1e6} mm`;

export default function P6Dialogs({ sourcePath, unsaved = false, tools, onDraft, notify, fail }) {
  const [open, setOpen] = useState(null);
  useEffect(() => {
    const on = event => {
      const action = event.detail?.action || '';
      if (action === 'make:fabdrawing') { if (sourcePath) drawFabrication(sourcePath); else fail(['Open a model first.']); return; }   // no dialog: the drawing opens in Documents
      if (!OWN.has(action)) return;
      if (MODEL_ACTIONS.has(action) && (!sourcePath || !tools)) { fail(['Open a model first.']); return; }
      if (FILE_ACTIONS[action] && !event.detail?.target?.path && !sourcePath) { fail(['Open a model first.']); return; }
      setOpen({ action, target: event.detail?.target || null, at: Date.now() });
    };
    window.addEventListener('mt-action', on);
    return () => window.removeEventListener('mt-action', on);
  }, [sourcePath, tools, notify, fail]);
  if (!open) return null;
  const close = () => setOpen(null);
  const shared = { sourcePath, tools, onClose: close, notify, fail, onDraft, target: open.target };
  if (open.action === 'manage:validate-materials' || open.action === 'manage:export-library') return <LibraryExportDialog key={open.action} materials={open.action === 'manage:validate-materials'} {...shared} />;
  if (open.action === 'rules:sheet') return <RulesDialog pack="sheet_rules" title="Sheet metal rules" {...shared} />;
  if (open.action === 'rules:plastic') return <RulesDialog pack="plastic_rules" title="Plastic rules" {...shared} />;
  if (open.action === 'rules:profiles') return <RulesDialog pack="frame_profiles" title="Profile sizes" {...shared} />;
  if (open.action === 'rules:shop') return <RulesDialog pack="shop" title="Shop profiles" {...shared} />;
  if (open.action === 'make:shop') return <ShopDialog Frame={Frame} {...shared} />;
  if (open.action === 'make:steps') return <StepsDialog key={open.at} Frame={Frame} unsaved={unsaved} {...shared} />;
  if (open.action === 'make:build') return <BuildDialog key={open.at} Frame={Frame} unsaved={unsaved} {...shared} />;
  if (open.action === 'make:cam') return <CamDialog Frame={Frame} {...shared} />;
  if (open.action === 'make:preview') return <PreviewDialog key={open.at} Frame={Frame} {...shared} />;
  if (open.action === 'make:print') return <PrintDialog Frame={Frame} {...shared} />;
  if (open.action === 'packaging:container') return <PackagingDialog key={open.at} Frame={Frame} {...shared} />;
  if (open.action === 'manage:checkpoint' || open.action === 'manage:restore') return <CheckpointDialog restore={open.action === 'manage:restore'} {...shared} />;
  const FileDialog = FILE_ACTIONS[open.action];
  if (FileDialog) return <FileDialog key={`${open.action}${open.at}`} path={open.target?.path || sourcePath} {...shared} />;
  if (open.action === 'manage:links') return <LinksDialog {...shared} />;
  if (open.action === 'manage:exploded') return open.target?.built ? <ExplodedViews {...shared} /> : <ExplodedPanel key={`${sourcePath}${open.at}`} {...shared}
    builtSteps={(tools?.modules || []).filter(row => /\.ExplodeSolids?$/.test(row.class)).length} onBuiltSteps={() => setOpen({ action: open.action, target: { built: true }, at: Date.now() })} />;
  if (open.action === 'manage:pcb-sketch') return <PcbLayerSketch {...shared} />;
  if (open.action === 'make:slicer') return <SlicerDialog {...shared} />;
  if (open.action === 'sheet:flat-export') return <FlatExportDialog {...shared} />;      // audit SM-014
  if (open.action === 'pipes:lines') return <LineListDialog key={sourcePath} {...shared} />;      // audit TR-115
  if (open.action === 'sheet:flat-view') return <SheetFlatPanel key={sourcePath} {...shared} />;      // audit SM-012
  return <PaintDialog material={open.action === 'manage:material'} {...shared} />;
}

function PcbLayerSketch({ tools, onClose, notify }) {
  const layers = (tools.modules || []).filter(row => row.class === 'Geometry.Import.PcbFromGerber').flatMap(row =>
    ['copper', 'copperBottom', 'silk', 'silkBottom', 'mask', 'maskBottom'].flatMap(key => {
      let path;
      try { path = JSON.parse(row.bindings?.[key] || '""'); } catch { return []; }
      return path ? [{ label: row.name + ' · ' + key, path, height: key.endsWith('Bottom') ? '0 mm' : row.bindings?.thickness || '1.6 mm' }] : [];
    }));
  const [file, setFile] = useState(layers[0]?.path || ''), [height, setHeight] = useState(layers[0]?.height || '0 mm');
  const [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const insert = async () => {
    setBusy(true); setProblem('');
    try { await tools.run('pcb.layer_sketch', { path: file, height }); notify('Added an editable Gerber layer sketch.'); onClose(); }
    catch (failure) { setProblem(failure.message); } finally { setBusy(false); }
  };
  return <Frame title="PCB layer sketch" onClose={onClose}>
    {layers.length > 0 && <label>Board layer<select defaultValue="0" onChange={event => { const layer = layers[Number(event.target.value)]; setFile(layer.path); setHeight(layer.height); }}>
      {layers.map((layer, i) => <option key={layer.label} value={i}>{layer.label}</option>)}</select></label>}
    <label>Gerber layer path<input value={file} onChange={event => setFile(event.target.value)} /></label>
    <label>Sketch height<input value={height} onChange={event => setHeight(event.target.value)} /></label>
    {problem && <p role="alert">{problem}</p>}
    <button type="button" className="button primary" disabled={busy || !file.trim()} onClick={insert}>Create layer sketch</button>
  </Frame>;
}

function ExplodedViews({ tools, onClose }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [playing, setPlaying] = useState('');
  const rows = (tools.modules || []).filter(row => /\.ExplodeSolids?$/.test(row.class));
  async function change(command, args) {
    setBusy(true); setError('');
    try { await tools.run(command, args); } catch (failure) { setError(failure.message); } finally { setBusy(false); }
  }
  // the step list (Audit AS-022, 2026-12-09): in the order the steps open; select, reorder, edit how far and how much it turns, delete
  // several edits in one go: each runs on the text the one before it made (`from`). Without it every edit is posted with the draft as the
  // window last drew it, so each one undoes the one before and only the last lands (found 2026-12-09: a step moved down left two steps 2).
  async function editInTurn(edits, group) {
    let from;
    for (const [name, bindings] of edits) {
      const result = await tools.run('module.edit', { name, bindings }, { group, ...(from !== undefined ? { from } : {}) });
      if (typeof result?.source === 'string') from = result.source;
    }
  }
  const steps = explodeStepRows(rows), byName = Object.fromEntries(rows.map(row => [row.name, row]));
  const [selected, setSelected] = useState('');
  const select = name => { setSelected(name); window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name, part: true } })); };
  async function reorder(name, delta) {
    const edits = Object.entries(reorderedSteps(rows, name, delta));
    if (!edits.length) return;
    const group = `explode-order-${Date.now()}`;
    setBusy(true); setError('');
    try { await editInTurn(edits, group); }
    catch (failure) { setError(failure.message); } finally { setBusy(false); }
  }
  const commit = (name, how, text) => {
    const value = amountText(text, how);
    if (value === null) { setError(how === 'factor' ? 'Type a number for the factor (0.5 moves it half its distance from the centre again).' : `Type the ${how === 'turn' ? 'turn in deg' : 'distance in mm'}.`); return; }
    change('module.edit', { name, bindings: how === 'turn' ? { turn: value } : { [how]: value } });
  };
  // Play (audit AS-022): each frame is applied as one preview group, shown for a moment, and the group is taken back at the end, so the
  // file is as it was and nothing is left in the undo history
  const frames = explodeFrames(rows);
  async function play() {
    const group = `explode-play-${Date.now()}`;
    setBusy(true); setError('');
    try {
      for (const [index, frame] of frames.entries()) {
        setPlaying(`${index + 1} of ${frames.length}`);
        await editInTurn(Object.entries(frame), group);
        await new Promise(resolve => window.setTimeout(resolve, PLAY_PAUSE_MS));
      }
    } catch (failure) { setError(failure.message); }
    finally { tools.revert?.(group); setPlaying(''); setBusy(false); }
  }
  return <Frame title="Exploded steps built into the model" onClose={onClose}>
    {error && <p role="alert">{error}</p>}
    {frames.length > 1 && <p><button type="button" className="button" title="Opens the view step by step, then puts it back as it is in the file" disabled={busy} onClick={play}>{playing ? `Playing ${playing}` : 'Play'}</button></p>}
    {rows.length ? <table className="parameter-table explode-steps"><thead><tr><th>Step</th><th>Feature</th><th>Moves</th><th>Turns</th><th>Shown</th><th>Trail</th><th /></tr></thead><tbody>
      {steps.map((step, index) => { const row = byName[step.name]; return <tr key={step.name} className={selected === step.name ? 'selected' : ''}>
        <td>{step.step >= 1 ? step.step : 'all'}</td>
        <td><button type="button" className="link-button" title="Select the part this step moves" onClick={() => select(step.name)}>{step.name}</button></td>
        <td><StepAmount label={`${step.name} ${step.how}`} value={step.amount} disabled={busy} onCommit={text => commit(step.name, step.how, text)} /></td>
        <td>{step.turns ? <StepAmount label={`${step.name} turn`} value={step.turn} disabled={busy} onCommit={text => commit(step.name, 'turn', text)} /> : null}</td>
        {['shown', 'trail'].map(key =>
        <td key={key}><input type="checkbox" aria-label={row.name + ' ' + key} checked={row.bindings?.[key] !== 'false'} disabled={busy}
          onChange={event => change('module.edit', { name: row.name, bindings: { [key]: String(event.target.checked) } })} /></td>)}
        <td className="explode-step-actions">
          <button type="button" className="icon-button" title="Earlier: open this step before the one above" aria-label={`Move ${step.name} up`} disabled={busy || index === 0} onClick={() => reorder(step.name, -1)}><ArrowUp size={14} /></button>
          <button type="button" className="icon-button" title="Later: open this step after the one below" aria-label={`Move ${step.name} down`} disabled={busy || index === steps.length - 1} onClick={() => reorder(step.name, 1)}><ArrowDown size={14} /></button>
          <button type="button" className="button" disabled={busy} onClick={() => change('module.delete', { name: row.name })}>Delete</button></td></tr>; })}
    </tbody></table> : <p>No exploded steps in this model.</p>}
    {rows.length > 0 && <p className="dialog-hint">Click a step to edit it in the 3D view. <InfoTip about="editing a step">The click selects its part. The Move triad then edits that step: R turns, T moves.</InfoTip></p>}
  </Frame>;
}

// One value of a step (how far it moves, its factor or its turn): typed, written on Enter or when the box is left (Audit AS-022, 2026-12-09)
function StepAmount({ label, value, disabled, onCommit }) {
  const [text, setText] = useState(value);
  useEffect(() => { setText(value); }, [value]);
  const commit = () => { if (text.trim() !== value) onCommit(text); };
  return <input className="explode-step-amount" aria-label={label} value={text} disabled={disabled} spellCheck={false} onChange={event => setText(event.target.value)} onBlur={commit}
    onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); commit(); } else if (event.key === 'Escape') setText(value); }} />;
}

function LibraryExportDialog({ materials, onClose, notify, fail }) {
  const [format, setFormat] = useState('designlibrary'), [material, setMaterial] = useState('');
  const [names, setNames] = useState([]), [problem, setProblem] = useState('');
  useEffect(() => {
    if (materials) api('/api/materials').then(result => setNames(result.materials.map(row => row.name))).catch(error => setProblem(error.message));
  }, [materials]);
  function download() {
    const filename = materials ? 'materials_check.csv' : format === 'designlibrary' ? 'design_library.zip' : 'design_library.json';
    downloadFile(exportUrl('', materials ? 'materialcheck' : format, material ? { material } : {}), filename, { notify, fail: message => fail([message]) });
    onClose();
  }
  return <Frame title={materials ? 'Validate physical material data' : 'Export design library'} onClose={onClose}>
    {materials ? <label>Material card<select value={material} onChange={event => setMaterial(event.target.value)}>
      <option value="">All materials</option>{names.map(name => <option key={name}>{name}</option>)}</select></label>
      : <label>Format<select value={format} onChange={event => setFormat(event.target.value)}>
        <option value="designlibrary">ZIP</option><option value="designlibraryjson">JSON</option></select></label>}
    {problem && <p role="alert">{problem}</p>}
    <button type="button" className="button primary" onClick={download}>{materials ? 'Download validation CSV' : 'Download library'}</button>
  </Frame>;
}

async function sendToSlicer(sourcePath, notify, fail, slicer = '', format = '3mf') {
  notify(`Writing the model as ${format.toUpperCase()} for the slicer…`);
  try {
    const result = await post('/api/p6/slicer', { source_path: sourcePath, ...(slicer ? { slicer } : {}), ...(format !== '3mf' ? { format } : {}) });
    notify(result.done);
    if (!result.slicer) downloadFile(exportUrl(sourcePath, format === 'stl' ? 'stlbinary' : '3mf'), `${sourcePath.split('/').pop().replace(/\.mt$/, '')}.${format}`, { notify, fail: message => fail([message]) });
  } catch (failure) { fail([failure.message]); }
}

// Send to slicer: which slicer (those found on this machine) and which file (3MF keeps colours and one object per part; STL for any slicer).
function SlicerDialog({ sourcePath, onClose, notify, fail }) {
  const [found, setFound] = useState(null), [slicer, setSlicer] = useState(''), [format, setFormat] = useState('3mf');
  useEffect(() => { api('/api/p6/slicers').then(data => { setFound(data.slicers || []); setSlicer((data.slicers || [])[0] || ''); }, () => setFound([])); }, []);
  return <Frame title="Send to slicer" onClose={onClose}>
    {found === null ? <p className="dialog-hint" role="status">Looking for slicers…</p> : <>
      <label>Slicer<select value={slicer} onChange={event => setSlicer(event.target.value)}>
        {found.map(name => <option key={name} value={name}>{name}</option>)}<option value="">{found.length ? 'none: download the file' : 'none found: download the file'}</option></select></label>
      <label>File<select value={format} onChange={event => setFormat(event.target.value)}><option value="3mf">3MF (colours, one object per part)</option><option value="stl">STL (binary)</option></select></label>
      <div className="dialog-actions-inline"><button type="button" className="button" onClick={() => { onClose(); if (slicer) sendToSlicer(sourcePath, notify, fail, slicer, format); else downloadFile(exportUrl(sourcePath, format === 'stl' ? 'stlbinary' : '3mf'), `${sourcePath.split('/').pop().replace(/\.mt$/, '')}.${format}`, { notify, fail: message => fail([message]) }); }}>{slicer ? `Open in ${slicer}` : 'Download'}</button></div></>}
  </Frame>;
}

export function Frame({ title, info, onClose, children, wide }) {
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className={`modal p6-dialog${wide ? ' p6-wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} onKeyDown={event => { if (event.key === 'Escape') onClose(); }}>
      <div className="modal-heading"><h2>{title}</h2>{info && <InfoTip about={title}>{info}</InfoTip>}<button type="button" className="icon-button" title="Close" aria-label="Close" onClick={onClose}><X size={16} /></button></div>
      <div className="modal-body">{children}</div>
    </div>
  </div>;
}

// ---------------------------------------------------------------- rules
function RulesDialog({ pack, title, onClose }) {
  const [state, setState] = useState(null), [editing, setEditing] = useState(null), [problem, setProblem] = useState(''), [done, setDone] = useState('');
  useEffect(() => { api('/api/p6/rules?pack=' + pack).then(setState).catch(failure => setProblem(failure.message)); }, [pack]);
  const text = value => (Array.isArray(value) ? value.join(' ') : value ?? '');
  const start = row => { setProblem(''); setEditing({ name: row?.name || '', original: row?.name || null, values: Object.fromEntries((state.fields || []).map(field => [field.name, text(row?.values?.[field.name])])) }); };
  const run = async (path, body) => { setProblem(''); try { const result = await post(path, { pack, ...body }); setState(result); setDone(result.done); setEditing(null); } catch (failure) { setProblem(failure.message); } };
  return <Frame title={title} onClose={onClose} wide>
    <p className="dialog-hint">{{ sheet_rules: 'One rule for all sheet parts.', plastic_rules: 'One rule for all plastic parts.', frame_profiles: 'The sizes Structural member offers. Add your own, or change one.', shop: 'The rates the cost, nest, route and G-code use. Add your own shop, then choose it in Shop and batch.' }[pack]} <InfoTip about="the rules">{pack === 'sheet_rules' ? 'A rule sets a Base flange\'s material, thickness, inside bend radius and K-factor together; minBendRatio is the least inside radius, in thicknesses, the radius check accepts.' : pack === 'frame_profiles' ? 'Width is the leg or flange width (the outside diameter of a round one), height the web height. The radii are drawn when Corner radii is on. For a section of your own shape leave the profile empty and give its corners as outline: 0 0, 40 0, 40 5 and so on. Every file that uses a size changes with it.' : 'A rule sets the wall band, the least draft and the pull direction the Mould check judges a part by. Assign plastic rule gives a part its rule; the others take default.'} {state && <> Your rules are kept in <code>{state.file}</code>; a built-in one you change is saved there too.</>}</InfoTip></p>
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {done && !problem && <p className="dialog-hint" role="status">{done}</p>}
    {state && !editing && <>
      <table className="parameter-table p6-rules"><thead><tr><th>Rule</th>{state.fields.map(field => <th key={field.name}>{field.name}{field.unit !== 'text' && field.unit !== 'vector' ? <small> {field.unit}</small> : null}</th>)}<th>From</th><th /></tr></thead>
        <tbody>{state.rules.map(row => <tr key={row.name}><td>{row.name}</td>{state.fields.map(field => <td key={field.name}>{text(row.values[field.name])}</td>)}<td className="used-by">{row.source}</td>
          <td className="row-actions"><button type="button" className="button" onClick={() => start(row)}>Edit</button>
            {row.source !== 'built-in' && <button type="button" className="icon-button" title={row.source === 'changed' ? `Go back to the built-in ${row.name}` : `Delete ${row.name}`} aria-label={`Delete ${row.name}`} onClick={() => run('/api/p6/rules/delete', { name: row.name })}>{row.source === 'changed' ? <RotateCcw size={13} /> : <Trash2 size={13} />}</button>}</td></tr>)}</tbody></table>
      <button type="button" className="button primary" onClick={() => start(null)}><Plus size={14} />Add rule</button>
    </>}
    {state && editing && <form className="p6-form" onSubmit={event => { event.preventDefault(); run('/api/p6/rules/save', { name: editing.name, values: editing.values }); }}>
      <label>Name<input aria-label="Rule name" value={editing.name} maxLength={60} onChange={event => setEditing({ ...editing, name: event.target.value })} disabled={Boolean(editing.original)} /></label>
      {state.fields.map(field => <label key={field.name}>{field.name}{field.unit !== 'text' ? <small> {field.unit === 'vector' ? 'x y z' : field.unit}</small> : null}
        {field.choices ? <select aria-label={field.name} value={editing.values[field.name]} onChange={event => setEditing({ ...editing, values: { ...editing.values, [field.name]: event.target.value } })}>
          <option value="">Default</option>{field.choices.map(choice => <option key={choice}>{choice}</option>)}</select>
          : <input aria-label={field.name} value={editing.values[field.name]} onChange={event => setEditing({ ...editing, values: { ...editing.values, [field.name]: event.target.value } })} />}</label>)}
      <div className="p6-buttons"><button type="button" className="button" onClick={() => setEditing(null)}>Cancel</button><button className="button primary" disabled={!editing.name.trim()}><Save size={14} />Save</button></div>
    </form>}
  </Frame>;
}

// ---------------------------------------------------------------- checkpoints
function CheckpointDialog({ restore, sourcePath, onClose, onDraft, notify }) {
  const project = projectOf(sourcePath), file = sourcePath.split('/').slice(2).join('/');
  const [history, setHistory] = useState(null), [message, setMessage] = useState(''), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false);
  const [forgetNewer, setForgetNewer] = useState(false);
  const load = () => api(`/api/versions/history?project=${encodeURIComponent(project)}&path=${encodeURIComponent(file)}&limit=40&checkpoints=1`).then(setHistory).catch(failure => setProblem(failure.message));
  useEffect(() => { if (project) load(); }, [project]);   // eslint-disable-line react-hooks/exhaustive-deps
  const act = async (path, body, after) => { setBusy(true); setProblem(''); try { const result = await post(path, { project, ...body }); await after?.(result); } catch (failure) { setProblem(failure.message); } finally { setBusy(false); } };
  if (!project) return <Frame title="Checkpoint" onClose={onClose}><p className="dialog-hint">Checkpoints are kept per User Library project: open a model from a project first.</p></Frame>;
  return <Frame title={restore ? 'Restore checkpoint' : 'Checkpoint'} onClose={onClose}>
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {history && !history.tracking && <><p className="dialog-hint">No history yet. Start one to keep checkpoints. <InfoTip about="checkpoints">Each checkpoint is a version of the whole project {project} that you can go back to. Agentic &gt; Versions shows them all.</InfoTip></p>
      <button type="button" className="button primary" disabled={busy} onClick={() => act('/api/versions/start', {}, load)}>Start history</button></>}
    {history?.tracking && !restore && <form className="parameter-add" onSubmit={event => { event.preventDefault(); const detail = { path: sourcePath }; window.dispatchEvent(new CustomEvent('mt-capture-checkpoint', { detail })); act('/api/versions/checkpoint', { message, path: file, editor: detail.editor && { ...detail.editor, sketch3d: detail.sketch3d } }, result => { notify(result.done); onClose(); }); }}>
      <input aria-label="Checkpoint message" placeholder="What this checkpoint is…" value={message} maxLength={200} onChange={event => setMessage(event.target.value)} autoFocus />
      <button className="button primary" disabled={busy}><Save size={14} />Save checkpoint</button></form>}
    {history?.tracking && <><p className="dialog-hint">{restore ? <>Opens as a draft. <InfoTip about="restoring">Save the draft to make it current, or close it to keep what you have.</InfoTip></> : 'Checkpoints of this model:'}</p>
      {restore && history.commits.length > 1 && <label><input type="checkbox" checked={forgetNewer} onChange={event => setForgetNewer(event.target.checked)} /> Forget newer checkpoints for this model when opening the draft</label>}
      {history.commits.length ? <table className="parameter-table"><thead><tr><th>Checkpoint</th><th>When</th><th /></tr></thead><tbody>{history.commits.map(row => <tr key={row.hash}>
        <td>{row.subject}<small className="used-by"> {row.short}</small></td><td className="used-by">{row.ago}</td>
        <td>{restore && <button type="button" className="button" disabled={busy} onClick={() => act('/api/versions/restore', { path: file, revision: row.hash, forgetNewer }, result => { onDraft(sourcePath, result.source, result.editor); notify(`Opened ${file} as it was at ${row.short} (${row.subject}) as a draft.`); onClose(); })}>Open as draft</button>}</td></tr>)}</tbody></table>
        : <p className="dialog-hint">No checkpoint has this model yet.</p>}</>}
  </Frame>;
}

// ---------------------------------------------------------------- links
function LinksDialog({ sourcePath, tools, onClose, onDraft, notify }) {
  const [state, setState] = useState(null), [problem, setProblem] = useState('');
  const source = tools.currentSource?.() || '';
  const load = () => post('/api/p6/links', { source_path: sourcePath, source }).then(setState).catch(failure => setProblem(failure.message));
  useEffect(() => { load(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const update = () => { window.dispatchEvent(new Event('mt-refresh-model')); notify('Rebuilt the model from its linked files as they are now.'); load(); };
  const cut = async row => { setProblem(''); try { const result = await post('/api/p6/links/break', { source_path: sourcePath, source, module: row.module, input: row.input }); onDraft(sourcePath, result.source); notify(result.done + ' (save the model to keep it).'); onClose(); } catch (failure) { setProblem(failure.message); } };
  return <Frame title="Links" onClose={onClose} wide>
    <p className="dialog-hint">The files this model reads. <InfoTip about="links">The model rebuilds from a linked file whenever it changes; Update links rebuilds now. Break link copies the file beside the model (named by its content) and reads that copy, so later changes to the original no longer reach the model.</InfoTip></p>
    {problem && <p className="three-group-error" role="alert">{problem}</p>}
    {state && (state.links.length ? <table className="parameter-table"><thead><tr><th>Module</th><th>File</th><th>State</th><th /></tr></thead><tbody>{state.links.map(row => <tr key={row.module + row.input}>
      <td><code>{row.module}</code><small className="used-by"> {row.class.split('.').pop()}.{row.input}</small></td><td>{row.path}</td>
      <td className="used-by">{!row.exists ? 'missing' : row.frozen ? `own copy, ${row.sha}` : row.newer ? `changed since the model was saved, ${row.sha}` : `up to date, ${row.sha}`}</td>
      <td>{row.exists && !row.frozen && <button type="button" className="button" onClick={() => cut(row)}><Unlink size={13} />Break link</button>}</td></tr>)}</tbody></table>
      : <p className="dialog-hint">This model reads no files.</p>)}
    <div className="p6-buttons"><button type="button" className="button primary" onClick={update}><Link2 size={14} />Update links</button></div>
  </Frame>;
}

// ---------------------------------------------------------------- appearance and material
// Physical material: a library material, optionally with a custom card for this part (density, colour, opacity: AssignMaterial's density, colour and
// opacity). Appearance: a colour for one face (FaceAppearance) or the whole part (BodyAppearance, the material stays), with an opacity, from a colour
// or from a library material's colour.
function PaintDialog({ material, tools, target, onClose, fail, notify }) {
  const solids = useMemo(() => paintableModules(tools.modules, tools.catalog), [tools.modules, tools.catalog]);
  const [module, setModule] = useState(target?.module || solids[solids.length - 1]?.name || ''), [colour, setColour] = useState('#d23c32');
  const [names, setNames] = useState([]), [choice, setChoice] = useState(''), [busy, setBusy] = useState(false);
  const [opacity, setOpacity] = useState(1), [density, setDensity] = useState(''), [custom, setCustom] = useState(false), [fromMaterial, setFromMaterial] = useState(false);
  const [maps, setMaps] = useState({}), [finish, setFinish] = useState(''), [keepColour, setKeepColour] = useState(true);
  const point = target?.point && target.module === module ? target.point : null;
  useEffect(() => { api('/api/materials').then(result => { const list = (result.materials || []).map(row => row.name); setNames(list); setChoice(list[0] || ''); }).catch(() => {}); }, []);
  const ok = async () => {
    setBusy(true);
    try {
      const { class: cls, bindings } = paintBindings({ material, point, solid: solidNameOf(tools.source, module), choice, colour, opacity, density, custom, fromMaterial, maps, finish, keepColour });
      await runAtMarker(tools, 'module.insert', { class: cls, bindings });
      const shown = point && finish && keepColour ? finish : fromMaterial ? `${choice}'s colour` : colour;
      notify(material ? `${module} is now ${choice}${custom ? ' (own card)' : ''}.` : point ? `The face of ${module} is now ${shown}.` : `${module} is now ${shown}.`);
      onClose();
    } catch (failure) { fail([failure.message]); } finally { setBusy(false); }
  };
  return <Frame title={material ? 'Physical material' : 'Appearance'} onClose={onClose}
    info={material ? 'The material sets the part\'s density (its mass is its exact volume times the density), strength and colour. Own card overrides the density, colour and opacity for this part only.' : point ? 'The face you clicked takes this colour (FaceAppearance); STEP and 3MF files carry it per face. A finish (polished, brushed) is how the face looks here and in a render; the roughness to make it to goes in Surface finish.' : 'The whole part takes this colour and opacity (BodyAppearance); its material, density and mass stay. Right-click a face in the 3D view to colour that face only.'}>
    <form className="p6-form" onSubmit={event => { event.preventDefault(); ok(); }}>
      <label>Part<select aria-label="Part" value={module} onChange={event => setModule(event.target.value)}>{solids.map(row => <option key={row.name} value={row.name}>{row.name}</option>)}</select></label>
      {point && <label>Face at<input aria-label="Face point" value={point.map(mm).join(', ')} readOnly /></label>}
      {!material && <label><input type="checkbox" aria-label="Colour from a material" checked={fromMaterial} onChange={event => setFromMaterial(event.target.checked)} /> Colour from a library material</label>}
      {point && !material && <label>Finish<select aria-label="Finish" value={finish} onChange={event => setFinish(event.target.value)}><option value="">None, colour only</option>{FACE_FINISHES.map(name => <option key={name}>{name}</option>)}</select></label>}
      {point && !material && finish && <label><input type="checkbox" aria-label="Keep the part's colour" checked={keepColour} onChange={event => setKeepColour(event.target.checked)} /> Keep the part's colour</label>}
      {!material && <details><summary>Texture maps</summary>{Object.entries({ baseColorMap: 'Base colour', normalMap: 'Normal', roughnessMap: 'Roughness', metalnessMap: 'Metalness' }).map(([key, label]) =>
        <label key={key}>{label} map<input value={maps[key] || ''} placeholder="Library image path" onChange={event => setMaps({ ...maps, [key]: event.target.value })} /></label>)}</details>}
      {(material || fromMaterial) && <label>Material<select aria-label="Material" value={choice} onChange={event => setChoice(event.target.value)}>{(names.length ? names : ['Steel']).map(name => <option key={name}>{name}</option>)}</select></label>}
      {material && <label><input type="checkbox" aria-label="Own card" checked={custom} onChange={event => setCustom(event.target.checked)} /> Own card for this part</label>}
      {material && custom && <label>Density<input aria-label="Density" type="number" min="0" step="any" placeholder="kg/m³ (empty keeps the material's)" value={density} onChange={event => setDensity(event.target.value)} /></label>}
      {((!material && !fromMaterial) || (material && custom)) && <label>Colour<input aria-label="Colour" type="color" value={colour} onChange={event => setColour(event.target.value)} /></label>}
      {(!material || custom) && <label>Opacity<input aria-label="Opacity" type="range" min="0.05" max="1" step="0.05" value={opacity} onChange={event => setOpacity(Number(event.target.value))} /><output>{Math.round(opacity * 100)}%</output></label>}
      <div className="p6-buttons"><button type="button" className="button" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || !module}><Check size={14} />OK</button></div>
    </form>
  </Frame>;
}


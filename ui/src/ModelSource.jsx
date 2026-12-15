import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Box, Boxes, Ellipsis, FileText, Lock, Redo2, Save, Undo2 } from 'lucide-react';
import { modelKind } from './modelKind.js';
import { objectAtOffset, sourceSelectionRange } from './sourceSelection.js';
import CodeEditor from './CodeEditor.jsx';
import { breadcrumbAt, indexSource, localDiagnostics } from './mtSymbols.js';
import { moduleBuildStatus } from './mtBuildStatus.js';
import { diagnosticsFrom } from './diagnosticsFrom.js';
import { efficiencyDiagnostics } from './mtEfficiency.js';
import MtOutline from './MtOutline.jsx';
import { CircleX, FilePlus2, ListTree, PanelRight, TriangleAlert, WrapText } from 'lucide-react';
import { STARTERS } from './newFileStarters.js';
import { useSetting } from './useSettings.js';
import { updateSetting } from './settings.js';
import { generatedByOf, generatedNotice } from './generatedFile.js';
import GeneratedCarry from './GeneratedCarry.jsx';
import { STEP_EVENT, lastStep, publishStep, stepBlock } from './selectedStep.js';

export { diagnosticsFrom };
export function ModelHistoryButtons({
  editor
}) {
  return <div className="icon-group"><button className="icon-button" title="Undo model change" disabled={!editor.canUndo} onClick={editor.undo}><Undo2 size={16} /></button>
    <button className="icon-button" title="Redo model change" disabled={!editor.canRedo} onClick={editor.redo}><Redo2 size={16} /></button></div>;
}
export default function ModelSource({
  architecture,
  setNotice,
  editor,
  selectedObjectId,
  onSelectObject,
  locationFor,
  objectForKey,
  onSave,
  onReloadFromDisk,
  saving = false,
  readOnly = false,
  readOnlyWhy = '',    // said on the lock in the code bar
  validationError = '',
  saveLabel = 'Save model draft',
  filename,
  moduleTools = null,
  onOpenFile,
  baseline,
  problems = null,     // the workspace's problem list (mtProblems.js): the squiggles and the lightbulb fixes come from it
  evaluation = null,   // the latest build ({ module_states?, warnings, wireframe }): each module line shows what it built
  sourcePath = '',
  following = false,   // an agent is building this model: the code keeps its newest lines in view (followChanges.js)
  templates = true,    // Start again from a template; a document in the Documents workspace keeps its own kind
  followSteps = false  // Split: the step selected in the Browser or picked in 3D is marked here (selectedStep.js)
}) {
  const codeEditor = useRef(null), mirror = useRef(null), jump = useRef('');
  const [caret, setCaret] = useState({ line: 1, column: 1, from: 0, to: 0 });
  const [outlineOpen, setOutlineOpen] = useState(() => { try { return localStorage.getItem('mt-code-outline') === 'open'; } catch { return false; } });
  const wrapOn = useSetting('appearance.codeWrap');
  const showOutline = next => { setOutlineOpen(next); try { localStorage.setItem('mt-code-outline', next ? 'open' : 'closed'); } catch { /* private window */ } };
  const text = editor.source;
  const location = locationFor ? locationFor(selectedObjectId) : editor?.locations[selectedObjectId];
  const classes = useMemo(() => new Map((moduleTools?.symbols || []).map(row => [row.class, row])), [moduleTools?.symbols]);
  const index = useMemo(() => indexSource(text), [text]);
  const timings = evaluation?.module_timings;
  const diagnostics = useMemo(() => {
    if (!problems) return [...diagnosticsFrom(validationError), ...localDiagnostics(text, index, classes), ...efficiencyDiagnostics(text, index, timings)];
    // the edit fixes ride on the squiggle as lightbulb actions (hover it, or Ctrl+.)
    const actionsOf = item => { const edits = (item.fixes || []).filter(fix => fix.edits); return edits.length ? { actions: edits.map(fix => ({ name: fix.label, apply(view) { if (view.state.doc.toString() === text) view.dispatch({ changes: fix.edits.map(edit => ({ from: edit.from, to: edit.to, insert: edit.insert })), userEvent: 'input.fix' }); } })) } : {}; };
    // build failures show on their module line (the lens) and in the Problems tab, not as squiggles
    const fromProblems = problems.filter(item => item.source === 'syntax' || item.source === 'check').map(item => item.source === 'syntax'
      ? { line: item.line, column: item.column, message: item.message }
      : { from: item.from, to: item.to, severity: item.severity === 'info' ? 'info' : item.severity, message: item.message, ...actionsOf(item) }).filter(item => item.line !== undefined || Number.isInteger(item.from));
    return [...fromProblems, ...efficiencyDiagnostics(text, index, timings)];
  }, [problems, validationError, text, index, classes, timings]);
  const buildStatus = useMemo(() => moduleBuildStatus({ modules: moduleTools?.modules, evaluation, sourcePath, source: text }), [moduleTools?.modules, evaluation, sourcePath, text]);
  const errors = diagnostics.filter(item => !item.severity || item.severity === 'error').length, warnings = diagnostics.filter(item => item.severity === 'warning').length;
  const kind = useMemo(() => modelKind({ source: text, classes: (moduleTools?.modules || []).map(row => row.class) }), [text, moduleTools?.modules]);
  const trail = useMemo(() => breadcrumbAt(index, caret.offset ?? 0), [index, caret.offset]);
  // 3D -> source: selecting an object selects the statement that produced it.
  useEffect(() => {
    if (!location || !codeEditor.current || jump.current === selectedObjectId) return;
    jump.current = selectedObjectId;
    codeEditor.current.select(...sourceSelectionRange(text, location));
  }, [selectedObjectId, location, text]);
  // Split: follow the selected step. Its block is marked and scrolled to; a body picked inside a part of an assembly marks the step of this
  // file that places it and says, above the code, which step of the part's own file made it, with a button that opens that file.
  const [step, setStep] = useState(null);
  useEffect(() => {
    if (!followSteps) { setStep(null); return undefined; }
    const follow = found => {
      if (!found || (found.path && found.path !== sourcePath)) return;
      setStep(found.module || found.part ? found : null);
    };
    const recent = lastStep();
    if (recent && recent.path === sourcePath && Date.now() - recent.at < 15000) follow(recent);   // the part's file, opened from the note
    const heard = event => { const found = event.detail; if (!found) setStep(null); else follow(found); };
    window.addEventListener(STEP_EVENT, heard);
    return () => window.removeEventListener(STEP_EVENT, heard);
  }, [followSteps, sourcePath]);
  const block = useMemo(() => step?.module ? stepBlock(text, step.module) : null, [step, text]);
  const shownStep = useRef(null);
  const blockKey = block ? block.ranges.map(range => `${range.from}-${range.to}`).join() : '';
  useEffect(() => {   // a new step is marked and scrolled to; a text that changed under it (a body hidden, a value set elsewhere) is marked again in place
    codeEditor.current?.mark(block, { scroll: shownStep.current !== step });
    shownStep.current = step;
  }, [step, blockKey]);   // eslint-disable-line react-hooks/exhaustive-deps
  const openPart = part => {   // in Split, at the step that made the picked body
    window.dispatchEvent(new CustomEvent('mt-open-model', { detail: { path: part.path, view: 'split' } }));
    publishStep({ path: part.path, module: part.module, from: 'open' });
  };
  useEffect(() => {   // the Problems tab asked for a place in the code
    const goto = event => {
      const detail = event.detail || {};
      if (detail.path && detail.path !== sourcePath) return;
      const editorView = codeEditor.current; if (!editorView) return;
      const declared = /^\w+$/.test(detail.module || '') ? new RegExp(`\\bmodule\\s+[\\w.<>, ]+?\\s+${detail.module}\\s*;`).exec(text) : null;   // a step asked for by name (the Motion joint list): its declaration line
      if (declared) editorView.select(declared.index, declared.index);
      else if (Number.isInteger(detail.from)) editorView.select(detail.from, detail.from);
      else if (detail.line) { const row = editorView.lineAt(detail.line); if (row) editorView.select(row.from, row.from); }
    };
    window.addEventListener('mt-code-goto', goto);
    return () => window.removeEventListener('mt-code-goto', goto);
  }, [sourcePath, text]);
  // The plain textarea stays beside the editor as a mirror of the source, for scripts and tests that read or fill it.
  useEffect(() => {
    const area = mirror.current;
    if (area && area.value === text) area.setSelectionRange(Math.min(caret.from, text.length), Math.min(caret.to, text.length));
  }, [text, caret.from, caret.to]);
  // Source -> 3D: moving the caret into a statement selects the object it produced.
  const onCaret = info => {
    setCaret(info);
    if (info.userEvent && step) setStep(null);   // a click or an edit in the code: the code is what is looked at now, the mark goes
    if (!onSelectObject || !info.userEvent) return;
    const key = objectAtOffset(text, editor?.locations, info.offset);
    // body:* keys are statements, not scene objects: only select them when a generated object maps back.
    const id = (objectForKey && objectForKey(key)) || (key && !key.startsWith('body:') ? key : null);
    if (!id || id === selectedObjectId) return;
    jump.current = id; // already looking at it: don't yank the caret back to the span start
    onSelectObject(id);
  };
  const jumpToError = () => {
    const line = diagnostics[0]?.line && codeEditor.current?.lineAt(diagnostics[0].line);
    if (line) codeEditor.current.select(line.from, line.to);
  };
  const generatedBy = generatedByOf(text);
  const [carrying, setCarrying] = useState(false);   // Save on a generated file: the person picks the script, this file only, or cancel (GeneratedCarry)
  const copy = () => navigator.clipboard.writeText(text).then(() => setNotice('Code copied.')).catch(() => setNotice('Clipboard access failed.'));
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' })), link = document.createElement('a');
    link.href = url; link.download = filename || `${architecture.product.id}.mt`; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const rewrite = async (command, done, nothing) => {
    try { const result = await moduleTools.run(command, {}); setNotice?.(`${done}${result?.message ? ': ' + result.message : ''}.`); }
    catch (failure) { setNotice?.(failure.message || nothing); }
  };
  const more = [   // the ••• menu: what is used now and then. Undo, redo and save are in the window's own bar (the user, 2026-12-12)
    !readOnly && { label: 'Format', keys: 'Shift+Alt+F', hint: 'Line up and indent the code', run: () => codeEditor.current?.format() },
    !readOnly && moduleTools?.run && { label: 'Tidy', hint: 'Move picked points to where they are used, and merge identical hole steps into one', run: () => rewrite('module.tidy', 'Tidied the code', 'Nothing to tidy.') },
    !readOnly && moduleTools?.run && { label: 'Expand', hint: 'The reverse of Tidy: one step per point, values on separate lines', run: () => rewrite('module.expand', 'Expanded the code', 'Nothing to expand.') },
    { label: 'Copy code', apart: !readOnly, disabled: !text, run: copy },
    { label: 'Download .mt', disabled: !text, run: download },
  ].filter(Boolean);
  return <main className="model-source">
    {generatedBy && <div className="source-generated" role="note"><span>{generatedNotice(generatedBy)}</span>
      {onSave && !readOnly && <button type="button" title={saveLabel} disabled={saving || editor?.locked || editor?.pending || Boolean(validationError) || !text} onClick={() => setCarrying(true)}><Save size={13} />Save…</button>}</div>}
    {step?.part && <div className="source-step-part" role="note" aria-label="Picked inside a part">
      <span>Picked inside <strong>{step.part.path.split('/').pop().replace(/\.mt$/, '')}</strong>{step.part.module ? <>, made by its step <code>{step.part.module}</code></> : null}. {step.part.via ? <>This file brings the part in as <code>{step.part.via}</code>{step.module && step.module !== step.part.via ? <> and places it with <code>{step.module}</code></> : null}: that is what is marked here. </> : null}The part's own steps are in its file.</span>
      <button type="button" onClick={() => openPart(step.part)}>Open {step.part.path.split('/').pop()}</button>
      <button type="button" className="icon-only" title="Close this note" aria-label="Close this note" onClick={() => setStep(current => current && { ...current, part: null })}>×</button>
    </div>}
    {carrying && <GeneratedCarry script={generatedBy} sourcePath={sourcePath} text={text} onSaveHere={() => { setCarrying(false); onSave(); }}
      onKept={message => { setCarrying(false); onReloadFromDisk?.(); setNotice?.(message); }} onClose={() => setCarrying(false)} />}
    <div className="source-editor">
      <div className="source-breadcrumb" aria-label="Where you are">
        {readOnly && <span className="source-read-only" title={readOnlyWhy || 'This view cannot be edited'}><Lock size={12} aria-hidden="true" />Read only</span>}
        {kind.shown && text.trim() && <KindLabel kind={kind} />}
        <span className="source-trail">{trail.map((item, at) => <React.Fragment key={at}>{at > 0 && <i aria-hidden="true">›</i>}<button type="button" className={item.kind} onClick={() => codeEditor.current?.select(item.from, item.from)}>{item.label}</button></React.Fragment>)}</span>
        <span className="source-breadcrumb-end">
          {!readOnly && templates && <StartAgain text={text} sourcePath={sourcePath} disabled={saving} onPick={source => editor.editSource(source)} />}
          <button type="button" aria-label="Go to symbol" title="Go to symbol (Ctrl+Shift+O); click again to close" onClick={() => codeEditor.current?.openSymbols()}><ListTree size={15} /></button>
          <button type="button" aria-label="Outline" title="Outline: sections, groups and declarations" aria-pressed={outlineOpen} onClick={() => showOutline(!outlineOpen)}><PanelRight size={15} /></button>
          <button type="button" aria-label="Wrap long lines" title="Wrap long lines (Alt+Z)" aria-pressed={wrapOn !== false} onClick={() => updateSetting('appearance.codeWrap', wrapOn === false)}><WrapText size={15} /></button>
          <MoreMenu items={more} />
        </span></div>
      <div className={`source-editor-body${outlineOpen ? ' with-outline' : ''}`}>
        <CodeEditor ref={codeEditor} value={text} buildStatus={buildStatus} dockProblems={Boolean(problems)} readOnly={saving || readOnly} following={following} diagnostics={diagnostics} onCaret={onCaret} onChange={editor.editSource}
          onUndo={readOnly ? undefined : editor.undo} onRedo={readOnly ? undefined : editor.redo} classes={classes} onOpenFile={onOpenFile} baseline={baseline} />
        {outlineOpen && <MtOutline text={text} index={index} timings={timings} caret={caret.offset ?? 0} onJump={from => codeEditor.current?.select(from, from)} onClose={() => showOutline(false)} />}
        <textarea ref={mirror} className="source-mirror" tabIndex={-1} aria-label="Current model MT source" spellCheck={false} readOnly={saving || readOnly} value={text} onChange={event => editor.editSource(event.target.value)} />
      </div>
      <div className="source-statusbar" aria-label="Editor status"><button type="button" className={`source-problems ${errors ? 'has-errors' : warnings ? 'has-warnings' : ''}`} title="Problems (Ctrl+Shift+M) opens the list. F8 goes to the next one. Ctrl+. applies the fix at the caret" onClick={() => { if (problems) window.dispatchEvent(new Event('mt-open-problems')); else codeEditor.current?.openProblems(); }}><CircleX size={13} />{errors}<TriangleAlert size={13} />{warnings}</button>{validationError && <button type="button" className="source-diagnostics" role="alert" title={`${validationError}${diagnostics[0]?.line ? '\nClick: go to the error' : ''}`} onClick={jumpToError}>{validationError}</button>}<span>Ln {caret.line}, Col {caret.column}</span>{caret.cursors > 1 && <span title="Several cursors: what you type goes to all of them. Esc goes back to one.">{caret.cursors} cursors</span>}<span>{text.split('\n').length} lines</span>{caret.to > caret.from && <span>{caret.to - caret.from} selected</span>}<span className="source-statusbar-end">MT</span></div>
    </div>
  </main>;
}

/** Start again from a template (the user, 2026-12-11): after Ctrl+A and Delete the code says "expected one class declaration", and the only
 *  way back was File > New. This puts the Part, Assembly or Document starter (the same as File > New, newFileStarters.js) in the open file,
 *  under the file's own model name; Undo (Ctrl+Z) brings back what was there. It stays usable while the code does not build (an emptied
 *  file is just that case; it was disabled then at first, 2026-12-11), and an empty file shows it in the accent colour. */
export function startFrom(starter, text, sourcePath) {
  const named = /^\s*MT\s+([A-Za-z_][\w]*)/m.exec(text || '')?.[1];
  const stem = (sourcePath.split('/').pop() || '').replace(/\.mt$/i, '');
  const name = named || (/^[A-Za-z_]\w*$/.test(stem) ? stem : 'NewModel');
  return starter.source.replace(/^(\s*MT\s+)NewModel\b/m, `$1${name}`);
}

const KIND_ICONS = { Part: Box, Assembly: Boxes, Document: FileText };
/** Part, Assembly or Document: the same reading as the Browser's label (modelKind.js), so it is known from the code alone. */
function KindLabel({ kind }) {
  const Icon = KIND_ICONS[kind.kind];
  return <span className="source-kind" title={kind.declared ? `This file says so: role ${kind.declared}; in its descriptor. Change that word to change the kind.`
    : 'Worked out from the steps: joints, mates, a ground or components make an assembly. Write role Part; or role Assembly; in the descriptor to set it.'}><Icon size={13} aria-hidden="true" />{kind.kind}</span>;
}

/** Open/closed for a small menu in the code bar: a click elsewhere or Esc closes it. */
function useMenu() {
  const [open, setOpen] = useState(false), box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const page = box.current?.ownerDocument?.defaultView || window;   // the code view may be in its own window
    const away = event => { if (!box.current?.contains(event.target)) setOpen(false); };
    const esc = event => { if (event.key === 'Escape') setOpen(false); };
    page.addEventListener('pointerdown', away); page.addEventListener('keydown', esc);
    return () => { page.removeEventListener('pointerdown', away); page.removeEventListener('keydown', esc); };
  }, [open]);
  return [open, setOpen, box];
}

function MoreMenu({ items }) {
  const [open, setOpen, box] = useMenu();
  return <span className="source-start-again" ref={box}>
    <button type="button" aria-label="More" aria-haspopup="menu" aria-expanded={open} title="More: format, tidy, copy, download" onClick={() => setOpen(value => !value)}><Ellipsis size={15} /></button>
    {open && <span className="source-start-menu source-more-menu" role="menu">
      {items.map(item => <button key={item.label} type="button" role="menuitem" className={item.apart ? 'apart' : undefined} title={item.hint} disabled={item.disabled} onClick={() => { setOpen(false); item.run(); }}>{item.label}{item.keys && <span>{item.keys}</span>}</button>)}
    </span>}
  </span>;
}

function StartAgain({ text, sourcePath, disabled, onPick }) {
  const [open, setOpen, box] = useMenu();
  const empty = !String(text || '').trim();
  return <span className={`source-start-again${empty ? ' is-empty' : ''}`} ref={box}>
    <button type="button" aria-haspopup="menu" aria-expanded={open} disabled={disabled} aria-label="Template" title="Start again from a template: Part, Assembly or Document. It replaces the code in this file (Ctrl+Z undoes it)"
      onClick={() => setOpen(value => !value)}><FilePlus2 size={15} />{empty && 'Template'}</button>
    {open && <span className="source-start-menu" role="menu">
      {STARTERS.map(starter => <button key={starter.id} type="button" role="menuitem" title={starter.hint}
        onClick={() => { onPick(startFrom(starter, text, sourcePath)); setOpen(false); }}><strong>{starter.label}</strong><span>{starter.hint}</span></button>)}
    </span>}
  </span>;
}

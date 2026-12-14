import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Code2, Copy, Download, Redo2, Save, Undo2 } from 'lucide-react';
import { objectAtOffset, sourceSelectionRange } from './sourceSelection.js';
import CodeEditor from './CodeEditor.jsx';
import { breadcrumbAt, indexSource, localDiagnostics } from './mtSymbols.js';
import { moduleBuildStatus } from './mtBuildStatus.js';
import { diagnosticsFrom } from './diagnosticsFrom.js';
import { efficiencyDiagnostics } from './mtEfficiency.js';
import MtOutline from './MtOutline.jsx';
import { CircleX, ListTree, PanelRight, TriangleAlert, WrapText } from 'lucide-react';
import { useSetting } from './useSettings.js';
import { updateSetting } from './settings.js';
import { generatedByOf, generatedNotice } from './generatedFile.js';
import GeneratedCarry from './GeneratedCarry.jsx';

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
  title = 'Current model',
  onSave,
  onReloadFromDisk,
  saving = false,
  readOnly = false,
  validationError = '',
  saveLabel = 'Save model draft',
  filename,
  moduleTools = null,
  onOpenFile,
  baseline,
  problems = null,     // the workspace's problem list (mtProblems.js): the squiggles and the lightbulb fixes come from it
  evaluation = null,   // the latest build ({ module_states?, warnings, wireframe }): each module line shows what it built
  sourcePath = ''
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
  const trail = useMemo(() => breadcrumbAt(index, caret.offset ?? 0), [index, caret.offset]);
  // 3D -> source: selecting an object selects the statement that produced it.
  useEffect(() => {
    if (!location || !codeEditor.current || jump.current === selectedObjectId) return;
    jump.current = selectedObjectId;
    codeEditor.current.select(...sourceSelectionRange(text, location));
  }, [selectedObjectId, location, text]);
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
  const save = () => { if (!generatedBy) onSave(); else setCarrying(true); };
  return <main className="model-source">
    <div className="canvas-toolbar model-source-toolbar"><Code2 size={16} /><strong>{title}</strong><span className="toolbar-label">{architecture?.product?.label}</span>
      <div className="toolbar-spacer" />
      {<><span className={`source-state ${validationError ? 'invalid' : ''}`} role="status">{readOnly ? 'Live read-only view' : editor.pending ? 'Validating' : validationError ? 'Invalid MT' : editor.sourceBacked ? 'Working source' : 'Live preview'}</span>{!readOnly && <ModelHistoryButtons editor={editor} />}</>}
      {onSave && !readOnly && <button className="icon-button" title={saveLabel} disabled={saving || editor?.locked || editor?.pending || Boolean(validationError) || !text} onClick={save}><Save size={16} /></button>}
      <button className="icon-button" title="Copy current model MT" disabled={!text} onClick={() => navigator.clipboard.writeText(text).then(() => setNotice('Model MT copied.')).catch(() => setNotice('Clipboard access failed.'))}><Copy size={16} /></button>
      <button className="icon-button" title="Download current model MT" disabled={!text} onClick={() => {
        const url = URL.createObjectURL(new Blob([text], {
          type: 'text/plain'
        }));
        const link = document.createElement('a');
        link.href = url;
        link.download = filename || `${architecture.product.id}.mt`;
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      }}><Download size={16} /></button>
    </div>
    {generatedBy && <div className="source-generated" role="note">{generatedNotice(generatedBy)}</div>}
    {carrying && <GeneratedCarry script={generatedBy} sourcePath={sourcePath} text={text} onSaveHere={() => { setCarrying(false); onSave(); }}
      onKept={message => { setCarrying(false); onReloadFromDisk?.(); setNotice?.(message); }} onClose={() => setCarrying(false)} />}
    <div className="source-editor">
      <div className="source-breadcrumb" aria-label="Where you are">{trail.map((item, at) => <React.Fragment key={at}>{at > 0 && <i aria-hidden="true">›</i>}<button type="button" className={item.kind} onClick={() => codeEditor.current?.select(item.from, item.from)}>{item.label}</button></React.Fragment>)}
        <span className="source-breadcrumb-end"><button type="button" title="Go to symbol (Ctrl+Shift+O); click again to close" onClick={() => codeEditor.current?.openSymbols()}><ListTree size={14} />Symbols</button><button type="button" title="Outline: sections, groups and declarations" aria-pressed={outlineOpen} onClick={() => showOutline(!outlineOpen)}><PanelRight size={14} />Outline</button><button type="button" title="Wrap long lines (Alt+Z)" aria-pressed={wrapOn !== false} onClick={() => updateSetting('appearance.codeWrap', wrapOn === false)}><WrapText size={14} />Wrap</button>{!readOnly && <button type="button" title="Format document (Shift+Alt+F)" onClick={() => codeEditor.current?.format()}>Format</button>}{!readOnly && moduleTools?.run && <button type="button" title="Tidy: move picked points (pick_17 and its six lines) to where they are used, and merge identical hole modules into one" onClick={async () => { try { const result = await moduleTools.run('module.tidy', {}); setNotice?.(`Tidied the code${result?.message ? ': ' + result.message : ''}.`); } catch (failure) { setNotice?.(failure.message || 'Nothing to tidy.'); } }}>Tidy</button>}{!readOnly && moduleTools?.run && <button type="button" title="Expand: the reverse of Tidy. Writes each Pick(...) as a point module with its values on separate lines, and splits a merged hole list into one module per point" onClick={async () => { try { const result = await moduleTools.run('module.expand', {}); setNotice?.(`Expanded the code${result?.message ? ': ' + result.message : ''}.`); } catch (failure) { setNotice?.(failure.message || 'Nothing to expand.'); } }}>Expand</button>}</span></div>
      <div className={`source-editor-body${outlineOpen ? ' with-outline' : ''}`}>
        <CodeEditor ref={codeEditor} value={text} buildStatus={buildStatus} dockProblems={Boolean(problems)} readOnly={saving || readOnly} diagnostics={diagnostics} onCaret={onCaret} onChange={editor.editSource}
          onUndo={readOnly ? undefined : editor.undo} onRedo={readOnly ? undefined : editor.redo} classes={classes} onOpenFile={onOpenFile} baseline={baseline} />
        {outlineOpen && <MtOutline text={text} index={index} timings={timings} caret={caret.offset ?? 0} onJump={from => codeEditor.current?.select(from, from)} onClose={() => showOutline(false)} />}
        <textarea ref={mirror} className="source-mirror" tabIndex={-1} aria-label="Current model MT source" spellCheck={false} readOnly={saving || readOnly} value={text} onChange={event => editor.editSource(event.target.value)} />
      </div>
      {validationError && <button type="button" className="source-diagnostics" role="alert" title={diagnostics[0]?.line ? 'Go to the error' : undefined} onClick={jumpToError}>{validationError}</button>}
      <div className="source-statusbar" aria-label="Editor status"><button type="button" className={`source-problems ${errors ? 'has-errors' : warnings ? 'has-warnings' : ''}`} title="Problems (Ctrl+Shift+M) opens the list. F8 goes to the next one. Ctrl+. applies the fix at the caret" onClick={() => { if (problems) window.dispatchEvent(new Event('mt-open-problems')); else codeEditor.current?.openProblems(); }}><CircleX size={13} />{errors}<TriangleAlert size={13} />{warnings}</button><span>Ln {caret.line}, Col {caret.column}</span>{caret.cursors > 1 && <span title="Several cursors: what you type goes to all of them. Esc goes back to one.">{caret.cursors} cursors</span>}<span>{text.split('\n').length} lines</span>{caret.to > caret.from && <span>{caret.to - caret.from} selected</span>}<span className="source-statusbar-end">MT</span></div>
    </div>
  </main>;
}

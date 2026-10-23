import React, { useEffect, useRef } from 'react';
import { Code2, Copy, Download, Redo2, Save, Undo2 } from 'lucide-react';
import { sourceSelectionRange } from './sourceSelection.js';
export function ModelHistoryButtons({
  editor
}) {
  return <><button className="icon-button" title="Undo model change" disabled={!editor.canUndo} onClick={editor.undo}><Undo2 size={16} /></button>
    <button className="icon-button" title="Redo model change" disabled={!editor.canRedo} onClick={editor.redo}><Redo2 size={16} /></button></>;
}
export default function ModelSource({
  architecture,
  setNotice,
  editor,
  selectedObjectId,
  title = 'Current model',
  onSave,
  saving = false,
  readOnly = false,
  validationError = '',
  saveLabel = 'Save model draft',
  filename
}) {
  const textarea = useRef(null),
    jump = useRef('');
  const text = editor.source;
  const location = editor?.locations[selectedObjectId];
  useEffect(() => {
    if (!location || !textarea.current || jump.current === selectedObjectId) return;
    jump.current = selectedObjectId;
    textarea.current.focus();
    textarea.current.setSelectionRange(...sourceSelectionRange(text, location));
    textarea.current.scrollTop = Math.max(0, (location.line - 5) * 21);
  }, [selectedObjectId, location, text]);
  return <main className="model-source">
    <div className="canvas-toolbar model-source-toolbar"><Code2 size={16} /><strong>{title}</strong><span className="toolbar-label">{architecture?.product?.label}</span>
      <div className="toolbar-spacer" />
      {<><span className={`source-state ${validationError ? 'invalid' : ''}`} role="status">{readOnly ? 'Live read-only view' : editor.pending ? 'Validating' : validationError ? 'Invalid MT' : editor.sourceBacked ? 'Working source' : 'Live preview'}</span>{!readOnly && <ModelHistoryButtons editor={editor} />}</>}
      {onSave && !readOnly && <button className="icon-button" title={saveLabel} disabled={saving || editor?.locked || editor?.pending || Boolean(validationError) || !text} onClick={onSave}><Save size={16} /></button>}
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
    {<div className="source-editor">
      <div className="source-editor-body"><pre className="source-gutter" aria-hidden="true">{text.split('\n').map((_, index) => <span className={location?.line === index + 1 ? 'selected' : ''} key={index}>{index + 1}</span>)}</pre>
        <textarea ref={textarea} aria-label="Current model MT source" spellCheck={false} wrap="off" readOnly={saving || readOnly} value={text} onChange={event => editor.editSource(event.target.value)} onScroll={event => {
          event.target.previousElementSibling.scrollTop = event.target.scrollTop;
        }} /></div>
      {validationError && <div className="source-diagnostics" role="alert">{validationError}</div>}
    </div>}
  </main>;
}

import React, { useRef,useState } from 'react';
import { Code2, Copy, Download, Redo2, Save, Undo2, Sun, Moon, FoldVertical, UnfoldVertical } from 'lucide-react';
import MTSourceEditor from './MTSourceEditor.jsx';
import InterfaceImpact from './InterfaceImpact.jsx';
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
  diagnostics = [],
  saveLabel = 'Save model draft',
  filename,
  documentKey,
  sourcePath,
  validatedSource,
  interfaceReview
}) {
  const sourceEditor=useRef(null);
  const [dark,setDark]=useState(()=>{try{return localStorage.getItem('loom-source-theme')!=='light';}catch{return true;}});
  const [showImpact, setShowImpact] = useState(false);
  const text = editor.source;
  const location = editor?.locations[selectedObjectId];
  return <main className="model-source">
    <div className="canvas-toolbar model-source-toolbar"><Code2 size={16} /><strong>{title}</strong><span className="toolbar-label">{architecture?.product?.label}</span>
      <div className="toolbar-spacer" />
      {interfaceReview && !readOnly && <button type="button" className="button secondary" disabled={saving || !text}
        onClick={() => setShowImpact(true)}>Interface impact</button>}
      <button className="icon-button" title="Collapse MT sections" onClick={()=>sourceEditor.current?.collapse()}><FoldVertical size={16}/></button>
      <button className="icon-button" title="Expand MT sections" onClick={()=>sourceEditor.current?.expand()}><UnfoldVertical size={16}/></button>
      <button className="icon-button" title={dark?'Switch MT source to light mode':'Switch MT source to dark mode'} onClick={()=>setDark(current=>{const next=!current;try{localStorage.setItem('loom-source-theme',next?'dark':'light');}catch{}return next;})}>{dark?<Sun size={16}/>:<Moon size={16}/>}</button>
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
    <div className="source-editor">
      <MTSourceEditor ref={sourceEditor} text={text} onChange={editor.editSource} readOnly={saving || readOnly} dark={dark} documentKey={documentKey||filename||architecture?.product?.id||title} location={location} selectedObjectId={selectedObjectId} sourcePath={sourcePath} validatedSource={validatedSource}/>
      <div className="source-diagnostics" role="alert" tabIndex={diagnostics.length ? 0 : undefined}>
        {diagnostics.map(message => <div key={message}>{message}</div>)}
      </div>
    </div>
    {showImpact && interfaceReview && <InterfaceImpact sourcePath={sourcePath} source={text}
      contentHash={interfaceReview.contentHash} onOpenSource={interfaceReview.onOpenSource}
      onClose={() => setShowImpact(false)} setNotice={setNotice} />}
  </main>;
}

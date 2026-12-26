import React from 'react';
import { Redo2, Undo2 } from 'lucide-react';

// Undo and redo for the model, in its own file so the workspace can show them without loading the code editor (ModelSource.jsx).
export default function ModelHistoryButtons({
  editor
}) {
  return <div className="icon-group"><button className="icon-button" title="Undo model change" disabled={!editor.canUndo} onClick={editor.undo}><Undo2 size={16} /></button>
    <button className="icon-button" title="Redo model change" disabled={!editor.canRedo} onClick={editor.redo}><Redo2 size={16} /></button></div>;
}

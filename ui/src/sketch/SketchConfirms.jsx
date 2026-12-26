import React, { useEffect, useRef } from 'react';

// The two questions of the sketch editor's corner: what Finish says about the outline (outlineCheck.finishQuestion), and Cancel with something drawn.
export function OutlineAsk({ ask, onBack, onFinish }) {
  return <div className="sk-confirm" role="alertdialog" aria-label="Check the outline">
    <strong>{ask.title}</strong>
    {ask.lines.map(line => <span key={line}>{line}</span>)}
    <div><button type="button" className="sk-pill" autoFocus onClick={onBack}>Go back</button><button type="button" className="sk-pill" onClick={onFinish}>Finish anyway</button></div>
  </div>;
}
export function DiscardAsk({ saved, onKeep, onDiscard }) {
  return <div className="sk-confirm" role="alertdialog" aria-label="Discard the sketch?">
    <strong>Discard this sketch?</strong>
    <span>{saved ? 'Your changes since it was last saved are lost.' : 'What you drew is lost.'}</span>
    <div><button type="button" className="sk-pill" autoFocus onClick={onKeep}>Keep editing</button><button type="button" className="sk-pill danger" onClick={onDiscard}>Discard</button></div>
  </div>;
}

// The sketch as it is now is kept in this browser until Finish or Discard, so a reload does not lose it (sketchDrafts.js). `keep` writes it, or clears
// it when nothing is changed; it runs a moment after each change and when the page goes away.
export function useSketchDraft(keep, changes) {
  const now = useRef(null); now.current = keep;
  useEffect(() => { const timer = window.setTimeout(() => now.current?.(), 300); return () => window.clearTimeout(timer); }, changes);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const flush = () => now.current?.(); window.addEventListener('pagehide', flush); return () => window.removeEventListener('pagehide', flush); }, []);
  return now;
}

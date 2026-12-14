import React, { useMemo } from 'react';
import { highlightMt } from './mtHighlight.js';

// Read-only MT text, coloured like the editor. One line per span, so a view can number lines or mark one active.
//   <MtCode text={source} />                                   a plain block
//   <MtCode text={peek} firstLine={40} activeLine={42} />      numbered from 40, line 42 marked
// `className` keeps a view's own frame (size, border, scrolling); colours and font come from .mt-code.
export default function MtCode({ text, className = '', firstLine, activeLine, label, wrap = false }) {
  const lines = useMemo(() => highlightMt(text), [text]);
  const numbered = Number.isFinite(firstLine);
  return <pre className={`mt-code${numbered ? ' mt-code-numbered' : ''}${wrap ? ' mt-code-wrap' : ''} ${className}`.trim()} aria-label={label}>{lines.map((pieces, at) => {
    const number = numbered ? firstLine + at : null;
    return <span key={at} className={`mt-code-line${number !== null && number === activeLine ? ' active' : ''}`}>
      {numbered && <b className="mt-code-ln" aria-hidden="true">{number}</b>}
      {pieces.length ? pieces.map(([piece, cls], i) => (cls ? <span key={i} className={cls}>{piece}</span> : piece)) : ' '}
      {at < lines.length - 1 && !numbered ? '\n' : null}
    </span>;
  })}</pre>;
}

import React, { useLayoutEffect, useRef } from 'react';
import MtCode from './MtCode.jsx';

// A plain <textarea> for MT text, coloured like the editor. The coloured copy (MtCode) sits under a textarea whose own
// letters are transparent, so typing, selection, undo, forms (`required`), labels and tests all stay the textarea's.
// The copy takes the textarea's font, padding and border widths, so the letters line up whatever the view's CSS is.
const COPIED = ['fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing', 'tabSize', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
  'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth', 'whiteSpace', 'overflowWrap', 'wordBreak'];

export default function MtTextArea({ className = '', value = '', onScroll, autoSize, minHeight = 0, maxHeight = Infinity, ...props }) {
  const area = useRef(null), copy = useRef(null);
  useLayoutEffect(() => {
    const textarea = area.current, pre = copy.current?.firstChild;
    if (!textarea || !pre) return;
    if (autoSize) {
      // grow to the text's own height (clamped), instead of a fixed box with dead space below short content
      textarea.style.height = 'auto';
      textarea.style.height = Math.min(Math.max(textarea.scrollHeight, minHeight), maxHeight) + 'px';
    }
    const style = getComputedStyle(textarea);
    for (const name of COPIED) pre.style[name] = style[name];
    // a scrollbar narrows the textarea's text; narrow the copy the same, so lines wrap at the same place
    const scrollbar = textarea.offsetWidth - textarea.clientWidth - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth);
    pre.style.paddingRight = (parseFloat(style.paddingRight) + Math.max(0, scrollbar)) + 'px';
    pre.style.borderStyle = 'solid'; pre.style.borderColor = 'transparent';
    pre.scrollTop = textarea.scrollTop; pre.scrollLeft = textarea.scrollLeft;
  });
  const sync = event => {
    const pre = copy.current?.firstChild;
    if (pre) { pre.scrollTop = event.target.scrollTop; pre.scrollLeft = event.target.scrollLeft; }
    onScroll?.(event);
  };
  // a trailing newline gets a line of its own in a textarea; the copy needs the same so the last line lines up
  return <div className="mt-textarea">
    <div ref={copy} className="mt-textarea-copy" aria-hidden="true"><MtCode text={String(value) + (String(value).endsWith('\n') ? ' ' : '')} /></div>
    <textarea ref={area} className={className} value={value} onScroll={sync} spellCheck={false} {...props} />
  </div>;
}

import React, { useLayoutEffect, useRef, useState } from 'react';
import { ArrowUp } from 'lucide-react';

// "Ask about this part" in a right-click menu: the row opens a one-line prompt bar laid over the menu just under that row, a little wider than the
// menu and by the same amount on both sides. Enter (or the arrow) sends the question to the chat; Escape closes the bar.
const OVERHANG = 22;      // px the bar reaches out past each side of the menu

export default function AskFlyout({ name, onAsk, onClose }) {
  const box = useRef(null), [top, setTop] = useState(40), [shift, setShift] = useState(0), [text, setText] = useState('');
  useLayoutEffect(() => {
    const row = box.current?.previousElementSibling, menu = box.current?.closest('.scene-context-menu');
    if (row && menu) setTop(row.offsetTop + row.offsetHeight + 4);
    const left = menu?.getBoundingClientRect().left ?? 0, right = menu?.getBoundingClientRect().right ?? 0;
    setShift(left - OVERHANG < 8 ? 8 - (left - OVERHANG) : right + OVERHANG > window.innerWidth - 8 ? (window.innerWidth - 8) - (right + OVERHANG) : 0);   // keep it on screen
  }, []);
  const send = () => { if (text.trim()) onAsk(text.trim()); };
  return <div ref={box} className="ask-bar" style={{ top, left: -OVERHANG + shift, right: -OVERHANG - shift }} role="dialog" aria-label={`Ask about ${name}`}>
    <input autoFocus value={text} placeholder={`Ask about ${name}…`} aria-label={`Ask about ${name}`} onChange={event => setText(event.target.value)}
      onKeyDown={event => { event.stopPropagation(); if (event.key === 'Enter') send(); else if (event.key === 'Escape') onClose(); }} />
    <button type="button" className="ask-send" aria-label="Send the question" title="Send (Enter)" onClick={send}><ArrowUp size={14} /></button>
  </div>;
}

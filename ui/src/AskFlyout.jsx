import React, { useLayoutEffect, useRef, useState } from 'react';
import { ArrowUp } from 'lucide-react';
import { askPlace } from './askPlace.js';
import { t } from './i18n/index.js';

// "Ask about this", the first row of a right-click menu: it opens a one-line prompt bar just above the menu, a little wider than it, so every
// other command stays in view. Near the top of the window the menu moves down to make room. Enter (or the arrow) sends the question to the chat;
// Escape closes the bar.
export default function AskFlyout({ name, onAsk, onClose }) {
  const box = useRef(null), [place, setPlace] = useState({ left: 0, top: 0, width: 260 }), [text, setText] = useState('');
  useLayoutEffect(() => {
    const menu = box.current?.closest('.scene-context-menu');
    if (!menu) return;
    const found = askPlace(menu.getBoundingClientRect(), box.current.offsetHeight, { w: window.innerWidth, h: window.innerHeight });
    if (found.menuTop !== null) Object.assign(menu.style, { top: `${found.menuTop}px`, maxHeight: `${found.menuMax}px`, overflowY: 'auto' });
    setPlace({ left: found.left, top: found.top, width: found.width });
  }, []);
  const send = () => { if (text.trim()) onAsk(text.trim()); };
  return <div ref={box} className="ask-bar" style={place} role="dialog" aria-label={t('Ask about {name}', { name: name })}>
    <input autoFocus value={text} placeholder={t('Ask about {name}…', { name: name })} aria-label={t('Ask about {name}', { name: name })} onChange={event => setText(event.target.value)}
      onKeyDown={event => { event.stopPropagation(); if (event.key === 'Enter') send(); else if (event.key === 'Escape') onClose(); }} />
    <button type="button" className="ask-send" aria-label={t('Send the question')} title={t('Send (Enter)')} onClick={send}><ArrowUp size={14} /></button>
  </div>;
}

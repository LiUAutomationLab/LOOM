import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronLeft, ChevronRight, Download, X } from 'lucide-react';
import ChatMarkdown, { CopyText } from './ChatMarkdown.jsx';
import { t } from '../i18n/index.js';

/** An answer (or an attached picture) opened wide in a pane beside the chat, over the 3D view, as Claude's artifacts and
 *  ChatGPT's canvas do. The arrows step through the conversation's answers; Esc closes it. Nothing here changes the model. */
export default function AnswerView({ anchor, turns, view, onView }) {
  const [box, setBox] = useState(null);
  const [size, setSize] = useState(null);   // the attached picture's own width and height, once loaded
  const picture = view?.picture;
  useEffect(() => {
    setSize(null);
    if (!picture) return undefined;
    const image = new Image();
    image.onload = () => setSize({ width: image.naturalWidth, height: image.naturalHeight });
    image.src = picture;
    return () => { image.onload = null; };
  }, [picture]);
  useEffect(() => {   // sit to the left of the chat panel, as tall as it
    const place = () => {
      const rect = anchor.current?.getBoundingClientRect();
      if (!rect || !rect.width) { setBox(null); return; }
      const width = Math.max(320, Math.min(760, rect.left - 24));
      setBox({ top: rect.top + 8, height: rect.height - 16, left: Math.max(8, rect.left - width - 8), width });
    };
    place();
    const observer = new ResizeObserver(place);
    if (anchor.current) observer.observe(anchor.current);
    window.addEventListener('resize', place);
    const close = event => { if (event.key === 'Escape') onView(null); };
    window.addEventListener('keydown', close);
    return () => { observer.disconnect(); window.removeEventListener('resize', place); window.removeEventListener('keydown', close); };
  }, [anchor, onView]);
  if (!box || !view) return null;
  const style = picture ? pictureBox(box, size) : box;
  const answered = turns.map((turn, index) => ({ turn, index })).filter(item => item.turn.reply);
  const at = answered.findIndex(item => item.index === view.index), turn = turns[view.index];
  const save = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([`# ${turn.question}\n\n${turn.reply}\n`], { type: 'text/markdown' }));
    link.download = 'answer.md'; link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  return createPortal(<section className={picture ? 'mtc-side mtc-side-picture' : 'mtc-side'} style={style} role="dialog" aria-label={view.picture ? t('Picture') : t('Answer')}>
    <header>
      {view.picture ? <strong>{t('Attached picture')}</strong> : <>
        <button type="button" className="mtc-tool" title={t('Earlier answer')} aria-label={t('Earlier answer')} disabled={at <= 0} onClick={() => onView({ index: answered[at - 1].index })}><ChevronLeft size={16} /></button>
        <span className="mtc-side-count">{at + 1} / {answered.length}</span>
        <button type="button" className="mtc-tool" title={t('Later answer')} aria-label={t('Later answer')} disabled={at >= answered.length - 1} onClick={() => onView({ index: answered[at + 1].index })}><ChevronRight size={16} /></button>
        <strong title={turn?.question}>{turn?.question}</strong>
        {turn?.reply && <CopyText text={turn.reply} />}
        {turn?.reply && <button type="button" className="chat-md-tool" title={t('Save as a Markdown file')} onClick={save}><Download size={13} /><span>.md</span></button>}
      </>}
      <button type="button" className="mtc-tool" title={t('Close (Esc)')} aria-label={t('Close')} onClick={() => onView(null)}><X size={16} /></button>
    </header>
    <div className="mtc-side-body">
      {view.picture ? <img src={view.picture} alt={t('Attached')} /> : turn ? <ChatMarkdown text={turn.reply || ''} /> : null}
    </div>
  </section>, document.body);
}

/** The pane for a picture: the picture as large as the space beside the chat allows (up to twice its own size), and the pane no
 *  bigger than the picture plus its header, so a wide drawing does not sit in a tall empty pane (user, 2026-12-11). The pane keeps
 *  its right edge next to the chat. */
export function pictureBox(box, size, head = 41, pad = 16) {
  if (!size?.width || !size?.height) return box;
  const scale = Math.min((box.width - pad * 2) / size.width, (box.height - head - pad * 2) / size.height, 2);
  const width = Math.max(240, Math.round(size.width * scale + pad * 2));
  const height = Math.round(size.height * scale + head + pad * 2);
  return { top: box.top, left: box.left + box.width - width, width, height };
}

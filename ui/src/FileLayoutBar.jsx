import React, { useEffect, useRef, useState } from 'react';
import { LayoutPanelTop, X } from 'lucide-react';
import { useSettings } from './useSettings.js';
import { applyLive } from './LayoutManager.jsx';

// A file that keeps its own layout (descriptor `layout`, document.layout.set) asks once, on a quiet bar, when it opens: "This file has its own layout,
// Drawing review. Use it / Not now". The person's layout never changes without that click, unless their "A file's own layout" setting says Always
// (used at once) or Never (the bar never shows). Asked once per file and layout in this window: Not now is not asked again until the page reloads.
import { fileLayoutKey, fileLayoutStep } from './fileLayout.js';
import { t } from './i18n/index.js';

const ANSWERED = new Set();   // for the life of the page: the bar is only drawn while a file with a layout is in front, so the answers outlive it
// A layout the person has just kept in the file is theirs already: the bar does not offer it back to them.
export const markFileLayoutAnswered = (path, layout) => { const key = fileLayoutKey(path, layout); if (key) ANSWERED.add(key); };

export default function FileLayoutBar({ path, layout }) {
  const settings = useSettings(), answered = useRef(ANSWERED), [asking, setAsking] = useState(null);
  const key = fileLayoutKey(path, layout), step = fileLayoutStep(settings['filelayout.use'], key, answered.current);
  useEffect(() => {
    if (step === 'apply') { answered.current.add(key); applyLive(layout); setAsking(null); }
    else setAsking(step === 'ask' ? { key, layout } : null);
  }, [key, step]);
  if (!asking || asking.key !== key) return null;
  const done = use => { answered.current.add(key); setAsking(null); if (use) applyLive(asking.layout); };
  return <div className="file-layout-bar" role="status">
    <LayoutPanelTop size={15} strokeWidth={1.6} aria-hidden="true" />
    <span>{t('This file has its own layout,')} <strong>{asking.layout.name}</strong>.</span>
    <button type="button" className="button primary" onClick={() => done(true)}>{t('Use it')}</button>
    <button type="button" className="button" onClick={() => done(false)}>{t('Not now')}</button>
    <button type="button" className="icon-button" aria-label={t('Close')} title={t('Not now')} onClick={() => done(false)}><X size={13} /></button>
  </div>;
}

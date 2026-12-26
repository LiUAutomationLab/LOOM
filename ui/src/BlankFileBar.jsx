import React, { useLayoutEffect, useState } from 'react';
import { Box, Boxes, FileText, Frame } from 'lucide-react';
import { STARTERS } from './newFileStarters.js';
import { shownName } from './blankFile.js';
import { t } from './i18n/index.js';

const ICONS = { Box, Boxes, Frame, FileText };

// Over an Untitled draft: say what it is, and it goes into a project as a real file (App.jsx opens the New MT file dialog on that kind).
export default function BlankFileBar({ path, onChoose }) {
  const [edge, setEdge] = useState(0);      // where the open Library panel ends: the bar stands beside it, never over its rows
  useLayoutEffect(() => {
    const panel = document.querySelector('.library-panel');
    if (!panel) return undefined;
    const measure = () => setEdge(panel.offsetWidth);
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(panel);
    return () => watch.disconnect();
  }, []);
  const beside = edge > 60 ? { left: edge + 12, transform: 'none', maxWidth: `calc(100vw - ${edge + 24}px)` } : undefined;
  if (beside && window.innerWidth - edge < 320) return null;      // a narrow window: no room beside the open Library, so it comes back when that closes
  return <div className="file-layout-bar blank-file-bar" style={beside} role="group" aria-label={t('What is this file?')}>
    <span><strong>{shownName(path)}</strong> {t('is a draft in no project yet. Make it a')}</span>
    {STARTERS.filter(starter => starter.where === 'tile').map(starter => { const Icon = ICONS[starter.icon] || Box; return <button key={starter.id} type="button" className="button" title={t(starter.hint)} onClick={() => onChoose(starter.id)}>
      <Icon size={14} strokeWidth={1.6} aria-hidden="true" />{t(starter.label)}</button>; })}
  </div>;
}

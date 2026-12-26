import React, { useState } from 'react';
import { Film } from 'lucide-react';
import { saveFilm } from './film.js';
import { t } from './i18n/index.js';

// "Save film": records the 3D view while `show(t)` moves the parts (film.js). `before` stops what plays, `after` puts the view back.
export default function FilmButton({ name, seconds, show, before, after, fail, disabled = false, className = 'button', compact = false }) {
  const [done, setDone] = useState(null);
  const run = async () => {
    setDone(0); before?.();
    await new Promise(resolve => window.setTimeout(resolve, 60));      // after what was playing has stopped
    try { await saveFilm({ name, seconds, show, onProgress: setDone }); } catch (problem) { fail?.(problem.message); } finally { setDone(null); after?.(); }
  };
  const words = done === null ? 'Save film' : `Saving ${Math.round(done * 100)} %`;
  return <button type="button" className={className} disabled={disabled || done !== null || !(seconds > 0)} onClick={run} aria-label={words} title={compact ? words : t('Save this movement as a video, seen from the view you have now')}><Film size={13} />{!compact && words}</button>;
}

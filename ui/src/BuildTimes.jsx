import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { formatMs } from './mtEfficiency.js';
import { slowest, summary, useBuildTimes } from './buildTimes.js';
import { t } from './i18n/index.js';

// The status bar's build time: how long the last build took, and on a click the slowest steps. A click on a step selects it in the Browser.
export default function BuildTimes() {
  const times = useBuildTimes(), [open, setOpen] = useState(false), [place, setPlace] = useState({ right: 14, bottom: 30 });
  const button = useRef(null), pop = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !button.current?.contains(event.target) && !pop.current?.contains(event.target)) setOpen(false); };
    window.addEventListener('keydown', away); window.addEventListener('pointerdown', away);
    return () => { window.removeEventListener('keydown', away); window.removeEventListener('pointerdown', away); };
  }, [open]);
  const text = summary(times);
  if (!text) return null;
  const rows = slowest(times), most = rows[0]?.ms || 1;
  const toggle = () => {
    const box = button.current?.getBoundingClientRect();
    if (box) setPlace({ right: Math.max(8, Math.round(window.innerWidth - box.right)), bottom: Math.round(window.innerHeight - box.top + 8) });
    setOpen(value => !value);
  };
  return <>
    <button type="button" ref={button} className="status-build" aria-haspopup="dialog" aria-expanded={open} title={t('Build time: show the slowest steps')} onClick={toggle}>{text}</button>
    {open && createPortal(<div className="status-fresh-pop build-times" role="dialog" aria-label={t('Slowest steps')} ref={pop} style={place}>
      <strong>{times.built ? t('Slowest steps') : t('Slowest steps when they were built')}</strong>
      {rows.length ? <ul>{rows.map(row => <li key={row.name}><button type="button" title={t('Select {name} in the Browser', { name: row.name })}
        onClick={() => window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: row.name } }))}>
        <span>{row.name}</span><i aria-hidden="true"><b style={{ width: `${Math.max(2, Math.round(100 * row.ms / most))}%` }} /></i><em>{formatMs(row.ms)}</em></button></li>)}</ul>
        : <p>{t('No step took time in the last build.')}</p>}
      {times.reused > 0 && <p className="status-fresh-how">{times.reused} {times.reused === 1 ? t('step was') : t('steps were')} {t('reused from an earlier build.')}</p>}
    </div>, document.body)}
  </>;
}

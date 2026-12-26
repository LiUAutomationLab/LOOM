import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { GitCompare, History, Pin, PinOff, RotateCcw, Trash2 } from 'lucide-react';
import InfoTip from './InfoTip.jsx';
import { ago, clearSnapshots, diffOps, listSnapshots, pinSnapshot, removeSnapshot, summarise } from './localHistory.js';
import './ideas.css';
import { t } from './i18n/index.js';

const REASON = { opened: 'Opened', saved: 'Saved', edited: 'Edited', restored: 'Restored', kept: 'Kept' };

// The History tab of the right-hand dock (VS Code's Timeline): the snapshots this browser took of the open file, newest first.
// Each row says what changed against the text you have now; Compare shows those lines, Restore puts that text in as an unsaved
// draft (undo goes back, and the 3D view tints what differs), Keep protects it from being thinned out.
export default function TimelinePanel({ path, current = '', onRestore, now = Date.now() }) {
  const [rows, setRows] = useState([]), [open, setOpen] = useState(''), [tick, setTick] = useState(0);
  const refresh = useCallback(() => listSnapshots(path).then(setRows), [path]);
  useEffect(() => { refresh(); }, [refresh, tick]);
  useEffect(() => {
    const on = event => { if (!event.detail?.path || event.detail.path === path) refresh(); };
    window.addEventListener('mt-history-snapshot', on);
    const timer = window.setInterval(() => setTick(value => value + 1), 60_000);   // "5 min ago" moves on
    return () => { window.removeEventListener('mt-history-snapshot', on); window.clearInterval(timer); };
  }, [path, refresh]);
  const compared = useMemo(() => new Map(rows.map(row => [row.id, summarise(row.text, current)])), [rows, current]);
  const diff = useMemo(() => open ? diffOps(rows.find(row => row.id === open)?.text || '', current, 2) : [], [open, rows, current]);
  const act = async work => { await work(); refresh(); };
  if (!path) return <div className="timeline-panel"><p className="problems-empty">{t('Open a model to see its history.')}</p></div>;
  return <div className="timeline-panel" aria-label={t('History of this file')}>
    <p className="timeline-note"><History size={13} /> {t('Snapshots')} <InfoTip about="snapshots">{t('Taken in this browser when you open the file, when you save it, and after a pause in editing.')}</InfoTip></p>
    {!rows.length && <p className="problems-empty">{t('No snapshots yet. The first one is taken when the file has loaded.')}</p>}
    <ul className="timeline-list">{rows.map((row, at) => {
      const same = compared.get(row.id)?.same, cmp = compared.get(row.id), isOpen = open === row.id;
      return <li key={row.id} className={`snapshot ${row.reason}${isOpen ? ' open' : ''}`}>
        <div className="snapshot-head">
          <span className={`snapshot-reason ${row.reason}`}>{REASON[row.reason] || row.reason}</span>
          <span className="snapshot-time" title={new Date(row.at).toLocaleString()}>{ago(row.at, now)}</span>
          {row.pinned && <Pin size={11} className="snapshot-pin" aria-label={t('Kept')} />}
          <span className="snapshot-delta" title={t('What changed since this snapshot: lines added and lines removed')}>{same ? (at === 0 ? t('the current text') : t('same as now')) : <><b className="plus">+{cmp.added}</b> <b className="minus">−{cmp.removed}</b></>}</span>
        </div>
        <div className="snapshot-actions">
          <button type="button" disabled={same} aria-pressed={isOpen} onClick={() => setOpen(isOpen ? '' : row.id)} title={t('Show the lines that differ from now')}><GitCompare size={13} />{t('Compare')}</button>
          <button type="button" disabled={same} onClick={() => onRestore?.(row.text, row)} title={t('Load this text as an unsaved draft')}><RotateCcw size={13} />{t('Restore')}</button>
          <button type="button" onClick={() => act(() => pinSnapshot(path, row.id, !row.pinned))} title={row.pinned ? t('Let this snapshot be thinned out again') : t('Keep this snapshot')}>{row.pinned ? <PinOff size={13} /> : <Pin size={13} />}{row.pinned ? t('Unkeep') : t('Keep')}</button>
          <button type="button" className="danger" onClick={() => act(() => removeSnapshot(path, row.id))} title={t('Delete this snapshot')} aria-label={t('Delete this snapshot')}><Trash2 size={13} /></button>
        </div>
        {isOpen && <pre className="snapshot-diff" aria-label={t('Lines that differ from the current text')}>{diff.map((op, i) => op.type === 'gap'
          ? <span key={i} className="gap">⋯ {op.count} unchanged {op.count === 1 ? 'line' : 'lines'}</span>
          : <span key={i} className={op.type}>{op.type === 'add' ? '+ ' : op.type === 'del' ? '− ' : '  '}{op.text}</span>)}
          <small>{t('− then, + now')}</small></pre>}
      </li>;
    })}</ul>
    {rows.length > 0 && <button type="button" className="timeline-clear" onClick={() => act(() => clearSnapshots(path))}>{t('Clear this file\'s history')}</button>}
  </div>;
}

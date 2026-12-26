// Audit SK-072 (2026-12-08): the sketch's snaps as a strip of buttons in its view bar, as SolidWorks' Quick Snaps toolbar: each shows whether
// its snap is on and switches it. They are the Preferences settings sketch.snap.* (sketchSnaps.js), so a switch here, in Preferences or in the
// right-click Quick snaps menu is the same switch.
import React, { useSyncExternalStore } from 'react';
import { getValues, subscribe, updateSetting } from '../settings.js';
import { QUICK_SNAPS, SNAP_STRIP_ICONS, snapSettingId } from './sketchSnaps.js';
import { t } from '../i18n/index.js';

function SnapIcon({ icon }) {
  return <svg width={14} height={14} viewBox="0 0 16 16" aria-hidden="true" focusable="false">
    {icon.d && <path d={icon.d} fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" />}
    {icon.dash && <path d={icon.dash} fill="none" stroke="currentColor" strokeWidth={1.5} strokeDasharray="2.2 1.8" strokeLinecap="round" />}
    {(icon.dots || []).map(([cx, cy, r], index) => <circle key={index} cx={cx} cy={cy} r={r} fill="currentColor" stroke="none" />)}
  </svg>;
}

export function SnapStrip() {
  const values = useSyncExternalStore(subscribe, getValues, getValues);
  return <span className="sk-snapstrip" role="group" aria-label={t('Snaps')}>
    {QUICK_SNAPS.map(([id, label]) => { const on = values[snapSettingId(id)] !== false; return <button key={id} type="button" className={on ? 'on' : 'off'} aria-pressed={on}
      title={`${label} snap: ${on ? 'on' : 'off'} (click to switch; also in Preferences > Design > Sketch snaps)`} aria-label={t('{label} snap', { label: label })}
      onClick={() => updateSetting(snapSettingId(id), !on)}><SnapIcon icon={SNAP_STRIP_ICONS[id]} /></button>; })}
  </span>;
}

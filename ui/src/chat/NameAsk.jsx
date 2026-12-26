import React, { useEffect, useState, useSyncExternalStore } from 'react';
import InfoTip from '../InfoTip.jsx';
import { getSetting, subscribe, updateSetting } from '../settings.js';
import { api } from '../model.js';
import { t } from '../i18n/index.js';

/* The person's name (Preferences > General > Your name): the Chat greets them by it, and what they save from this window is recorded
   under it (studio_person.py). When none is set the empty Chat asks once, offering the name this computer's Git uses; Skip asks no more.
   It records who did what as the person said it: it is not a sign-in. */
const ASKED = 'mt.nameAsked';

export function usePersonName() {
  return useSyncExternalStore(subscribe, () => getSetting('general.name') || '');
}

export const firstName = name => String(name || '').trim().split(/\s+/)[0] || '';

export default function NameAsk() {
  const name = usePersonName();
  const [asked, setAsked] = useState(() => { try { return localStorage.getItem(ASKED) === '1'; } catch { return false; } });
  const [value, setValue] = useState('');
  useEffect(() => {   // offer the name Git uses on this computer, never a login id
    if (name || asked) return;
    api('/api/me').then(found => setValue(current => current || found?.suggested_name || '')).catch(() => {});
  }, [name, asked]);
  if (name || asked) return null;
  const done = () => { try { localStorage.setItem(ASKED, '1'); } catch { /* private mode */ } setAsked(true); };
  const save = event => { event.preventDefault(); if (value.trim()) updateSetting('general.name', value.trim().slice(0, 80)); done(); };
  return <form className="mtc-name-ask" onSubmit={save}>
    <label htmlFor="mtc-name">{t('What should I call you?')} <InfoTip about={t('the name')}>{t('Used to greet you and to show who saved each version. Change it in Preferences › General.')}</InfoTip></label>
    <div><input id="mtc-name" value={value} maxLength={80} placeholder={t('Your name')} autoComplete="name" onChange={event => setValue(event.target.value)} />
      <button type="submit" className="button primary" disabled={!value.trim()}>{t('Save')}</button>
      <button type="button" className="mtc-link-btn" onClick={done}>{t('Skip')}</button></div>
  </form>;
}

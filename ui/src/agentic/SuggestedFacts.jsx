import React, { useEffect, useRef, useState } from 'react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { t } from '../i18n/index.js';

// Facts a run or an applied Chat change suggested remembering (harness/fact_proposals.py): read from what the run holds, no model call. They are
// never in an assistant's instructions until a person accepts one here, into the remembered facts; a dismissed one is not suggested again.
export default function SuggestedFacts({ project, onAccepted, onError }) {
  const [rows, setRows] = useState(null), [busy, setBusy] = useState('');
  const report = useRef(onError);
  report.current = onError;
  useEffect(() => {   // on a project change only, not on every re-render of the page (audit AW-004)
    let live = true;
    setRows(null);
    api('/api/harness/facts', { method: 'POST', body: JSON.stringify({ project }) }).then(value => live && setRows(value.suggested)).catch(failure => live && report.current(failure.message));
    return () => { live = false; };
  }, [project]);
  const decide = async (row, accept) => {
    setBusy(row.id);
    try {
      const value = await api(`/api/harness/facts/${accept ? 'accept' : 'dismiss'}`, { method: 'POST', body: JSON.stringify({ project, id: row.id }) });
      setRows(value.suggested);
      if (accept) onAccepted?.();
    } catch (failure) { onError(failure.message); }
    finally { setBusy(''); }
  };
  if (!rows || rows.length === 0) return null;
  return <section className="ag-suggested-facts">
    <h3>{t('Suggested facts')} <small className="ag-muted">{t('{length} waiting', { length: rows.length })}</small></h3>
    <p className="ag-muted">{t('Not used until you accept them.')} <InfoTip about={t('suggested facts')}>{t('Read from agent runs and Chat changes you applied. A fact you accept joins the remembered facts.')}</InfoTip></p>
    <ul className="br-notes">{rows.map(row => <li key={row.id}><span>{row.text} <small className="ag-muted">from {row.source?.kind === 'chat' ? t('a Chat change') : t('an agent run')}{row.source?.task ? `: ${row.source.task.slice(0, 80)}` : ''}</small></span>
      <button type="button" className="button" disabled={busy === row.id} onClick={() => decide(row, true)}>{t('Accept')}</button>{' '}
      <button type="button" className="pr-link" disabled={busy === row.id} onClick={() => decide(row, false)}>{t('Dismiss')}</button></li>)}</ul>
  </section>;
}

// The remembered facts' upkeep (chat/memory.py, /api/harness/facts/upkeep): facts that look like duplicates ("sizeX is 20 mm", later "sizeX is
// 30 mm") with Merge, which keeps the newest; and at the cap, the oldest unused facts with Forget. Only offered: nothing goes without a click,
// and each removal is kept in the removed-facts log.
export function FactUpkeep({ project, version, onChanged, onError }) {
  const [data, setData] = useState(null), [busy, setBusy] = useState('');
  useEffect(() => {
    let live = true;
    setData(null);
    api('/api/harness/facts/upkeep', { method: 'POST', body: JSON.stringify({ project }) }).then(value => live && setData(value.upkeep)).catch(failure => live && onError(failure.message));
    return () => { live = false; };
  }, [project, version]);   // not onError: the page passes a new one each render
  const act = async (route, body, label) => {
    setBusy(label);
    try {
      const value = await api(`/api/harness/facts/${route}`, { method: 'POST', body: JSON.stringify({ project, ...body }) });
      setData(value.upkeep);
      onChanged?.();
    } catch (failure) { onError(failure.message); }
    finally { setBusy(''); }
  };
  if (!data) return null;
  const doubled = data.duplicates.reduce((sum, group) => sum + group.drop.length + 1, 0);
  if (!doubled && !data.full && !data.removed?.length) return null;
  return <section className="ag-fact-upkeep">
    {doubled > 0 && <>
      <h3>{doubled} {t('facts look like duplicates')} <button type="button" className="button" disabled={!!busy} title={t('Keeps the newest fact of each group and forgets the older ones')} onClick={() => act('merge', {}, 'all')}>{t('Merge')}</button></h3>
      <ul className="br-notes">{data.duplicates.map(group => <li key={group.key}><span>{t('Keep “')}{group.keep.text}{t('”; forget')} {group.drop.map(item => `“${item.text}”`).join(', ')}</span>
        <button type="button" className="pr-link" disabled={!!busy} onClick={() => act('merge', { key: group.key }, group.key)}>{t('Merge these')}</button></li>)}</ul>
    </>}
    {data.full && <>
      <p className="ag-warning">{t('Memory is full: {count} of {cap} facts. The Chat remembers nothing new until you forget one. The oldest unused:', { count: data.count, cap: data.cap })}</p>
      <ul className="br-notes">{data.forget.map(item => <li key={item.id}><span>{item.text} <small className="ag-muted">{item.used ? t('last used {value}', { value: item.used.slice(0, 10) }) : t('never used')}</small></span>
        <button type="button" className="pr-link" disabled={!!busy} onClick={() => act('forget', { id: item.id }, item.id)}>{t('Forget')}</button></li>)}</ul>
    </>}
    {data.removed?.length > 0 && <details><summary className="ag-muted">{t('Recently forgotten or merged ({length})', { length: data.removed.length })}</summary>
      <ul className="br-notes">{data.removed.map((row, index) => <li key={index}><span>{row.kind === 'merge' ? `Merged into “${row.kept}”: ` : 'Forgot: '}{row.removed.join('; ')} <small className="ag-muted">{row.how === 'chat' ? t('in the Chat') : 'here'}, {String(row.at).slice(0, 10)}</small></span></li>)}</ul>
    </details>}
  </section>;
}

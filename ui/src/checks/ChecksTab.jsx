import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { useDisplayUnits } from '../documentSettings.js';
import { t } from '../i18n/index.js';
import { useViewBodies } from '../viewBodies.js';
import { publishWorkspaceTab } from '../workspaceTabs.js';
import { CHECKS, SHOWN, changedSince, checksOf, forgetCheck, offered, onlyMarks, placeOf, sayCheck, stampOf, subscribeChecks } from './checksModel.js';

// Analysis's own tab in the Browser (workspaceTabs.js): each check run on the open model, what it found and in which parts, and the checks that fit it and are not run yet.
// A click shows the kept result in the panel, the parts and the place in 3D; it does not run the check again.
const fire = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }));

const inAnalysis = () => { try { return localStorage.getItem('mt-workspace') === 'analysis'; } catch { return false; } };

/** The checks that fit, as the file came with them; a lone solid is read for bends as well, once Analysis is on screen (that takes a request). */
function useFit(path, draft, given) {
  const [here, setHere] = useState(inAnalysis), [closer, setCloser] = useState(null);
  useEffect(() => {
    const change = event => setHere(event.detail?.space === 'analysis');
    window.addEventListener('mt-workspace-change', change);
    return () => window.removeEventListener('mt-workspace-change', change);
  }, []);
  useEffect(() => {
    if (!here || !given?.look || closer?.of === given) return undefined;
    let gone = false;
    fetch('/api/library/analysis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path, kind: 'fitting', ...(draft == null ? {} : { source: draft }) }) })
      .then(response => (response.ok ? response.json() : null)).then(fit => { if (!gone && fit?.checks) setCloser({ of: given, fit }); }).catch(() => {});      // the list it came with stays
    return () => { gone = true; };
  }, [here, given, path, draft]);
  return closer && closer.of === given ? closer.fit : given;
}

export default function ChecksTab({ path, source, draft = null, fit: given, onOpen }) {
  const fit = useFit(path, draft, given);
  const checks = useSyncExternalStore(subscribeChecks, () => checksOf(path));
  const { units, decimals } = useDisplayUnits();
  const bodies = useViewBodies(undefined, checks.size > 0);
  const stamp = useMemo(() => stampOf(source, bodies), [source, bodies]);
  useEffect(() => {
    const boxes = new Map(bodies.map(body => [body.id, body.box]));
    const again = kind => onOpen({ kind, target: null, at: Date.now(), form: checks.get(kind)?.form });
    const show = (entry, finding) => {
      onOpen({ kind: entry.kind, target: null, at: Date.now(), saved: finding && finding.no == null ? { ...entry, result: onlyMarks(entry.result, finding) } : entry, focus: finding?.no ?? null });
      const place = finding && placeOf(finding, idsOf(entry, finding), boxes);
      if (place) window.setTimeout(() => fire('mt-view-command', { action: 'view:zoomPoint', ...place }), 60);      // after the panel has drawn the result
    };
    const sections = CHECKS.filter(([kind]) => checks.has(kind)).map(([kind, label]) => {
      const entry = checks.get(kind), old = changedSince(entry.stamp, stamp);
      const menu = [{ id: 'again', label: t('Run again'), icon: 'Repeat', run: () => again(kind) }, { id: 'forget', label: t('Take off the list'), icon: 'X', run: () => forgetCheck(path, kind) }];
      if (entry.error) return { key: kind, label: t(label), icon: 'Missed', tone: 'cut', count: false, rows: [{ key: 'line', label: t('Did not finish'), mark: 'bad', title: entry.error, onPick: () => again(kind), menu }] };
      const said = sayCheck(kind, entry.result, { t, units, decimals });
      return { key: kind, label: t(label), icon: old ? 'Scan' : said.mark === 'good' ? 'Reached' : said.mark === 'bad' ? 'Missed' : 'Gauge', tone: old ? undefined : said.mark === 'bad' ? 'cut' : said.mark === 'good' ? 'layout' : undefined, count: said.findings.length || false,
        rows: [
          { key: 'line', label: said.line, title: t('Show this result'), onPick: () => show(entry), menu },
          old && { key: 'old', label: t('The model has changed: run again'), icon: 'Repeat', title: t('This result is from before the change'), onPick: () => again(kind), menu },
          ...said.findings.slice(0, SHOWN).map((finding, n) => ({ key: `f${n}`, label: finding.label, detail: finding.detail, title: finding.title ? `${finding.label}: ${finding.title}` : finding.label, ids: idsOf(entry, finding), onPick: () => show(entry, finding), menu })),
          said.findings.length > SHOWN && { key: 'more', label: t('{n} more in the panel', { n: said.findings.length - SHOWN }), onPick: () => show(entry) },
        ].filter(Boolean) };
    });
    const left = offered(fit, checks);
    publishWorkspaceTab('analysis', { label: t('Checks'), icon: 'Limits', name: path.split('/').pop().replace(/\.mt$/, ''), status: checks.size ? '' : fit && !fit.checks.length ? t('There is no solid to check yet.') : t('Run a check: what it finds is kept here.'),
      sections: [...sections, left.length > 0 && { key: 'left', label: t('Not run yet'), icon: 'Play', rows: left.map(row => ({ key: row.kind, label: t(row.label), detail: row.ask ? t('looks bent') : undefined, icon: 'Play',
        title: `${t('Run this check')}${row.why ? `: ${row.ask ? `${t('It looks like a bent sheet')}, ${row.text}` : t(row.why)}` : ''}`, onPick: () => again(row.kind) })) }].filter(Boolean) });
  }, [checks, bodies, stamp, path, units, decimals, fit]);
  useEffect(() => () => publishWorkspaceTab('analysis', null), []);
  return null;
}

/** The ids in the 3D view of the parts a finding names. */
function idsOf(entry, finding) {
  const names = new Set(finding.parts || []);
  return (entry.result?.bodies || []).filter(body => names.has(body.label)).map(body => body.id);
}

// Analysis > the Checks tab of the Browser (ChecksTab.jsx): what each check of the open model found, kept while the Studio is open. The Analysis panel
// (AnalysisPanel.jsx) writes a result down when it has it; this file says it in a line and lists the parts it concerns. Nothing is computed here.
import { formatValue } from '../analysisPanelModel.js';

// The checks the tab knows, in the ribbon's order (Analysis > Check). Those that need parts or sizes chosen first (Compare bodies, Tolerance stack-up) are not offered.
export const CHECKS = [['interference', 'Interference'], ['hole-alignment', 'Hole alignment'], ['stability', 'Stability'], ['thickness', 'Thickness'], ['draft', 'Draft analysis'], ['print-check', '3D print check'], ['sheet-check', 'Sheet check'],
  ['tolerance-status', 'Tolerance status'], ['geometry', 'Geometry check'], ['symmetry', 'Symmetry'], ['self-intersection', 'Self-intersection'], ['repair', 'Repair report']];
const KNOWN = new Set(CHECKS.map(([kind]) => kind));

/** The checks to offer that have no result yet: those that fit the open model, in the order the server gives (fitting_checks.py has the rules, for the agents too).
 * [{ kind, label, why, text?, ask? }]; every check when the server did not say. The ribbon keeps the others. */
export function offered(fit, done = new Map()) {
  const names = new Map(CHECKS);
  const rows = fit ? fit.checks.filter(row => names.has(row.kind)) : CHECKS.map(([kind]) => ({ kind, why: '' }));
  return rows.filter(row => !done.has(row.kind)).map(row => ({ ...row, label: names.get(row.kind) }));
}
export const SHOWN = 8;      // findings listed for one check; the panel has them all
const THINNEST = 3;

// ---------------------------------------------------------------- what was found, by model
const kept = new Map(), listeners = new Set();
const EMPTY = new Map();
const tell = () => listeners.forEach(listener => listener());
export const subscribeChecks = listener => { listeners.add(listener); return () => listeners.delete(listener); };
export const checksOf = path => kept.get(path) || EMPTY;
export function recordCheck(path, kind, entry) {
  if (!path || !KNOWN.has(kind)) return;
  kept.set(path, new Map(checksOf(path)).set(kind, { kind, at: Date.now(), ...entry }));
  tell();
}
export function forgetCheck(path, kind) {
  const next = new Map(checksOf(path));
  if (next.delete(kind)) { kept.set(path, next); tell(); }
}

/** The model as a check saw it: its text and its shapes (a sub-assembly's own file can change with the text the same). */
export const stampOf = (source, bodies = []) => ({ source: source ?? '', shapes: bodies.map(body => `${body.id}:${body.box}`).join('|') });
export const changedSince = (then, now) => Boolean(then && now && (then.source !== now.source || (then.shapes && now.shapes && then.shapes !== now.shapes)));

// ---------------------------------------------------------------- in words
const sum = (result, label) => (result.summary || []).find(row => row[0] === label)?.[1];
const plural = (t, n, one, many) => t(n === 1 ? one : many, { n });
/** Findings of one body as one row: [{ label, parts, detail }]. */
function byBody(rows, name, words) {
  const found = new Map();
  for (const row of rows) found.set(row[name], [...(found.get(row[name]) || []), words(row)]);
  return [...found].map(([label, details]) => ({ label, parts: [label], detail: details.join(', ') }));
}

/** One check's result: { line, mark: 'good' | 'bad' | undefined, findings: [{ label, parts, detail, no?, at?, reach? }] }. `mark` is left out where the
 * check gives a number and no verdict, and where it did not get through everything. */
export function sayCheck(kind, result, { t, units = 'mm', decimals = 2 }) {
  const rows = result.rows || [], value = (number, unit) => formatValue(number, unit, units, decimals);
  if (result.cannot) return { line: t(result.cannot), findings: [] };      // it does not fit this model: no verdict
  if (kind === 'stability') return { line: result.supported === false ? t('Cannot stand') : result.inside ? t('Stable') : t('Unstable'), mark: result.supported !== false && result.inside ? 'good' : 'bad', findings: [] };
  if (kind === 'sheet-check' && !rows.length) return { line: result.ask?.length ? t('Looks like a bent sheet: say yes in the panel') : t('No sheet-metal parts'), findings: [] };
  if (kind === 'interference') {
    const open = rows.filter(row => row.state === 'open' || row.state === 'changed'), seen = result.coverage || {};
    const partly = Boolean(result.truncated), done = partly ? t('{n} of {all} pairs checked', { n: seen.pairs_checked, all: seen.candidate_pairs }) : '';
    return { line: [open.length ? plural(t, open.length, '{n} to look at', '{n} to look at') : partly ? t('None so far') : t('No overlaps'), done].filter(Boolean).join(', '), mark: open.length ? 'bad' : partly ? undefined : 'good',
      findings: open.map(row => ({ label: `${row.a} / ${row.b}`, parts: [row.a, row.b], detail: '', title: row.problem, no: row.no, at: row.at_m, reach: row.reach_m })) };
  }
  if (kind === 'hole-alignment') return { line: rows.length ? plural(t, rows.length, '{n} out of line', '{n} out of line') : t('{n} in line', { n: sum(result, 'In line') ?? 0 }), mark: rows.length ? 'bad' : 'good',
    findings: rows.map(row => ({ label: `${row.a} / ${row.b}`, parts: [row.a, row.b], detail: value(row.offset_m, 'm'), no: row.no, at: row.at_m, reach: row.reach_m })) };
  if (kind === 'self-intersection') {
    const bad = rows.filter(row => row.self_intersecting);
    return { line: bad.length ? plural(t, bad.length, '{n} part crosses itself', '{n} parts cross themselves') : t('None'), mark: bad.length ? 'bad' : 'good',
      findings: bad.map(row => ({ label: row.body, parts: [row.body], detail: plural(t, row.face_pairs, '{n} place', '{n} places') })) };
  }
  if (kind === 'thickness') {
    const thin = rows.filter(row => Number.isFinite(row.min_thickness_m)).sort((a, b) => a.min_thickness_m - b.min_thickness_m);
    return { line: thin.length ? t('Thinnest {size}', { size: value(thin[0].min_thickness_m, 'm') }) : t('Nothing measured'),
      findings: thin.slice(0, THINNEST).map(row => ({ label: row.body, parts: [row.body], detail: value(row.min_thickness_m, 'm'), at: row.at_m, reach: 0.02 })) };
  }
  if (kind === 'print-check') {
    const bad = rows.filter(row => row.problems?.length);
    return { line: bad.length ? plural(t, bad.length, '{n} part needs a look', '{n} parts need a look') : t('Prints as it is'), mark: bad.length ? 'bad' : 'good',
      findings: bad.map(row => ({ label: row.body, parts: [row.body], detail: '', title: row.problems.join(', '), no: row.no })) };
  }
  if (rows.some(row => 'status' in row)) {
    const name = 'part' in rows[0] ? 'part' : 'body', fails = rows.filter(row => row.status === 'fail'), warns = rows.filter(row => row.status === 'warn');
    const line = [fails.length && plural(t, fails.length, '{n} fault', '{n} faults'), warns.length && plural(t, warns.length, '{n} warning', '{n} warnings')].filter(Boolean).join(', ');
    return { line: line || t('No faults'), mark: line ? 'bad' : 'good', findings: byBody([...fails, ...warns], name, row => row.test || row.check).map(row => ({ ...row, detail: '', title: row.detail })) };
  }
  if (kind === 'repair') {
    const bad = rows.filter(row => row.valid === false);
    return { line: bad.length ? plural(t, bad.length, '{n} part is not valid', '{n} parts are not valid') : t('No faults'), mark: bad.length ? 'bad' : 'good', findings: bad.map(row => ({ label: row.body, parts: [row.body], detail: '' })) };
  }
  const [label, first, unit] = result.summary?.[0] || [];      // draft, symmetry, tolerance status: a number to read, with no verdict
  return { line: label ? `${t(label)}: ${value(first, unit)}` : t('Done'), findings: [] };
}

/** A result with only one finding's marks in 3D, as dots: a part with 168 of them is hidden behind their labels. As it was when no mark names the part. */
export function onlyMarks(result, finding) {
  const marks = result.overlay?.markers || [], mine = marks.filter(mark => finding.parts.some(part => String(mark.label || '').startsWith(`${part}:`)));
  return mine.length ? { ...result, overlay: { ...result.overlay, markers: mine.map(mark => ({ ...mark, label: '' })) } } : result;
}

/** Where a finding is, for the camera: its own place, else the middle of its parts. `boxes`: Map(body id -> box in metres). */
export function placeOf(finding, ids, boxes) {
  if (Array.isArray(finding.at)) return { at: finding.at, radius: finding.reach };
  const found = ids.map(id => boxes.get(id)).filter(Boolean);
  if (!found.length) return null;
  const box = [0, 1, 2, 3, 4, 5].map(i => (i < 3 ? Math.min : Math.max)(...found.map(row => row[i])));
  return { at: [0, 1, 2].map(i => (box[i] + box[i + 3]) / 2), radius: 0.3 * Math.hypot(...[0, 1, 2].map(i => box[i + 3] - box[i])) };
}

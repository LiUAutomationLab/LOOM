// A fastener's size, length and grip from the hole it is put in (hand test 2026-12-13, GAP-104, 106 and 107). The click on the hole asks the server
// (fastener.fit, studio/fastener_fit.py, the rule of Screws in holes) and the rows take the answer. A row the user filled in stays, and a
// size chosen by hand is asked with, so the length goes with it. Only a new fastener: one that is in the file keeps what it has.
import { useEffect, useRef, useState } from 'react';
import { api } from './model.js';

const short = cls => String(cls || '').split('.').pop();
const text = value => String(value ?? '').trim();
const CLICKED = { FastenerInHole: 'opening', IsoScrew: 'axisAt', IsoHexBolt: 'axisAt', IsoNut: 'axisAt', IsoWasher: 'axisAt', IsoFastenerStack: 'axisAt', IsoFastenerSeries: 'at' };
export const FITTED = ['size', 'length', 'grip', 'clamped'];

// Whether a row holds what the user put in: something else than it opened with, or than the last hole gave
export const typedByHand = (port, values, own = {}) => Boolean(text(values[port])) && text(values[port]) !== text(own[port]);

// What the server is asked for these values, or null while no hole is clicked
export function fitQuestion(cls, values = {}, own = {}) {
  const port = CLICKED[short(cls)], at = port && (text(values[port]) || text(values.at));
  if (!at || !/Pick\(/.test(at)) return null;
  return { class: cls, at, ...(typedByHand('size', values, own) ? { size: text(values.size) } : {}), ...(text(values.part) ? { part: text(values.part) } : {}),
    ...(text(values.standOff) ? { standOff: text(values.standOff) } : {}) };
}

// The rows that change with an answer, and a sentence about it
export function fitAnswer(found, values = {}, own = {}, ports = FITTED, shown = value => value) {
  if (found?.why) return { rows: {}, said: found.why };
  if (!found?.size) return { rows: {}, said: '' };
  const rows = Object.fromEntries(FITTED.filter(port => ports.includes(port) && found[port] && !typedByHand(port, values, own)).map(port => [port, port === 'length' || port === 'grip' ? shown(found[port]) : found[port]]));
  const size = found.size.replace(/"/g, ''), measure = rows.length ? `, ${rows.length} long` : rows.grip ? `, ${rows.grip} to clamp` : '';
  return { rows, said: rows.size || measure ? `${size} for this ${found.tapped ? 'thread' : `${found.bore} mm hole`}${measure}` : '' };
}

export function useFastenerFit({ cls, inserting, info, values, setValues, setPicked, currentSource, sourcePath, shown }) {
  const own = useRef({}), round = useRef(0), latest = useRef(values), [opened, setOpened] = useState(false), [answered, setAnswered] = useState('');
  latest.current = values;
  useEffect(() => {      // what the rows opened with: the class's own sizes and those of the last one, which come a moment after the rows
    if (!info || round.current > 1) return;
    if (round.current++ === 1) { own.current = { ...values }; setOpened(true); }
  }, [info, values]);
  const question = inserting && opened && sourcePath ? fitQuestion(cls, values, own.current) : null, key = question ? JSON.stringify(question) : '';
  useEffect(() => {
    if (!key) return undefined;
    let gone = false, source = '';
    try { source = currentSource?.() || ''; } catch { source = ''; }
    if (!source) { setAnswered(key); return undefined; }
    api('/api/library/command', { method: 'POST', body: JSON.stringify({ command: 'fastener.fit', params: JSON.parse(key), source, source_path: sourcePath }) })
      .then(found => {
        if (gone) return;
        const { rows, said } = fitAnswer(found, latest.current, own.current, (info.parameters || []).map(row => row.name), shown);
        own.current = { ...own.current, ...rows };
        if (Object.keys(rows).length) setValues(previous => ({ ...previous, ...rows }));
        if (said) setPicked(said);
      })
      .catch(() => {})
      .finally(() => { if (!gone) setAnswered(key); });
    return () => { gone = true; };
  }, [key, sourcePath]);   // eslint-disable-line react-hooks/exhaustive-deps
  return Boolean(key) && answered !== key;      // still reading the hole: OK waits, so the sizes are never those of before the click
}

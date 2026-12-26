// Saved parameter sets ("configurations") an older LOOM kept in browser storage: read so they are not lost (the table now lives in the MT
// file, configuration.save; ParametersDialog moves these rows into the file on the next change). snapshotValues and sweepRowText are still used.
import { formatSize, formatVolume } from './format.js';
const KEY = 'mt-studio.configs.v1:';
export const MAX_CONFIGS = 20;
const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };

export function readConfigurations(path, storage = defaultStorage()) {
  return guard(() => {
    const rows = JSON.parse(storage.getItem(KEY + path) || '[]');
    return Array.isArray(rows) ? rows.filter(row => typeof row?.name === 'string' && row.values && typeof row.values === 'object') : [];
  }, []);
}

// The current defaults of every parameter that has one, as { name: expression }.
export function snapshotValues(parameters = []) {
  return Object.fromEntries(parameters.filter(row => row.default).map(row => [row.name, row.default]));
}

export function saveConfiguration(path, name, parameters, storage = defaultStorage()) {
  const clean = String(name || '').trim().slice(0, 40);
  const values = snapshotValues(parameters);
  if (!path || !clean || !Object.keys(values).length) return readConfigurations(path, storage);
  const rows = [...readConfigurations(path, storage).filter(row => row.name !== clean), { name: clean, values }].slice(-MAX_CONFIGS);
  guard(() => storage.setItem(KEY + path, JSON.stringify(rows)));
  return rows;
}

// The whole list written back (the configuration table edits cells of several rows).
export function writeConfigurations(path, rows, storage = defaultStorage()) {
  const clean = rows.filter(row => typeof row?.name === 'string' && row.name.trim() && row.values && typeof row.values === 'object').slice(-MAX_CONFIGS);
  guard(() => storage.setItem(KEY + path, JSON.stringify(clean)));
  return readConfigurations(path, storage);
}

export function deleteConfiguration(path, name, storage = defaultStorage()) {
  const rows = readConfigurations(path, storage).filter(row => row.name !== name);
  guard(() => storage.setItem(KEY + path, JSON.stringify(rows)));
  return rows;
}

// Only the parameters that still exist and differ from now: what applying the configuration would change.
export function configurationChanges(configuration, parameters = []) {
  const now = new Map(parameters.map(row => [row.name, String(row.default ?? '').trim()]));
  return Object.fromEntries(Object.entries(configuration.values).filter(([name, value]) => now.has(name) && now.get(name) !== String(value).trim()));
}

// One line per sweep row for the table: value, status, volume and overall size (in display units when given).
export function sweepRowText(row, format = null) {
  if (!row.ok) return row.refused ? { status: 'refused', detail: row.error || 'Not a value this parameter takes' } : { status: 'fails', detail: row.error || 'The model did not build' };
  if (format) return { status: 'ok', detail: `${formatVolume(row.volume, format.units, format.decimals)}${row.size ? ' · ' + formatSize(row.size, format.units, format.decimals) : ''}` };
  const size = row.size ? row.size.map(v => Number(v.toPrecision(3))).join(' × ') + ' m' : '';
  return { status: 'ok', detail: `${Number(row.volume.toPrecision(4))} m³${size ? ' · ' + size : ''}` };
}

// Favourite parameters of one model (SC050): starred in the Parameters dialog, listed first and filterable. Browser storage like the
// configurations; a favourite whose parameter is gone is simply not shown.
const FAVOURITES = 'mt-studio.parameter-favourites.v1:';
export function readFavourites(path, storage = defaultStorage()) {
  return guard(() => {
    const names = JSON.parse(storage.getItem(FAVOURITES + path) || '[]');
    return Array.isArray(names) ? names.filter(name => typeof name === 'string') : [];
  }, []);
}
export function toggleFavourite(path, name, storage = defaultStorage()) {
  const now = readFavourites(path, storage);
  const next = now.includes(name) ? now.filter(other => other !== name) : [...now, name];
  guard(() => storage.setItem(FAVOURITES + path, JSON.stringify(next)), null);
  return next;
}
// The parameters with the favourites first (in their own order), the rest after; only favourites when `only`.
export function favouritesFirst(parameters = [], favourites = [], only = false) {
  const starred = parameters.filter(row => favourites.includes(row.name));
  return only ? starred : [...starred, ...parameters.filter(row => !favourites.includes(row.name))];
}

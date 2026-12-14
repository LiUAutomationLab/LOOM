// Light / dark theme. The preference is 'system' (follow the OS), 'light', 'dark' or 'warm' (the dark theme in Claude's warm greys
// and clay accent: data-theme="dark" plus data-palette="warm", whose colours are in theme-warm.css). An explicit choice sets
// data-theme on <html>; 'system' removes it so the prefers-color-scheme rule in styles.css decides.
// Stored in browser storage only: a per-viewer convenience, and the app works without it.
const KEY = 'mt-studio.theme.v1';
export const THEMES = ['system', 'light', 'dark', 'warm'];
const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };

export function readTheme(storage = defaultStorage()) {
  const value = guard(() => storage.getItem(KEY), null);
  return THEMES.includes(value) ? value : 'system';
}

export function saveTheme(preference, storage = defaultStorage()) {
  if (THEMES.includes(preference)) guard(() => storage.setItem(KEY, preference));
  return preference;
}

export const nextTheme = preference => THEMES[(THEMES.indexOf(preference) + 1) % THEMES.length];

export const resolveTheme = (preference, prefersDark) => preference === 'system' ? (prefersDark ? 'dark' : 'light') : preference === 'warm' ? 'dark' : preference;

const prefersDark = () => guard(() => window.matchMedia('(prefers-color-scheme: dark)').matches, false);

// Apply a preference to the document and tell the 3D scene to re-read its colours.
export function applyTheme(preference, root = document.documentElement) {
  if (preference === 'system') root.removeAttribute('data-theme'); else root.setAttribute('data-theme', preference === 'warm' ? 'dark' : preference);
  if (preference === 'warm') root.setAttribute('data-palette', 'warm'); else root.removeAttribute('data-palette');
  window.dispatchEvent(new CustomEvent('mt-theme-change', { detail: { preference, theme: resolveTheme(preference, prefersDark()) } }));
}

export function initTheme() {
  const preference = readTheme();
  applyTheme(preference);
  guard(() => window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (readTheme() === 'system') applyTheme('system'); }));
  return preference;
}

// '#rrggbb' to the 0xrrggbb number three.js takes; anything unparsable falls back.
export function hexNumber(text, fallback) {
  const match = /^#?([0-9a-f]{6})$/i.exec(String(text || '').trim());
  return match ? parseInt(match[1], 16) : fallback;
}

// Colours the 3D scene needs. `mode` follows the theme (read from its CSS variables) or forces light or dark.
export const SCENE_LIGHT = { background: 0xf6f8f7, gridA: 0xbcd3cb, gridB: 0xdce9e4 };
export const SCENE_DARK = { background: 0x262b35, gridA: 0x3f6a5f, gridB: 0x31453f };
export function sceneColors(style = getComputedStyle(document.documentElement), mode = 'follow') {
  if (mode === 'light') return SCENE_LIGHT;
  if (mode === 'dark') return SCENE_DARK;
  const read = (name, fallback) => hexNumber(style.getPropertyValue(name), fallback);
  return { background: read('--scene-bg', SCENE_LIGHT.background), gridA: read('--scene-grid-a', SCENE_LIGHT.gridA), gridB: read('--scene-grid-b', SCENE_LIGHT.gridB) };
}

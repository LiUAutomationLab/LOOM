// Turns settings into what the page shows: theme, scale, accent, imported theme colours, layout classes, and the
// global keyboard helpers (Ctrl +/-, arrow-key stepping of numbers). Installed once from main.jsx.
import { applyTheme } from './theme.js';
import { getValues, subscribe, updateSetting } from './settings.js';
import { stepValue } from './format.js';
import { languageTag } from './i18n/languages.js';
import { CHAT_SIZES, CHAT_WIDTHS, CODE_SIZES, DOC_SIZES, codeFontStack, docFontStack, uiFontStack } from './fontChoices.js';

const root = () => document.documentElement;
const SCALES = [75, 90, 100, 110, 125, 150, 200];

// Accent per ribbon tab: [light, dark]. Overrides the main accent variables only; every other colour stays themed.
export const ACCENTS = {
  model: null, geometry: ['#2878aa', '#6db0dc'], surface: ['#b87920', '#e0a850'], assemble: ['#7a5aa6', '#b497de'], insert: ['#138e85', '#55c9bf'],
  inspect: ['#c44363', '#ec7f98'], manage: ['#47758f', '#86b3ca'], view: ['#4a67b0', '#8ea6e6'], sheetmetal: ['#2f7f8f', '#6cc1d0'], weldments: ['#8b5b08', '#d9a24a'], plastic: ['#7b4fa8', '#b794dc'], make: ['#2d6f9c', '#7ab6dc'], mat_library: ['#3f8f4e', '#7cc78a'],
};
const ACCENT_VARIABLES = ['--c18765c', '--c126a51', '--c125e4c'];
let activeTab = 'model';

function applyAccent(values) {
  const dark = root().dataset.theme === 'dark' || (!root().dataset.theme && window.matchMedia?.('(prefers-color-scheme: dark)').matches);
  const pair = values['appearance.accent'] ? ACCENTS[activeTab] : null;
  for (const name of ACCENT_VARIABLES) { if (pair) root().style.setProperty(name, pair[dark ? 1 : 0]); else root().style.removeProperty(name); }
}

const COLOUR = /^(#[0-9a-f]{3,8}|rgba?\([\d\s.,%]+\))$/i;
// An imported theme: { name, light: { "--c18765c": "#..." }, dark: { ... } }. Only colour variables are accepted.
export function parseTheme(text) {
  let data;
  try { data = JSON.parse(text); } catch { throw new Error('That is not a valid theme file (not JSON)'); }
  if (!data || typeof data !== 'object' || (!data.light && !data.dark)) throw new Error('A theme file needs a "light" and/or a "dark" colour map');
  const pick = map => Object.fromEntries(Object.entries(map || {}).filter(([name, value]) => /^--(c[0-9a-f]+(a\d\d)?|scene-[a-z-]+)$/.test(name) && COLOUR.test(String(value).trim())));
  const theme = { name: String(data.name || 'Imported theme').slice(0, 40), light: pick(data.light), dark: pick(data.dark) };
  if (!Object.keys(theme.light).length && !Object.keys(theme.dark).length) throw new Error('That theme has no usable colours (variables look like --c18765c)');
  return theme;
}

export function themeCss(theme) {
  const block = map => Object.entries(map).map(([name, value]) => `${name}:${value};`).join('');
  return `:root{${block(theme.light)}}:root[data-theme="dark"]{${block(theme.dark)}}@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){${block(theme.dark)}}}`;
}

function applyCustomTheme(text) {
  let style = document.getElementById('mt-custom-theme');
  if (!text) { style?.remove(); return; }
  try {
    if (!style) { style = document.createElement('style'); style.id = 'mt-custom-theme'; document.head.appendChild(style); }
    style.textContent = themeCss(parseTheme(text));
  } catch { style?.remove(); }
}

const CLASSES = values => ({
  'pref-icons-only': values['layout.toolbarLabels'] === 'icons',
  'pref-no-highlight': !values['layout.highlightActive'],
  'pref-dialog-top': values['layout.dialogButtons'] === 'top',
  'pref-notices-centre': values['layout.notices'] === 'centre',
  'pref-notices-top': values['layout.notices'] === 'top',
  'pref-notices-view': (values['layout.notices'] ?? 'view') === 'view',
  'pref-browser-translucent': values['layout.browser'] === 'translucent',
  'pref-browser-hover': values['layout.browserReveal'] === 'hover',
  'pref-no-statusbar': !values['layout.statusBar'],
  'pref-nav-hidden': !values['layout.nav.show'],
  'pref-nav-left': values['layout.nav.position'] === 'left',
  'pref-nav-right': values['layout.nav.position'] === 'right',
  'pref-nav-compact': values['layout.nav.size'] === 'compact',
  'pref-nav-fade': values['layout.nav.idle'] === 'fade',
  'pref-nav-hover': values['layout.nav.idle'] === 'hover',
  'pref-no-nav-fit': !values['layout.nav.fit'],
  'pref-no-nav-views': !values['layout.nav.views'],
  'pref-no-nav-grid': !values['layout.nav.grid'],
  'pref-no-nav-projection': !values['layout.nav.projection'],
  'pref-no-nav-shadow': !values['layout.nav.shadow'],
  'pref-no-ai': !values['assistant.show'],
  'pref-chat-calm': values['assistant.chatMotion'] === 'reduce',
  'pref-chat-motion': values['assistant.chatMotion'] === 'full',
  'pref-chat-serif': values['assistant.chatFont'] === 'serif',
  'pref-chat-plain': values['assistant.chatColour'] === 'plain',
  'pref-panel-left': values['layout.panelSide'] === 'left',
  'pref-no-keyhints': values['layout.keyHints'] === false,
});

let last = {};
export function applyValues(values) {
  if (last['appearance.theme'] !== values['appearance.theme']) applyTheme(values['appearance.theme']);
  if (last['appearance.customTheme'] !== values['appearance.customTheme']) applyCustomTheme(values['appearance.customTheme']);
  root().lang = languageTag(values['general.language']);   // spell-check, hyphenation and screen readers follow the interface language
  root().style.setProperty('--ui-font', uiFontStack(values['appearance.font']));
  if (values['appearance.codeTheme'] && values['appearance.codeTheme'] !== 'auto') root().dataset.codeTheme = values['appearance.codeTheme']; else delete root().dataset.codeTheme;
  root().dataset.minimap = values['appearance.minimap'] === false ? 'off' : 'on';
  root().dataset.minimapScale = ['1', '2', '3'].includes(String(values['appearance.minimapScale'])) ? String(values['appearance.minimapScale']) : '2';
  window.dispatchEvent(new Event('mt-minimap'));
  root().style.setProperty('--code-font', codeFontStack(values['appearance.codeFont']));
  const [codeSize, codeLine] = CODE_SIZES[values['appearance.codeSize']] || CODE_SIZES.medium;
  root().style.setProperty('--code-size', codeSize);
  root().style.setProperty('--code-line', codeLine);
  const [docSize, docLine] = DOC_SIZES[values['documents.size']] || DOC_SIZES.medium;
  root().style.setProperty('--doc-font', docFontStack(values['documents.font']));
  root().style.setProperty('--doc-size', docSize);
  root().style.setProperty('--doc-line', docLine);
  const [chatText, chatWidth] = [CHAT_SIZES[values['assistant.chatSize']] || CHAT_SIZES.medium, CHAT_WIDTHS[values['assistant.chatWidth']] || CHAT_WIDTHS.normal];
  root().style.setProperty('--mtc-text', chatText);
  root().style.setProperty('--mtc-width', chatWidth);
  root().classList.toggle('doc-plain-paper', values['documents.ruled'] === false);
  root().classList.toggle('doc-hand', values['documents.font'] === 'hand');
  root().style.zoom = values['appearance.scale'] === '100' ? '' : String(Number(values['appearance.scale']) / 100);
  for (const [name, on] of Object.entries(CLASSES(values))) root().classList.toggle(name, on);
  applyAccent(values);
  last = values;
}

export function installSettings() {
  try {   // one-time move of the earlier stand-alone theme choice into settings
    const old = window.localStorage.getItem('mt-studio.theme.v1');
    if (old && getValues()['appearance.theme'] === 'system') updateSetting('appearance.theme', old);
    window.localStorage.removeItem('mt-studio.theme.v1');
  } catch { /* storage blocked: nothing to move */ }
  window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener('change', () => { if (getValues()['appearance.theme'] === 'system') applyTheme('system'); });
  applyValues(getValues());
  subscribe(() => applyValues(getValues()));
  window.addEventListener('mt-ribbon-tab', event => { activeTab = event.detail?.tab || 'model'; applyAccent(getValues()); });
  window.addEventListener('mt-theme-change', () => applyAccent(getValues()));
  window.addEventListener('keydown', event => {   // Ctrl + / Ctrl - / Ctrl 0 change the interface scale
    if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
    const index = SCALES.indexOf(Number(getValues()['appearance.scale']));
    const next = event.key === '=' || event.key === '+' ? SCALES[Math.min(SCALES.length - 1, index + 1)] : event.key === '-' ? SCALES[Math.max(0, index - 1)] : event.key === '0' ? 100 : null;
    if (next === null) return;
    event.preventDefault();
    updateSetting('appearance.scale', String(next));
  });
  const isSearchBox = input => input.type === 'search' || /search/i.test(`${input.getAttribute('aria-label') || ''} ${input.placeholder || ''}`);
  const stepInput = (input, direction, event) => {
    if (!getValues()['design.stepArrows'] || input.readOnly || input.disabled) return false;
    const next = stepValue(input.value, direction, { shift: event.shiftKey, alt: event.altKey });
    if (next === null) return false;
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;   // React listens to the native setter
    setter.call(input, next);
    input.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  };
  window.addEventListener('keydown', event => {
    if ((event.key !== 'ArrowUp' && event.key !== 'ArrowDown') || event.target.tagName !== 'INPUT' || event.target.type === 'range') return;
    if (event.defaultPrevented || isSearchBox(event.target)) return;   // the palette or a list already moves its selection with the arrows
    if (stepInput(event.target, event.key === 'ArrowUp' ? 1 : -1, event)) event.preventDefault();
  });
  window.addEventListener('wheel', event => {
    if (event.target.tagName !== 'INPUT' || document.activeElement !== event.target || event.target.type === 'range') return;
    if (stepInput(event.target, event.deltaY < 0 ? 1 : -1, event)) event.preventDefault();
  }, { passive: false });
}

/* A tab opened before LOOM was rebuilt asks for the old build's files when it opens a part that loads late (the sketch editor, a panel,
   a dialog). The server keeps them a week and answers 404 for older ones (studio_ctl._keep_assets, studio_server.serve_static); when one
   is gone the part cannot load, and the person is told why and offered a reload, not shown a raw import error (the user, 2026-12-22:
   "Failed to fetch dynamically imported module ... SketchEditor-C_uNnppM.js"). */
import { t } from './i18n/index.js';

const STALE = /dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS|Loading chunk .* failed/i;

/** Did this error come from a file of an older build that is gone? */
export const isStaleBuild = error => STALE.test(String(error?.message || error || ''));

export const staleWords = () => t('LOOM was updated after this tab was opened, so this part cannot load. Save your open files, then reload the tab.');

let shown = false;
/** One notice at the bottom of the window, with a Reload button; shown once a tab. */
export function noticeStaleBuild() {
  if (shown || typeof document === 'undefined') return;
  shown = true;
  const box = document.createElement('div');
  box.className = 'mt-stale-build';
  box.setAttribute('role', 'alert');
  box.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:10000;max-width:520px;padding:10px 14px;border-radius:8px;'
    + 'background:var(--k-panel,#1f2329);color:var(--k-text,#e6e6e6);border:1px solid var(--k-line,#3a3f47);box-shadow:0 6px 24px rgba(0,0,0,.35);display:flex;gap:12px;align-items:center;font-size:13px';
  const words = document.createElement('span');
  words.textContent = staleWords();
  const reload = document.createElement('button');
  reload.type = 'button';
  reload.textContent = t('Reload');
  reload.onclick = () => window.location.reload();
  const close = document.createElement('button');
  close.type = 'button';
  close.textContent = t('Later');
  close.onclick = () => box.remove();
  box.append(words, reload, close);
  document.body.appendChild(box);
}

/** Listen for a late part that fails to load: Vite's own event and a failed import nobody caught. */
export function installStaleBuild() {
  window.addEventListener('vite:preloadError', event => { event.preventDefault(); noticeStaleBuild(); });
  window.addEventListener('unhandledrejection', event => { if (isStaleBuild(event.reason)) noticeStaleBuild(); });
}

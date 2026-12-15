/** Print the document's page alone, on paper as it looks on screen: a copy of it, with the app's styles, in a frame nobody sees. False when no page is on screen. */
export default function printPage(page = document.querySelector('.documents-workspace .pg, .documents-workspace .dc-paper')) {
  if (!page) return false;
  document.querySelector('.dc-print-frame')?.remove();
  const frame = document.createElement('iframe');
  frame.className = 'dc-print-frame'; frame.setAttribute('aria-hidden', 'true'); frame.tabIndex = -1;
  frame.style.cssText = 'position:fixed;width:0;height:0;border:0;left:0;bottom:0;visibility:hidden';
  document.body.append(frame);
  const inner = frame.contentDocument, styles = [...document.querySelectorAll('link[rel=stylesheet], style')].map(node => node.cloneNode(true));
  inner.documentElement.style.colorScheme = 'light';   // paper is white, also in the dark theme
  inner.body.style.cssText = 'display:block;height:auto;min-height:0;margin:0;overflow:visible;background:#fff';
  const copy = page.cloneNode(true);
  copy.querySelectorAll('[aria-current]').forEach(node => node.removeAttribute('aria-current'));
  styles.forEach(node => inner.head.append(node)); inner.title = document.querySelector('.pg h1')?.textContent || 'Document'; inner.body.append(copy);
  const sheets = styles.filter(node => node.tagName === 'LINK').map(node => new Promise(done => { node.onload = node.onerror = done; window.setTimeout(done, 3000); }));
  Promise.all(sheets).then(() => { frame.contentWindow.focus(); frame.contentWindow.print(); });
  return true;
}

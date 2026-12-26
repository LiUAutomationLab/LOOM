import { sizesMode } from './sizes.js';
/** Print the document's page alone, on paper as it looks on screen: a copy of it, with the app's styles, in a frame nobody sees. False when no page is on screen. */
const SCREEN_ONLY = '.dc-lang, .dc-swap, .dc-file, .dc-measure, .dc-pic-actions, input, select, textarea';

// The sheet itself (DOC-041): its size and margins, the page number on every page and the document's number at the top of every page after the
// first (the first has it in its own head), and tables, figures and headings kept with what follows them.
function paperStyle(inner, page) {
  const style = inner.createElement('style'), sheet = page.classList.contains('pg-sheet'), slides = page.classList.contains('pr-slides');
  const label = (page.querySelector('.pg-running span, .pg > footer')?.textContent || '').trim();   // the page's own foot, not a quote's source line (R2-U10)
  if (slides) {   // a picture to a page, on its side (Presentations > Slides)
    style.textContent = '@page { size: A4 landscape; margin: 10mm; } .pr-slides section { break-after: page; display: flex; flex-direction: column; height: 186mm; } .pr-slides h2 { font: 600 16pt sans-serif; margin: 0 0 6mm; } .pr-slides img { flex: 1; min-height: 0; object-fit: contain; width: 100%; }';
    return style;
  }
  style.textContent = `@page { size: ${sheet ? 'A3 landscape' : sizesMode() === 'in' ? 'letter' : 'A4'};   /* sizes in inch: US Letter paper (R2-U55) */ margin: 16mm 16mm 18mm;
  @bottom-right { content: counter(page) " / " counter(pages); font: 9pt sans-serif; color: #555; }
  ${label && !sheet ? `@top-left { content: ${JSON.stringify(label)}; font: 9pt sans-serif; color: #555; }` : ''} }
@page :first { @top-left { content: none; } }
.pg table, .pg figure, .pg-titleblock, .pg-message { break-inside: avoid; }
.pg thead { display: table-header-group; }
.pg h1, .pg h2, .pg h3, .pg h4, .pg h5, .pg h6, .pg figcaption { break-after: avoid; }
.pg > footer { display: none; }`;
  return style;
}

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
  copy.querySelectorAll(SCREEN_ONLY).forEach(node => node.remove());   // the language switch, the swap button, the file viewer: controls, not the document (DOC-042)
  copy.querySelectorAll('.selected').forEach(node => node.classList.remove('selected'));
  styles.forEach(node => inner.head.append(node));
  inner.head.append(paperStyle(inner, page)); inner.title = page.dataset.title || page.querySelector('h1, .pg-cover-title')?.textContent || 'Document';   // the page printed, not whatever page is on screen (R2-U37) inner.body.append(copy);
  const sheets = styles.filter(node => node.tagName === 'LINK').map(node => new Promise(done => { node.onload = node.onerror = done; window.setTimeout(done, 3000); }));
  const pictures = [...copy.querySelectorAll('img')].map(node => node.complete ? null : new Promise(done => { node.onload = node.onerror = done; window.setTimeout(done, 8000); }));   // a figure still loading is waited for, not printed blank (DOC-046)
  Promise.all([...sheets, ...pictures.filter(Boolean)]).then(() => { frame.contentWindow.focus(); frame.contentWindow.print(); });
  return true;
}

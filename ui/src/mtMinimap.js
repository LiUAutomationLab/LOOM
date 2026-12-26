import { ViewPlugin, EditorView } from '@codemirror/view';
import { forEachDiagnostic } from '@codemirror/lint';
import { statusAtLine } from './mtBuildStatusView.js';

// A minimap for the code view, as an edge strip: a 12 px hairline at rest (module heads and errors as ticks, a thumb for where you are), which opens to the whole
// file on hover, tinted by what MT knows (modules built, failed or blocked, errors, the caret line), with a peek of the line under the pointer. Click or drag to scroll.
// Preferences > Appearance > "Minimap in the code" switches it off (the page's data-minimap attribute, set by applySettings.js).

export const modeNow = () => (document.documentElement.dataset.minimap === 'off' ? 'off' : 'edge');

const ROW = 2;      // pixels a line takes when the file fits, at size 1 (Preferences > Minimap size multiplies it)
export const minimapScale = () => { const value = Number(document.documentElement.dataset.minimapScale); return value >= 1 && value <= 3 ? value : 2; };
const MAX_COLS = 110;

export const mtMinimap = () => [ViewPlugin.fromClass(class {
  constructor(view) {
    this.view = view;
    this.root = document.createElement('div');
    this.root.className = 'cm-mini';
    this.canvas = document.createElement('canvas');
    this.peek = document.createElement('div');
    this.peek.className = 'cm-mini-peek';
    this.root.append(this.canvas, this.peek);
    view.dom.appendChild(this.root);
    this.dragging = false;
    this.onMode = () => { this.apply(); this.draw(); };
    window.addEventListener('mt-minimap', this.onMode);
    this.onScroll = () => this.draw(true);
    view.scrollDOM.addEventListener('scroll', this.onScroll, { passive: true });
    this.resize = new ResizeObserver(() => this.draw());
    this.resize.observe(this.root);
    this.root.addEventListener('mousemove', event => this.hover(event));
    this.root.addEventListener('mouseleave', () => { this.peek.style.display = 'none'; });
    this.root.addEventListener('mousedown', event => { event.preventDefault(); this.dragging = true; this.go(event); });
    this.onMove = event => { if (this.dragging) this.go(event); };
    this.onUp = () => { this.dragging = false; };
    window.addEventListener('mousemove', this.onMove);
    window.addEventListener('mouseup', this.onUp);
    this.apply();
    this.scheduled = false;
    this.draw();
  }

  apply() {
    const mode = modeNow();
    this.root.dataset.mode = mode;
    this.root.style.display = mode === 'off' ? 'none' : '';
  }

  update(update) {
    if (update.docChanged || update.viewportChanged || update.selectionSet || update.geometryChanged || update.transactions.length) this.schedule();
  }

  schedule() {
    if (this.scheduled) return;
    this.scheduled = true;
    requestAnimationFrame(() => { this.scheduled = false; this.draw(); });
  }

  // line number -> y in the canvas: ROW px a line, squeezed to fit when the file is longer than the strip
  scale(lines, height) { return Math.min(ROW * minimapScale(), height / Math.max(1, lines)); }

  lineAtY(event) {
    const box = this.canvas.getBoundingClientRect(), doc = this.view.state.doc;
    const step = this.scale(doc.lines, box.height);
    return Math.min(doc.lines, Math.max(1, Math.floor((event.clientY - box.top) / step) + 1));
  }

  go(event) {
    const line = this.view.state.doc.line(this.lineAtY(event));
    this.view.dispatch({ effects: EditorView.scrollIntoView(line.from, { y: 'center' }) });
  }

  hover(event) {
        const line = this.view.state.doc.line(this.lineAtY(event));
    this.peek.textContent = `${line.number}  ${line.text.trim().slice(0, 70)}`;
    this.peek.style.display = 'block';
    this.peek.style.top = `${Math.max(0, event.clientY - this.root.getBoundingClientRect().top - 11)}px`;
  }

  draw() {
    const mode = this.root.dataset.mode;
    if (mode === 'off') return;
    const { canvas, view } = this, width = this.root.clientWidth, height = this.root.clientHeight;
    if (!width || !height) return;
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
      canvas.style.width = `${width}px`; canvas.style.height = `${height}px`;
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const doc = view.state.doc, step = this.scale(doc.lines, height), barH = Math.max(1, step - (step >= 2 ? 0.6 : 0));
    const css = getComputedStyle(view.dom), ink = css.color || '#888';
    const dim = 'rgba(150,160,170,.75)', accent = css.getPropertyValue('--c18765c').trim() || '#1b8f6a';
    const colour = { built: '#2f9e6e', failed: '#d1495b', warning: '#d9a441', blocked: '#8a8f98', suppressed: '#8a8f98' };
    const errors = new Set(); forEachDiagnostic(view.state, (d, from) => errors.add(view.state.doc.lineAt(from).number));
    const head = view.state.doc.lineAt(view.state.selection.main.head).number;
    const wide = width > 60, cols = Math.min(MAX_COLS * minimapScale(), width - 6), char = wide ? 1.15 * minimapScale() : 0.5;
    for (let n = 1; n <= doc.lines; n += 1) {
      const text = doc.line(n).text, trimmed = text.trimStart();
      if (!trimmed) continue;
      const y = (n - 1) * step, x = 3 + Math.min(cols * 0.4, (text.length - trimmed.length) * char), w = Math.max(2, Math.min(cols - (x - 3), trimmed.length * char));
      const isModule = /^\s*(module|class|MT)\b/.test(text), isComment = trimmed.startsWith('//');
      const status = statusAtLine(view.state, text);
      if (!wide) {   // the hairline: structure only
        if (isModule || errors.has(n)) { ctx.fillStyle = errors.has(n) ? colour.failed : status ? colour[status.state] : accent; ctx.fillRect(width - 9, y, 7, Math.max(1.5, barH)); }
        continue;
      }
      ctx.fillStyle = errors.has(n) ? colour.failed : status ? colour[status.state] : isComment ? 'rgba(150,160,170,.45)' : isModule ? ink : dim;
      if (n === head) ctx.fillStyle = accent;
      ctx.fillRect(x, y, w, barH);
    }
    if (!wide) {   // the thumb on the hairline
      const sc = view.scrollDOM, top = (sc.scrollTop / sc.scrollHeight) * doc.lines * step, h = Math.max(6, (sc.clientHeight / sc.scrollHeight) * doc.lines * step);
      ctx.fillStyle = 'rgba(128,128,128,.4)'; ctx.fillRect(width - 3, top, 2, h);
      return;
    }
    {   // the viewport box
      const sc = view.scrollDOM, ratio = (doc.lines * step) / Math.max(1, sc.scrollHeight);
      const top = sc.scrollTop * ratio, h = Math.max(8, sc.clientHeight * ratio);
      ctx.fillStyle = 'rgba(128,128,128,.16)'; ctx.fillRect(0, top, width, h);
      ctx.fillStyle = 'rgba(128,128,128,.45)'; ctx.fillRect(width - 2, top, 2, h);
    }
  }

  destroy() {
    window.removeEventListener('mt-minimap', this.onMode);
    window.removeEventListener('mousemove', this.onMove);
    window.removeEventListener('mouseup', this.onUp);
    this.view.scrollDOM.removeEventListener('scroll', this.onScroll);
    this.resize.disconnect();
    this.root.remove();
  }
}), EditorView.baseTheme({
  '&': { position: 'relative' },
  '.cm-mini': { position: 'absolute', top: 0, bottom: 0, right: 0, zIndex: 5, overflow: 'hidden', cursor: 'pointer', transition: 'opacity .18s ease, width .18s ease, background-color .18s ease', userSelect: 'none' },
  '.cm-mini canvas': { display: 'block' },
  '.cm-mini-peek': { display: 'none', position: 'absolute', right: '104px', maxWidth: '420px', padding: '2px 8px', borderRadius: '6px', font: '11px var(--code-font)', whiteSpace: 'pre', background: 'var(--cffffff, #fff)', color: 'inherit', border: '1px solid rgba(128,128,128,.35)', pointerEvents: 'none', boxShadow: '0 4px 14px rgba(0,0,0,.25)' },
  // edge: a hairline that opens to the full minimap
  '.cm-mini[data-mode=edge]': { width: '12px', opacity: 0.85 },
  '.cm-mini[data-mode=edge]:hover': { width: '104px', opacity: 1, backgroundColor: 'rgba(128,128,128,.07)' },
  // Preferences > Minimap size: the open strip is wider for the larger sizes (the page's data-minimap-scale, set by applySettings.js)
  ':root[data-minimap-scale="2"] & .cm-mini[data-mode=edge]:hover': { width: '150px' },
  ':root[data-minimap-scale="3"] & .cm-mini[data-mode=edge]:hover': { width: '200px' },
  ':root[data-minimap-scale="2"] & .cm-mini-peek': { right: '150px' },
  ':root[data-minimap-scale="3"] & .cm-mini-peek': { right: '200px' },
})];

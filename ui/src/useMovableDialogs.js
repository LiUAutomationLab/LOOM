import { useEffect } from 'react';
import { EDGES, clampOffset, draggedOffset, readOffset, readSize, resizedBox, saveOffset, saveSize, sizeLimits } from './dialogPosition.js';

// Makes every dialog (`.modal`) movable by its title bar (`.modal-heading`), and remembers where each one was left.
// One listener for the whole app, so each dialog needs no code of its own. Double-click the title bar to put it back.
// The remembered name is the dialog's kind (its title id), so every Insert dialog shares one position.
// Every dialog can also be resized by dragging its edges or corners; the size is remembered by the same name, and a double click on an
// edge puts the size back. The handles are fixed-position elements beside the dialog, so they stay put while its content scrolls.
const nameOf = modal => modal.getAttribute('aria-labelledby') || modal.getAttribute('aria-label') || modal.querySelector('h2')?.textContent?.trim() || '';
const HANDLE = '.modal-heading, .pref-head';
const offsetOf = modal => ({ x: Number(modal.dataset.dx) || 0, y: Number(modal.dataset.dy) || 0 });

function place(modal, offset) {
  modal.dataset.dx = offset.x; modal.dataset.dy = offset.y;
  modal.style.translate = offset.x || offset.y ? `${offset.x}px ${offset.y}px` : '';
}

function limits(modal, offset) {
  const rect = modal.getBoundingClientRect();
  const now = offsetOf(modal);   // where it is drawn at the moment: its centred position is that minus the current offset
  return clampOffset(offset, { left: rect.left - now.x, top: rect.top - now.y, width: rect.width, height: rect.height }, { width: window.innerWidth, height: window.innerHeight });
}

const handles = new Map();   // dialog -> the element holding its eight resize handles

function applySize(modal, size) {
  if (size && modal.hasAttribute('data-auto-height')) { modal.style.width = `${size.width}px`; return; }   // its height follows its content (a dialog whose code bar opens and closes): only the width is remembered
  if (!size) { modal.style.width = ''; modal.style.height = ''; modal.style.maxHeight = ''; modal.classList.remove('modal-sized'); return; }
  modal.style.width = `${size.width}px`; modal.style.height = `${size.height}px`; modal.style.maxHeight = 'none';
  modal.classList.toggle('modal-sized', Boolean(modal.querySelector(':scope > .modal-body, :scope > .pref-body')));   // a header, a scrolling body and a footer that stays in view
}

// Keeps a dialog's handles on its edges.
function syncHandles(modal) {
  const holder = handles.get(modal);
  if (!holder) return;
  const rect = modal.getBoundingClientRect(), edge = 5;
  holder.style.cssText = `left:${rect.left}px;top:${rect.top}px;width:${rect.width}px;height:${rect.height}px`;
  holder.hidden = rect.width === 0;
  holder.querySelectorAll('.dialog-resize').forEach(handle => {
    const side = handle.dataset.edge;
    handle.style.cssText = `${side.includes('w') ? `left:${-edge}px;` : side.includes('e') ? `right:${-edge}px;` : 'left:10px;right:10px;'}${side.includes('n') ? `top:${-edge}px;` : side.includes('s') ? `bottom:${-edge}px;` : 'top:10px;bottom:10px;'}${side.length === 2 ? 'width:14px;height:14px;' : side === 'n' || side === 's' ? `height:${edge * 2}px;` : `width:${edge * 2}px;`}`;
  });
}

export default function useMovableDialogs() {
  useEffect(() => {
    const observer = new ResizeObserver(entries => entries.forEach(entry => syncHandles(entry.target)));
    const addHandles = modal => {
      const holder = document.createElement('div');
      holder.className = 'dialog-resizers'; holder.setAttribute('aria-hidden', 'true');
      EDGES.forEach(edge => { const handle = document.createElement('div'); handle.className = 'dialog-resize'; handle.dataset.edge = edge; holder.appendChild(handle); });
      document.body.appendChild(holder); handles.set(modal, holder); observer.observe(modal); syncHandles(modal);
    };
    const restore = modal => {
      if (modal.dataset.movable || modal.closest('.feature-slot')) return;     // a panel docked in the 3D view stays where it is: no remembered offset, no handles
      modal.dataset.movable = '1';
      const name = nameOf(modal), size = readSize(globalThis.localStorage, name);
      if (size) { const box = sizeLimits({ width: window.innerWidth, height: window.innerHeight }); applySize(modal, { width: Math.min(size.width, box.maxWidth), height: Math.min(size.height, box.maxHeight) }); }
      const saved = readOffset(globalThis.localStorage, name);
      if (saved) place(modal, limits(modal, saved));
      addHandles(modal);
    };
    const sweep = () => handles.forEach((holder, modal) => { if (!modal.isConnected) { holder.remove(); handles.delete(modal); observer.unobserve(modal); } });
    const scan = () => { sweep(); document.querySelectorAll('.modal').forEach(restore); handles.forEach((_, modal) => syncHandles(modal)); };
    scan();
    const onWindow = () => handles.forEach((_, modal) => syncHandles(modal));
    window.addEventListener('resize', onWindow);
    const watcher = new MutationObserver(scan);
    watcher.observe(document.body, { childList: true, subtree: true });

    const grabEdge = event => {
      const handle = event.target.closest?.('.dialog-resize');
      if (!handle || event.button !== 0) return false;
      const holder = handle.parentElement, modal = [...handles].find(([, value]) => value === holder)?.[0];
      if (!modal) return false;
      const rect = modal.getBoundingClientRect(), box = sizeLimits({ width: window.innerWidth, height: window.innerHeight }), edge = handle.dataset.edge;
      const start = { width: rect.width, height: rect.height, ...offsetOf(modal) }, from = { x: event.clientX, y: event.clientY };
      document.body.classList.add('dialog-resizing'); document.body.dataset.resizeEdge = edge;
      const move = moveEvent => {
        const next = resizedBox(start, edge, { x: moveEvent.clientX - from.x, y: moveEvent.clientY - from.y }, box);
        applySize(modal, next); place(modal, { x: next.x, y: next.y }); syncHandles(modal);
      };
      const stop = () => {
        document.removeEventListener('pointermove', move); document.removeEventListener('pointerup', stop); document.removeEventListener('pointercancel', stop);
        document.body.classList.remove('dialog-resizing'); delete document.body.dataset.resizeEdge;
        const done = modal.getBoundingClientRect();
        saveSize(globalThis.localStorage, nameOf(modal), { width: Math.round(done.width), height: Math.round(done.height) });
        saveOffset(globalThis.localStorage, nameOf(modal), offsetOf(modal));
      };
      document.addEventListener('pointermove', move); document.addEventListener('pointerup', stop); document.addEventListener('pointercancel', stop);
      event.preventDefault();
      return true;
    };
    const down = event => {
      if (grabEdge(event)) return;
      const heading = event.target.closest?.(HANDLE);
      const modal = heading?.closest('.modal');
      if (!modal || modal.closest('.feature-slot') || event.button !== 0 || event.target.closest('button, input, select, textarea, a')) return;
      const start = offsetOf(modal), from = { x: event.clientX, y: event.clientY };
      document.body.classList.add('dialog-moving');
      const move = moveEvent => place(modal, limits(modal, draggedOffset(start, from, { x: moveEvent.clientX, y: moveEvent.clientY })));
      const stop = () => {
        document.removeEventListener('pointermove', move); document.removeEventListener('pointerup', stop); document.removeEventListener('pointercancel', stop);
        document.body.classList.remove('dialog-moving');
        saveOffset(globalThis.localStorage, nameOf(modal), offsetOf(modal));
      };
      document.addEventListener('pointermove', move); document.addEventListener('pointerup', stop); document.addEventListener('pointercancel', stop);
      event.preventDefault();
    };
    const reset = event => {
      const edge = event.target.closest?.('.dialog-resize');
      if (edge) {   // a double click on an edge puts the dialog back to its own size
        const modal = [...handles].find(([, value]) => value === edge.parentElement)?.[0];
        if (modal) { applySize(modal, null); place(modal, offsetOf(modal)); saveSize(globalThis.localStorage, nameOf(modal), null); requestAnimationFrame(() => syncHandles(modal)); }
        return;
      }
      const heading = event.target.closest?.(HANDLE);
      const modal = heading?.closest('.modal');
      if (!modal || modal.closest('.feature-slot') || event.target.closest('button, input, select, textarea, a')) return;
      place(modal, { x: 0, y: 0 });
      saveOffset(globalThis.localStorage, nameOf(modal), { x: 0, y: 0 });
    };
    document.addEventListener('pointerdown', down); document.addEventListener('dblclick', reset);
    return () => { watcher.disconnect(); observer.disconnect(); window.removeEventListener('resize', onWindow); handles.forEach(holder => holder.remove()); handles.clear(); document.removeEventListener('pointerdown', down); document.removeEventListener('dblclick', reset); };
  }, []);
}

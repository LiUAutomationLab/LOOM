import React, { useState } from 'react';
import { menuFit, submenuFit, submenuOnWindow } from './menuFit.js';
import { ArrowUpFromLine, ChevronRight, CircleDot, CornerUpRight, Crosshair, Download, Expand, Eye, EyeOff, History, Home, Info, Layers, Layers2, ListTree, Minus, Move3d, Palette,
  Folder, PencilLine, PencilRuler, Printer, Redo2, Ruler, ScanEye, Slash, SquareDashed, SquareSplitHorizontal, Trash2, Triangle, Undo2, Weight, Axis3d, Dot, Anchor, Check, Combine, Copy, FilePlus2, Grid3x3, Link, Link2, MousePointer2, Repeat, Settings2, Star, Tag, Ungroup, Unlink, X } from 'lucide-react';

// the icons by name, for the menus and the pick bar's mini toolbar (EntityTools.jsx)
export const ICONS = { Folder, ArrowUpFromLine, CircleDot, CornerUpRight, Crosshair, Download, Expand, Eye, EyeOff, History, Home, Info, Layers, Layers2, ListTree, Minus, Move3d, Palette, PencilLine,
  PencilRuler, Printer, Redo2, Ruler, ScanEye, Slash, SquareDashed, SquareSplitHorizontal, Trash2, Triangle, Undo2, Weight, Axis3d, Dot, Anchor, Check, Combine, Copy, FilePlus2, Grid3x3, Link, Link2, MousePointer2, Repeat, Settings2, Star, Tag, Ungroup, X, Unlink };

// The items of a right-click menu (from sceneContext.js): plain rows, rules, and rows with a sub-menu that opens beside them. `iconFor(item)`:
// an icon of the caller's own for a row (the sketch's relation icons, audit SK-013), else the row's named lucide icon.
export default function SceneMenu({ items, onRun, iconFor }) {
  const [open, setOpen] = useState(null);
  return <>{items.map((item, index) => {
    if (item.rule) return <hr key={`rule${index}`} className="menu-rule" />;
    if (item.row) return <div key={item.id} className="menu-icon-row" role="group" aria-label={item.label} onMouseEnter={() => setOpen(null)}>   {/* a row of icon buttons on top (the sketch's, audit SK-042) */}
      {item.row.map(child => { const ChildIcon = ICONS[child.icon] || null; return <button key={child.id} type="button" role="menuitem" title={child.label} aria-label={child.label} disabled={child.disabled} onClick={() => onRun(child)}>{iconFor?.(child) || (ChildIcon && <ChildIcon size={16} />)}</button>; })}</div>;
    const Icon = ICONS[item.icon] || null, own = iconFor?.(item);
    const body = <>{own || (Icon ? <Icon size={15} /> : <span style={{ width: 15 }} />)}{item.label}{item.key && !item.children && <kbd>{item.key}</kbd>}
      {item.children && <ChevronRight size={13} style={{ marginLeft: 'auto' }} />}</>;
    if (item.children) return <div key={item.id} className="menu-sub">
      <button role="menuitem" aria-haspopup="menu" aria-expanded={open === item.id} className={open === item.id ? 'open' : ''} disabled={item.disabled}
        onClick={event => setOpen(event.detail || open !== item.id ? item.id : null)} onMouseEnter={() => setOpen(item.id)}>{body}</button>
      {open === item.id && <div className="scene-context-menu scene-submenu" role="menu" ref={fitSubmenu}>
        {item.children.map((child, at) => {   // a sub-menu's rows: plain, or with an icon and key (More, PF-018), and rules between groups
          if (child.rule) return <hr key={`rule${at}`} className="menu-rule" />;
          const ChildIcon = ICONS[child.icon] || null, own = iconFor?.(child);
          return <button key={child.id} role="menuitem" className={child.danger ? 'danger' : ''} disabled={child.disabled} onClick={() => onRun(child)}>{own || (ChildIcon && <ChildIcon size={15} />)}{child.label}{child.key && <kbd>{child.key}</kbd>}</button>;
        })}</div>}
    </div>;
    return <button key={item.id} role="menuitem" className={item.danger ? 'danger' : ''} title={item.title} disabled={item.disabled} onClick={() => onRun(item)} onMouseEnter={() => setOpen(null)}>{body}</button>;
  })}</>;
}

// A sub-menu that would run past the bottom of the window moves up (and scrolls if it is taller than the window); past the right edge, it opens to the left.
function fitSubmenu(element) {
  if (!element) return;
  element.style.maxHeight = `${Math.max(60, window.innerHeight - 8)}px`;      // lift the stylesheet's 60vh first so the box measured is the one that will be drawn
  const box = element.getBoundingClientRect(), fit = submenuFit(box, { w: window.innerWidth, h: window.innerHeight });
  if (fit.dy) element.style.top = `${-4 - fit.dy}px`;
  if (fit.flip) { element.style.left = 'auto'; element.style.right = 'calc(100% + 2px)'; }
  // A menu taller than the window scrolls, and what scrolls clips what stands beside it: no sub-menu of the face menu was seen in a window 700 px high.
  // There the sub-menu is placed on the window instead of on its row.
  const menu = element.parentElement?.closest('.scene-context-menu'), row = element.parentElement?.getBoundingClientRect();
  if (menu && row && menu.scrollHeight > menu.clientHeight + 1) {
    const place = submenuOnWindow(box, row, menu.getBoundingClientRect(), { w: window.innerWidth, h: window.innerHeight });
    Object.assign(element.style, { position: 'fixed', right: 'auto', left: `${place.left}px`, top: `${place.top}px` });
  }
}

// A menu that would run past the bottom or right of the window moves up or left to fit (use as the menu element's ref); one taller than the window is
// capped to it and scrolls (menuFit.js, Audit PF-018: the face menu was clipped top and bottom).
export function fitMenu(element) {
  if (!element) return;
  const box = element.getBoundingClientRect(), fit = menuFit(box, { w: window.innerWidth, h: window.innerHeight });
  if (fit.top !== null) element.style.top = `${fit.top}px`;
  if (fit.left !== null) element.style.left = `${fit.left}px`;
  if (fit.maxHeight !== null) { element.style.maxHeight = `${fit.maxHeight}px`; element.style.overflowY = 'auto'; }
}

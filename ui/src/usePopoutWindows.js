import { useCallback, useEffect, useRef, useState } from 'react';
import {preparePopoutStyles} from './popoutStyles.js';

export default function usePopoutWindows() {
  const windows = useRef(new Map());
  const [targets, setTargets] = useState({});

  const close = useCallback(id => {
    const popup = windows.current.get(id);
    windows.current.delete(id);
    setTargets(current => {
      if (!current[id]) return current;
      const next = { ...current };
      delete next[id];
      return next;
    });
    if (popup && !popup.closed) popup.close();
  }, []);

  const focus = useCallback(id => {
    const popup = windows.current.get(id);
    if (popup && !popup.closed) { popup.focus(); return true; }
    return false;
  }, []);

  const open = useCallback((id, title) => {
    if (focus(id)) return true;
    let popup;
    try { popup = window.open('', `loom-${id}`, 'popup,width=1100,height=780,resizable=yes,scrollbars=yes'); }
    catch { return false; }
    if (!popup || popup.closed) return false;
    popup.document.head.innerHTML = '<meta name="viewport" content="width=device-width, initial-scale=1">';
    popup.document.title = `${title} - LOOM`;
    const icon = popup.document.createElement('link');
    icon.rel = 'icon';
    icon.type = 'image/svg+xml';
    icon.href = new URL('/loom-icon.svg', window.location.href).href;
    popup.document.head.appendChild(icon);
    popup.document.body.className = 'mt-popout-body';
    const root = popup.document.createElement('div');
    root.className = 'mt-popout-root';
    root.textContent = 'Preparing view…';
    popup.document.body.appendChild(root);
    windows.current.set(id, popup);
    popup.addEventListener('pagehide', () => {
      if (windows.current.get(id) === popup) close(id);
    }, { once: true });
    preparePopoutStyles(document,popup.document,popup).then(()=>{
      if(popup.closed || windows.current.get(id)!==popup)return;
      root.textContent='';
      setTargets(current => ({ ...current, [id]: root }));
    }).catch(()=>{
      if(!popup.closed && windows.current.get(id)===popup)
        root.textContent='Could not load the view styles. Close this window and try again.';
    });
    popup.focus();
    return true;
  }, [close, focus]);

  useEffect(() => () => {
    windows.current.forEach(popup => { if (!popup.closed) popup.close(); });
    windows.current.clear();
  }, []);

  return { targets, open, close, focus };
}

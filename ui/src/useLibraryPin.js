import { useLayoutEffect, useState } from 'react';

// The pin in the Library's header. Pinned: the Library stands beside the model, stays open, and is open again when the Studio starts.
// Not pinned (the first start): it opens over the view, so the model keeps its size, and a click outside it puts it away (App.jsx).
export const LIBRARY_PIN_KEY = 'mt-library-pin';
export const readLibraryPin = storage => { try { return storage?.getItem(LIBRARY_PIN_KEY) === '1'; } catch { return false; } };
const savePin = (storage, on) => { try { storage?.setItem(LIBRARY_PIN_KEY, on ? '1' : '0'); } catch { /* private window: just not remembered */ } };

export default function useLibraryPin() {
  const [docked, setDockedState] = useState(() => readLibraryPin(globalThis.localStorage));
  const setDocked = on => { setDockedState(on); savePin(globalThis.localStorage, on); };
  return [docked, setDocked];
}

// Over the view the Library starts under the ribbon, so the tools stay in reach: --library-top on the body that holds both.
export function useLibraryTop(over, ...shown) {
  useLayoutEffect(() => {
    const body = document.querySelector('.studio-body');
    if (!over || !body) return undefined;
    const set = () => {
      const ribbon = [...body.querySelectorAll('.ribbon, .ribbon-hidden-bar')].find(node => node.getClientRects().length);   // the open model's; the other tabs' are hidden
      body.style.setProperty('--library-top', `${ribbon ? Math.max(0, Math.round(ribbon.getBoundingClientRect().bottom - body.getBoundingClientRect().top)) : 0}px`);
    };
    set();
    window.addEventListener('mt-ribbon-size', set);   // a ribbon came, went or changed its height (Ribbon.jsx)
    return () => { window.removeEventListener('mt-ribbon-size', set); body.style.removeProperty('--library-top'); };
  }, [over, ...shown]);   // eslint-disable-line react-hooks/exhaustive-deps
}

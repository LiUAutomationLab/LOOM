import { useEffect, useRef, useState } from 'react';

// The bodies in the 3D view with their boxes in metres, read again when the model is built again (view:bodies in ThreeWireframe). `read` shapes the list.
export function useViewBodies(read = rows => rows, on = true) {
  const [bodies, setBodies] = useState([]), signature = useRef('');
  useEffect(() => {
    if (!on) return undefined;
    const look = () => window.dispatchEvent(new CustomEvent('mt-view-command', { detail: { action: 'view:bodies', reply: rows => {
      const now = rows.map(row => `${row.id}:${row.box}`).join('|');
      if (now !== signature.current) { signature.current = now; setBodies(read(rows)); }
    } } }));
    look();
    const timer = window.setInterval(look, 1000);
    return () => window.clearInterval(timer);
  }, [on]);
  return bodies;
}

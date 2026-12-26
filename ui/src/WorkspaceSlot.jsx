import React, { useEffect, useRef } from 'react';

// The empty element a workspace's tab of controls draws in (workspaceTabs.js `host`). Every open model keeps its own Browser, so only the one on
// screen (the one with a size) is given out.
export default function WorkspaceSlot({ host }) {
  const ref = useRef(null);
  useEffect(() => {
    const element = ref.current, leave = () => host(now => (now === element ? null : now));
    const look = () => { if (element.getBoundingClientRect().width > 0) host(element); else leave(); };
    look();
    const watch = new ResizeObserver(look); watch.observe(element);
    return () => { watch.disconnect(); leave(); };
  }, [host]);
  return <div className="browser-body browser-slot" ref={ref} />;
}

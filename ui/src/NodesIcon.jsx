import React from 'react';
// The icon of the Nodes view: two blocks joined by a curved wire, like the nodes on the canvas.
// Same props as a lucide icon, so it sits in the tab bar like the others.
export default function NodesIcon({ size = 15, strokeWidth = 2, className, ...rest }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>
    <rect x="2.5" y="3.5" width="8" height="6" rx="1.8" />
    <rect x="13.5" y="14.5" width="8" height="6" rx="1.8" />
    <path d="M10.5 6.5H14a3.5 3.5 0 0 1 3.5 3.5v4.5" />
    <circle cx="10.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
    <circle cx="17.5" cy="14.5" r="1" fill="currentColor" stroke="none" />
  </svg>;
}

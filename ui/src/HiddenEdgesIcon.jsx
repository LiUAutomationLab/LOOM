import React from 'react';
// The icon of the Hidden edges style: lucide's box outline with the three edges at its back dashed, as CAD tools show it.
// Same props as a lucide icon. Hidden line keeps the dashed square, so the two styles are not mixed up.
export default function HiddenEdgesIcon({ size = 24, strokeWidth = 2, className, ...rest }) {
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>
    <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
    <path d="M12 12V3M12 12l-8 4.6M12 12l8 4.6" strokeDasharray="2 3.2" />
  </svg>;
}

import React from 'react';

// The MT Studio mark: three circles and one arrow, in green. There are three readings (A pull request, B triangle with
// the arrow out, C merge up); one is picked at random per page load (index.html picks it and sets window.__mtLogo, so the
// favicon and the in-page mark agree). The geometry is on a 24 grid; the favicon script in index.html repeats the same
// shapes, so change both together. Strokes are a little heavier at small sizes so the fine lines survive in the top bar.
export const LOGO_MARKS = {
  A: '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M6 7.5V16.5"/><path d="M18 16.5V9.5Q18 6 14.5 6H11"/><path d="M13.2 3.6L10.8 6L13.2 8.4"/>',
  B: '<circle cx="6" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/><circle cx="14" cy="12" r="2.5"/><path d="M6 8.5V15.5M8 7.6L12 10.4M8 16.4L12 13.6"/><path d="M16.5 12H21.5"/><path d="M19.4 9.8L21.6 12L19.4 14.2"/>',
  C: '<circle cx="12" cy="4.5" r="2.5"/><circle cx="5" cy="19.5" r="2.5"/><circle cx="19" cy="19.5" r="2.5"/><path d="M5 17C5 13 12 16 12 12"/><path d="M19 17C19 13 12 16 12 12"/><path d="M12 7V14"/><path d="M9.8 9.6L12 7.4L14.2 9.6"/>',
};
const KEYS = Object.keys(LOGO_MARKS);
const PICKED = (typeof window !== 'undefined' && LOGO_MARKS[window.__mtLogo]) ? window.__mtLogo : KEYS[Math.floor(Math.random() * KEYS.length)];

export default function Logo({ size = 22, strokeWidth, className = 'logo' }) {
  const weight = strokeWidth ?? (size <= 18 ? 2.3 : size <= 24 ? 2 : 1.7);
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" style={{ color: 'var(--logo-green, #3ddc84)' }} strokeWidth={weight} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <g dangerouslySetInnerHTML={{ __html: LOGO_MARKS[PICKED] }} />
  </svg>;
}

// Tabler Icons (outline), MIT License, Copyright (c) 2020-2024 Paweł Kuna, https://tabler.io/icons
// Only the icons the library lists use, copied from the @tabler/icons package (icons/outline/<name>.svg): the paths of each, 24x24, stroke 2.
// A small local copy instead of the whole package. lucide stays the set for everything else in the app.
import React from 'react';
import { TABLER_PATHS } from './tablerPaths.js';

export default function TablerIcon({ name, size = 14, className, ...rest }) {
  const paths = TABLER_PATHS[name] || TABLER_PATHS.box;
  return <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className ? 'tabler-icon ' + className : 'tabler-icon'} data-tabler={name} aria-hidden="true" focusable="false" {...rest}>
    {paths.map((d, i) => <path key={i} d={d} />)}
  </svg>;
}

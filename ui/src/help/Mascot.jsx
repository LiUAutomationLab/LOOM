import React from 'react';
import Mascot3D, { MOODS, VARIANTS, MAX_YAW } from './Mascot3D.jsx';
import Mascot2D from './Mascot2D.jsx';
import MascotFlat from './MascotFlat.jsx';

// The MT Studio helpers (Oscar, Aref, Mehdi, Hamideh; personas.js). A simple 3D head (soft clay) that turns toward the pointer, up to 62 degrees each
// way. Where WebGL is not available the flat 2D drawing is used instead, with the same props.
export { MOODS, VARIANTS, MAX_YAW };
// Without WebGL every helper has a flat drawing: Oscar's own (Mascot2D), and one drawn from the same data for the others (MascotFlat).
export default function Mascot({ persona = 'oscar', ...props }) {
  return <Mascot3D {...props} persona={persona} fallback={persona === 'oscar' ? <Mascot2D {...props} /> : <MascotFlat persona={persona} {...props} />} />;
}

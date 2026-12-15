// A mate's flip, said one way and turned over in the view (Audit AS-011, 2026-12-08). flip meant "faces against each other" on Mate and the joints
// but "flush" on Constrain; the labels now name both sides in the same words (anti-aligned: against; aligned: flush, as SolidWorks' alignment
// buttons do), a blue arrow is left at the last face clicked (the Edge flange's flip arrow, SM-003: a click on it turns flip over), and Tab
// turns it over while the pointer is in the 3D view, as during a SolidWorks SmartMate.
export const MATE_FLIP_CLASSES = new Set(['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint',
  'PinSlotJoint', 'UniversalJoint', 'GeneralJoint', 'Constrain']);
export const mateFlipFor = className => MATE_FLIP_CLASSES.has(String(className || '').split('.').pop());

// What flip true means for the class, in the shared words.
export const flipMeaning = className => (String(className || '').endsWith('.Constrain') ? 'aligned' : 'anti-aligned');

// Tab in the view (not in a box of the panel, where it moves to the next row) turns the flip over: returns the listener's clean-up.
export function tabFlips(onFlip) {
  const key = event => {
    if (event.key !== 'Tab' || event.ctrlKey || event.altKey || event.metaKey) return;
    const at = event.target;
    if (at && at.closest?.('input, select, textarea, button, [contenteditable="true"], .module-form, .feature-panel')) return;
    event.preventDefault();
    onFlip();
  };
  window.addEventListener('keydown', key);
  return () => window.removeEventListener('keydown', key);
}

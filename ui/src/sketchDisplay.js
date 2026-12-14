// What the 3D view shows of each sketch (CM052), chosen in the Browser's sketch menu: Show/Hide the sketch, Hide/Show Profile (the shaded
// closed regions), Show/Hide Dimensions. One choice per sketch per open file, for this session; unset means the default (sketchProfiles.displayOf).
// Readers listen to 'mt-sketch-display'.
const choices = new Map();   // path -> Map(name -> { shown?, profile?, dims? })

export const sketchChoices = path => choices.get(path || '') || new Map();

export function setSketchChoice(path, name, change) {
  const key = path || '', file = new Map(choices.get(key) || []);
  file.set(name, { ...(file.get(name) || {}), ...change });
  choices.set(key, file);
  window.dispatchEvent(new CustomEvent('mt-sketch-display', { detail: { path: key, name } }));
}

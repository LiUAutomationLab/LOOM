// Why a 3D view has no picture (2026-12-14): the browser said "Error creating WebGL context." and nothing else, with both graphics cards filled by a
// local model. `LOST` is the view that had a picture and lost it.
export const LOST = 'context lost';

export function graphicsProblem(reason) {
  return { title: reason === LOST ? 'The 3D view lost the graphics card' : 'The 3D view could not start',
    text: 'The browser gets no graphics memory. This happens when another program fills the graphics card, often a local AI model, or when many 3D pages are open. Free some of it, then try again. Your model is not affected.' };
}

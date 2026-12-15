// Save with a feature panel open (GAP-014, 2026-12-13): the panel's live preview is in the MT, and Ctrl+S wrote it to the file before anybody pressed OK.
// The save asks the panel on screen to take its preview out, saves, and the panel then puts the preview back. Pressing OK afterwards works as before.
const ASIDE = 'mt-panel-set-aside', RESUME = 'mt-panel-resume';

// The save's side: { name, base } of the panel whose preview was taken out (`base`: the text to wait for), or null when none was in the text.
export function setPanelAside(win = window) {
  const detail = { taken: null };
  win.dispatchEvent(new CustomEvent(ASIDE, { detail }));
  return detail.taken;
}
export const resumePanel = (win = window) => win.dispatchEvent(new CustomEvent(RESUME));

// The panel's side: `take` takes the preview out and gives { name, base }, or null when it has none in; `resume` starts it again.
export function onSetAside(take, resume, win = window) {
  const aside = event => { if (!event.detail.taken) event.detail.taken = take() || null; };
  win.addEventListener(ASIDE, aside); win.addEventListener(RESUME, resume);
  return () => { win.removeEventListener(ASIDE, aside); win.removeEventListener(RESUME, resume); };
}
export const savedWithout = name => `Saved without the open ${name}. Press OK in its panel to add it, then save again.`;

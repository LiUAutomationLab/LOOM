// When a feature panel's live preview runs (audit PF-031, 2026-12-08). A preview applies the change to the draft and builds the whole
// model, so on a heavy model every pause in typing started a build that the next key made stale. Two cheap levers:
//   - design.livePreview (Preferences, and the Preview box in the panel's footer): off, nothing builds until OK or Apply;
//   - the wait before a preview grows with what the last one took: 600 ms as before, up to 2.5 s on a model whose preview takes that long.
import { getValues, setValues } from './settings.js';

export const BASE_DELAY_MS = 600;
export const MAX_DELAY_MS = 2500;
let lastSeconds = 0;

export const livePreviewOn = (values = getValues()) => values['design.livePreview'] !== false;
export function setLivePreview(on) { setValues({ ...getValues(), 'design.livePreview': Boolean(on) }); }

/** The wait before a preview starts, from how long the last preview took (seconds). */
export const previewDelay = (seconds = lastSeconds) => Math.round(Math.min(MAX_DELAY_MS, Math.max(BASE_DELAY_MS, seconds * 1000)));

/** Record how long a preview took, start to finish (seconds); a cancelled or failed one counts as well, it held the build as long. */
export function notePreviewSeconds(seconds) { if (Number.isFinite(seconds) && seconds >= 0) lastSeconds = seconds; }
export const lastPreviewSeconds = () => lastSeconds;

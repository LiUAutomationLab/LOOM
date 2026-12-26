import { draftOf, keepDraft, typed } from './documentDraft.js';

// What the figure picker (FigurePicture.jsx) needs without React: setting a figure's file in MT text, and shrinking a large picture.

const STRING = '"(?:[^"\\\\]|\\\\.)*"';
const escapeRegExp = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** `text` with figure `anchor` showing the file `from`: its `from "..."` replaced, or added before the `;`. Unchanged when there is no such figure. */
export function setFigureFrom(text, anchor, from) {
  const found = new RegExp(`(^|\\n)([ \\t]*figure\\s+${escapeRegExp(anchor)}\\s+${STRING})([^;{}]*);`).exec(text);
  if (!found) return text;
  const tail = found[3], written = `from ${JSON.stringify(from)}`;
  const next = new RegExp(`\\bfrom\\s+${STRING}`).test(tail) ? tail.replace(new RegExp(`\\bfrom\\s+${STRING}`), () => written) : `${tail.replace(/\s+$/, '')} ${written}`;
  const start = found.index + found[1].length + found[2].length;
  return text.slice(0, start) + next + text.slice(start + tail.length);
}

/** Write figure `anchor`'s file into the draft of `path` in the draft store (documentDraft.js), and tell the Documents page that is on screen.
 * The store, not a page's state: choosing "Use the 3D view" shows the 3D view for a moment, and the Documents page that comes back is a new one. */
export function chooseFigure(path, anchor, from, store = { draftOf, keepDraft, typed }) {
  const now = store.draftOf(path);
  if (!now) return false;
  const text = setFigureFrom(now.text, anchor, from);
  if (text === now.text) return false;
  store.keepDraft(path, store.typed(now, text));
  window.dispatchEvent(new CustomEvent('mt-docs-draft-changed', { detail: { path } }));
  return true;
}

// The server takes about 2 MB in one request (studio_server.read_json); a picture in a report needs no more than 2400 points across.
export const MOST_BYTES = 1_400_000, MOST_SIDE = 2400;

const asDataUrl = blob => new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = () => reject(new Error('The file could not be read.')); reader.readAsDataURL(blob); });

/** The file as a data: URL, a large photo made smaller (JPEG) so it can be sent. An SVG is sent as it is. */
export async function smaller(file) {
  if (!/^image\/(png|jpeg|svg\+xml)$/.test(file.type)) throw new Error('A figure shows a PNG, JPEG or SVG picture.');
  if (file.type === 'image/svg+xml') {
    if (file.size > MOST_BYTES) throw new Error('The SVG is larger than 1.4 MB.');
    return asDataUrl(file);
  }
  const url = await asDataUrl(file);
  const picture = await new Promise((resolve, reject) => { const image = new Image(); image.onload = () => resolve(image); image.onerror = () => reject(new Error('The picture could not be read.')); image.src = url; });
  if (file.size <= MOST_BYTES && Math.max(picture.width, picture.height) <= MOST_SIDE) return url;
  for (const [side, quality] of [[MOST_SIDE, 0.9], [1800, 0.85], [1200, 0.8]]) {
    const scale = Math.min(1, side / Math.max(picture.width, picture.height)), canvas = document.createElement('canvas');
    canvas.width = Math.round(picture.width * scale); canvas.height = Math.round(picture.height * scale);
    canvas.getContext('2d').drawImage(picture, 0, 0, canvas.width, canvas.height);
    const made = canvas.toDataURL('image/jpeg', quality);
    if (made.length * 0.75 <= MOST_BYTES) return made;
  }
  throw new Error('The picture is too large to send, even made smaller.');
}

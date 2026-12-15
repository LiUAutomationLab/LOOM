// The name in front of a sketch size in the editor: `width := 80 mm` (sketchSizes.js). Apart, so the model can read it without importing that file.
export const SIZE = /^\s*([A-Za-z_]\w*)\s*:=\s*/;
export const sizeName = text => SIZE.exec(String(text ?? ''))?.[1] || '';
export const sizeBody = text => String(text ?? '').replace(SIZE, '');
// `text` with the size name of `before`, unless it brings its own
export const keepSizeName = (before, text) => (sizeName(before) && !sizeName(text) ? `${sizeName(before)} := ${String(text).trim()}` : text);

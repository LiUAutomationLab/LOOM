// The fonts Preferences offers. Each is a CSS font stack: the first font that is installed on the computer wins, so a
// font that is missing falls back to the next, ending on a generic family. IBM Plex Sans and Mono ship with the app.

export const UI_FONTS = [
  { id: 'plex', label: 'IBM Plex Sans (default)', stack: '"IBM Plex Sans", Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif' },
  { id: 'inter', label: 'Inter', stack: '"Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif' },
  { id: 'segoe', label: 'Segoe UI', stack: '"Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif' },
  { id: 'calibri', label: 'Calibri', stack: 'Calibri, "Segoe UI", system-ui, sans-serif' },
  { id: 'verdana', label: 'Verdana (wide and clear)', stack: 'Verdana, "Segoe UI", system-ui, sans-serif' },
  { id: 'trebuchet', label: 'Trebuchet MS', stack: '"Trebuchet MS", "Segoe UI", system-ui, sans-serif' },
  { id: 'system', label: 'System default', stack: 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif' },
];

export const CODE_FONTS = [
  { id: 'jetbrains', label: 'JetBrains Mono (default)', stack: '"JetBrains Mono", "IBM Plex Mono", ui-monospace, "Cascadia Code", Consolas, monospace' },
  { id: 'plex-mono', label: 'IBM Plex Mono', stack: '"IBM Plex Mono", ui-monospace, "Cascadia Code", Consolas, monospace' },
  { id: 'cascadia', label: 'Cascadia Code', stack: '"Cascadia Code", "Cascadia Mono", Consolas, monospace' },
  { id: 'consolas', label: 'Consolas', stack: 'Consolas, "Cascadia Mono", monospace' },
  { id: 'system-mono', label: 'System monospace', stack: 'ui-monospace, "Cascadia Mono", Consolas, monospace' },
];

// The script font of the Documents workspace: how a specification, standard or report reads on its ruled paper.
export const DOC_FONTS = [
  { id: 'mono', label: 'Typed: monospace (default)', stack: '"Cascadia Mono", "Cascadia Code", Consolas, "IBM Plex Mono", ui-monospace, monospace' },
  { id: 'hand', label: 'Handwritten: Segoe Print', stack: '"Segoe Print", "Ink Free", "Segoe Script", "Comic Sans MS", "Comic Neue", cursive' },
  { id: 'serif', label: 'Book: serif', stack: 'Cambria, Georgia, "Times New Roman", serif' },
];
// Code text size and line height, used by the MT editor and every view that shows MT code.
// the Chat panel's text and its column (Preferences > Assistant > Chat)
export const CHAT_SIZES = { small: '13px', medium: '14px', large: '16px', larger: '18px' };
export const CHAT_WIDTHS = { narrow: '640px', normal: '760px', wide: '1000px', full: 'none' };
export const CODE_SIZES = { small: ['12px', '20px'], medium: ['13px', '21px'], large: ['14px', '23px'] };
// Font size and ruled line pitch go together, so every line of text sits on a rule.
export const DOC_SIZES = { small: ['12px', '20px'], medium: ['12.5px', '22px'], large: ['14px', '24px'] };

const find = (list, id) => list.find(item => item.id === id) || list[0];
export const uiFontStack = id => find(UI_FONTS, id).stack;
export const codeFontStack = id => find(CODE_FONTS, id).stack;
export const docFontStack = id => find(DOC_FONTS, id).stack;
export const fontOptions = list => list.map(item => [item.id, item.label]);

// Which parts of an assembly stand still, said at the part's own lines in the code (hand-built assembly GAP-071): Ground writes the part's name in the
// descriptor's `fixed` list, far from the part. The word is shown, dim, at the end of the line the part starts on; it is not in the file.
import { Decoration, ViewPlugin } from '@codemirror/view';
import { fixedParts } from './assemblyTree.js';
import { HintWidget } from './mtValuesView.js';

// [{ name, at: the end of the line the part starts on }]: `index` is the editor's symbol index (instances by name, each with its `from`)
export function fixedLines(text, index) {
  const fixed = new Set(fixedParts(text)), out = [];
  if (fixed.size) for (const symbol of index?.instances?.values() || []) {
    if (!fixed.has(symbol.name)) continue;
    const end = text.indexOf('\n', symbol.to);
    out.push({ name: symbol.name, at: end < 0 ? text.length : text[end - 1] === '\r' ? end - 1 : end });
  }
  return out.sort((a, b) => a.at - b.at);
}

export const fixedHint = indexOf => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    try {
      return Decoration.set(fixedLines(view.state.doc.toString(), indexOf(view.state)).map(row => Decoration.widget({ side: 1,
        widget: new HintWidget('fixed', 'cm-mt-defaults-hint', `${row.name} stays where it is. Float in its right-click menu frees it.`) }).range(row.at)), true);
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });

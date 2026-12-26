import { RangeSetBuilder } from '@codemirror/state';
import { Decoration, ViewPlugin } from '@codemirror/view';
import { KIND_CLASS, semanticRanges } from './mtSemantics.js';

// The editor's half of mtSemantics.js: names coloured by meaning in the code editor.
const marks = Object.fromEntries(Object.values(KIND_CLASS).map(kind => [kind, Decoration.mark({ class: `cm-mt-sem-${kind}` })]));

// `indexOf(state)` gives the symbol index the rest of the editor already keeps up to date.
export const semanticHighlights = indexOf => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged || update.viewportChanged) this.decorations = this.build(update.view); }
  build(view) {
    const index = indexOf(view.state), builder = new RangeSetBuilder();
    for (const { from, to } of view.visibleRanges) {
      for (const [start, end, kind] of semanticRanges(index.masked, index, from, to)) builder.add(start, end, marks[kind]);
    }
    return builder.finish();
  }
}, { decorations: plugin => plugin.decorations });

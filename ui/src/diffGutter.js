import { GutterMarker, gutter } from '@codemirror/view';
import { StateEffect, StateField } from '@codemirror/state';
import { lineChanges } from './lineDiff.js';

// Change bars beside the line numbers, like VS Code's source control gutter:
// green for new lines, blue for edited lines, a red notch where saved lines were deleted.
export const setBaseline = StateEffect.define();

const diffField = StateField.define({
  create: state => ({ base: null, changes: null, doc: state.doc }),
  update(value, tr) {
    let base = value.base;
    for (const effect of tr.effects) if (effect.is(setBaseline)) base = effect.value;
    if (base === value.base && !tr.docChanged) return value;
    return { base, doc: tr.state.doc, changes: typeof base === 'string' ? lineChanges(base, tr.state.doc.toString()) : null };
  },
});

class Bar extends GutterMarker {
  constructor(kind, removedBelow) { super(); this.kind = kind; this.removedBelow = removedBelow; }
  eq(other) { return other.kind === this.kind && other.removedBelow === this.removedBelow; }
  toDOM() { const dom = document.createElement('div'); dom.className = `cm-diff-bar ${this.kind ? `cm-diff-${this.kind}` : ''} ${this.removedBelow ? 'cm-diff-removed' : ''}`; dom.title = this.kind === 'added' ? 'New since the last save' : this.kind === 'modified' ? 'Changed since the last save' : 'Lines were removed here'; return dom; }
}
const bars = { none: new Bar('', false), added: new Bar('added', false), modified: new Bar('modified', false), addedRemoved: new Bar('added', true), modifiedRemoved: new Bar('modified', true), removed: new Bar('', true) };

export function diffGutter() {
  return [diffField, gutter({
    class: 'cm-diff-gutter',
    lineMarker(view, line) {
      const { changes } = view.state.field(diffField);
      if (!changes) return null;
      const number = view.state.doc.lineAt(line.from).number - 1;
      const kind = changes.added.has(number) ? 'added' : changes.modified.has(number) ? 'modified' : '';
      const removed = changes.removed.has(number) || (number === 0 && changes.removed.has(-1));
      if (!kind && !removed) return null;
      return kind ? (removed ? bars[`${kind}Removed`] : bars[kind]) : bars.removed;
    },
    lineMarkerChange: update => update.docChanged || update.transactions.some(tr => tr.effects.some(effect => effect.is(setBaseline))),
    initialSpacer: () => bars.none,
  })];
}

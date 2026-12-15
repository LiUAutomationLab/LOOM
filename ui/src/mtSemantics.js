import { RangeSetBuilder } from '@codemirror/state';
import { Decoration, ViewPlugin } from '@codemirror/view';
import { sectionId } from './mtWords.js';

// Colour by meaning, like VS Code's semantic highlighting: once a name is declared in the file, every use of it is
// coloured by what it is. Inputs you tune (parameter, value) stand out from the objects and locals the algorithm builds.
// A plain name that is declared nowhere keeps the text colour, so a typo or a loop variable reads differently.

const KIND_CLASS = { parameter: 'input', value: 'input', instance: 'instance', let: 'local', loop: 'local', output: 'output', prefix: 'prefix' };

// A binding line `extrude2.profile = ...` repeats its module's name on every line of the block; that name is shown quietly (prefix), so
// the eye reads the ports. Elsewhere (sketch1.profile on the right of =) the module name keeps its own colour.
const bindingPrefix = (masked, at, name) => {
  let before = at - 1;
  while (before >= 0 && (masked[before] === ' ' || masked[before] === '\t')) before--;
  if (before >= 0 && !'\n;{}'.includes(masked[before])) return false;
  return /^\.[A-Za-z_]\w*\s*=(?!=)/.test(masked.slice(at + name.length, at + name.length + 80));
};
const marks = Object.fromEntries(Object.values(KIND_CLASS).map(kind => [kind, Decoration.mark({ class: `cm-mt-sem-${kind}` })]));

// The kind of every name in `masked` (comments and strings blanked) between from and to: [[from, to, kind], ...].
// `index` is indexSource's result. A declaration names its own kind; a use takes the first declaration that matches.
export function semanticRanges(masked, index, from = 0, to = masked.length) {
  const declared = new Map(index.symbols.filter(symbol => KIND_CLASS[symbol.kind]).map(symbol => [symbol.from, symbol.kind]));
  const lookup = name => (index.instances.has(name) ? 'instance' : index.lets.has(name) ? 'let'
    : index.parameters.has(name) ? 'parameter' : index.values.has(name) ? 'value' : index.outputs.has(name) ? 'output' : index.loops.has(name) ? 'loop' : null);
  const found = [];
  const pattern = /(?<![\w.])([A-Za-z_]\w*)|(?<=\b(inputs|parameters|configuration|steps|algorithm)\.)([A-Za-z_]\w*)/g;
  pattern.lastIndex = from;
  for (let match; (match = pattern.exec(masked)) && match.index < to;) {
    const name = match[1] || match[3], prefix = match[2] && sectionId(match[2]);
    if (index.mateWords?.has(match.index)) continue;      // the words of a mate line keep the keyword colour, whatever else has that name
    let kind = declared.get(match.index);
    if (!kind && prefix === 'inputs') kind = index.values.has(name) ? 'value' : null;
    else if (!kind && prefix === 'configuration') kind = index.parameters.has(name) ? 'parameter' : null;
    else if (!kind && prefix === 'algorithm') kind = index.instances.has(name) ? 'instance' : index.lets.has(name) ? 'let' : null;
    else if (!kind && !prefix) kind = lookup(name);
    if (kind === 'instance' && !declared.has(match.index) && bindingPrefix(masked, match.index, name)) kind = 'prefix';
    if (kind) found.push([match.index, match.index + name.length, KIND_CLASS[kind]]);
  }
  return found;
}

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

// The words of MT that were renamed on 2026-12-14 (mtstudio/language/mt_words.py holds the same table): a file may have either word, LOOM writes the new
// one, and ids (the symbol paths of the Studio, the keys of a saved layout, `body:algorithm.base`) keep the older word.
import { OLD_SECTIONS } from './mtLexicon.js';

const OLD = Object.fromEntries(Object.entries(OLD_SECTIONS).map(([old, now]) => [now, old]));
// `steps` -> `algorithm`: the id of a section or of a prefix, whichever of its words the file has.
export const sectionId = word => Object.hasOwn(OLD, word) ? OLD[word] : word;
// `algorithm.base.sizeX` -> `steps.base.sizeX`: an id as a person reads it and as a file is written.
export const wordOf = id => { const [head, ...rest] = String(id).split('.'); return [Object.hasOwn(OLD_SECTIONS, head) ? OLD_SECTIONS[head] : head, ...rest].join('.'); };
// A file with `outputs { }` takes all its parameters as inputs; one with the older `methodSignature { }` says so in a line. `masked`: without comments and texts.
export const everyParameterIsAnInput = masked => /(?:^|[;{}\s])values[ \t]+(?:parameters|configuration)[ \t]*;|\boutputs\s*\{/.test(masked);

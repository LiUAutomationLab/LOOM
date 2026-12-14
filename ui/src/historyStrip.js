// The History strip's one bar (HistoryTimeline.jsx): where it sits among the feature chips, and which feature a drag lands on.
// Plain functions so they can be tested without a browser.

// The bar sits after the chip of feature `at` (1..count, replay numbering). `chips` are the modules shown as chips, in order;
// `features` the replay's features (chips that build something: no points, planes or suppressed modules). Returns the chip index
// the bar follows, or chips.length - 1 when the bar is at the end.
export function barAfterChip(chips, features, at) {
  if (!chips.length) return -1;
  if (!features.length || at >= features.length) return chips.length - 1;
  const name = features[Math.max(at, 1) - 1]?.name;
  const index = chips.findIndex(chip => chip.name === name);
  return index === -1 ? chips.length - 1 : index;
}

// A drag of the bar ends at pointer x: the bar goes after the last feature chip whose middle is left of the pointer (at least the
// first feature). `rects` are the chips' { name, left, width } on screen.
export function featureAtPointer(rects, features, x) {
  const order = new Map(features.map((row, index) => [row.name, index + 1]));
  let at = 1;
  for (const rect of rects) {
    const index = order.get(rect.name);
    if (index && rect.left + rect.width / 2 <= x) at = Math.max(at, index);
  }
  return Math.min(at, Math.max(features.length, 1));
}

// Moving the bar to feature `at` is rolling the History marker there; at the last feature (or past it) the marker goes to the end.
export const markerFor = (features, at) => (at >= features.length ? null : features[Math.max(at, 1) - 1]?.name || null);

// A sketch and the feature built from it sit side by side as one pair (as a feature owns its sketch in other CAD): a Sketch chip is
// paired with the chip right after it when that module reads the sketch (`extrude1.profile = sketch1.profile;`). Returns
// Map<sketch name, feature name>. A sketch that several features read, or one not followed by its reader, stays on its own.
export function sketchPairs(modules, source = '') {
  const pairs = new Map(), text = String(source || '');
  const readers = name => new Set([...text.matchAll(new RegExp(`^[ \\t]*([A-Za-z_]\\w*)\\.\\w+\\s*=[^;]*\\b${name}\\.`, 'gm'))].map(match => match[1]).filter(reader => reader !== name));
  modules.forEach((module, index) => {
    const next = modules[index + 1];
    if (!next || !/\.Sketches\.Sketch$/.test(module.class || '') || /\.Sketches\.Sketch$/.test(next.class || '')) return;
    const read = readers(module.name);
    if (read.size === 1 && read.has(next.name)) pairs.set(module.name, next.name);
  });
  return pairs;
}

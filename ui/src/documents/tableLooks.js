// How a table is drawn around its cells, from its resolved look (mtstudio/documents/looks.py; docs/architecture/MT_TABLE_LOOKS.md).
//
// The look is data: a line (weight and style) for each boundary, a tone for each part that can be shaded, an emphasis for the text of each part. This file turns it into CSS custom
// properties and class names on the table's wrapper, and tableLooks.css draws from those. Nothing here knows about one table: any table that gives its cells the part classes
// (lk-bottom, lk-last, lk-cg, lk-gf, lk-odd, lk-rodd) is drawn the same way, so an agent that writes `look` lines gets the same result in every table.

const WIDTH = { none: 0, hair: 1, thin: 1, medium: 2, heavy: 2 };
const INK = { hair: 16, thin: 34, medium: 55, heavy: 92 };   // how much of the text colour a line carries: a heavy rule is nearly the ink, a hair almost the paper
const TONE = { none: 'transparent', soft: 'color-mix(in srgb, var(--dc-ink, currentColor) 6%, transparent)', strong: 'color-mix(in srgb, var(--dc-ink, currentColor) 13%, transparent)', accent: 'color-mix(in srgb, var(--dc-expr, #4a9fb5) 16%, transparent)' };

const border = line => !line || line.weight === 'none' || !WIDTH[line.weight] ? '0 solid transparent'
  : `${WIDTH[line.weight]}px ${line.style || 'solid'} color-mix(in srgb, var(--dc-ink, currentColor) ${INK[line.weight]}%, transparent)`;

// { className, style } for the wrapper of a table, or null when the table has no resolved look (it is then drawn the old way).
export function lookStyle(look) {
  if (!look?.line) return null;
  const style = {}, classes = ['dc-look'];
  for (const [edge, line] of Object.entries(look.line)) style[`--lk-${edge}`] = border(line);
  for (const [part, shade] of Object.entries(look.shade || {})) {
    if (!shade || shade.tone === 'none') continue;
    style[`--lk-shade-${part}`] = TONE[shade.tone] || TONE.soft;
    classes.push(`lk-fill-${part}`);
    if (shade.alternate) classes.push(`lk-alt-${part}`);
  }
  for (const [part, emphasis] of Object.entries(look.text || {})) classes.push(`lk-text-${part}-${emphasis}`);
  return { className: classes.join(' '), style };
}

// the part classes of a row of the body, from what the layout says about it
export const rowParts = row => [row.groupFirst ? 'lk-gf' : '', row.group % 2 ? 'lk-odd' : '', row.index % 2 ? 'lk-rodd' : ''].filter(Boolean).join(' ');
export const cellParts = cell => [cell.bottom ? 'lk-bottom' : '', cell.last ? 'lk-last' : '', cell.cg ? 'lk-cg' : ''].filter(Boolean).join(' ');

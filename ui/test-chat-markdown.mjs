import assert from 'node:assert/strict';
import { parseBlocks, parseInline } from './src/chat/chatMarkdown.js';

// inline
assert.deepEqual(parseInline('a **b** `c` d'), [{ t: 'text', v: 'a ' }, { t: 'bold', children: [{ t: 'text', v: 'b' }] }, { t: 'text', v: ' ' }, { t: 'code', v: 'c' }, { t: 'text', v: ' d' }]);
assert.deepEqual(parseInline('**`legHeight`** limits'), [{ t: 'bold', children: [{ t: 'code', v: 'legHeight' }] }, { t: 'text', v: ' limits' }]);
assert.deepEqual(parseInline('2 ** 3 and **open'), [{ t: 'text', v: '2 ** 3 and **open' }].map(x => x), 'an unclosed marker stays literal');
assert.deepEqual(parseInline('`unclosed'), [{ t: 'text', v: '`unclosed' }]);
assert.deepEqual(parseInline('x * y * z'), [{ t: 'text', v: 'x * y * z' }]);   // single asterisks are maths, not emphasis
assert.deepEqual(parseInline('<img src=x onerror=alert(1)> **b**')[0], { t: 'text', v: '<img src=x onerror=alert(1)> ' });   // markup is just text
// links: [text](https://...) and bare web addresses; anything that is not http(s) stays text
assert.deepEqual(parseInline('see [the docs](https://example.com/a) now'), [{ t: 'text', v: 'see ' }, { t: 'link', href: 'https://example.com/a', children: [{ t: 'text', v: 'the docs' }] }, { t: 'text', v: ' now' }]);
assert.deepEqual(parseInline('at https://example.com/b.'), [{ t: 'text', v: 'at ' }, { t: 'link', href: 'https://example.com/b', children: [{ t: 'text', v: 'https://example.com/b' }] }, { t: 'text', v: '.' }]);
assert.deepEqual(parseInline('[x](javascript:alert(1))'), [{ t: 'text', v: '[x](javascript:alert(1))' }]);
// italics: *a* and _a_, but not maths, not snake_case, not a lone marker
assert.deepEqual(parseInline('an *exact* fit'), [{ t: 'text', v: 'an ' }, { t: 'italic', children: [{ t: 'text', v: 'exact' }] }, { t: 'text', v: ' fit' }]);
assert.deepEqual(parseInline('_The first version_ failed'), [{ t: 'italic', children: [{ t: 'text', v: 'The first version' }] }, { t: 'text', v: ' failed' }]);
assert.deepEqual(parseInline('leg_height and 2*3*4'), [{ t: 'text', v: 'leg_height and 2*3*4' }]);
// a quote block
assert.deepEqual(parseBlocks('> quoted **line**\n> second\n\nafter').map(b => b.type), ['quote', 'p']);

// blocks: the real reply the assistant gave for the Table
const reply = `Based on the current model, here's what I can tell you:

**Solids produced:** The model contains **5 solid objects**:

1. **\`box1\`** — a \`Geometry.Solids.Box\` (the base box)
2. **\`boxPlastic\`** — \`box1\` with material "ABS Plastic" assigned
3. **\`cupOuter\`** — a cylinder
   that continues on an indented line

So there are **7 solid-typed objects**. However:

- **\`boxPlastic\`** (ABS Plastic box)
- **\`cupGlass\`** (Glass cup)
## Tabletop material
Done.`;
const blocks = parseBlocks(reply);
assert.deepEqual(blocks.map(b => b.type), ['p', 'p', 'ol', 'p', 'ul', 'heading', 'p']);
const ol = blocks[2];
assert.equal(ol.items.length, 3);
assert.equal(ol.start, 1);
assert.deepEqual(ol.items[0][0], { t: 'bold', children: [{ t: 'code', v: 'box1' }] });
assert.match(ol.items[2].map(x => x.v || '').join(''), /cylinder that continues on an indented line/);   // continuation joined
assert.equal(blocks[4].items.length, 2);

// code fences, numbering that does not start at 1, windows newlines, empty input
assert.deepEqual(parseBlocks('```\nx = 1\n- not a list\n```\nafter'), [{ type: 'code', text: 'x = 1\n- not a list' }, { type: 'p', lines: [[{ t: 'text', v: 'after' }]] }]);
assert.equal(parseBlocks('3. three\n4. four')[0].start, 3);
assert.equal(parseBlocks('a\r\nb')[0].lines.length, 2);
assert.deepEqual(parseBlocks(''), []);
assert.deepEqual(parseBlocks(null), []);
assert.equal(parseBlocks('```\nnever closed')[0].type, 'code');   // an unclosed fence must not swallow the app
console.log('chat markdown ok');

// tables: the real reply the assistant produced for "Which parameters control its size?"
const table = parseBlocks(`The Table model has six size parameters:

| Parameter | Value | Range | What it controls |
|---|---|---|---|
| **tableLength** | 1.6 m | 0.1 – 10 m | Length of the tabletop (and leg span) |
| topThickness | 0.04 m | 0.01 – 0.5 m | Thickness |
| \`cup\` \\| box | only two |

Then more text.`);
assert.deepEqual(table.map(b => b.type), ['p', 'table', 'p']);
const t = table[1];
assert.equal(t.head.length, 4);
assert.equal(t.rows.length, 3);
assert.deepEqual(t.rows[0][0], [{ t: 'bold', children: [{ t: 'text', v: 'tableLength' }] }]);
assert.equal(t.rows[2][0].map(x => x.v || '').join(''), 'cup | box');       // an escaped pipe stays in its cell
assert.deepEqual(t.rows[2][3], []);                                         // a short row is padded, not shifted
assert.deepEqual(parseBlocks('|a|b|\n|:--|--:|\n|1|2|')[0].align, ['left', 'right']);
assert.equal(parseBlocks('a | b but not a table').length, 1);               // a pipe in a sentence is just text
assert.equal(parseBlocks('a | b but not a table')[0].type, 'p');
assert.equal(parseBlocks('| only one line |')[0].type, 'p');
console.log('chat markdown tables ok');

// a fenced block keeps its language, so the chat can draw ```mermaid blocks
assert.deepEqual(parseBlocks('```mermaid\nstateDiagram-v2\n  [*] --> a\n```'), [{ type: 'code', text: 'stateDiagram-v2\n  [*] --> a', language: 'mermaid' }]);
console.log('chat markdown: mermaid fence ok');

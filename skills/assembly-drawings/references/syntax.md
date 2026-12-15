# assembly-drawings: What an engineer needs, and how to write it in MT today

| Need | Write | Status (2026-12-07) |
|---|---|---|
| Assembly drawing kind | `documentType "Assembly drawing";` in the descriptor | works (title block) |
| Assembled view | `view V1 front;` (+ `top`, `left`, ...) | works |
| Pictorial | `view V4 iso;` | works |
| Exploded view | `view V4 exploded;` (replaces iso; labelled EXPLODED VIEW) | works: parts move along their joint axis (`drawing_exploded.offsets`) |
| A pipe line as an isometric | `views { piping "CW-001"; }` | works: lengths, welds, spools, parts and cut lengths; one line on a sheet |
| Parts list (BOM) | `annotations { bom components; }` | works: ITEM, QTY, PART, MATERIAL, KG |
| Balloons | automatic with the BOM | works; hand-placed `balloon ...` is planned (warning) |
| Overall sizes | `dimensions overall;` | works |
| Sizes and notes by hand | in `annotations`: `dim D1 between (0, 0, 0) and (60, 0, 0) in V1;`, `datum A at ...;`, `leader "text" at ...;`, `hole H1 at ...;`, `edge "-0.3" at ...;`, `balloon B1 at ...;` | works: places are on the part, in mm |
| Mates and fits | automatic: INTERFACES table (`interfaces off;` removes it) | table only, see gaps |
| Assembly sequence | `sequence on;` | works |
| Section through the joints | `section A of V1 at y 0 mm;` in `views` | drawn only with `dimensions auto`, see gaps |
| Tables block `tables { bom T1 ... }` | do not write it | planned: a warning, nothing drawn |

The PART column is the part number and the component's name ("SS-03 - Collar"); with no part number it is the output's name in words.
`bom parts` (or `on`, the default) lists bodies instead: identical parts on different outputs become separate lines, numbered in
alphabetical order of the outputs. Use `bom components` on assemblies.

# Starting sizes for parts that meet

Read with `skill_read tolerances-and-fits` and `reference=starting-sizes`, before you draw two parts that touch, turn or seal. Put the gap in
one named size that both parts use. Where a source is named the number is from it; "rule of thumb" is a start to try, not a standard.

## Gap between two parts, by how they are made

| Made | Fixed by hand | Turns or slides | From |
|---|---|---|---|
| machined, turned | H7/h6 | H7/g6 guided, H8/f7 in a plain bearing | ISO 286 (`reference=fits`) |
| printed (FDM) | 0.3 mm each side | 0.3 mm each side or more; 0.5 mm in all | UAL Creative Computing Institute guide; University of Zurich FDM guideline |
| laser cut and bent sheet | 0.2 to 0.5 mm in all | 0.5 mm in all | rule of thumb |
| moulded | 0.1 to 0.2 mm each side | 0.2 to 0.3 mm each side | rule of thumb: ask the moulder |

Try a printed gap on a small test piece first: printers differ more than the table does.
At nominal a press fit is drawn with equal radii: no gap and no overlap. Its interference is the tolerance, not the drawn size.

## Seals, gears, axes

| What | Start | From |
|---|---|---|
| O-ring that does not move: how much it is squeezed | 22 to 32 % of a small cord (the table is for vacuum); take the maker's table for yours | Parker, static vacuum seal glands |
| O-ring groove | wider than the cord, so the squeezed ring has room: never fill it | maker's gland table |
| Axis of a gear | bore tolerance H7 for ground gears, H8 for cut ones | KHK catalogue (centre distance) |
| Play between gear teeth | about 0.05 x module between the axes for cut gears, 0.1 to 0.2 mm for printed ones | rule of thumb; then turn them (`product_finish` and the hand-in do) |
| Tooth numbers and distances | `calc_gear_train` | worked out |

## Modules below 0.5

[ISO 54](https://www.iso.org/standard/22644.html) lists modules for general and heavy engineering. Instruments and watches use smaller ones, such as
0.1 to 0.4: that one is missing from ISO 54 is no reason to change it. Ask who cuts the gear which cutters there are.

## Bought parts

A seal, a spring, a bearing, a crystal or a screw has the size its maker sells. Search for it, name maker, size and page in the part's `about`,
and draw the parts round it, not the other way about. Not found: say the size is assumed.

Sources: [Creative Computing Institute, clearance and tolerance](https://wiki.cci.arts.ac.uk/books/digital-fabrication-lab/page/design-the-clearance-and-tolerance),
[University of Zurich, FDM design guideline](https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf),
[Parker, static vacuum seal glands](https://www.parker.com/content/dam/Parker-com/Literature/O-Ring-Division-Literature/O-Ring-ehandbook-pdfs/Design-table-and-chart-for-static-vacuum-seal-glands.pdf),
[KHK catalogue](https://khkgears.us/media/3brezdia/catalog-2025-helical-gears.pdf). Looked up 2027-01-02.

# assembly-drawings: Gaps (what the engine cannot do for assemblies yet)

- **Sections need `dimensions auto`**: hand and automatic sections are planned only when the features are extracted
  (`compose_sheet`: `if extraction is not None and (sections or hand_sections)`); with `dimensions overall` a `section A of V1 at y 0 mm;`
  is dropped **without a warning**. So a section through the joints costs the part dimensions you do not want. Adjacent parts are
  hatched at different angles and spacings (`drawing_sections.HATCH_ANGLES`); no `noCut` for shafts, pins and screws.
- **Interface dimensions on the views**: mate offsets are drawn as dimensions only with `dimensions auto`; with `overall` they are
  table rows. No fit callouts (H7/g6), no clearance dimension between two named faces of different parts.
- **The drawing checks say nothing with `dimensions overall`**: `drawing.redraw` and `drawing.layout` report not applicable (there is
  no redraw report), and with `auto` the redraw test asks for the parts' own sizes. Neither checks "every BOM line has a balloon"
  on an overall sheet. Check the rendered sheet instead.
- **BOM columns are fixed** (`drawing_fabrication.bom_table`: ITEM, QTY, PART, MATERIAL, KG): no part-file, stock or description
  column; `StockSize`/`Stock` properties reach the bill-of-materials export, not this table. No indented (sub-assembly) BOM.
- **Balloons cannot be placed, styled or renumbered by hand**; one balloon per line (the second collar has none).
- **One exploded view, automatic**: no explode steps, trails or storyboard on the sheet (`ExplodeSolids`/`ExplodeTrail` are 3D only).

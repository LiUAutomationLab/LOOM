# Imported models: the classes, how the import lays a project out, and two worked edits

## What the import makes

- **File > Open, a drop, or File > Import** of a `.step`/`.stp` file makes a new User Library project. The file is split into its
  parts, and each part is kept as its own STEP file in `reference/`, read back exactly. For each part there is one class in
  `stepparts/`: an `ImportStep` step and nothing else. Its summary keeps the part name and number from the file. Each level of the
  file's structure is an assembly class: the sub-assemblies in `assemblies/`, the whole in the project's own file. A part or a
  sub-assembly used several times has one file, and every copy stands where the file places it. A file that holds one part makes one
  part file and no assembly. Surface-only fasteners become solids that share their geometry
  (`ImportStepCopies`, one solid per distinct fastener).
- **Convert to editable MT** (right-click a part in `stepparts/`) writes `library/<Part>.mt`, a rebuild as sketches and sheet,
  curved-sheet or skin-plate features, or "sketches and slabs" when none of those fits. The exact part stays, and fasteners are not
  converted.
- **IGES, BREP, meshes and point clouds** come in through the general file import: a solid when the file holds or closes one,
  otherwise a surface or a mesh. A mesh is a solid only when it is watertight, and its faces are triangles with nothing to pick
  by, so rebuild a meshed part that must change rather than cut it.

## The classes

- `Geometry.Import.ImportStep`: `path` (inside the model library, such as `"User Library/Parts/bracket.step"`), `unit` (`"file"`
  trusts the file; `"mm"` or `"m"` override a wrong declaration), `bodies` (`"one"`, the default, wants exactly one solid; `"all"`
  keeps every solid as one multi-body part), and `upAxis` (`"z"`, or `"y"` for a Y-up file). Output: `solid`.
- `Geometry.Import.ImportStepCopies`: many copies of a few shared solids, from a STEP file and the JSON beside it.
- `Geometry.Import.ImportBrep`: a BREP file.

`mt_describe_class` gives each one's inputs, and `/class ImportStep` shows them to a person.

## Worked edit 1: keep the body, add a feature

Task: "Add a 10 mm through hole in the upright of the imported L-bracket, centred across it, 28 mm above the bottom."
First, measure: the box is x -30..30, y 0..40, z 0..48 mm. `part.probe` says (0, 4, 30) is solid and (0, 20, 20) is empty, so the
upright is the 8 mm wall at y 0..8, and its front face is at y = 8. The hole goes after the import, at a point on that face, along the
face normal. The import step and its name are untouched. `geometry.mass` before and after: 37947.6 -> 37319.3 mm3, down by about one 10 mm hole through 8 mm of wall.

```mt
// expected volume: 37319.3 mm3
MT LBracketImported {
  descriptor { usage Template; }
  about { summary "The imported L-bracket with a 10 mm hole added through its upright."; }
  outputs {
    output Solid solid source steps.uprightHole.solid;
  }
  parameters {
    parameter Length uprightHoleDiameter domain [0.002 m,0.03 m] default 10 mm;
    parameter Length uprightHoleHeight domain [0.012 m,0.044 m] default 28 mm;
  }
  steps {
    module Geometry.Import.ImportStep bracket;
    bracket.path = "User Library/Task/l_bracket.step";
    // the upright's front face is y = 8 mm (part.probe: (0, 4, 30) solid, (0, 20, 20) empty)
    module Geometry.Points.PointXYZ uprightHoleAt;
    uprightHoleAt.x = 0 m; uprightHoleAt.y = 8 mm; uprightHoleAt.z = inputs.uprightHoleHeight;
    module Geometry.Operations.HoleAtPoints uprightHole;
    uprightHole.solid = bracket.solid; uprightHole.at = [uprightHoleAt.point]; uprightHole.diameter = inputs.uprightHoleDiameter; uprightHole.depth = 0 m;
  }
}
```

## Worked edit 2: open existing holes on an imported body

Task: "Open the two 6 mm holes in the base to 8 mm." `part.probe` gives the holes: 6 mm, along z, at x = -20 and 20 mm, y = 26 mm,
through the 8 mm base. A click there would land in the hole and snap to the wrong face, so drill each one by its measured axis from
the top face (`HoleSolid` at x, y, z, straight down, deeper than the base). `geometry.mass` before and after: 37947.6 -> 37595.7 mm3,
down by a small amount: two thin rings of the base, not two whole holes.

```mt
// expected volume: 37595.7 mm3
MT LBracketImported {
  descriptor { usage Template; }
  about { summary "The imported L-bracket with its two base holes opened from 6 to 8 mm."; }
  outputs {
    output Solid solid source steps.holeRight.solid;
  }
  parameters {
    parameter Length baseHoleDiameter domain [0.006 m,0.02 m] default 8 mm;
  }
  steps {
    module Geometry.Import.ImportStep bracket;
    bracket.path = "User Library/Task/l_bracket.step";
    // the holes' axes from part.probe on the import: x = -20 and 20 mm, y = 26 mm, through the 8 mm base
    module Geometry.Operations.HoleSolid holeLeft;
    holeLeft.solid = bracket.solid; holeLeft.x = -20 mm; holeLeft.y = 26 mm; holeLeft.z = 8 mm;
    holeLeft.diameter = inputs.baseHoleDiameter; holeLeft.depth = 10 mm;
    module Geometry.Operations.HoleSolid holeRight;
    holeRight.solid = holeLeft.solid; holeRight.x = 20 mm; holeRight.y = 26 mm; holeRight.z = 8 mm;
    holeRight.diameter = inputs.baseHoleDiameter; holeRight.depth = 10 mm;
  }
}
```

## The rebuild

`examples/l_bracket_rebuilt.mt` is the same bracket rebuilt as one L section, an extrude and a mirrored hole. It matches the import's
volume (37947.6 mm3), box and holes exactly, so it can replace the import without moving anything that mates on it.

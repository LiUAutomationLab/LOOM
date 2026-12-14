# Class examples

Generated usage examples: one module for each instantiable Standard Library class that no other model in the library uses,
with its required inputs bound to simple fixtures (the origin point, the XY plane, a 100 mm box, a square or rounded-rectangle
profile, a line, a curve, a patch surface, a 2 mm sheet-metal plate, pipe ports) and its optional inputs left at their
defaults. The feature registry (`tools/build_feature_registry.py`, `library_uses`) reads them, so every class it lists has an
example of how it is written. Every module here was built with the real builder; one that failed is not written.

The examples show how a class is wired, not a good design: the fixtures are the same simple shapes everywhere.

## Regenerate

```
python tools/class_examples/build_examples.py          # probe every class, then write and check the files
python tools/class_examples/build_examples.py --write  # rewrite the files from the last probe (tools/class_examples/probe.json)
python tools/class_examples/build_examples.py --only Geometry.Operations.Boss   # probe some classes again, then rewrite
python tools/build_feature_registry.py                 # then rebuild the registry
```

Run with the Python that has Open CASCADE (`.venv`). A class that a model elsewhere in the library starts to use drops out on
the next run. `files/` holds small sample files for the importer classes.

## Counts

- Classes covered: **232** in 18 files
- Classes tried: 289; skipped: 57

Build time: the file built in a fresh process after a warm-up (catalog and kernel loaded), so it is the modules' own time.

| File | Classes | Build time |
|---|---:|---:|
| Collections.mt | 20 | 0.1 s |
| Geometry_Assembly.mt | 6 | 1.1 s |
| Geometry_Cables.mt | 1 | 0.7 s |
| Geometry_Curves.mt | 18 | 0.8 s |
| Geometry_Decals.mt | 1 | 0.7 s |
| Geometry_Hardware.mt | 6 | 0.7 s |
| Geometry_Joints.mt | 20 | 0.8 s |
| Geometry_Operations_1.mt | 30 | 0.9 s |
| Geometry_Operations_2.mt | 17 | 0.8 s |
| Geometry_Pipes.mt | 12 | 0.6 s |
| Geometry_Planes.mt | 9 | 0.6 s |
| Geometry_Points.mt | 14 | 0.7 s |
| Geometry_Profiles.mt | 3 | 0.6 s |
| Geometry_SheetMetal.mt | 24 | 0.8 s |
| Geometry_Sketches.mt | 6 | 0.7 s |
| Geometry_Solids.mt | 15 | 0.8 s |
| Geometry_Surfaces.mt | 28 | 1.1 s |
| Geometry_Weldments.mt | 2 | 0.7 s |

### Not given an example: not instantiable

| Reason | Classes |
|---|---:|
| document type (Documents/) | 103 |
| role Declaration | 57 |
| generic class (type parameters) | 20 |
| interface | 16 |

### Skipped: no building example with the simple fixtures

- build failed: 35
- not selectable in the catalog: 14
- unsupported input: 7
- crashed the build process: 1

#### build failed (35)

- `Geometry.Curves.ExtendCurveToFace`: Build error in exExtendCurveToFace (ExtendCurveToFace) at line:30: Extend to a face needs a point on the face to run to (at) | then: Build error in exExtendCurveToFace (ExtendCurveToFace) at line:30: Neither end of the c
- `Geometry.Curves.SpunProfile`: Build error in exSpunProfile (SpunProfile) at line:29: Give the axis: click a round face, a circular edge or a straight edge (axisAt), or give an axis line | then: Build error in exSpunProfile (SpunProfile) at line:29: T
- `Geometry.Curves.SurfaceIntersection`: Build error in exSurfaceIntersection (SurfaceIntersection) at line:29: The face nearest to the pick (0.05, 0, 0.05) m does not point the way it did when picked (0.00, -1.00, 0.00): no face within 17 mm. The model has cha
- `Geometry.Hardware.FastenerInHole`: Build error in exFastenerInHole (FastenerInHole) at line:20: Standard Library/Geometry/15Hardware/FastenerInHole.mt:22: That face is not round: pick a cylinder, cone, torus or sphere face | then: Build error in exFastene
- `Geometry.Joints.CamFollower`: Build error in exCamFollower (CamFollower) at line:20: Give the follower line, or click the follower (followerAt) to take its own axis as the line it slides along | then: Build error in exCamFollower (CamFollower) at lin
- `Geometry.Operations.AlignSolid`: Build error in exAlignSolid (AlignSolid) at line:29: The face nearest to the pick (0.05, 0, 0.05) m does not point the way it did when picked (0.00, -1.00, 0.00): no face within 17 mm. The model has changed since the pic
- `Geometry.Operations.CoreCavity`: Build error in exCoreCavity (CoreCavity) at line:29: The parting plane leaves no core: put it through the part | then: Build error in exCoreCavity (CoreCavity) at line:22: The parting plane leaves no cavity: put it throu
- `Geometry.Operations.FeatureExtrude`: Build error in exFeatureExtrude (FeatureExtrude) at line:40: Name the face to stop at with one point on it (at) | then: Build error in exFeatureExtrude (FeatureExtrude) at line:30: The face nearest to the pick (0.05, 0, 
- `Geometry.Operations.FeatureSweep`: Build error in exFeatureSweep (FeatureSweep) at line:48: The feature sweep left an invalid solid | then: Build error in exFeatureSweep (FeatureSweep) at line:38: The feature sweep failed: check for tight bends, or a prof
- `Geometry.Operations.LipOnRim`: Build error in exLipOnRim (LipOnRim) at line:20: The point names 2 faces; pick a point inside one face | then: Build error in exLipOnRim (LipOnRim) at line:20: The rim face has no inside edge (no opening): pick the rim o
- `Geometry.Operations.MirrorFeatures`: Build error in exMirrorFeatures (MirrorFeatures) at line:32: Mirror features: the mirrored copy lands on the feature itself (it is symmetric about this plane), so the part is unchanged. Mirror across another plane, or ch
- `Geometry.Operations.PathFeaturePattern`: Build error in exPathFeaturePattern (PathFeaturePattern) at line:33: Pattern on path: No face near the point (0.03, 0.13, 0.1) m: the nearest is 0.03 m away, farther than 0.0034641 m
- `Geometry.Operations.RemoveBody`: Build error in exRemoveBody (RemoveBody) at line:20: Every body would be removed: nothing is left
- `Geometry.Operations.ReshapeFace`: Build error in exReshapeFace (ReshapeFace) at line:32: Open CASCADE could not build a surface through the face edges and those points | then: Build error in exReshapeFace (ReshapeFace) at line:32: The face nearest to the
- `Geometry.Operations.Rest`: Build error in exRest (Rest) at line:29: The plane cuts no hollow: put it inside a shelled part, below the rim, where it crosses the walls round a cavity | then: Build error in exRest (Rest) at line:22: The plane cuts no
- `Geometry.Operations.RevolvedRib`: Build error in exRevolvedRib (RevolvedRib) at line:32: Give the axis: click a round face, a circular edge or a straight edge (axisAt), or give an axis line | then: Build error in exRevolvedRib (RevolvedRib) at line:39: E
- `Geometry.Operations.SplitBySurface`: Build error in exSplitBySurface (SplitBySurface) at line:29: Give the surfaces or the lines (paths) to split the solid with
- `Geometry.Operations.Web`: Build error in exWeb (Web) at line:29: A web needs a line of at least two points (its free edge) | then: Build error in exWeb (Web) at line:22: A web needs a line of at least two points (its free edge)
- `Geometry.Operations.WrapOnFace`: Build error in exWrapOnFace (WrapOnFace) at line:38: Pick a curved face such as a cylinder or a cone, or use Extrude on a flat face. | then: Build error in exWrapOnFace (WrapOnFace) at line:28: The point names 2 faces; p
- `Geometry.Pipes.PipeFlange`: Build error in exPipeFlange (PipeFlange) at line:15: flange produced 2 separate solids where one solid is needed; join them with a Boolean union whose tool bridges them, or group them
- `Geometry.Pipes.PipeRun`: Build error in exPipeRun (PipeRun) at line:25: A run needs a bend radius: give radius, or a standard and size
- `Geometry.SheetMetal.BreakCorner`: Build error in exBreakCorner (BreakCorner) at line:39: Point 1 is 30 mm from the nearest base corner: put it at a corner of the base flange | then: Build error in exBreakCorner (BreakCorner) at line:39: Point 1 is 42.4 m
- `Geometry.SheetMetal.ContourFlange`: Build error in exContourFlange (ContourFlange) at line:49: A contour flange takes a profile of straight lines (a polyline or sketch lines): each corner becomes a bend of the bend radius | then: Build error in exContourFl
- `Geometry.SheetMetal.Refold`: Build error in exRefold (Refold) at line:39: Refold takes a sheet unfolded with Unfold (Sheet > Flat > Unfold): it remembers the folded part to fold back to
- `Geometry.SheetMetal.Rip`: Build error in exRip (Rip) at line:42: Boolean difference produced 2 separate solids where one solid is needed: set bodies = "keep all" to keep them as a multi-body part (a later Boolean union whose tool bridges them mak
- `Geometry.SheetMetal.SketchedBend`: Build error in exSketchedBend (SketchedBend) at line:42: The point that stays flat (hold) lies on the bend line: put it on one side of it | then: Build error in exSketchedBend (SketchedBend) at line:42: A sketched bend n
- `Geometry.SheetMetal.SweptFlange`: Build error in exSweptFlange (SweptFlange) at line:49: A swept flange takes a profile of straight lines, open: a polyline of the flange centre line (a bend of the bend radius at every corner) | then: Build error in exSwe
- `Geometry.Solids.EvolvedSweep`: Build error in exEvolvedSweep (EvolvedSweep) at line:39: Evolved sweep did not close into a valid solid
- `Geometry.Surfaces.ConvertMesh`: Build error in exConvertMesh (ConvertMesh) at line:18: Convert mesh works on a mesh inserted with Insert mesh
- `Geometry.Surfaces.StitchSurfaces`: Build error in exStitchSurfaces (StitchSurfaces) at line:39: The surfaces leave 8 open edge(s): they do not close a volume (widen the tolerance if the gaps are tiny)
- `Geometry.Surfaces.SurfaceFillet`: Build error in exSurfaceFillet (SurfaceFillet) at line:15: Surface fillet needs body A: give surfaceA or solidA
- `Geometry.Surfaces.TrimSurface`: Build error in exTrimSurface (TrimSurface) at line:24: The tool does not cut the surface: nothing to trim
- `Geometry.Weldments.GussetAtFaces`: Build error in exGussetAtFaces (GussetAtFaces) at line:20: The clip must be shorter than both legs of the gusset | then: Build error in exGussetAtFaces (GussetAtFaces) at line:20: The face nearest to the pick (0.05, 0, 0
- `Geometry.Weldments.IntermittentWeldAtFaces`: Build error in exIntermittentWeldAtFaces (IntermittentWeldAtFaces) at line:20: Click the two faces the weld joins (faceA, faceB), or the seam edge where they meet (seam)
- `Geometry.Weldments.WeldBeadAtFaces`: Build error in exWeldBeadAtFaces (WeldBeadAtFaces) at line:20: Click the two faces the weld joins (faceA, faceB), or the seam edge where they meet (seam)

#### not selectable in the catalog (14)

- `Geometry.Assembly.GeometryAssembly`: User Library/ClassExamples/ClassExampleProbe.mt:20: Unavailable typed MT callable: Geometry.Assembly.GeometryAssembly
- `Geometry.Curves.AngleNormalLine`: User Library/ClassExamples/ClassExampleProbe.mt:24: Unavailable typed MT callable: Geometry.Curves.AngleNormalLine
- `Geometry.Curves.FollowAngleLine`: User Library/ClassExamples/ClassExampleProbe.mt:17: Unavailable typed MT callable: Geometry.Curves.FollowAngleLine
- `Geometry.Curves.GuideCurve`: User Library/ClassExamples/ClassExampleProbe.mt:15: Unavailable typed MT callable: Geometry.Curves.GuideCurve
- `Geometry.Curves.SplineCurve`: User Library/ClassExamples/ClassExampleProbe.mt:15: Unavailable typed MT callable: Geometry.Curves.SplineCurve
- `Geometry.Surfaces.MultiSectionSurface`: User Library/ClassExamples/ClassExampleProbe.mt:56: Unavailable typed MT callable: Geometry.Surfaces.MultiSectionSurface
- `Geometry.Operations.Parameterization`: User Library/ClassExamples/ClassExampleProbe.mt:25: Unavailable typed MT callable: Geometry.Operations.Parameterization
- `Geometry.Operations.ProfileProjector`: User Library/ClassExamples/ClassExampleProbe.mt:28: Unavailable typed MT callable: Geometry.Operations.ProfileProjector
- `Geometry.Points.LineEndpoint`: User Library/ClassExamples/ClassExampleProbe.mt:22: Unavailable typed MT callable: Geometry.Points.LineEndpoint
- `Geometry.Profiles.ClosedProfile`: User Library/ClassExamples/ClassExampleProbe.mt:25: Unavailable typed MT callable: Geometry.Profiles.ClosedProfile
- `Geometry.Profiles.CrossSectionGenerator`: User Library/ClassExamples/ClassExampleProbe.mt:25: Unavailable typed MT callable: Geometry.Profiles.CrossSectionGenerator
- `Geometry.Profiles.RectangleProfile`: User Library/ClassExamples/ClassExampleProbe.mt:17: Unavailable typed MT callable: Geometry.Profiles.RectangleProfile
- `Geometry.Profiles.RectangleProfile2`: User Library/ClassExamples/ClassExampleProbe.mt:15: Unavailable typed MT callable: Geometry.Profiles.RectangleProfile2
- `Geometry.Solids.ExtrudedProfile`: User Library/ClassExamples/ClassExampleProbe.mt:25: Unavailable typed MT callable: Geometry.Solids.ExtrudedProfile

#### unsupported input (7)

- `Collections.Lists.Count`: input items is a List<Item>: no simple fixture
- `Collections.Maps.LegacyMap`: input items is a List<Item>: no simple fixture
- `Geometry.Assembly.GeometryGroup`: input members is a GeometryMember: no simple fixture
- `Geometry.Curves.FitMeshFileSection`: reads its file relative to the process folder, not the library, so no library path is portable
- `Geometry.Profiles.StationToProfile`: input item is a Station: no simple fixture
- `Geometry.Import.ImportDocument`: input path is a file of a format with no sample file here
- `Geometry.Import.PcbFromGerber`: input path is a file of a format with no sample file here

#### crashed the build process (1)

- `Geometry.Cables.SplineCable`: exit code 3221225477

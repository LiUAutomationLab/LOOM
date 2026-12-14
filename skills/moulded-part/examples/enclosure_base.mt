// expected volume: 16978.4 mm3
// Volume measured 16978.4 mm3. Hand estimate: shell without draft 7938 (floor) + 8763 (walls) = 16701, less about 400 for the 1.5 deg draft,
// plus four bosses about 4*(pi*3^2*10 - pi*1.25^2*8) = 760: about 17060, within 0.5 %.
MT EnclosureBase {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (moulded-part): the base of an injection-moulded enclosure. The outer shape is one rounded-rectangle sketch extruded; its side walls are drafted from the parting plane so it releases from the mould; it is shelled open at the top to one wall thickness; four screw bosses stand on the floor at sketched centres."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.cover.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,0.5 m] default 80 mm;
    parameter Length width domain [0.02 m,0.5 m] default 50 mm;
    parameter Length height domain [0.005 m,0.2 m] default 20 mm;
    parameter Length cornerRadius domain [0.001 m,0.05 m] default 6 mm;
    parameter Length wall domain [0.0005 m,0.01 m] default 2 mm;
    parameter Angle draft domain [0 deg,10 deg] default 1.5 deg;
  }
  algorithm {
    // Outer shape: one rounded rectangle, extruded to the height
    module Geometry.Planes.StandardPlane parting;
    parting.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = parting.plane;
    outline.entities = ["rectangle edge centre O #0 #1", "fillet f1 edge.p1 #2", "fillet f2 edge.p2 #2", "fillet f3 edge.p3 #2", "fillet f4 edge.p4 #2"];
    outline.dimensions = [inputs.length, inputs.width, inputs.cornerRadius];
    module Geometry.Solids.ExtrudeClosedProfile body;
    body.profile = outline.profile; body.plane = outline.plane; body.distance = inputs.height;

    // Draft on the side walls from the parting plane, then shell open at the top to one wall thickness
    module Geometry.Operations.DraftFaces drafted;
    drafted.solid = body.solid; drafted.selector = "vertical,curved"; drafted.angle = inputs.draft; drafted.neutral = parting.plane;
    module Geometry.Operations.ShellSolid shell;
    shell.solid = drafted.solid; shell.thickness = inputs.wall; shell.open = "top";

    // Four screw bosses standing on the floor, at sketched centres
    module Geometry.Planes.OffsetPlane floor;
    floor.plane = parting.plane; floor.distance = inputs.wall;
    module Geometry.Sketches.Sketch bossCentres;
    bossCentres.plane = floor.plane;
    bossCentres.entities = [
      "point b1 0.03 0.015", "point b2 -0.03 0.015", "point b3 -0.03 -0.015", "point b4 0.03 -0.015",
      "dim dx O b1 #0", "dim dy O b1 #1", "dim dx b2 O #0", "dim dy O b2 #1",
      "dim dx b3 O #0", "dim dy b3 O #1", "dim dx O b4 #0", "dim dy b4 O #1"
    ];
    bossCentres.dimensions = [inputs.length / 2 - 10 mm, inputs.width / 2 - 10 mm];
    module Geometry.Sketches.SketchPoints bossPoints;
    bossPoints.plane = bossCentres.plane;
    module Geometry.Operations.Boss cover;
    cover.solid = shell.solid; cover.at = bossPoints.points; cover.diameter = 6 mm; cover.height = 10 mm;
    cover.holeDiameter = 2.5 mm; cover.holeDepth = 8 mm; cover.draft = 0.5 deg;
  }
}

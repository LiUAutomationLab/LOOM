// expected volume: 78838.1 mm3
// Volume = base 100*50*10 - 4*pi*3.3^2*10 (48631.5) + cover 80*50*6 - 4*pi*3.3^2*6 (23178.9) + 4 bolts M6x30 (hex s10 k4: 86.603*4 + pi*3^2*30 = 1194.6)
//        + 8 washers (pi/4*(12^2-6.4^2)*1.6 = 129.5) + 4 nuts (86.603*5.2 - pi*3^2*5.2 = 303.3) = 78838.1 mm3.
// Bolt length: grip 10 + 6 = 16, + two washers 3.2 + nut 5.2 + at least one pitch 1.0 beyond the nut = 25.4 -> next standard length 30.
MT BoltedPlates {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (fasteners-and-standard-parts): a cover plate bolted to a base plate with four M6 hex bolts, washers on both sides and nuts. Each plate is drawn at its own origin; the four bolt centres are one sketch of points, and one M6 clearance hole series (ISO 273 normal, 6.6 mm) drills both plates at them. The cover is placed on the base by a rigid joint. The fasteners are one series per kind (bolt, head washer, nut washer, nut) on the same points, so the holes place them: no mates, no copies. Bolt length worked out from the grip and rounded up to the standard length."; }
  methodSignature {
    values configuration;
    output List<Solid> base source algorithm.basePart.parts;
    output Solid cover source algorithm.coverOnBase.solid;
    output List<Solid> bolts source algorithm.bolts.parts;
    output List<Solid> headWashers source algorithm.headWashers.parts;
    output List<Solid> nutWashers source algorithm.nutWashers.parts;
    output List<Solid> nuts source algorithm.nuts.parts;
  }
  configuration {
    parameter Length baseLength domain [0.04 m,1 m] default 100 mm;
    parameter Length coverLength domain [0.04 m,1 m] default 80 mm;
    parameter Length width domain [0.02 m,1 m] default 50 mm;
    parameter Length baseThickness domain [0.002 m,0.1 m] default 10 mm;
    parameter Length coverThickness domain [0.002 m,0.1 m] default 6 mm;
    parameter Length boltSpacingX domain [0.01 m,1 m] default 60 mm;
    parameter Length boltSpacingY domain [0.01 m,1 m] default 30 mm;
    parameter Length boltLength domain [0.006 m,0.2 m] default 30 mm;
  }
  algorithm {
    // The joint face is the XY plane of both plates' own frames: each plate stands on its own origin, symmetric about XZ and YZ.
    module Geometry.Planes.StandardPlane footprint;
    footprint.orientation = "XY";

    // Bolt centres: one sketch of points on the plates' underside, dimensioned from the origin. Both plates are drilled at these points,
    // so their holes line up by construction, and the fasteners are placed on the same points.
    module Geometry.Sketches.Sketch boltCentres;
    boltCentres.plane = footprint.plane;
    boltCentres.entities = [
      "point b1 30mm 15mm", "point b2 -30mm 15mm", "point b3 -30mm -15mm", "point b4 30mm -15mm",
      "dim dx O b1 #0", "dim dy O b1 #1", "dim dx b2 O #0", "dim dy O b2 #1",
      "dim dx b3 O #0", "dim dy b3 O #1", "dim dx O b4 #0", "dim dy b4 O #1"
    ];
    boltCentres.dimensions = [inputs.boltSpacingX / 2, inputs.boltSpacingY / 2];
    module Geometry.Sketches.SketchPoints boltPoints;
    boltPoints.plane = boltCentres.plane;

    // Part 1, the base plate: outline extruded, then M6 clearance holes (normal fit, 6.6 mm) right through at the bolt centres
    module Geometry.Sketches.Sketch baseOutline;
    baseOutline.plane = footprint.plane;
    baseOutline.entities = ["rectangle edge centre O #0 #1"];
    baseOutline.dimensions = [inputs.baseLength, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile basePlate;
    basePlate.profile = baseOutline.profile; basePlate.plane = baseOutline.plane; basePlate.distance = inputs.baseThickness;
    module Geometry.Hardware.IsoHoleSeries base;
    base.solid = basePlate.solid; base.at = boltPoints.points; base.size = "M6"; base.kind = "simple"; base.fit = "normal";

    // Part 2, the cover plate, drawn at its own origin the same way, with the same hole series
    module Geometry.Sketches.Sketch coverOutline;
    coverOutline.plane = footprint.plane;
    coverOutline.entities = ["rectangle edge centre O #0 #1"];
    coverOutline.dimensions = [inputs.coverLength, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile coverPlate;
    coverPlate.profile = coverOutline.profile; coverPlate.plane = coverOutline.plane; coverPlate.distance = inputs.coverThickness;
    module Geometry.Hardware.IsoHoleSeries cover;
    cover.solid = coverPlate.solid; cover.at = boltPoints.points; cover.size = "M6"; cover.kind = "simple"; cover.fit = "normal";

    // The parts, named as components: the base is the grounded base, the cover is mated onto it
    module Geometry.Assembly.Component basePart;
    basePart.solids = [base.solid]; basePart.name = "Base"; basePart.grounded = true;
    module Geometry.Assembly.Component coverPart;
    coverPart.solids = [cover.solid]; coverPart.name = "Cover";
    // the base gives its top face as a frame; the cover's underside (its own origin) is its frame; one joint puts one on the other
    module Geometry.Points.PointXYZ baseTop;
    baseTop.x = 0 m; baseTop.y = 0 m; baseTop.z = inputs.baseThickness;
    module Geometry.Joints.JointOrigin baseFrame;
    baseFrame.solid = basePart.parts[0]; baseFrame.at = baseTop.point; baseFrame.name = "top";
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;
    module Geometry.Joints.JointOrigin coverFrame;
    coverFrame.solid = coverPart.parts[0]; coverFrame.at = partOrigin.point; coverFrame.name = "underside";
    module Geometry.Joints.OriginJoint coverOnBase;
    coverOnBase.solid = coverFrame.solid; coverOnBase.origin = "underside"; coverOnBase.parent = baseFrame.solid; coverOnBase.parentOrigin = "top";

    // Fasteners: one series per kind on the bolt centres. The head side is the cover's top face; the nut side is the base's underside.
    // A washer or nut starts on its point and extends the way (dx, dy, dz) points; a bolt's head bears on its point and the shank runs that way.
    module Geometry.Points.MovePoints coverTop;
    coverTop.points = boltPoints.points; coverTop.dz = inputs.baseThickness + inputs.coverThickness;
    module Geometry.Hardware.IsoFastenerSeries headWashers;
    headWashers.at = coverTop.points; headWashers.part = "washer"; headWashers.size = "M6"; headWashers.dz = 1 mm;
    module Geometry.Points.MovePoints underHead;
    underHead.points = boltPoints.points; underHead.dz = inputs.baseThickness + inputs.coverThickness + 1.6 mm;   // ISO 7089 M6 washer: 1.6 mm
    module Geometry.Hardware.IsoFastenerSeries bolts;
    bolts.at = underHead.points; bolts.part = "bolt"; bolts.size = "M6"; bolts.length = inputs.boltLength; bolts.dz = -1 mm;
    module Geometry.Hardware.IsoFastenerSeries nutWashers;
    nutWashers.at = boltPoints.points; nutWashers.part = "washer"; nutWashers.size = "M6"; nutWashers.dz = -1 mm;
    module Geometry.Points.MovePoints underWasher;
    underWasher.points = boltPoints.points; underWasher.dz = -1.6 mm;
    module Geometry.Hardware.IsoFastenerSeries nuts;
    nuts.at = underWasher.points; nuts.part = "nut"; nuts.size = "M6"; nuts.dz = -1 mm;
  }
}

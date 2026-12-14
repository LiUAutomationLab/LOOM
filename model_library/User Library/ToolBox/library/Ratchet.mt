MT Ratchet {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A 3/8 inch drive ratchet lying on the plane z = 0 with the square drive pointing up: a round head on the origin, a flat tapering beam along +X (sketch, Extrude, Fillet), a collar and a round tang with a turned grip (Revolve of a spline section), the square drive with its detent pin, and the knurled direction ring round the drive. Three bodies: body, ring and grip. 215 mm long."; }
  methodSignature {
    value String gripMaterial source configuration.gripMaterial;
    output Solid body source algorithm.bodyTagged.solid;
    output Solid ring source algorithm.ringTagged.solid;
    output Solid grip source algorithm.gripTagged.solid;
  }
  configuration {
    parameter String gripMaterial default "TPU 95A #1c1d20";
  }
  algorithm {
    let Length zc = 8.55 mm;
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";

    // head: a disc with softened rims
    module ToolBox.library.TbRod headDisc;
    headDisc.x1 = 0 mm; headDisc.y1 = 0 mm; headDisc.z1 = 0 mm;
    headDisc.x2 = 0 mm; headDisc.y2 = 0 mm; headDisc.z2 = 15 mm;
    headDisc.radius = 17 mm;
    module Geometry.Operations.FilletEdges headRound;
    headRound.solid = headDisc.solid; headRound.radius = 2 mm; headRound.selector = "circular";

    // beam: wide at the head, narrow at the grip
    module Geometry.Planes.OffsetPlane beamPlane;
    beamPlane.plane = ground.plane;
    beamPlane.distance = 4.5 mm;
    module Geometry.Sketches.Sketch beamOutline;
    beamOutline.plane = beamPlane.plane;
    beamOutline.entities = [
      "point b0 8mm 10.5mm",
      "point b1 70mm 6mm",
      "point b2 126mm 6mm",
      "point b3 126mm -6mm",
      "point b4 70mm -6mm",
      "point b5 8mm -10.5mm",
      "line l0 b0 b1",
      "line l1 b1 b2",
      "line l2 b2 b3",
      "line l3 b3 b4",
      "line l4 b4 b5",
      "line l5 b5 b0"
    ];
    module Geometry.Solids.ExtrudeClosedProfile beam;
    beam.profile = beamOutline.profile;
    beam.plane = beamOutline.plane;
    beam.distance = 8 mm;
    module Geometry.Operations.FilletEdges beamRound;
    beamRound.solid = beam.solid; beamRound.radius = 2.5 mm; beamRound.selector = "top,bottom";
    module Geometry.Boolean.BooleanUnion headBeam;
    headBeam.target = headRound.solid; headBeam.tool = beamRound.solid;

    // a collar closes the end of the beam; the tang for the grip starts inside it
    module ToolBox.library.AddRod collared;
    collared.solid = headBeam.solid; collared.radius = 7.5 mm;
    collared.x1 = 121 mm; collared.y1 = 0 mm; collared.z1 = zc;
    collared.x2 = 128 mm; collared.y2 = 0 mm; collared.z2 = zc;
    module ToolBox.library.TbRod tang;
    tang.x1 = 124 mm; tang.y1 = 0 mm; tang.z1 = zc;
    tang.x2 = 208 mm; tang.y2 = 0 mm; tang.z2 = zc;
    tang.radius = 5 mm;
    module Geometry.Boolean.BooleanUnion withTang;
    withTang.target = collared.solid; withTang.tool = tang.solid;

    // square drive with a detent pin (a Sphere joined here gave an invalid solid, see the bug log R9)
    module ToolBox.library.TbBlock driveBlock;
    driveBlock.x = -4.75 mm; driveBlock.y = -4.75 mm; driveBlock.z = 14 mm;
    driveBlock.sizeX = 9.5 mm; driveBlock.sizeY = 9.5 mm; driveBlock.sizeZ = 13 mm;
    module Geometry.Operations.ChamferEdges driveEased;
    driveEased.solid = driveBlock.solid; driveEased.distance = 0.8 mm; driveEased.selector = "top";
    module Geometry.Boolean.BooleanUnion withDrive;
    withDrive.target = withTang.solid; withDrive.tool = driveEased.solid;
    module ToolBox.library.AddRod withBall;
    withBall.solid = withDrive.solid; withBall.radius = 1.5 mm;
    withBall.x1 = 4 mm; withBall.y1 = 0 mm; withBall.z1 = 22 mm;
    withBall.x2 = 5.4 mm; withBall.y2 = 0 mm; withBall.z2 = 22 mm;

    // direction ring round the drive: a low disc with a square hole, drawn as a circle with an inner loop
    module Geometry.Planes.OffsetPlane ringPlane;
    ringPlane.plane = ground.plane;
    ringPlane.distance = 15.05 mm;
    module Geometry.Sketches.Sketch ringOutline;
    ringOutline.plane = ringPlane.plane;
    ringOutline.entities = [
      "point c 0mm 0mm",
      "circle rim c 12mm",
      "point h0 4.85mm 4.85mm",
      "point h1 -4.85mm 4.85mm",
      "point h2 -4.85mm -4.85mm",
      "point h3 4.85mm -4.85mm",
      "line e0 h0 h1",
      "line e1 h1 h2",
      "line e2 h2 h3",
      "line e3 h3 h0"
    ];
    module Geometry.Solids.ExtrudeClosedProfile ringDisc;
    ringDisc.profile = ringOutline.profile;
    ringDisc.plane = ringOutline.plane;
    ringDisc.distance = 3 mm;
    module Geometry.Operations.ChamferEdges ringEased;
    ringEased.solid = ringDisc.solid; ringEased.distance = 0.8 mm; ringEased.selector = "circular";

    // grip: a barrel turned about the tang, closed over its end
    module Geometry.Planes.OffsetPlane axisPlane;
    axisPlane.plane = ground.plane;
    axisPlane.distance = zc;
    module Geometry.Sketches.Sketch gripSection;
    gripSection.plane = axisPlane.plane;
    gripSection.entities = [
      "point g0 128mm 0mm",
      "point g1 128mm 6.5mm",
      "point g2 140mm 8mm",
      "point g3 160mm 8.3mm",
      "point g4 185mm 7.8mm",
      "point g5 200mm 8.2mm",
      "point g6 210mm 7.5mm",
      "point g7 214.5mm 4.5mm",
      "point g8 215mm 0mm",
      "line face g0 g1",
      "spline barrel g1 g2 g3 g4 g5 g6 g7 g8",
      "line centre g8 g0",
      "axis spin g0 g8"
    ];
    module Geometry.Solids.RevolveProfile gripTurned;
    gripTurned.profile = gripSection.profile;
    gripTurned.axis = gripSection.axis;
    module Geometry.Boolean.BooleanDifference gripSleeve;
    gripSleeve.target = gripTurned.solid; gripSleeve.tool = tang.solid;

    module Geometry.Operations.AssignMaterial bodyTagged;
    bodyTagged.solid = withBall.solid; bodyTagged.material = "Steel 4140 #c9cdd2";
    module Geometry.Operations.AssignMaterial ringTagged;
    ringTagged.solid = ringEased.solid; ringTagged.material = "Steel 4140 #26282b";
    module Geometry.Operations.AssignMaterial gripTagged;
    gripTagged.solid = gripSleeve.solid; gripTagged.material = inputs.gripMaterial;
  }
}

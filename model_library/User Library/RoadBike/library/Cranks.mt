MT Cranks {
  // A part of the RoadBike: drawn with the spindle on the origin along Y (+Y is the drive side), the right arm along +X.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A compact road crankset: a 24 mm spindle, two sketched and rounded arms drilled for the pedals, a four-arm spider on the drive side, and 50 and 34 tooth chainrings held to it by four bolts on the 110 mm circle. The chainline is 44 mm."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.cranks.solid;
  }

  configuration {
    parameter Length crankLength domain [0.155 m,0.185 m] default 0.1725 m;
    parameter Integer bigRing domain [44,56] default 50;
    parameter Integer smallRing domain [30,40] default 34;
  }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Points.PointXYZ axisA;
    axisA.x = 0 m; axisA.y = -0.08 m; axisA.z = 0 m;
    module Geometry.Points.PointXYZ axisB;
    axisB.x = 0 m; axisB.y = 0.08 m; axisB.z = 0 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisA.point; axis.endPoint = axisB.point;

    // spindle: 24 mm, through both arms
    module Geometry.Points.PointXYZ spindleLeft;
    spindleLeft.x = 0 m; spindleLeft.y = -0.075 m; spindleLeft.z = 0 m;
    module Geometry.Points.PointXYZ spindleRight;
    spindleRight.x = 0 m; spindleRight.y = 0.075 m; spindleRight.z = 0 m;
    module Geometry.Curves.TwoPointLine spindleAxis;
    spindleAxis.startPoint = spindleLeft.point; spindleAxis.endPoint = spindleRight.point;
    module Geometry.Solids.Cylinder spindle;
    spindle.axis = spindleAxis.line; spindle.radius = 0.012 m;

    // arms: a 30 mm slot from the spindle to the pedal eye, 15 mm thick, edges rounded, the pedal thread drilled 14 mm
    module Geometry.Sketches.Sketch armOutline;
    armOutline.plane = front.plane;
    armOutline.entities = [
      "point eye 172.5mm 0mm", "dim dx O eye #0", "dim dy O eye 0mm",
      "slot arm O eye 30mm", "circle pedalThread eye 7mm"
    ];
    armOutline.dimensions = [inputs.crankLength];
    module Geometry.Solids.ExtrudeClosedProfile rightArmBlank;
    rightArmBlank.profile = armOutline.profile; rightArmBlank.plane = front.plane;
    rightArmBlank.startOffset = -0.075 m; rightArmBlank.distance = 0.015 m;
    module Geometry.Operations.FilletEdges rightArm;
    rightArm.solid = rightArmBlank.solid; rightArm.radius = 0.003 m;
    module Geometry.Operations.RotateSolid leftArmTurned;
    leftArmTurned.solid = rightArm.solid; leftArmTurned.axis = axis.line; leftArmTurned.angle = 180 deg;
    module Geometry.Points.PointXYZ mirrorAt;
    mirrorAt.x = 0 m; mirrorAt.y = 0 m; mirrorAt.z = 0 m;
    module Geometry.Operations.MirrorSolid leftArm;
    leftArm.solid = leftArmTurned.solid; leftArm.point = mirrorAt.point; leftArm.nx = 0; leftArm.ny = 1; leftArm.nz = 0;

    // spider: four arms out to the 110 mm bolt circle, behind the right arm
    module Geometry.Sketches.Sketch spiderArmOutline;
    spiderArmOutline.plane = front.plane;
    spiderArmOutline.entities = ["point boltA 38.891mm 38.891mm", "slot spiderArm O boltA 16mm"];
    module Geometry.Solids.ExtrudeClosedProfile spiderArm;
    spiderArm.profile = spiderArmOutline.profile; spiderArm.plane = front.plane;
    spiderArm.startOffset = -0.06 m; spiderArm.distance = 0.006 m;
    module Geometry.Operations.CircularPattern spiderArms;
    spiderArms.solid = spiderArm.solid; spiderArms.axis = axis.line; spiderArms.count = 4;

    // chainrings: real tooth counts on the 12.7 mm pitch, the big ring on the 44 mm chainline, the small one 5 mm inboard
    module Geometry.Solids.Sprocket bigChainring;
    bigChainring.cy = 0.0433 m; bigChainring.teeth = inputs.bigRing;
    bigChainring.rootRadius = inputs.bigRing * 0.00202 m - 0.0039 m; bigChainring.tipRadius = inputs.bigRing * 0.00202 m + 0.0024 m;
    bigChainring.thickness = 0.002 m; bigChainring.boreRadius = 0.05 m; bigChainring.material = "Aluminium 7075";
    module Geometry.Solids.Sprocket smallChainring;
    smallChainring.cy = 0.0383 m; smallChainring.teeth = inputs.smallRing;
    smallChainring.rootRadius = inputs.smallRing * 0.00202 m - 0.0039 m; smallChainring.tipRadius = inputs.smallRing * 0.00202 m + 0.0024 m;
    smallChainring.thickness = 0.002 m; smallChainring.boreRadius = 0.05 m; smallChainring.material = "Aluminium 7075";

    // four chainring bolts through both rings into the spider
    module Geometry.Points.PointXYZ boltIn;
    boltIn.x = 0.038891 m; boltIn.y = 0.037 m; boltIn.z = 0.038891 m;
    module Geometry.Points.PointXYZ boltOut;
    boltOut.x = 0.038891 m; boltOut.y = 0.061 m; boltOut.z = 0.038891 m;
    module Geometry.Curves.TwoPointLine boltAxis;
    boltAxis.startPoint = boltIn.point; boltAxis.endPoint = boltOut.point;
    module Geometry.Solids.Cylinder bolt;
    bolt.axis = boltAxis.line; bolt.radius = 0.004 m;
    module Geometry.Operations.CircularPattern bolts;
    bolts.solid = bolt.solid; bolts.axis = axis.line; bolts.count = 4;

    let List<Solid> joined = [leftArm.solid, bigChainring.solid, smallChainring.solid];
    for each piece in spiderArms.solids { append piece to joined; }
    for each piece in bolts.solids { append piece to joined; }
    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = spindle.solid; assembled.tool = rightArm.solid; assembled.tools = joined;
    module Geometry.Operations.AssignMaterial cranks;
    cranks.solid = assembled.solid; cranks.material = "Aluminium 7075";
  }
}

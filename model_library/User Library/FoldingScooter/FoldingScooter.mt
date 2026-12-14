MT FoldingScooter {
  descriptor {
    version "0.2";
    usage Instance;
    hide_construction [
      "sketches",
      "profiles",
      "curves",
      "lines",
      "planes",
      "points"
    ];
  }
  naturalLanguage { summary "A folding electric kick scooter built from real parts, down to the screw, with every Design and Fabricate method: a sheet-metal deck (base flange, downturned side flanges) on a welded SHS under-frame; a rear wheel with five cast spokes and a front hub-motor wheel with a drilled brake disc, both from one wheel class with tyres, tread, rims, bearings, axles, washers and nuts; a fork with its disc caliper; a fold hinge (clevis ears, pin, knuckle, latch hook and pin, spring, clamp collar); a stem with handlebar, grips, brake lever, thumb throttle, display, bell and cables; a 30-cell battery with its housing, controller, charge port and wiring; a headlight; a rear fender with its stay, hinge, spring, tail light and reflector; rear stays, deck screws, grip strips and a kickstand. Every fastener is a real screw with a hex socket. foldAngle 0 rides, 78 lies flat over the deck."; }
  methodSignature {
    values configuration;
    output Solid deck source algorithm.deckAl.solid;
    output List<Solid> underframe source algorithm.underframe.members;
    output List<Solid> frameWelds source algorithm.frameWeldBeads;
    output List<Solid> rearWheel source algorithm.rearWheel.parts;
    output List<Solid> frontWheel source algorithm.frontWheel.parts;
    output List<Solid> fork source algorithm.fork;
    output List<Solid> column source algorithm.fold.posed;
    output List<Solid> cables source algorithm.cableParts;
    output Length brakeCableLength source algorithm.brakeCable.length;
    output Length throttleCableLength source algorithm.throttleCable.length;
    output List<Solid> power source algorithm.power.parts;
    output List<Solid> body source algorithm.body.parts;
    output List<Solid> fender source algorithm.fender.parts;
  }
  configuration {
    parameter Length wheelbase domain [0.5 m,1.4 m] default 0.86 m;
    parameter Length wheelRadius domain [0.06 m,0.2 m] default 0.108 m;
    parameter Length deckLength domain [0.3 m,0.9 m] default 0.56 m;
    parameter Length deckWidth domain [0.08 m,0.3 m] default 0.15 m;
    parameter Length deckHeight domain [0.05 m,0.3 m] default 0.095 m;
    parameter Length thickness domain [0.0008 m,0.006 m] default 0.002 m;
    parameter Length bendRadius domain [0.0008 m,0.02 m] default 0.002 m;
    parameter Length stemLength domain [0.4 m,1.1 m] default 0.78 m;
    parameter Angle stemTilt domain [0 deg,30 deg] default 12 deg;
    parameter Length handlebarWidth domain [0.3 m,0.6 m] default 0.43 m;
    parameter Angle foldAngle domain [0 deg,80 deg] default 0 deg;
  }
  algorithm {
    let Length headX = inputs.wheelbase - 0.06 m;
    let Length headZ = inputs.wheelRadius + 0.192 m;
    let Length deckX0 = inputs.wheelbase - inputs.deckLength - 0.14 m;
    let Length deckX1 = deckX0 + inputs.deckLength;
    let Length topX = headX - inputs.stemLength * sin(inputs.stemTilt);
    let Length topZ = headZ + inputs.stemLength * cos(inputs.stemTilt);

    // Deck: sheet metal. A base flange from a rectangle, downturned flanges on both long sides.
    // The deck outline has cut corners: 12 mm at the rear and 20 mm at the nose.
    let Length rearCut = 0.012 m;
    let Length noseCut = 0.02 m;
    module Geometry.Points.PointXYZ d0;
    d0.x = deckX0 + rearCut;
    d0.y = 0 m - inputs.deckWidth / 2;
    d0.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d1;
    d1.x = deckX1 - noseCut;
    d1.y = 0 m - inputs.deckWidth / 2;
    d1.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d2;
    d2.x = deckX1;
    d2.y = 0 m - inputs.deckWidth / 2 + noseCut;
    d2.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d3;
    d3.x = deckX1;
    d3.y = inputs.deckWidth / 2 - noseCut;
    d3.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d4;
    d4.x = deckX1 - noseCut;
    d4.y = inputs.deckWidth / 2;
    d4.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d5;
    d5.x = deckX0 + rearCut;
    d5.y = inputs.deckWidth / 2;
    d5.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d6;
    d6.x = deckX0;
    d6.y = inputs.deckWidth / 2 - rearCut;
    d6.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ d7;
    d7.x = deckX0;
    d7.y = 0 m - inputs.deckWidth / 2 + rearCut;
    d7.z = inputs.deckHeight;
    module Geometry.Profiles.ClosedPolygonProfile deckOutline;
    deckOutline.points = [d0.point, d1.point, d2.point, d3.point, d4.point, d5.point, d6.point, d7.point];
    module Geometry.Planes.PlaneThroughPointNormal deckPlane;
    deckPlane.point = d0.point;
    deckPlane.nx = 0;
    deckPlane.ny = 0;
    deckPlane.nz = 1;
    module Geometry.SheetMetal.BaseFlange deckSheet;
    deckSheet.profile = deckOutline.profile;
    deckSheet.plane = deckPlane.plane;
    deckSheet.thickness = inputs.thickness;
    deckSheet.bendRadius = inputs.bendRadius;
    deckSheet.kFactor = 0.44;
    module Geometry.Points.PointXYZ sideA;
    sideA.x = (deckX0 + deckX1) / 2;
    sideA.y = 0 m - inputs.deckWidth / 2;
    sideA.z = inputs.deckHeight;
    module Geometry.Points.PointXYZ sideB;
    sideB.x = (deckX0 + deckX1) / 2;
    sideB.y = inputs.deckWidth / 2;
    sideB.z = inputs.deckHeight;
    module Geometry.SheetMetal.EdgeFlange deckSides;
    deckSides.sheet = deckSheet.solid;
    deckSides.at = [sideA.point, sideB.point];
    deckSides.length = 0.02 m;
    deckSides.angle = 90 deg;
    // Clearance holes for the eight deck screws (the same places Body puts them) and a cut-out for the charge port.
    // Eight deck screw holes: one Hole series (a clearance hole for M5 at every point) instead of eight lines in the tree.
    module Geometry.Points.PointXYZ screwSpot_0;
    screwSpot_0.x = deckX0 + 0.06 m + 0.00 m;
    screwSpot_0.y = 0 m - 0.05 m;
    screwSpot_0.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_1;
    screwSpot_1.x = deckX0 + 0.06 m + 0.12 m;
    screwSpot_1.y = 0 m - 0.05 m;
    screwSpot_1.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_2;
    screwSpot_2.x = deckX0 + 0.06 m + 0.24 m;
    screwSpot_2.y = 0 m - 0.05 m;
    screwSpot_2.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_3;
    screwSpot_3.x = deckX0 + 0.06 m + 0.36 m;
    screwSpot_3.y = 0 m - 0.05 m;
    screwSpot_3.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_4;
    screwSpot_4.x = deckX0 + 0.06 m + 0.00 m;
    screwSpot_4.y = 0.05 m;
    screwSpot_4.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_5;
    screwSpot_5.x = deckX0 + 0.06 m + 0.12 m;
    screwSpot_5.y = 0.05 m;
    screwSpot_5.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_6;
    screwSpot_6.x = deckX0 + 0.06 m + 0.24 m;
    screwSpot_6.y = 0.05 m;
    screwSpot_6.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_7;
    screwSpot_7.x = deckX0 + 0.06 m + 0.36 m;
    screwSpot_7.y = 0.05 m;
    screwSpot_7.z = inputs.deckHeight + inputs.thickness;
    // the front neck stands on a plate bolted through the deck at four holes (ScNeck puts the bolts in them)
    let Length neckFootX = deckX1 - 0.12 m;
    let Length neckFaceX = (neckFootX - 0.01 m) + ((inputs.deckHeight + inputs.thickness + 0.004 m) - (inputs.deckHeight + inputs.thickness - 0.02 m)) / ((headZ - 0.034 m) - (inputs.deckHeight + inputs.thickness - 0.02 m)) * (headX - neckFootX + 0.01 m);
    module Geometry.Points.PointXYZ screwSpot_8;
    screwSpot_8.x = neckFaceX - 0.03925 m;
    screwSpot_8.y = 0 m - 0.03 m;
    screwSpot_8.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_9;
    screwSpot_9.x = neckFaceX + 0.03925 m;
    screwSpot_9.y = 0 m - 0.03 m;
    screwSpot_9.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_10;
    screwSpot_10.x = neckFaceX - 0.03925 m;
    screwSpot_10.y = 0.03 m;
    screwSpot_10.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Points.PointXYZ screwSpot_11;
    screwSpot_11.x = neckFaceX + 0.03925 m;
    screwSpot_11.y = 0.03 m;
    screwSpot_11.z = inputs.deckHeight + inputs.thickness;
    module Geometry.Hardware.IsoHoleSeries deckHoles;
    deckHoles.solid = deckSides.solid;
    deckHoles.at = [screwSpot_0.point, screwSpot_1.point, screwSpot_2.point, screwSpot_3.point, screwSpot_4.point, screwSpot_5.point, screwSpot_6.point, screwSpot_7.point, screwSpot_8.point, screwSpot_9.point, screwSpot_10.point, screwSpot_11.point];
    deckHoles.size = "M5";
    module FoldingScooter.library.ScStrut portHole;
    portHole.x1 = 0.2 m;
    portHole.y1 = 0 m - 0.083 m;
    portHole.z1 = 0.082 m;
    portHole.x2 = 0.2 m;
    portHole.y2 = 0 m - 0.072 m;
    portHole.z2 = 0.082 m;
    portHole.radius = 0.0085 m;
    module Geometry.Boolean.BooleanDifference portCut; portCut.target = deckHoles.solid; portCut.tool = portHole.solid;
    module Geometry.Operations.AssignMaterial deckAl; deckAl.solid = portCut.solid; deckAl.material = "Aluminium 6061";

    // Under-frame: a welded rectangle of 25 mm SHS bolted under the deck, mitred at its corners.
    module Geometry.Points.PointXYZ u0;
    u0.x = deckX0 + 0.03 m;
    u0.y = 0 m - 0.05 m;
    u0.z = inputs.deckHeight - 0.0125 m;
    module Geometry.Points.PointXYZ u1;
    u1.x = deckX1 - 0.03 m;
    u1.y = 0 m - 0.05 m;
    u1.z = inputs.deckHeight - 0.0125 m;
    module Geometry.Points.PointXYZ u2;
    u2.x = deckX1 - 0.03 m;
    u2.y = 0.05 m;
    u2.z = inputs.deckHeight - 0.0125 m;
    module Geometry.Points.PointXYZ u3;
    u3.x = deckX0 + 0.03 m;
    u3.y = 0.05 m;
    u3.z = inputs.deckHeight - 0.0125 m;
    module Geometry.Curves.PolylineSegments rim;
    rim.points = [u0.point, u1.point, u2.point, u3.point];
    rim.closed = true;
    module Geometry.Weldments.StructuralMember underframe;
    underframe.paths = rim.lines;
    underframe.profile = "SHS";
    underframe.width = 0.025 m;
    underframe.wall = 0.002 m;
    underframe.corner = "miter";

    // Each mitred corner of the under-frame is welded all round its seam: a cap across the top and bottom, a cap over the outside corner and a fillet in the inside corner.
    let List<Solid> frameWeldBeads = [];
    module Geometry.Weldments.WeldAtContact cornerWeld_0;
    cornerWeld_0.solidA = underframe.members[0];
    cornerWeld_0.solidB = underframe.members[1];
    cornerWeld_0.avoid = [deckAl.solid];
    cornerWeld_0.size = 0.003 m;
    cornerWeld_0.process = "MIG";
    cornerWeld_0.material = "Steel";
    for each bead in cornerWeld_0.beads { append bead to frameWeldBeads; }
    module Geometry.Weldments.WeldAtContact cornerWeld_1;
    cornerWeld_1.solidA = underframe.members[1];
    cornerWeld_1.solidB = underframe.members[2];
    cornerWeld_1.avoid = [deckAl.solid];
    cornerWeld_1.size = 0.003 m;
    cornerWeld_1.process = "MIG";
    cornerWeld_1.material = "Steel";
    for each bead in cornerWeld_1.beads { append bead to frameWeldBeads; }
    module Geometry.Weldments.WeldAtContact cornerWeld_2;
    cornerWeld_2.solidA = underframe.members[2];
    cornerWeld_2.solidB = underframe.members[3];
    cornerWeld_2.avoid = [deckAl.solid];
    cornerWeld_2.size = 0.003 m;
    cornerWeld_2.process = "MIG";
    cornerWeld_2.material = "Steel";
    for each bead in cornerWeld_2.beads { append bead to frameWeldBeads; }
    module Geometry.Weldments.WeldAtContact cornerWeld_3;
    cornerWeld_3.solidA = underframe.members[3];
    cornerWeld_3.solidB = underframe.members[0];
    cornerWeld_3.avoid = [deckAl.solid];
    cornerWeld_3.size = 0.003 m;
    cornerWeld_3.process = "MIG";
    cornerWeld_3.material = "Steel";
    for each bead in cornerWeld_3.beads { append bead to frameWeldBeads; }

    // Wheels: one class. The rear wheel has cast spokes; the front is a hub motor with a brake disc.
    module FoldingScooter.library.ScWheel rearWheel;
    rearWheel.cx = 0 m;
    rearWheel.cz = inputs.wheelRadius;
    rearWheel.radius = inputs.wheelRadius;
    rearWheel.motor = 0;
    rearWheel.brake = 0;
    module FoldingScooter.library.ScWheel frontWheel;
    frontWheel.cx = inputs.wheelbase;
    frontWheel.cz = inputs.wheelRadius;
    frontWheel.radius = inputs.wheelRadius;
    frontWheel.motor = 1;
    frontWheel.brake = 1;

    // Fork: legs, crown stubs, dropouts and the disc caliper; the neck tube down to the deck; the fixed half of the fold hinge.
    module FoldingScooter.library.ScFork forkParts;
    forkParts.ax = inputs.wheelbase;
    forkParts.az = inputs.wheelRadius;
    forkParts.headX = headX;
    forkParts.headZ = headZ;
    module FoldingScooter.library.FoldHinge hinge;
    hinge.hx = headX;
    hinge.hz = headZ;
    hinge.tilt = inputs.stemTilt;
    hinge.topX = topX;
    hinge.topZ = topZ;
    // The neck is a weldment: a tube trimmed to the deck, a bolted base plate, a gusset and fillet welds (ScNeck), set back so it clears the front tyre.
    module FoldingScooter.library.ScNeck neckFrame;
    neckFrame.footX = deckX1 - 0.12 m;
    neckFrame.footZ = inputs.deckHeight + inputs.thickness;
    neckFrame.headX = headX;
    neckFrame.headZ = headZ - 0.034 m;
    let List<Solid> fork = [];
    for each piece in forkParts.parts { append piece to fork; }
    for each piece in hinge.fixedParts { append piece to fork; }
    module FoldingScooter.library.Headlight headlight; headlight.hx = headX; headlight.hz = headZ;
    for each piece in headlight.parts { append piece to fork; }
    for each piece in neckFrame.parts { append piece to fork; }

    // Column: the stem tube (from the top of the knuckle), the hinge's folding half and the whole cockpit, folded back about the hinge.
    module FoldingScooter.library.ScCockpit cockpit;
    cockpit.topX = topX;
    cockpit.topZ = topZ;
    cockpit.width = inputs.handlebarWidth;
    cockpit.hx = headX;
    cockpit.hz = headZ;
    cockpit.tilt = inputs.stemTilt;
    let List<Solid> columnParts = [];
    for each piece in hinge.foldingParts { append piece to columnParts; }
    for each piece in cockpit.parts { append piece to columnParts; }
    module Geometry.Points.PointXYZ hingeA;
    hingeA.x = headX;
    hingeA.y = 0.05 m;
    hingeA.z = headZ;
    module Geometry.Points.PointXYZ hingeB;
    hingeB.x = headX;
    hingeB.y = 0 m - 0.05 m;
    hingeB.z = headZ;
    module Geometry.Curves.TwoPointLine hingeAxis;
    hingeAxis.startPoint = hingeA.point;
    hingeAxis.endPoint = hingeB.point;
    module Geometry.Joints.RotateJoint fold;
    fold.solids = columnParts;
    fold.axis = hingeAxis.line;
    fold.angle = inputs.foldAngle; fold.angleMin = 0 deg; fold.angleMax = 80 deg;   // the fold's real stops: upright to folded flat

    // Cables: runs between ports, not straight struts with typed ends. The ends on the folding column (the lever barrel and a stem clip, from the cockpit) are posed with the
    // fold; the glands on the fixed neck are not. Each cable is computed from those ports, so at every fold angle it still starts and ends where it should.
    let Length neckX0 = deckX1 - 0.08 m;
    let Length neckZ0 = inputs.deckHeight + inputs.thickness;
    let Length neckX1 = headX;
    let Length neckZ1 = headZ - 0.034 m;
    let Length glandX = neckX0 + 0.8 * (neckX1 - neckX0);
    let Length glandZ = neckZ0 + 0.8 * (neckZ1 - neckZ0);
    module FoldingScooter.library.ScStrut brakeGlandBody;
    brakeGlandBody.x1 = glandX;
    brakeGlandBody.y1 = 0 m - 0.0142 m;
    brakeGlandBody.z1 = glandZ;
    brakeGlandBody.x2 = glandX;
    brakeGlandBody.y2 = 0 m - 0.04 m;
    brakeGlandBody.z2 = glandZ;
    brakeGlandBody.radius = 0.003 m;
    brakeGlandBody.material = "Nylon";
    module Geometry.Points.DirectedPoint brakeGlandAt;
    brakeGlandAt.x = glandX;
    brakeGlandAt.y = 0 m - 0.04 m;
    brakeGlandAt.z = glandZ;
    brakeGlandAt.dx = (neckX1 - neckX0) / 0.1 m;
    brakeGlandAt.dy = 0;
    brakeGlandAt.dz = (neckZ1 - neckZ0) / 0.1 m;
    module Geometry.Pipes.PortAt brakeGland;
    brakeGland.solid = brakeGlandBody.solid;
    brakeGland.at = brakeGlandAt.point;
    brakeGland.name = "cable";
    brakeGland.size = 0.005 m;
    brakeGland.kind = "cable";
    brakeGland.stubLength = 0.03 m;
    module FoldingScooter.library.ScStrut throttleGlandBody;
    throttleGlandBody.x1 = glandX;
    throttleGlandBody.y1 = 0.0142 m;
    throttleGlandBody.z1 = glandZ;
    throttleGlandBody.x2 = glandX;
    throttleGlandBody.y2 = 0.04 m;
    throttleGlandBody.z2 = glandZ;
    throttleGlandBody.radius = 0.003 m;
    throttleGlandBody.material = "Nylon";
    module Geometry.Points.DirectedPoint throttleGlandAt;
    throttleGlandAt.x = glandX;
    throttleGlandAt.y = 0.04 m;
    throttleGlandAt.z = glandZ;
    throttleGlandAt.dx = (neckX1 - neckX0) / 0.1 m;
    throttleGlandAt.dy = 0;
    throttleGlandAt.dz = (neckZ1 - neckZ0) / 0.1 m;
    module Geometry.Pipes.PortAt throttleGland;
    throttleGland.solid = throttleGlandBody.solid;
    throttleGland.at = throttleGlandAt.point;
    throttleGland.name = "cable";
    throttleGland.size = 0.0042 m;
    throttleGland.kind = "cable";
    throttleGland.stubLength = 0.03 m;
    module Geometry.Operations.RotateSolid brakeEndPosed;
    brakeEndPosed.solid = cockpit.brakeEnd;
    brakeEndPosed.axis = hingeAxis.line;
    brakeEndPosed.angle = inputs.foldAngle;
    module Geometry.Operations.RotateSolid brakeClipPosed;
    brakeClipPosed.solid = cockpit.brakeClipPart;
    brakeClipPosed.axis = hingeAxis.line;
    brakeClipPosed.angle = inputs.foldAngle;
    module Geometry.Operations.RotateSolid throttleEndPosed;
    throttleEndPosed.solid = cockpit.throttleEnd;
    throttleEndPosed.axis = hingeAxis.line;
    throttleEndPosed.angle = inputs.foldAngle;
    module Geometry.Operations.RotateSolid throttleClipPosed;
    throttleClipPosed.solid = cockpit.throttleClipPart;
    throttleClipPosed.axis = hingeAxis.line;
    throttleClipPosed.angle = inputs.foldAngle;
    let Angle otherPose = if inputs.foldAngle < 40 deg then 78 deg else 0 deg;
    module Geometry.Operations.RotateSolid brakeEndOther;
    brakeEndOther.solid = cockpit.brakeEnd;
    brakeEndOther.axis = hingeAxis.line;
    brakeEndOther.angle = otherPose;
    module Geometry.Operations.RotateSolid brakeClipOther;
    brakeClipOther.solid = cockpit.brakeClipPart;
    brakeClipOther.axis = hingeAxis.line;
    brakeClipOther.angle = otherPose;
    module Geometry.Operations.RotateSolid throttleEndOther;
    throttleEndOther.solid = cockpit.throttleEnd;
    throttleEndOther.axis = hingeAxis.line;
    throttleEndOther.angle = otherPose;
    module Geometry.Operations.RotateSolid throttleClipOther;
    throttleClipOther.solid = cockpit.throttleClipPart;
    throttleClipOther.axis = hingeAxis.line;
    throttleClipOther.angle = otherPose;
    module FoldingScooter.library.ScHingeCable brakeCable;
    brakeCable.startPart = brakeEndPosed.solid;
    brakeCable.clipPart = brakeClipPosed.solid;
    brakeCable.endPart = brakeGland.solid;
    brakeCable.startPartB = brakeEndOther.solid;
    brakeCable.clipPartB = brakeClipOther.solid;
    brakeCable.passX = headX - 0.03 m;
    brakeCable.passY = 0 m - 0.045 m;
    brakeCable.passZ = headZ;
    brakeCable.cableType = "brake cable 5";
    brakeCable.label = "BRAKE";
    brakeCable.radius = 0.03 m;
    module FoldingScooter.library.ScHingeCable throttleCable;
    throttleCable.startPart = throttleEndPosed.solid;
    throttleCable.clipPart = throttleClipPosed.solid;
    throttleCable.endPart = throttleGland.solid;
    throttleCable.startPartB = throttleEndOther.solid;
    throttleCable.clipPartB = throttleClipOther.solid;
    throttleCable.passX = headX - 0.03 m;
    throttleCable.passY = 0.045 m;
    throttleCable.passZ = headZ;
    throttleCable.cableType = "signal 4x0.25";
    throttleCable.label = "THROTTLE";
    throttleCable.radius = 0.03 m;
    let List<Solid> cableParts = [];
    append brakeCable.solid to cableParts; append throttleCable.solid to cableParts;
    append brakeGland.solid to cableParts; append throttleGland.solid to cableParts;
    append brakeEndPosed.solid to cableParts;
    append brakeClipPosed.solid to cableParts;
    append throttleEndPosed.solid to cableParts;
    append throttleClipPosed.solid to cableParts;

    // Electrics under the deck, and the body hardware around it.
    module FoldingScooter.library.PowerPack power;
    power.x0 = deckX0 + 0.11 m;
    power.z0 = inputs.deckHeight - 0.059 m;
    power.axleX = inputs.wheelbase;
    power.axleZ = inputs.wheelRadius;
    module FoldingScooter.library.Body body;
    body.deckX0 = deckX0;
    body.deckTop = inputs.deckHeight + inputs.thickness;
    body.axleZ = inputs.wheelRadius;
    module FoldingScooter.library.Fender fender;
    fender.cz = inputs.wheelRadius;
    fender.tyreRadius = inputs.wheelRadius;
    fender.deckX0 = deckX0;
    fender.deckTop = inputs.deckHeight + inputs.thickness;
  }
}

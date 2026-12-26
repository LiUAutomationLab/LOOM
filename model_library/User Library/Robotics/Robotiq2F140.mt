MT Robotiq2F140 {
  descriptor { version "0.1"; usage Instance; }
  about { summary "Robotiq 2F-140 adaptive gripper: two long fingers on parallel links, opening 0 to 140 mm, 1025 g. The body is the 2F-85's, used by reference. The gripper's mounting face is at the origin, z points out of it and the fingers open along x; toolPoint is the middle between the fingertips, which rise as the gripper closes. The opening gives the angle of the links exactly, so the fingertips stay upright and meet at 0. Published by Robotiq (2F-140 manual): opening 0-140 mm, 10-125 N, 30-250 mm/s, payload 2.5 kg, 1025 g, greatest height 232.8 mm. The pivots and the shapes were measured from the meshes of PickNikRobotics/ros2_robotiq_gripper (commit 5cede13, BSD-3-Clause); no mesh, STEP file or logo is used here. The size of the pad is that package's 27 x 65 x 7.5 mm box, but not its place: the box would open only 128.5 mm in the position where the width is the published 202.1 mm, so the gripping face is set to open 140 mm there, which is also how the 2F-85 is built. The mass of each link is an estimate that makes up the published total. Left out: logos and lettering, screws, the coupling to the robot, the drive arm inside the body, the springs and the motion of a finger wrapping round a part."; }
  outputs {
    output List<Solid> parts source steps.parts;
    output Point toolPoint source steps.toolPoint.point;
  }
  parameters {
    parameter Length opening domain [0 mm,140 mm] default 140 mm;         // gap between the fingertips
    parameter Length linkLength domain [90 mm,120 mm] default 100 mm;      // pivot to pivot, both links
    parameter Length linkRound domain [4 mm,8 mm] default 6 mm;            // round ends of the links
    parameter Length padReach domain [24 mm,32 mm] default 25.2 mm;       // fingertip pivot to gripping face
    parameter Length padHeight domain [40 mm,80 mm] default 65 mm;
    parameter String linkColour default "Aluminium 6061 #8d9195";
    parameter String fingerColour default "Aluminium 6061 #2f3133";
    parameter String tipColour default "Rubber #1c1d1e";
  }
  steps {
    module Robotics.Robotiq2F85 small;                     // its first part is the body both grippers share

    // ---- the parallelogram: two pivots on the body, two on the fingertip, both links the same length and always parallel
    let Length outerX = 30.6 mm; let Length outerZ = 54.9 mm;
    let Length innerX = 12.7 mm; let Length innerZ = 61.42 mm;
    // link angle from x: the gripping face stands at outerX + linkLength * cos(angle) - padReach, half the opening from the middle
    let Angle linkAngle = acos((inputs.opening / 2 - outerX + inputs.padReach) / inputs.linkLength);
    let Angle drawnAngle = 1.27 deg;                       // the outer link is drawn along x, its far pivot this much above
    let Length tipX = outerX + inputs.linkLength * cos(linkAngle);
    let Length tipZ = outerZ + inputs.linkLength * sin(linkAngle);

    module Geometry.Points.PointXYZ origin;
    module Geometry.Points.PointXYZ alongY; alongY.y = 0 mm - 100 mm;
    module Geometry.Curves.TwoPointLine turnAxis; turnAxis.startPoint = origin.point; turnAxis.endPoint = alongY.point;
    module Geometry.Planes.StandardPlane front; front.orientation = "XZ";

    // ---- knuckle: the driven end of the outer link, about its pivot at the origin
    module Geometry.Sketches.Sketch knuckleOutline; knuckleOutline.plane = front.plane;
    knuckleOutline.sizes = [hub = 7.8 mm, far = inputs.linkRound, corner = 4 mm, joint = 5 mm];
    knuckleOutline.entities = [
      "point O1 0mm 0mm fixed", "point c 18.22mm -26mm fixed", "point p1 7.62mm 1.666mm", "point p2 -1.5mm -7.654mm", "point e1 12.241mm -25.5mm", "point e2 21.65mm -30.924mm",
      "point f 33.5mm -22.7mm", "point g 25.7mm -6.9mm", "point h 12.5mm -8.9mm",
      "arc hubArc O1 p1 p2", "line inside p2 e1", "arc farArc c e1 e2", "line under e2 f", "line outside f g", "line back g h", "line neck h p1",
      "dim radius hubArc hub", "dim radius farArc far", "fillet f1 under outside corner", "fillet f2 outside back corner", "fillet f3 back neck 6mm",
      "circle pinHole c 2.5mm", "dim diameter pinHole joint"
    ];
    module Geometry.Solids.ExtrudeClosedProfile knuckle; knuckle.profile = knuckleOutline.profile; knuckle.plane = front.plane; knuckle.distance = 9.4 mm; knuckle.startOffset = 0 mm - 4.7 mm;

    // ---- finger: the long half of the outer link, bolted to the knuckle; drawn about the knuckle's far hole
    module Geometry.Sketches.Sketch fingerOutline; fingerOutline.plane = front.plane;
    fingerOutline.sizes = [far = inputs.linkRound];
    fingerOutline.entities = [
      "point O1 0mm 0mm fixed", "point e 81.755mm 28.22mm fixed", "point a1 -3.42mm 4.93mm", "point a2 3.42mm -4.93mm", "point k1 17.18mm 4.67mm", "point b1 83.312mm 22.425mm", "point b2 80.198mm 34.015mm", "point k2 12.2mm 15.77mm",
      "arc heel O1 a1 a2", "line under1 a2 k1", "line under2 k1 b1", "arc end e b1 b2", "line over2 b2 k2", "line over1 k2 a1",
      "dim radius heel far", "dim radius end far", "fillet bendUnder under1 under2 4mm", "fillet bendOver over2 over1 20mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile fingerBlock; fingerBlock.profile = fingerOutline.profile; fingerBlock.plane = front.plane; fingerBlock.distance = 24.4 mm; fingerBlock.startOffset = 0 mm - 12.2 mm;
    // a fork at each end: narrow for the knuckle, wide for the fingertip
    module Geometry.Sketches.Sketch heelSlot; heelSlot.plane = front.plane;
    heelSlot.entities = ["point a -12mm -12mm", "point b 23.4mm -2mm", "point c 4.3mm 25.3mm", "point d -12mm 25mm", "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Solids.ExtrudeClosedProfile heelCut; heelCut.profile = heelSlot.profile; heelCut.plane = front.plane; heelCut.distance = 10 mm; heelCut.startOffset = 0 mm - 5 mm;
    module Geometry.Sketches.Sketch endSlot; endSlot.plane = front.plane;
    endSlot.entities = ["point a 70.4mm 37.6mm", "point b 76.7mm 14.4mm", "point c 100.8mm 20.9mm", "point d 94.5mm 44.1mm", "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Solids.ExtrudeClosedProfile endCut; endCut.profile = endSlot.profile; endCut.plane = front.plane; endCut.distance = 16 mm; endCut.startOffset = 0 mm - 8 mm;
    module Geometry.Points.PointXYZ endPinStart; endPinStart.x = 81.755 mm; endPinStart.y = 0 mm - 20 mm; endPinStart.z = 28.22 mm;
    module Geometry.Solids.CylinderAt endPinHole; endPinHole.base = endPinStart.point; endPinHole.direction = "Y"; endPinHole.radius = 2.6 mm; endPinHole.height = 40 mm;
    module Geometry.Boolean.BooleanDifference finger; finger.target = fingerBlock.solid; finger.tool = heelCut.solid; finger.tools = [endCut.solid, endPinHole.solid];

    // ---- inner link: a round-ended bar drawn along x from its pivot, forked wide at the body and narrow at the fingertip
    module Geometry.Sketches.Sketch barOutline; barOutline.plane = front.plane;
    barOutline.sizes = [far = inputs.linkRound, reach = inputs.linkLength];
    barOutline.entities = [
      "point O1 0mm 0mm fixed", "point e 100mm 0mm", "point a 0mm 6mm", "point b 0mm -6mm", "point c 100mm -6mm", "point d 100mm 6mm",
      "arc near O1 a b", "line under b c", "arc farArc e c d", "line over d a", "online e H", "horizontal under", "horizontal over", "tangent near under", "dim dx O1 e reach", "dim radius near far", "dim radius farArc far",
      "circle hole1 O1 2.6mm", "circle hole2 e 2.6mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile barBlock; barBlock.profile = barOutline.profile; barBlock.plane = front.plane; barBlock.distance = 35 mm; barBlock.startOffset = 0 mm - 17.5 mm;
    // what is cut away: both forks, and the sides beyond the wide end
    let List<Length> cutX = [0 mm - 10 mm, inputs.linkLength - 13 mm, 34 mm, 34 mm];
    let List<Length> cutY = [0 mm - 12 mm, 0 mm - 8 mm, 12.2 mm, 0 mm - 20 mm];
    let List<Length> longX = [40 mm, 30 mm, 100 mm, 100 mm];
    let List<Length> longY = [24 mm, 16 mm, 7.8 mm, 7.8 mm];
    let List<Solid> barCuts = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ cutCorner; cutCorner.x = cutX[i]; cutCorner.y = cutY[i]; cutCorner.z = 0 mm - 10 mm;
      module Geometry.Solids.Box barCut; barCut.corner = cutCorner.point; barCut.sizeX = longX[i]; barCut.sizeY = longY[i]; barCut.sizeZ = 20 mm;
      append barCut.solid to barCuts;
    }
    module Geometry.Boolean.BooleanDifference bar; bar.target = barBlock.solid; bar.tool = barCuts[0]; bar.tools = barCuts;

    // ---- fingertip, drawn about its outer pivot: the carrier with both pivots, and the pad round its front with its gripping face at x = -padReach
    module Geometry.Sketches.Sketch carrierOutline; carrierOutline.plane = front.plane;
    carrierOutline.sizes = [far = inputs.linkRound];
    carrierOutline.entities = [
      "point O1 0mm 0mm fixed", "point c2 -17.9mm 6.52mm fixed", "point b0 2.053mm 5.638mm", "point b1 -2.053mm -5.638mm", "point b2 -19.953mm 0.882mm", "point b3 -23.9mm 6.52mm",
      "point c3 -23.9mm 44.5mm", "point c4 -13.9mm 44.5mm", "point c5 -11.9mm 42mm", "point c6 -11.9mm 10.72mm",
      "arc outerEnd O1 b1 b0", "line under b2 b1", "arc innerEnd c2 b3 b2", "line front b3 c3", "line cap c3 c4", "line bevel c4 c5", "line back c5 c6", "line shin c6 b0",
      "dim radius outerEnd far", "dim radius innerEnd far", "fillet elbow back shin 7mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile carrier; carrier.profile = carrierOutline.profile; carrier.plane = front.plane; carrier.distance = 15.2 mm; carrier.startOffset = 0 mm - 7.6 mm;
    let Length padTop = 12.9 mm + inputs.padHeight;
    module Geometry.Points.PointXYZ padCorner; padCorner.x = 0 mm - inputs.padReach; padCorner.y = 0 mm - 13.5 mm; padCorner.z = 12.9 mm;
    module Geometry.Solids.Box padBlock; padBlock.corner = padCorner.point; padBlock.sizeX = 7.5 mm; padBlock.sizeY = 27 mm; padBlock.sizeZ = inputs.padHeight;
    module Geometry.Operations.FilletEdges pad; pad.solid = padBlock.solid; pad.radius = 4 mm; pad.at = [Pick(0 mm - inputs.padReach + 3 mm, 13.5 mm, padTop), Pick(0 mm - inputs.padReach + 3 mm, 0 mm - 13.5 mm, padTop)];
    let List<Solid> tipPins = [];
    for each i in range(2) {
      module Geometry.Points.PointXYZ jointStart; jointStart.x = 0 mm - i * 17.9 mm; jointStart.y = 0 mm - 12.2 mm; jointStart.z = i * 6.52 mm;
      module Geometry.Solids.CylinderAt jointPin; jointPin.base = jointStart.point; jointPin.direction = "Y"; jointPin.radius = 2.5 mm; jointPin.height = 24.4 mm;
      append jointPin.solid to tipPins;
    }
    module Geometry.Boolean.BooleanUnion tip; tip.target = carrier.solid; tip.tool = pad.solid; tip.tools = tipPins;

    // ---- the links turned to the opening and set on their pivots, then all four moving parts again half round for the other side
    module Geometry.Operations.RotateSolid knuckleTurned; knuckleTurned.solid = knuckle.solid; knuckleTurned.axis = turnAxis.line; knuckleTurned.angle = linkAngle - drawnAngle;
    module Geometry.Operations.TranslateSolid knuckleAt; knuckleAt.solid = knuckleTurned.solid; knuckleAt.dx = outerX; knuckleAt.dz = outerZ;
    module Geometry.Operations.TranslateSolid fingerDrawn; fingerDrawn.solid = finger.solid; fingerDrawn.dx = 18.22 mm; fingerDrawn.dz = 0 mm - 26 mm;
    module Geometry.Operations.RotateSolid fingerTurned; fingerTurned.solid = fingerDrawn.solid; fingerTurned.axis = turnAxis.line; fingerTurned.angle = linkAngle - drawnAngle;
    module Geometry.Operations.TranslateSolid fingerAt; fingerAt.solid = fingerTurned.solid; fingerAt.dx = outerX; fingerAt.dz = outerZ;
    module Geometry.Operations.RotateSolid barTurned; barTurned.solid = bar.solid; barTurned.axis = turnAxis.line; barTurned.angle = linkAngle;
    module Geometry.Operations.TranslateSolid barAt; barAt.solid = barTurned.solid; barAt.dx = innerX; barAt.dz = innerZ;
    module Geometry.Operations.TranslateSolid tipAt; tipAt.solid = tip.solid; tipAt.dx = tipX; tipAt.dz = tipZ;

    let List<Solid> parts = [small.parts[0]];
    let List<Solid> links = [knuckleAt.solid, fingerAt.solid, barAt.solid, tipAt.solid];
    let List<String> colours = [inputs.linkColour, inputs.fingerColour, inputs.fingerColour, inputs.tipColour];
    let List<String> masses = ["0.0222 kg", "0.0589 kg", "0.0450 kg", "0.0527 kg"];
    for each side in [1, 0 - 1] {
      for each i in range(4) {
        module Geometry.Operations.PlaceByMatrix linkSide; linkSide.solid = links[i]; linkSide.m11 = side; linkSide.m22 = side;
        module Geometry.Operations.AssignMaterial linkPaint; linkPaint.solid = linkSide.solid; linkPaint.material = colours[i];
        module Geometry.Operations.SetProperty link; link.solid = linkPaint.solid; link.name = "Mass"; link.value = masses[i];
        append link.solid to parts;
      }
    }
    module Geometry.Points.PointXYZ toolPoint; toolPoint.z = tipZ + padTop;
  }
}

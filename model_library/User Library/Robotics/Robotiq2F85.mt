MT Robotiq2F85 {
  descriptor { version "0.1"; usage Instance; }
  about { summary "Robotiq 2F-85 adaptive gripper: two fingers on parallel links, opening 0 to 85 mm, 925 g. The gripper's mounting face is at the origin, z points out of it and the fingers open along x; toolPoint is the middle between the fingertips, which rise as the gripper closes. The opening gives the angle of the links exactly, so the fingertips stay upright and meet at 0. Published by Robotiq (2F-85 manual): opening 0-85 mm, 20-235 N, 20-150 mm/s, payload 5 kg, 925 g, greatest height 162.8 mm. The pivots and the shapes were measured from the meshes of PickNikRobotics/ros2_robotiq_gripper (commit 5cede13, BSD-3-Clause); no mesh, STEP file or logo is used here. How the mass is shared between the parts follows that package. Left out: logos and lettering, cap screws, the coupling to the robot, the springs and the motion of a finger wrapping round a part."; }
  outputs {
    output List<Solid> parts source steps.parts;
    output Point toolPoint source steps.toolPoint.point;
  }
  parameters {
    parameter Length opening domain [0 mm,85 mm] default 85 mm;           // gap between the fingertips
    parameter Length linkLength domain [40 mm,80 mm] default 57.16 mm;     // pivot to pivot, both links
    parameter Length linkRound domain [4 mm,8 mm] default 6 mm;            // round ends of the links
    parameter Length bodyRadius domain [30 mm,45 mm] default 37.5 mm;
    parameter Length padReach domain [20 mm,30 mm] default 25.26 mm;       // fingertip pivot to gripping face
    parameter String bodyColour default "Aluminium 6061 #2f3133";
    parameter String linkColour default "Aluminium 6061 #8d9195";
    parameter String tipColour default "Rubber #1c1d1e";
  }
  steps {
    // ---- the parallelogram: two pivots on the body, two on the fingertip, both links the same length and always parallel
    let Length outerX = 30.6 mm; let Length outerZ = 54.9 mm;
    let Length innerX = 12.7 mm; let Length innerZ = 61.42 mm;
    // link angle from x: the gripping face stands at outerX + linkLength * cos(angle) - padReach, half the opening from the middle
    let Angle linkAngle = acos((inputs.opening / 2 - outerX + inputs.padReach) / inputs.linkLength);
    let Angle openAngle = 49.44 deg;                       // the angle the outer link is drawn at
    let Angle turn = linkAngle - openAngle;
    let Length tipX = outerX + inputs.linkLength * cos(linkAngle);
    let Length tipZ = outerZ + inputs.linkLength * sin(linkAngle);

    module Geometry.Points.PointXYZ origin;
    module Geometry.Points.PointXYZ alongZ; alongZ.z = 100 mm;
    module Geometry.Points.PointXYZ alongY; alongY.y = 0 mm - 100 mm;
    module Geometry.Curves.TwoPointLine zAxis; zAxis.startPoint = origin.point; zAxis.endPoint = alongZ.point;
    module Geometry.Curves.TwoPointLine turnAxis; turnAxis.startPoint = origin.point; turnAxis.endPoint = alongY.point;
    module Geometry.Planes.StandardPlane front; front.orientation = "XZ";

    // ---- body: a turned drum with a flat slab standing on it that carries the pivots
    module Geometry.Sketches.Sketch drumSection; drumSection.plane = front.plane;
    drumSection.sizes = [foot = 35.5 mm, footHeight = 3 mm, bodySize = inputs.bodyRadius, height = 36 mm, rim = 6 mm];
    drumSection.entities = [
      "point a 0mm 0mm fixed", "point b 35.5mm 0mm", "point c 35.5mm 3mm", "point d 37.5mm 3mm", "point e 37.5mm 36mm", "point f 0mm 36mm",
      "line under a b", "line footSide b c", "line step c d", "line side d e", "line cap e f", "line middle f a",
      "horizontal under", "vertical footSide", "horizontal step", "vertical side", "horizontal cap", "vertical middle",
      "dim dx a b foot", "dim dy b c footHeight", "dim dx a d bodySize", "dim dy a f height", "fillet rimRound side cap rim"
    ];
    module Geometry.Solids.RevolveProfile drum; drum.profile = drumSection.profile; drum.axis = zAxis.line;
    module Geometry.Sketches.Sketch slabOutline; slabOutline.plane = front.plane;
    slabOutline.sizes = [ear = 11.8 mm, shoulder = 9 mm, neck = 10 mm];
    slabOutline.entities = [
      "point r 30.6mm 54.9mm fixed", "point l -30.6mm 54.9mm fixed",
      "point a 40.146mm 61.836mm", "point b 39.6mm 47.265mm", "point c 35.5mm 41.5mm", "point d 35.5mm 20mm", "point e -35.5mm 20mm", "point f -35.5mm 41.5mm", "point g -39.6mm 47.265mm", "point h -40.146mm 61.836mm",
      "point k -19.7mm 90mm", "point m 19.7mm 90mm",
      "arc earRight r b a", "line neckRight b c", "line sideRight c d", "line under d e", "line sideLeft e f", "line neckLeft f g", "arc earLeft l h g", "line slopeLeft h k", "line cap k m", "line slopeRight m a",
      "dim radius earRight ear", "dim radius earLeft ear", "fillet n1 neckRight sideRight neck", "fillet n2 sideLeft neckLeft neck", "fillet s1 slopeLeft cap shoulder", "fillet s2 cap slopeRight shoulder"
    ];
    module Geometry.Solids.ExtrudeClosedProfile slabBlock; slabBlock.profile = slabOutline.profile; slabBlock.plane = front.plane; slabBlock.distance = 22 mm; slabBlock.startOffset = 0 mm - 11 mm;
    module Geometry.Operations.FilletEdges slab; slab.solid = slabBlock.solid; slab.radius = 4 mm; slab.at = [Pick(0 mm, 11 mm, 90 mm), Pick(0 mm, 0 mm - 11 mm, 90 mm)];
    module Geometry.Boolean.BooleanUnion bodyBlock; bodyBlock.target = drum.solid; bodyBlock.tool = slab.solid;
    // at each side: a slot the outer link swings in, and a pin for the inner link
    let List<Solid> slots = [];
    let List<Solid> pins = [];
    for each side in [1, 0 - 1] {
      module Geometry.Points.PointXYZ slotCorner; slotCorner.x = side * 22.4 mm; slotCorner.y = 0 mm - 5 mm; slotCorner.z = 46.5 mm;
      module Geometry.Solids.Box slot; slot.corner = slotCorner.point; slot.sizeX = side * 30 mm; slot.sizeY = 10 mm; slot.sizeZ = 50 mm;
      append slot.solid to slots;
      module Geometry.Points.PointXYZ pinStart; pinStart.x = side * innerX; pinStart.y = 0 mm - 17.4 mm; pinStart.z = innerZ;
      module Geometry.Solids.CylinderAt pin; pin.base = pinStart.point; pin.direction = "Y"; pin.radius = 2.5 mm; pin.height = 34.8 mm;
      append pin.solid to pins;
    }
    // four holes for the M5 screws that hold the gripper, heads sunk into the drum's rim
    for each place in [Pick(27.2 mm, 16.1 mm, 0 mm), Pick(0 mm - 27.2 mm, 16.1 mm, 0 mm), Pick(0 mm - 27.2 mm, 0 mm - 16.1 mm, 0 mm), Pick(27.2 mm, 0 mm - 16.1 mm, 0 mm)] {
      module Geometry.Solids.CylinderAt screwHole; screwHole.base = place; screwHole.radius = 2.7 mm; screwHole.height = 45 mm;
      append screwHole.solid to slots;
    }
    module Geometry.Boolean.BooleanDifference bodyCut; bodyCut.target = bodyBlock.solid; bodyCut.tool = slots[0]; bodyCut.tools = slots;
    module Geometry.Boolean.BooleanUnion body; body.target = bodyCut.solid; body.tool = pins[0]; body.tools = pins;

    // ---- knuckle: the driven end of the outer link, drawn open about its pivot at the origin
    module Geometry.Sketches.Sketch knuckleOutline; knuckleOutline.plane = front.plane;
    knuckleOutline.sizes = [hub = 7.6 mm, far = inputs.linkRound, bolt = 5 mm, joint = 7 mm];
    knuckleOutline.entities = [
      "point O1 0mm 0mm fixed", "point c 31.53mm -3.76mm fixed", "point p1 5.6mm 5.138mm", "point p2 5.6mm -5.138mm", "point e1 28mm -8.612mm", "point e2 30.3mm 2.113mm",
      "point n 26.6mm 2.6mm", "point h 26.9mm 10.9mm", "point w 15mm 3.75mm",
      "arc hubArc O1 p1 p2", "line lower p2 e1", "arc farArc c e1 e2", "line back e2 n", "line hornBack n h", "line hornFront h w", "line upper w p1",
      "dim radius hubArc hub", "dim radius farArc far", "fillet notch back hornBack 3.2mm", "fillet hornTip hornBack hornFront 1.4mm", "fillet blend hornFront upper 10mm",
      "circle pinHole c 3.5mm", "point bo 23.03mm 1.51mm fixed", "circle boltHole bo 2.5mm", "dim diameter pinHole joint", "dim diameter boltHole bolt"
    ];
    module Geometry.Solids.ExtrudeClosedProfile knuckle; knuckle.profile = knuckleOutline.profile; knuckle.plane = front.plane; knuckle.distance = 9.4 mm; knuckle.startOffset = 0 mm - 4.7 mm;

    // ---- finger: the outer half of the outer link, bolted to the knuckle; drawn open about the knuckle's far hole
    module Geometry.Sketches.Sketch fingerOutline; fingerOutline.plane = front.plane;
    fingerOutline.sizes = [far = inputs.linkRound];
    fingerOutline.entities = [
      "point ca -8.5mm 5.27mm fixed", "point cb 2.48mm -0.29mm fixed", "point cc 8.1mm 46.9mm fixed", "point cd 5.63mm 47.19mm fixed",
      "point a1 -11.746mm 10.316mm", "point a2 -11.21mm -0.083mm", "point b1 -0.232mm -5.642mm", "point b2 8.438mm -0.999mm", "point c1 14.058mm 46.191mm", "point c2 8.798mm 52.859mm", "point d1 6.328mm 53.149mm", "point d2 -0.328mm 46.482mm",
      "point k1 -1.45mm 17mm", "point k2 0.85mm 36.8mm",
      "arc heel ca a1 a2", "line under a2 b1", "arc toe cb b1 b2", "line back b2 c1", "arc topBack cc c1 c2", "line cap c2 d1", "arc topFront cd d1 d2", "line neck d2 k2", "line front k2 k1", "line chin k1 a1",
      "dim radius heel far", "dim radius toe far", "dim radius topBack far", "dim radius topFront far", "fillet chinRound front chin 6.6mm", "fillet neckRound neck front 20mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile fingerBlock; fingerBlock.profile = fingerOutline.profile; fingerBlock.plane = front.plane; fingerBlock.distance = 28 mm; fingerBlock.startOffset = 0 mm - 14 mm;
    // hollow from the front: narrow below for the knuckle, wide above for the fingertip
    module Geometry.Sketches.Sketch lowPocket; lowPocket.plane = front.plane;
    lowPocket.entities = ["point a -30mm -12mm", "point b 5.8mm -12mm", "point c 8.2mm 12.6mm", "point d -1.5mm 14.2mm", "point e -30mm 17mm", "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e a"];
    module Geometry.Solids.ExtrudeClosedProfile lowCut; lowCut.profile = lowPocket.profile; lowCut.plane = front.plane; lowCut.distance = 10 mm; lowCut.startOffset = 0 mm - 5 mm;
    module Geometry.Sketches.Sketch highPocket; highPocket.plane = front.plane;
    highPocket.entities = ["point a -30mm 29.5mm", "point b 9.6mm 29.5mm", "point c 13.3mm 60mm", "point d -30mm 60mm", "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Solids.ExtrudeClosedProfile highCut; highCut.profile = highPocket.profile; highCut.plane = front.plane; highCut.distance = 20 mm; highCut.startOffset = 0 mm - 10 mm;
    module Geometry.Points.PointXYZ tipPinStart; tipPinStart.x = 5.63 mm; tipPinStart.y = 0 mm - 20 mm; tipPinStart.z = 47.19 mm;
    module Geometry.Solids.CylinderAt tipPinHole; tipPinHole.base = tipPinStart.point; tipPinHole.direction = "Y"; tipPinHole.radius = 2.6 mm; tipPinHole.height = 40 mm;
    module Geometry.Boolean.BooleanDifference finger; finger.target = fingerBlock.solid; finger.tool = lowCut.solid; finger.tools = [highCut.solid, tipPinHole.solid];

    // ---- inner link: a round-ended bar drawn along x from its pivot, forked wide at the body and narrow at the fingertip
    module Geometry.Sketches.Sketch barOutline; barOutline.plane = front.plane;
    barOutline.sizes = [far = inputs.linkRound, reach = inputs.linkLength];
    barOutline.entities = [
      "point O1 0mm 0mm fixed", "point e 57.16mm 0mm", "point a 0mm 6mm", "point b 0mm -6mm", "point c 57.16mm -6mm", "point d 57.16mm 6mm",
      "arc near O1 a b", "line under b c", "arc farArc e c d", "line over d a", "online e H", "horizontal under", "horizontal over", "tangent near under", "dim dx O1 e reach", "dim radius near far", "dim radius farArc far",
      "circle hole1 O1 2.6mm", "circle hole2 e 2.6mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile barBlock; barBlock.profile = barOutline.profile; barBlock.plane = front.plane; barBlock.distance = 35 mm; barBlock.startOffset = 0 mm - 17.5 mm;
    // what is cut away: x from, y from, z from, and the sizes
    let List<Length> cutX = [0 mm - 10 mm, 37 mm, 47.6 mm, 35 mm, 35 mm];
    let List<Length> cutY = [0 mm - 12 mm, 0 mm - 9.2 mm, 0 mm - 9.2 mm, 13.6 mm, 0 mm - 20 mm];
    let List<Length> cutZ = [0 mm - 10 mm, 0 mm - 10 mm, 0 mm - 10 mm, 0 mm - 10 mm, 0 mm - 10 mm];
    let List<Length> longX = [40 mm, 11 mm, 30 mm, 40 mm, 40 mm];
    let List<Length> longY = [24 mm, 18.4 mm, 18.4 mm, 6.4 mm, 6.4 mm];
    let List<Length> longZ = [20 mm, 14 mm, 20 mm, 20 mm, 20 mm];
    let List<Solid> barCuts = [];
    for each i in range(5) {
      module Geometry.Points.PointXYZ cutCorner; cutCorner.x = cutX[i]; cutCorner.y = cutY[i]; cutCorner.z = cutZ[i];
      module Geometry.Solids.Box barCut; barCut.corner = cutCorner.point; barCut.sizeX = longX[i]; barCut.sizeY = longY[i]; barCut.sizeZ = longZ[i];
      append barCut.solid to barCuts;
    }
    module Geometry.Boolean.BooleanDifference bar; bar.target = barBlock.solid; bar.tool = barCuts[0]; bar.tools = barCuts;

    // ---- fingertip, drawn about its outer pivot: the carrier with both pivots, and the pad with its gripping face at x = -padReach
    module Geometry.Sketches.Sketch carrierOutline; carrierOutline.plane = front.plane;
    carrierOutline.sizes = [far = inputs.linkRound];
    carrierOutline.entities = [
      "point O1 0mm 0mm fixed", "point c2 -17.9mm 6.52mm fixed", "point b0 2.053mm 5.638mm", "point b1 -2.053mm -5.638mm", "point b2 -19.953mm 0.882mm", "point b3 -23.9mm 6.52mm",
      "point c3 -23.9mm 34mm", "point c4 -18.9mm 34mm", "point c5 -18.9mm 28.6mm", "point c6 -6.1mm 21.4mm", "point c7 -6.1mm 8.607mm",
      "arc outerEnd O1 b1 b0", "line under b2 b1", "arc innerEnd c2 b3 b2", "line front b3 c3", "line cap c3 c4", "line back c4 c5", "line slope c5 c6", "line heel c6 c7", "line shin c7 b0",
      "dim radius outerEnd far", "dim radius innerEnd far", "fillet f1 back slope 5.6mm", "fillet f2 slope heel 5mm", "fillet f3 heel shin 6.3mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile carrier; carrier.profile = carrierOutline.profile; carrier.plane = front.plane; carrier.distance = 17.8 mm; carrier.startOffset = 0 mm - 8.9 mm;
    module Geometry.Points.PointXYZ padCorner; padCorner.x = 0 mm - inputs.padReach; padCorner.y = 0 mm - 11 mm; padCorner.z = 13 mm;
    module Geometry.Solids.Box padBlock; padBlock.corner = padCorner.point; padBlock.sizeX = 6.4 mm; padBlock.sizeY = 22 mm; padBlock.sizeZ = 38 mm;
    module Geometry.Operations.FilletEdges pad; pad.solid = padBlock.solid; pad.radius = 3.5 mm; pad.at = [Pick(0 mm - inputs.padReach + 3 mm, 11 mm, 51 mm), Pick(0 mm - inputs.padReach + 3 mm, 0 mm - 11 mm, 51 mm)];
    let List<Solid> tipPins = [];
    for each i in range(2) {
      module Geometry.Points.PointXYZ jointStart; jointStart.x = 0 mm - i * 17.9 mm; jointStart.y = 0 mm - 13.5 mm; jointStart.z = i * 6.52 mm;
      module Geometry.Solids.CylinderAt jointPin; jointPin.base = jointStart.point; jointPin.direction = "Y"; jointPin.radius = 2.5 mm; jointPin.height = 27 mm;
      append jointPin.solid to tipPins;
    }
    module Geometry.Boolean.BooleanUnion tip; tip.target = carrier.solid; tip.tool = pad.solid; tip.tools = tipPins;

    // ---- the links turned to the opening and set on their pivots, then all four moving parts again half round for the other side
    module Geometry.Operations.RotateSolid knuckleTurned; knuckleTurned.solid = knuckle.solid; knuckleTurned.axis = turnAxis.line; knuckleTurned.angle = turn;
    module Geometry.Operations.TranslateSolid knuckleAt; knuckleAt.solid = knuckleTurned.solid; knuckleAt.dx = outerX; knuckleAt.dz = outerZ;
    module Geometry.Operations.TranslateSolid fingerDrawn; fingerDrawn.solid = finger.solid; fingerDrawn.dx = 31.53 mm; fingerDrawn.dz = 0 mm - 3.76 mm;
    module Geometry.Operations.RotateSolid fingerTurned; fingerTurned.solid = fingerDrawn.solid; fingerTurned.axis = turnAxis.line; fingerTurned.angle = turn;
    module Geometry.Operations.TranslateSolid fingerAt; fingerAt.solid = fingerTurned.solid; fingerAt.dx = outerX; fingerAt.dz = outerZ;
    module Geometry.Operations.RotateSolid barTurned; barTurned.solid = bar.solid; barTurned.axis = turnAxis.line; barTurned.angle = linkAngle;
    module Geometry.Operations.TranslateSolid barAt; barAt.solid = barTurned.solid; barAt.dx = innerX; barAt.dz = innerZ;
    module Geometry.Operations.TranslateSolid tipAt; tipAt.solid = tip.solid; tipAt.dx = tipX; tipAt.dz = tipZ;

    module Geometry.Operations.AssignMaterial bodyPaint; bodyPaint.solid = body.solid; bodyPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty housing; housing.solid = bodyPaint.solid; housing.name = "Mass"; housing.value = "0.6674 kg";
    let List<Solid> parts = [housing.solid];
    let List<Solid> links = [knuckleAt.solid, fingerAt.solid, barAt.solid, tipAt.solid];
    let List<String> colours = [inputs.linkColour, inputs.bodyColour, inputs.bodyColour, inputs.tipColour];
    let List<String> masses = ["0.0138 kg", "0.0426 kg", "0.0297 kg", "0.0427 kg"];
    for each side in [1, 0 - 1] {
      for each i in range(4) {
        module Geometry.Operations.PlaceByMatrix linkSide; linkSide.solid = links[i]; linkSide.m11 = side; linkSide.m22 = side;
        module Geometry.Operations.AssignMaterial linkPaint; linkPaint.solid = linkSide.solid; linkPaint.material = colours[i];
        module Geometry.Operations.SetProperty link; link.solid = linkPaint.solid; link.name = "Mass"; link.value = masses[i];
        append link.solid to parts;
      }
    }
    module Geometry.Points.PointXYZ toolPoint; toolPoint.z = tipZ + 51 mm;
  }
}

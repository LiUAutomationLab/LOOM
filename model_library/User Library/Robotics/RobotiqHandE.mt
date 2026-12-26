MT RobotiqHandE {
  descriptor { version "0.1"; usage Instance; }
  about { summary "Robotiq Hand-E adaptive gripper with its ISO 9409-1-50-4-M6 coupling: two parallel fingers, opening 0 to 50 mm, 1.07 kg. The coupling's mounting face is at the origin, z points out of the gripper and the fingers open along x; toolPoint is the middle between the fingertips. Mount it on any robot flange by placing `parts` on the flange face. Published by Robotiq (Hand-E data sheet and manual): opening 0-50 mm, 20-185 N, 20-150 mm/s, payload 7 kg form-fit, diameter 75 mm, 1070 g with coupling. The other dimensions were measured from the meshes of macmacal/robotiq_hande_description (commit 5ae8b97, Apache-2.0); no mesh, STEP file or logo is used here. How the mass is shared between the parts follows that package, with the body rounded up to reach 1070 g. Left out: logos and lettering, the cable connector and the inside mechanism."; }
  outputs {
    output List<Solid> parts source steps.parts;
    output Point toolPoint source steps.toolPoint.point;
  }
  parameters {
    parameter Length opening domain [0 mm,50 mm] default 50 mm;       // gap between the fingertips
    parameter Length bodyRadius domain [30 mm,45 mm] default 37.5 mm;
    parameter Length waistRadius domain [20 mm,30 mm] default 25.5 mm;
    parameter Length shoulderRound domain [5 mm,30 mm] default 18 mm;  // the round where the body turns in to the waist
    parameter Length waistRound domain [5 mm,30 mm] default 18 mm;     // the round where it runs into the waist
    parameter Length flatHalfWidth domain [25 mm,37 mm] default 31 mm; // the two flats stand this far from the middle
    parameter String bodyColour default "Aluminium 6061 #474747";
    parameter String fingerColour default "Aluminium 6061 #b8bcc0";
  }
  steps {
    // ---- heights: the coupling lifts the body off the flange, the fingers stand on the body
    let Length couplingHeight = 11 mm;
    let Length bodyHeight = 99 mm;
    let Length fingerHeight = 46.5 mm;
    let Length half = inputs.opening / 2;

    module Geometry.Points.PointXYZ origin;
    module Geometry.Points.PointXYZ alongZ; alongZ.z = 100 mm;
    module Geometry.Curves.TwoPointLine zAxis; zAxis.startPoint = origin.point; zAxis.endPoint = alongZ.point;
    module Geometry.Planes.StandardPlane front; front.orientation = "XZ";
    module Geometry.Planes.StandardPlane top; top.orientation = "XY";

    // ---- coupling: a ring that reaches 3 mm over the robot's flange below and 3 mm around the body's foot above
    module Geometry.Sketches.Sketch couplingSection; couplingSection.plane = front.plane;
    couplingSection.sizes = [bodySize = inputs.bodyRadius, flangeRing = 31.6 mm, foot = 35.6 mm, height = couplingHeight, lip = 3 mm];
    couplingSection.entities = [
      "point a 0mm 0mm fixed", "point b 31.6mm 0mm", "point c 31.6mm -3mm", "point d 37.5mm -3mm", "point e 37.5mm 14mm", "point f 35.6mm 14mm", "point g 35.6mm 11mm", "point h 0mm 11mm",
      "line under a b", "line skirt b c", "line rim c d", "line side d e", "line lipTop e f", "line lipSide f g", "line seat g h", "line middle h a",
      "horizontal under", "vertical skirt", "horizontal rim", "vertical side", "horizontal lipTop", "vertical lipSide", "horizontal seat", "vertical middle",
      "dim dx a b flangeRing", "dim dy c b lip", "dim dx a d bodySize", "dim dx a f foot", "dim dy a h height", "dim dy g f lip"
    ];
    module Geometry.Solids.RevolveProfile couplingTurned; couplingTurned.profile = couplingSection.profile; couplingTurned.axis = zAxis.line;
    // ISO 9409-1-50-4-M6: four M6 screws on a 50 mm circle, heads sunk 8.5 mm, and a 6 mm dowel hole on the same circle
    let Length screwAt = 25 mm * cos(45 deg);
    module Geometry.Operations.HoleAtPoints screwHeads; screwHeads.solid = couplingTurned.solid; screwHeads.diameter = 11.4 mm; screwHeads.depth = 8.5 mm;
    screwHeads.at = [Pick(screwAt, screwAt, 11 mm), Pick(0 mm - screwAt, screwAt, 11 mm), Pick(0 mm - screwAt, 0 mm - screwAt, 11 mm), Pick(screwAt, 0 mm - screwAt, 11 mm)];
    module Geometry.Operations.HoleAtPoints screwHoles; screwHoles.solid = screwHeads.solid; screwHoles.diameter = 6.4 mm;
    screwHoles.at = [Pick(screwAt, screwAt, 2.5 mm), Pick(0 mm - screwAt, screwAt, 2.5 mm), Pick(0 mm - screwAt, 0 mm - screwAt, 2.5 mm), Pick(screwAt, 0 mm - screwAt, 2.5 mm)];
    module Geometry.Operations.HoleAtPoints dowelHole; dowelHole.solid = screwHoles.solid; dowelHole.at = [Pick(0 mm, 25 mm, couplingHeight)]; dowelHole.diameter = 6 mm;

    // ---- body, drawn from its foot at z = 0. The waist is turned: shoulder arc, straight run, waist arc, and the same back out, all tangent
    module Geometry.Sketches.Sketch waistSection; waistSection.plane = front.plane;
    waistSection.sizes = [
      bodySize = inputs.bodyRadius, waist = inputs.waistRadius, shoulder = inputs.shoulderRound, neck = inputs.waistRound, foot = 35.5 mm, footHeight = 3 mm, height = bodyHeight,
      shoulderLow = 17.7 mm, waistLow = 45.3 mm, waistHigh = 52.7 mm, shoulderHigh = 80.3 mm
    ];
    waistSection.entities = [
      "point a 0mm 0mm fixed", "point b 35.5mm 0mm", "point c 35.5mm 3mm", "point d 37.5mm 3mm",
      "point e 37.5mm 17.7mm", "point f 33.563mm 28.937mm", "point g 29.437mm 34.063mm", "point h 25.5mm 45.3mm",
      "point k 25.5mm 52.7mm", "point l 29.437mm 63.937mm", "point m 33.563mm 69.063mm", "point n 37.5mm 80.3mm", "point p 37.5mm 99mm", "point q 0mm 99mm",
      "point lowIn 19.5mm 17.7mm", "point lowOut 43.5mm 45.3mm", "point highOut 43.5mm 52.7mm", "point highIn 19.5mm 80.3mm",
      "line under a b", "line footSide b c", "line step c d", "line sideLow d e", "arc shoulderLowArc lowIn e f", "line slopeLow f g", "arc waistLowArc lowOut g h cw",
      "line waistLine h k", "arc waistHighArc highOut k l cw", "line slopeHigh l m", "arc shoulderHighArc highIn m n", "line sideHigh n p", "line cap p q", "line middle q a",
      "horizontal under", "vertical footSide", "horizontal step", "vertical sideLow", "vertical waistLine", "vertical sideHigh", "horizontal cap", "vertical middle",
      "tangent sideLow shoulderLowArc", "tangent shoulderLowArc slopeLow", "tangent slopeLow waistLowArc", "tangent waistLowArc waistLine",
      "tangent waistLine waistHighArc", "tangent waistHighArc slopeHigh", "tangent slopeHigh shoulderHighArc", "tangent shoulderHighArc sideHigh",
      "dim dx a b foot", "dim dy b c footHeight", "dim dx a d bodySize", "dim dx a h waist", "dim dx a p bodySize", "dim dy a q height",
      "dim radius shoulderLowArc shoulder", "dim radius waistLowArc neck", "dim radius waistHighArc neck", "dim radius shoulderHighArc shoulder",
      "dim dy a e shoulderLow", "dim dy a h waistLow", "dim dy a k waistHigh", "dim dy a n shoulderHigh"
    ];
    module Geometry.Solids.RevolveProfile turned; turned.profile = waistSection.profile; turned.axis = zAxis.line;
    module Geometry.Planes.OffsetPlane atWaist; atWaist.plane = top.plane; atWaist.distance = 49 mm;
    module Geometry.Operations.TrimByPlane lower; lower.solid = turned.solid; lower.plane = atWaist.plane; lower.keep = "below";
    // four pockets that let a key reach the coupling's screws
    let List<Solid> pockets = [];
    for each corner in [Pick(38.9 mm, 23 mm, 19 mm), Pick(0 mm - 38.9 mm, 23 mm, 19 mm), Pick(0 mm - 38.9 mm, 0 mm - 23 mm, 19 mm), Pick(38.9 mm, 0 mm - 23 mm, 19 mm)] {
      module Geometry.Solids.CylinderAt pocket; pocket.base = corner; pocket.radius = 19 mm; pocket.height = 28 mm;
      append pocket.solid to pockets;
    }
    module Geometry.Boolean.BooleanDifference lowerBody; lowerBody.target = lower.solid; lowerBody.tool = pockets[0]; lowerBody.tools = pockets;

    // the upper body seen from above: the round with two flats, blended into each other
    module Geometry.Sketches.Sketch headPlan; headPlan.plane = atWaist.plane;
    headPlan.sizes = [bodySize = inputs.bodyRadius, flat = inputs.flatHalfWidth, blend = 18 mm];
    headPlan.entities = [
      "point c 0mm 0mm fixed", "point r1 21.101mm -31mm", "point r2 21.101mm 31mm", "point l1 -21.101mm 31mm", "point l2 -21.101mm -31mm",
      "arc right c r1 r2", "line flatBack r2 l1", "arc left c l1 l2", "line flatFront l2 r1",
      "horizontal flatBack", "horizontal flatFront", "dim radius right bodySize", "dim radius left bodySize", "dim dy c r2 flat", "dim dy l2 c flat",
      "fillet blend1 right flatBack blend", "fillet blend2 flatBack left blend", "fillet blend3 left flatFront blend", "fillet blend4 flatFront right blend"
    ];
    module Geometry.Solids.ExtrudeClosedProfile head; head.profile = headPlan.profile; head.plane = atWaist.plane; head.distance = bodyHeight - 49 mm;
    module Geometry.Operations.FilletEdges headRound; headRound.solid = head.solid; headRound.radius = 6.3 mm; headRound.at = [Pick(0 mm, inputs.flatHalfWidth, bodyHeight)];
    module Geometry.Boolean.BooleanIntersection upper; upper.target = headRound.solid; upper.tool = turned.solid;
    module Geometry.Boolean.BooleanUnion joined; joined.target = lowerBody.solid; joined.tool = upper.solid;
    module Geometry.Operations.HoleAtPoints capScrews; capScrews.solid = joined.solid; capScrews.diameter = 7 mm; capScrews.depth = 2 mm;
    capScrews.at = [Pick(15 mm, 26 mm, bodyHeight), Pick(0 mm - 15 mm, 26 mm, bodyHeight), Pick(15 mm, 0 mm - 26 mm, bodyHeight), Pick(0 mm - 15 mm, 0 mm - 26 mm, bodyHeight), Pick(30 mm, 0 mm, bodyHeight), Pick(0 mm - 30 mm, 0 mm, bodyHeight)];
    // two T-slots along x, one for each finger's carriage: neck, wide channel, groove (y from, z from, width, height)
    let List<Length> slotY = [11 mm, 7 mm, 11 mm];
    let List<Length> slotZ = [94 mm, 87 mm, 84 mm];
    let List<Length> slotWidth = [6.4 mm, 14 mm, 6.4 mm];
    let List<Length> slotHeight = [6 mm, 8 mm, 4 mm];
    let List<Solid> slots = [];
    for each i in range(3) {
      module Geometry.Points.PointXYZ backCorner; backCorner.x = 0 mm - 40 mm; backCorner.y = slotY[i]; backCorner.z = slotZ[i];
      module Geometry.Solids.Box backSlot; backSlot.corner = backCorner.point; backSlot.sizeX = 80 mm; backSlot.sizeY = slotWidth[i]; backSlot.sizeZ = slotHeight[i];
      module Geometry.Points.PointXYZ frontCorner; frontCorner.x = 0 mm - 40 mm; frontCorner.y = 0 mm - slotY[i]; frontCorner.z = slotZ[i];
      module Geometry.Solids.Box frontSlot; frontSlot.corner = frontCorner.point; frontSlot.sizeX = 80 mm; frontSlot.sizeY = 0 mm - slotWidth[i]; frontSlot.sizeZ = slotHeight[i];
      append backSlot.solid to slots;
      append frontSlot.solid to slots;
    }
    module Geometry.Boolean.BooleanDifference body; body.target = capScrews.solid; body.tool = slots[0]; body.tools = slots;

    // ---- one finger, drawn closed: its gripping face at x = 0, z = 0 on top of the body. The other finger is the same part turned half round
    // side view: foot, upright, crank in to the gripping pad
    module Geometry.Sketches.Sketch upright; upright.plane = front.plane;
    upright.sizes = [thick = 6 mm, reach = 10.8 mm, height = fingerHeight, bend = 5 mm, root = 4 mm];
    upright.entities = [
      "point O1 0mm 0mm fixed", "point j -3.8mm 0mm", "point a -3.8mm 7.9mm", "point b 4.8mm 7.9mm", "point c 4.8mm 17mm", "point d 0mm 25.314mm", "point e 0mm 46.5mm", "point f 6mm 46.5mm", "point g 6mm 26.914mm", "point h 10.8mm 18.6mm", "point k 10.8mm 0mm",
      "line floor a b", "line back b c", "line crankIn c d", "line pad d e", "line tip e f", "line padBack f g", "line crankOut g h", "line outside h k", "line under k j", "line heel j a",
      "horizontal floor", "vertical back", "vertical pad", "horizontal tip", "vertical padBack", "vertical outside", "horizontal under", "online O1 under", "vertical heel", "parallel crankIn crankOut",
      "dim dx j O1 3.8mm", "dim dy O1 a 7.9mm", "dim dx O1 k reach", "dim dx c h thick", "dim dx d f thick", "online d V", "dim dy O1 e height", "dim dy O1 c 17mm", "dim dy O1 d 25.3mm", "dim dy O1 g 26.9mm",
      "fillet rootRound floor back root", "fillet bendIn back crankIn bend", "fillet bendOut crankOut outside 8mm", "fillet padIn crankIn pad 2mm", "fillet padOut padBack crankOut 2mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile uprightBlock; uprightBlock.profile = upright.profile; uprightBlock.plane = front.plane; uprightBlock.distance = 21 mm; uprightBlock.startOffset = 0 mm - 10.5 mm;
    module Geometry.Operations.FilletEdges uprightRound; uprightRound.solid = uprightBlock.solid; uprightRound.radius = 2.7 mm;
    uprightRound.at = [Pick(3 mm, 10.5 mm, fingerHeight), Pick(3 mm, 0 mm - 10.5 mm, fingerHeight)];
    // the foot's inner edge runs aslant through the middle, so two closed fingers stand side by side without touching
    module Geometry.Sketches.Sketch slant; slant.plane = top.plane;
    slant.entities = ["point a -4.5mm -10.5mm", "point b 5.1mm 11mm", "point c -12mm 11mm", "point d -12mm -10.5mm", "line edge a b", "line back b c", "line side c d", "line front d a"];
    module Geometry.Solids.ExtrudeClosedProfile slantCut; slantCut.profile = slant.profile; slantCut.plane = top.plane; slantCut.distance = 11.5 mm;
    module Geometry.Boolean.BooleanDifference uprightCut; uprightCut.target = uprightRound.solid; uprightCut.tool = slantCut.solid;
    // the plate that joins the foot to its carriage at the side
    module Geometry.Sketches.Sketch platePlan; platePlan.plane = top.plane;
    platePlan.entities = [
      "point a -6.6mm -18.7mm", "point b 10.8mm -18.7mm", "point c 10.8mm -8mm", "point d -3.4mm -8mm", "point e -4.6mm -10.7mm", "point f -6.6mm -14.7mm",
      "line front a b", "line outside b c", "line back c d", "line slantA d e", "line slantB e f", "line side f a", "fillet near a 3mm", "fillet far b 6mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate; plate.profile = platePlan.profile; plate.plane = top.plane; plate.distance = 4.8 mm;
    // the carriage in the T-slot: a wide bar with round ends and a narrow web above and below it
    module Geometry.Sketches.Sketch barPlan; barPlan.plane = top.plane; barPlan.sizes = [end = 34.2 mm];
    barPlan.entities = [
      "point c1 0mm 0mm fixed", "point c2 -22mm 0mm fixed", "point a -26.997mm -21mm", "point b -33.476mm -7mm", "point c 11.476mm -7mm", "point d 4.997mm -21mm",
      "arc inner c1 b a", "line front a d", "arc outer c2 d c", "line back c b", "dim radius inner end", "dim radius outer end", "horizontal front", "horizontal back", "dim dy a c1 20.8mm", "dim dy c c1 7.2mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile bar; bar.profile = barPlan.profile; bar.plane = top.plane; bar.startOffset = 0 mm - 11.8 mm; bar.distance = 7.6 mm;
    module Geometry.Points.PointXYZ webCorner; webCorner.x = 0 mm - 31.6 mm; webCorner.y = 0 mm - 17.2 mm; webCorner.z = 0 mm - 14.8 mm;
    module Geometry.Solids.Box web; web.corner = webCorner.point; web.sizeX = 42 mm; web.sizeY = 6 mm; web.sizeZ = 16 mm;
    module Geometry.Boolean.BooleanUnion finger; finger.target = uprightCut.solid; finger.tool = plate.solid; finger.tools = [bar.solid, web.solid];
    module Geometry.Operations.PlaceByMatrix fingerTurned; fingerTurned.solid = finger.solid; fingerTurned.m11 = -1; fingerTurned.m22 = -1;

    // ---- the four parts in place, each painted and given its mass (1070 g in all, coupling included)
    let Length fingerBase = couplingHeight + bodyHeight;
    module Geometry.Operations.AssignMaterial couplingPaint; couplingPaint.solid = dowelHole.solid; couplingPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty coupling; coupling.solid = couplingPaint.solid; coupling.name = "Mass"; coupling.value = "0.119 kg";
    module Geometry.Operations.TranslateSolid bodyAt; bodyAt.solid = body.solid; bodyAt.dz = couplingHeight;
    module Geometry.Operations.AssignMaterial bodyPaint; bodyPaint.solid = bodyAt.solid; bodyPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty housing; housing.solid = bodyPaint.solid; housing.name = "Mass"; housing.value = "0.875 kg";
    let List<Solid> parts = [coupling.solid, housing.solid];
    // each finger moves half the opening, one towards +x and one towards -x
    let List<Solid> fingers = [finger.solid, fingerTurned.solid];
    let List<Length> travel = [half, 0 mm - half];
    for each i in range(2) {
      module Geometry.Operations.AssignMaterial fingerPaint; fingerPaint.solid = fingers[i]; fingerPaint.material = inputs.fingerColour;
      module Geometry.Operations.SetProperty fingerMass; fingerMass.solid = fingerPaint.solid; fingerMass.name = "Mass"; fingerMass.value = "0.038 kg";
      module Geometry.Operations.TranslateSolid fingerAt; fingerAt.solid = fingerMass.solid; fingerAt.dx = travel[i]; fingerAt.dz = fingerBase;
      append fingerAt.solid to parts;
    }
    module Geometry.Points.PointXYZ toolPoint; toolPoint.z = fingerBase + fingerHeight;
  }
}

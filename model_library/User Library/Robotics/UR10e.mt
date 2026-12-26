MT UR10e {
  descriptor { version "0.2"; usage Instance; }
  about { summary "UR10e six-axis collaborative robot arm (the UR12e arm is the same): 1300 mm reach, 12.5 kg payload. The link lengths are Universal Robots' DH table (d1, a2, a3, d4, d5, d6). The six blue-capped joint modules are one design in three sizes: a motor cylinder, a boss to the next part and a cap whose seam and top are tilted. Joints turn with q1..q6 (UR sign convention); q = 0 is the arm stretched out along -X. The base stands on the floor at the origin, z up, and toolPoint is the centre of the flange face. Shapes were measured from the UR10e meshes of Universal_Robots_ROS2_Description (Universal Robots A/S, commit d2d53bb, BSD-3-Clause); no mesh is used here. Left out: the logos, the cap screws and the cable. Link masses are the published ones, 33.5 kg in all; the base takes 4.396 kg to reach that, since the 4.0 kg in the ROS file is marked there as uncertain."; }
  outputs {
    output List<Solid> base source steps.base;
    output List<Solid> arm source steps.joint_1.posed;
    output Point toolPoint source steps.toolPoint.point;
  }
  parameters {
    // Link lengths: Universal Robots, DH parameters for calculations of kinematics and dynamics
    parameter Length d1 domain [0 m, 2 m] default 0.1807 m;
    parameter Length a2 domain [-2 m, 2 m] default -0.6127 m;
    parameter Length a3 domain [-2 m, 2 m] default -0.57155 m;
    parameter Length d4 domain [0 m, 2 m] default 0.17415 m;
    parameter Length d5 domain [0 m, 2 m] default 0.11985 m;
    parameter Length d6 domain [0 m, 2 m] default 0.11655 m;
    // How far the two tubes stand to the side of the shoulder axis: they pass each other at the elbow
    parameter Length upperArmOffset domain [0 m, 1 m] default 176.2 mm;
    parameter Length forearmOffset domain [0 m, 1 m] default 39.1 mm;
    // Radii of the three module sizes and the two tubes
    parameter Length shoulderRadius domain [60 mm, 90 mm] default 75 mm;
    parameter Length elbowRadius domain [50 mm, 65 mm] default 57.9 mm;
    parameter Length wristRadius domain [42 mm, 50 mm] default 45 mm;
    parameter Length upperArmRadius domain [30 mm, 56 mm] default 55.2 mm;
    parameter Length forearmRadius domain [25 mm, 43 mm] default 42.65 mm;
    parameter Angle q1 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q2 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q3 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q4 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q5 domain [-360 deg,360 deg] default 0 deg;
    parameter Angle q6 domain [-360 deg,360 deg] default 0 deg;
    parameter String housingColour default "Aluminium 6061 #474747";
    parameter String tubeColour default "Aluminium 6061 #d1d1d1";
    parameter String capColour default "ABS #7dadcc";
    parameter String sealColour default "Rubber #080808";
  }
  steps {
    // Where the elbow and the wrist stand at q = 0
    let Length xElbow = inputs.a2;
    let Length xWrist = inputs.a2 + inputs.a3;

    // ---- axes through the origin, for drawing
    module Geometry.Points.PointXYZ origin;
    module Geometry.Points.PointXYZ alongX; alongX.x = 100 mm;
    module Geometry.Points.PointXYZ alongZ; alongZ.z = 100 mm;
    module Geometry.Curves.TwoPointLine xAxis; xAxis.startPoint = origin.point; xAxis.endPoint = alongX.point;
    module Geometry.Curves.TwoPointLine zAxis; zAxis.startPoint = origin.point; zAxis.endPoint = alongZ.point;
    module Geometry.Planes.StandardPlane front; front.orientation = "XZ";

    // ---- the joint module, drawn at the origin: motor along z, cap on top, the low side of the cap towards +x, boss towards -x.
    // One entry per size: shoulder, elbow, wrist.
    let List<Length> radius = [inputs.shoulderRadius, inputs.elbowRadius, inputs.wristRadius];
    let List<Length> seamHeight = [54.4 mm, 34.3 mm, 28.6 mm];      // where the seam crosses the motor axis
    let List<Real> seamSlope = [0.347, 0.432, 0.403];
    let List<Length> topHeight = [87.8 mm, 65.1 mm, 53.6 mm];       // where the cap's flat top crosses it
    let List<Real> topSlope = [0.088, 0.127, 0.084];
    let List<Length> wallShrink = [2.65 mm, 1.4 mm, 1.2 mm];        // the cap wall leans in: the top is this much smaller ...
    let List<Length> wallShift = [1.65 mm, 0.8 mm, 0.6 mm];         // ... and this much towards the high side
    let List<Length> roundLow = [17 mm, 15 mm, 12 mm];              // the round of the top rim, wide on the low side
    let List<Length> roundHigh = [5 mm, 5 mm, 4.5 mm];
    let List<Length> lip = [1.4 mm, 2.1 mm, 1.8 mm];                // the lip along the seam stands out by this much
    let List<Solid> caps = [];
    let List<Plane> seams = [];
    for each i in range(3) {
      module Geometry.Points.PointXYZ seamPoint; seamPoint.z = seamHeight[i];
      module Geometry.Planes.PlaneThroughPointNormal seam; seam.point = seamPoint.point; seam.nx = seamSlope[i]; seam.nz = 1;
      module Geometry.Points.PointXYZ topPoint; topPoint.x = 0 mm - wallShift[i]; topPoint.z = topHeight[i] + topSlope[i] * wallShift[i];
      module Geometry.Planes.PlaneThroughPointNormal top; top.point = topPoint.point; top.nx = topSlope[i]; top.nz = 1;
      // a round wall cut by a tilted plane is an ellipse, longer along the tilt
      let Length wallRadius = radius[i];
      let Length topRadius = radius[i] - wallShrink[i];
      let Real seamStretch = sqrt(1 + seamSlope[i] * seamSlope[i]);
      let Real topStretch = sqrt(1 + topSlope[i] * topSlope[i]);
      module Geometry.Sketches.Sketch seamRim; seamRim.plane = seam.plane; seamRim.horizontal = [xAxis.line];
      seamRim.sizes = [long = wallRadius * seamStretch, short = wallRadius];
      seamRim.entities = ["ellipse rim O long short"];
      module Geometry.Sketches.Sketch topRim; topRim.plane = top.plane; topRim.horizontal = [xAxis.line];
      topRim.sizes = [long = topRadius * topStretch, short = topRadius];
      topRim.entities = ["ellipse rim O long short"];
      module Geometry.Solids.LoftOptions wall; wall.profiles = [seamRim.profile, topRim.profile]; wall.ruled = true;
      // the round of the top rim runs from wide on the low side to narrow on the high side: made on one half of the cap, then mirrored
      module Geometry.Operations.TrimByPlane halfWall; halfWall.solid = wall.solid; halfWall.plane = front.plane; halfWall.keep = "below";
      module Geometry.Operations.FilletLaw halfDome; halfDome.solid = halfWall.solid;
      halfDome.at = [Pick(0 mm - wallShift[i], radius[i] - wallShrink[i], topHeight[i] + topSlope[i] * wallShift[i])];
      halfDome.radii = [roundLow[i], roundLow[i] - 0.146 * (roundLow[i] - roundHigh[i]), (roundLow[i] + roundHigh[i]) / 2, roundHigh[i] + 0.146 * (roundLow[i] - roundHigh[i]), roundHigh[i]];
      module Geometry.Operations.MirrorSolid otherHalf; otherHalf.solid = halfDome.solid; otherHalf.plane = front.plane;
      // the lip: a slice of a slightly larger cylinder between the seam and a plane 5 mm above it
      module Geometry.Solids.CylinderAt lipBlank; lipBlank.base = origin.point; lipBlank.radius = radius[i] + lip[i]; lipBlank.height = 2 * topHeight[i];
      module Geometry.Operations.TrimByPlane lipAbove; lipAbove.solid = lipBlank.solid; lipAbove.plane = seam.plane; lipAbove.keep = "above";
      module Geometry.Planes.OffsetPlane lipTop; lipTop.plane = seam.plane; lipTop.distance = 5 mm;
      module Geometry.Operations.TrimByPlane lipBand; lipBand.solid = lipAbove.solid; lipBand.plane = lipTop.plane; lipBand.keep = "below";
      module Geometry.Boolean.BooleanUnion cap; cap.target = halfDome.solid; cap.tool = otherHalf.solid; cap.tools = [lipBand.solid];
      append cap.solid to caps;
      append seam.plane to seams;
    }

    // One entry per housing: shoulder, elbow, wrist, wrist with the long boss (wrist 1, which carries the seal of the forearm)
    let List<Integer> size = [0, 1, 2, 2];
    let List<Length> below = [81.5 mm, 63.4 mm, 56.9 mm, 56.9 mm];  // from the boss axis down to the motor's open end
    let List<Length> bossReach = [80.1 mm, 60.6 mm, 53.6 mm, 68.2 mm];
    let List<Length> blend = [6 mm, 5 mm, 4 mm, 4 mm];              // the round where motor and boss cross
    let List<Solid> housings = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ openEnd; openEnd.z = 0 mm - below[i];
      module Geometry.Solids.CylinderAt motor; motor.base = openEnd.point; motor.radius = radius[size[i]]; motor.height = below[i] + 2 * topHeight[size[i]];
      // 0.2 mm smaller than the motor: two cylinders of one size only touch at the sides, and that crossing cannot be rounded
      module Geometry.Solids.CylinderAt boss; boss.base = origin.point; boss.direction = "X"; boss.radius = radius[size[i]] - 0.2 mm; boss.height = 0 mm - bossReach[i];
      module Geometry.Operations.JunctionBlend crossing; crossing.target = motor.solid; crossing.tool = boss.solid; crossing.radius = blend[i];
      // cut at the seam last, so the round has wall to run onto
      module Geometry.Operations.TrimByPlane housing; housing.solid = crossing.solid; housing.plane = seams[size[i]]; housing.keep = "below";
      append housing.solid to housings;
    }

    // ---- the two arm tubes, turned about x from their left end: the upper arm (elbow to shoulder) and the forearm (wrist to elbow)
    let List<Length> tubeLength = [0 mm - inputs.a2 - 167.3 mm, 0 mm - inputs.a3 - 139.15 mm];
    let List<Length> tubeRadius = [inputs.upperArmRadius, inputs.forearmRadius];
    let List<Length> leftRadius = [inputs.elbowRadius, inputs.wristRadius];
    let List<Length> rightRadius = [inputs.shoulderRadius, inputs.elbowRadius];
    let List<Length> flare = [20.2 mm, 16.3 mm];                    // length of the cone up to the right-hand collar
    let List<Solid> tubes = [];
    for each i in range(2) {
      let Length longThis = tubeLength[i];
      let Length tubeThis = tubeRadius[i];
      let Length leftThis = leftRadius[i];
      let Length rightThis = rightRadius[i];
      let Length flareThis = flare[i];
      module Geometry.Sketches.Sketch tubeSection; tubeSection.plane = front.plane;
      tubeSection.sizes = [tubeLong = longThis, tubeSize = tubeThis, leftSize = leftThis, rightSize = rightThis, coneLength = flareThis];
      tubeSection.entities = [
        "point a 0mm 50mm", "point b 2.7mm 50mm", "point c 7.8mm 45mm", "point d 420mm 45mm", "point e 437mm 65mm", "point f 440mm 65mm", "point g 440mm 0mm",
        "line leftEnd O a", "line leftRim a b", "line leftCone b c", "line side c d", "line rightCone d e", "line rightRim e f", "line rightEnd f g", "line middle g O",
        "vertical leftEnd", "horizontal leftRim", "horizontal side", "horizontal rightRim", "vertical rightEnd", "horizontal middle",
        "dim dy O a leftSize", "dim dx a b 2.7mm", "dim dx O c 7.8mm", "dim dy O c tubeSize",
        "dim dx O g tubeLong", "dim dy g f rightSize", "dim dx e f 2.7mm", "dim dx d e coneLength",
        "fillet leftRound c 5mm", "fillet rightRound d 7mm"
      ];
      module Geometry.Solids.RevolveProfile tube; tube.profile = tubeSection.profile; tube.axis = xAxis.line;
      append tube.solid to tubes;
    }

    // ---- the forearm's elbow: a quarter bend from the seal under the upper arm to the forearm tube. Its outside is one arc of radius 135.4 mm whose
    // centre stands 16.8 mm beyond the bend axis both ways, so the bar is a little flatter half way round than at its ends.
    let Length bend = 98.7 mm - inputs.forearmOffset;
    let Length outsideArc = 135.4 mm;
    let Length beyond = 16.8 mm;
    module Geometry.Points.PointXYZ bendCentre; bendCentre.x = 0 mm - bend;
    let List<ClosedProfile> bendSections = [];
    for each i in range(5) {
      let Angle turn = 22.5 deg * i;
      let Length lean = beyond * (cos(turn) + sin(turn));
      let Length outside = sqrt(lean * lean + outsideArc * outsideArc - 2 * beyond * beyond) - lean;
      let Length inside = bend - inputs.elbowRadius;
      let Length middle = (outside + inside) / 2;
      module Geometry.Points.PointXYZ sectionCentre; sectionCentre.x = middle * cos(turn) - bend; sectionCentre.y = middle * sin(turn);
      module Geometry.Planes.PlaneThroughPointNormal sectionPlane; sectionPlane.point = sectionCentre.point; sectionPlane.nx = 0 - sin(turn); sectionPlane.ny = cos(turn); sectionPlane.nz = 0;
      module Geometry.Curves.TwoPointLine across; across.startPoint = bendCentre.point; across.endPoint = sectionCentre.point;
      module Geometry.Sketches.Sketch bendSection; bendSection.plane = sectionPlane.plane; bendSection.horizontal = [across.line];
      bendSection.sizes = [along = (outside - inside) / 2, up = inputs.elbowRadius];
      bendSection.entities = ["ellipse bar O along up"];
      append bendSection.profile to bendSections;
    }
    module Geometry.Solids.LoftOptions bendBar; bendBar.profiles = bendSections; bendBar.startDirection = "none"; bendBar.endDirection = "none";
    module Geometry.Points.PointXYZ bendEnd; bendEnd.x = 0 mm - bend; bendEnd.y = bend;
    module Geometry.Solids.CylinderAt bendStub; bendStub.base = bendEnd.point; bendStub.direction = "X"; bendStub.radius = inputs.elbowRadius; bendStub.height = bend - 62.7 mm;
    module Geometry.Boolean.BooleanUnion elbowBend; elbowBend.target = bendBar.solid; elbowBend.tool = bendStub.solid;

    // ---- the base: a turned foot with four bolt pockets at 45 degrees
    module Geometry.Sketches.Sketch footSection; footSection.plane = front.plane;
    footSection.sizes = [foot = 95 mm, neck = inputs.shoulderRadius, footTop = 84.9 mm];
    footSection.entities = [
      "point a 95mm 0mm", "point b 95mm 20mm", "point c 75mm 75mm", "point d 75mm 85mm", "point e 0mm 85mm",
      "line floor O a", "line rim a b", "line cone b c", "line neckSide c d", "line top d e", "line middle e O",
      "horizontal floor", "vertical rim", "vertical neckSide", "horizontal top", "vertical middle",
      "dim dx O a foot", "dim dy a b 20mm", "dim dx O c neck", "dim dy O c 74.8mm", "dim dy O e footTop",
      "fillet footRound b 26mm", "fillet neckRound c 26mm"
    ];
    module Geometry.Solids.RevolveProfile foot; foot.profile = footSection.profile; foot.axis = zAxis.line;
    // Bolt circle 170 mm and hole 8.4 mm for M8: UR10e user manual, base mounting. The screw head's seat (dia 13.9 mm at z = 16.9 mm) is from the mesh.
    let Length boltAt = 85 mm * cos(45 deg);
    module Geometry.Points.PointXYZ boltFoot; boltFoot.x = boltAt; boltFoot.y = boltAt; boltFoot.z = -1 mm;
    module Geometry.Solids.CylinderAt boltHole; boltHole.base = boltFoot.point; boltHole.diameter = 8.4 mm; boltHole.height = 20 mm;
    module Geometry.Points.PointXYZ boltSeat; boltSeat.x = boltAt; boltSeat.y = boltAt; boltSeat.z = 16.9 mm;
    module Geometry.Solids.CylinderAt headSeat; headSeat.base = boltSeat.point; headSeat.diameter = 13.9 mm; headSeat.height = 10 mm;
    module Geometry.Planes.StandardPlane floorPlane; floorPlane.orientation = "XY";
    module Geometry.Sketches.Sketch pocketSection; pocketSection.plane = floorPlane.plane; pocketSection.offset = 25.2 mm;
    pocketSection.sizes = [side = boltAt - 7.95 mm];
    pocketSection.entities = [
      "point a 52mm 52mm", "point b 120mm 52mm", "point c 120mm 120mm", "point d 52mm 120mm",
      "line s1 a b", "line s2 b c", "line s3 c d", "line s4 d a", "horizontal s1", "vertical s2", "horizontal s3", "vertical s4",
      "dim dx O a side", "dim dy O a side", "dim dx a b 60mm", "dim dy b c 60mm", "fillet inner a 7.95mm"
    ];
    module Geometry.Planes.OffsetPlane pocketFloor; pocketFloor.plane = floorPlane.plane; pocketFloor.distance = 25.2 mm;
    module Geometry.Solids.ExtrudeClosedProfile pocket; pocket.profile = pocketSection.profile; pocket.plane = pocketSection.plane; pocket.distance = 60 mm;
    module Geometry.Boolean.BooleanUnion boltCut; boltCut.target = pocket.solid; boltCut.tool = headSeat.solid; boltCut.tools = [boltHole.solid];
    module Geometry.Operations.CircularPattern boltCuts; boltCuts.solid = boltCut.solid; boltCuts.axis = zAxis.line; boltCuts.count = 4;
    module Geometry.Boolean.BooleanDifference drilledFoot; drilledFoot.target = foot.solid; drilledFoot.tool = boltCuts.solids[0]; drilledFoot.tools = [boltCuts.solids[1], boltCuts.solids[2], boltCuts.solids[3]];

    // ---- wrist 3, drawn with the flange face at z = 0 and the wrist below it: the ISO 9409-1-50-4-M6 tool flange
    module Geometry.Sketches.Sketch wrist3Section; wrist3Section.plane = front.plane;
    wrist3Section.sizes = [bodyRadius = inputs.wristRadius, ringRadius = 31.5 mm, boreRadius = 15.75 mm];
    wrist3Section.entities = [
      "point a 0mm -48.8mm fixed", "point b 45mm -48.8mm", "point c 45mm -9.1mm", "point d 42.5mm -6.7mm", "point e 31.5mm -6.7mm",
      "point f 31.5mm 0mm", "point g 15.75mm 0mm", "point h 15.75mm -6.3mm", "point k 0mm -6.3mm",
      "line back a b", "line side b c", "line rim c d", "line step d e", "line ringSide e f", "line face f g", "line boreSide g h", "line boreFloor h k", "line middle k a",
      "horizontal back", "vertical side", "horizontal step", "vertical ringSide", "horizontal face", "vertical boreSide", "horizontal boreFloor", "vertical middle",
      "dim dx a b bodyRadius", "dim dy b c 39.7mm", "dim dx d c 2.5mm", "dim dy c d 2.4mm", "dim dx a e ringRadius", "dim dx a g boreRadius", "dim dy h g 6.3mm", "dim dy a f 48.8mm"
    ];
    module Geometry.Solids.RevolveProfile wrist3Turned; wrist3Turned.profile = wrist3Section.profile; wrist3Turned.axis = zAxis.line;
    // four M6 on a 50 mm circle at 45, 135, 225 and 315 degrees, and a 6 mm dowel hole on the same circle, on the connector's side
    let Length m6At = 25 mm * cos(45 deg);
    module Geometry.Hardware.IsoHoleSeries m6Holes; m6Holes.solid = wrist3Turned.solid; m6Holes.size = "M6"; m6Holes.kind = "tapped"; m6Holes.depth = 8.3 mm;
    m6Holes.at = [Pick(m6At, m6At, 0 mm), Pick(0 mm - m6At, m6At, 0 mm), Pick(0 mm - m6At, 0 mm - m6At, 0 mm), Pick(m6At, 0 mm - m6At, 0 mm)];
    module Geometry.Operations.HoleAtPoints dowelHole; dowelHole.solid = m6Holes.solid; dowelHole.at = [Pick(0 mm, -25 mm, 0 mm)]; dowelHole.diameter = 6 mm; dowelHole.depth = 6.3 mm;
    // the tool connector, a round plug standing 6.6 mm out of the side
    module Geometry.Points.PointXYZ plugStart; plugStart.y = -30 mm; plugStart.z = -35.8 mm;
    module Geometry.Solids.CylinderAt plug; plug.base = plugStart.point; plug.direction = "Y"; plug.radius = 4.9 mm; plug.height = -21.6 mm;
    module Geometry.Operations.FilletEdges plugRound; plugRound.solid = plug.solid; plugRound.radius = 2.8 mm; plugRound.at = [Pick(4.9 mm, -51.6 mm, -35.8 mm)];
    module Geometry.Boolean.BooleanUnion wrist3Body; wrist3Body.target = dowelHole.solid; wrist3Body.tool = plugRound.solid;

    // ---- the parts set in place at q = 0, each painted and given its mass

    // base
    module Geometry.Operations.AssignMaterial baseFootPaint; baseFootPaint.solid = drilledFoot.solid; baseFootPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty baseFoot; baseFoot.solid = baseFootPaint.solid; baseFoot.name = "Mass"; baseFoot.value = "3.8967 kg";
    module Geometry.Points.PointXYZ baseSealStart; baseSealStart.z = 84.9 mm;
    module Geometry.Solids.CylinderAt baseSealShape; baseSealShape.base = baseSealStart.point; baseSealShape.direction = "Z"; baseSealShape.radius = inputs.shoulderRadius; baseSealShape.height = inputs.d1 - 166.4 mm;
    module Geometry.Operations.AssignMaterial baseSealPaint; baseSealPaint.solid = baseSealShape.solid; baseSealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty baseSeal; baseSeal.solid = baseSealPaint.solid; baseSeal.name = "Mass"; baseSeal.value = "0.4993 kg";
    // link 1
    // shoulder: low side of the cap towards +Y, boss towards the upper arm
    module Geometry.Operations.PlaceByMatrix shoulderHousingAt; shoulderHousingAt.solid = housings[0]; shoulderHousingAt.m11 = 0; shoulderHousingAt.m12 = -1; shoulderHousingAt.m21 = 1; shoulderHousingAt.m22 = 0;
    shoulderHousingAt.dz = inputs.d1;
    module Geometry.Operations.PlaceByMatrix shoulderCapAt; shoulderCapAt.solid = caps[0]; shoulderCapAt.m11 = 0; shoulderCapAt.m12 = -1; shoulderCapAt.m21 = 1; shoulderCapAt.m22 = 0;
    shoulderCapAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial shoulderHousingPaint; shoulderHousingPaint.solid = shoulderHousingAt.solid; shoulderHousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty shoulderHousing; shoulderHousing.solid = shoulderHousingPaint.solid; shoulderHousing.name = "Mass"; shoulderHousing.value = "4.9566 kg";
    module Geometry.Operations.AssignMaterial shoulderCapPaint; shoulderCapPaint.solid = shoulderCapAt.solid; shoulderCapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty shoulderCap; shoulderCap.solid = shoulderCapPaint.solid; shoulderCap.name = "Mass"; shoulderCap.value = "0.7859 kg";
    module Geometry.Points.PointXYZ shoulderSealStart; shoulderSealStart.y = -80.1 mm; shoulderSealStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt shoulderSealShape; shoulderSealShape.base = shoulderSealStart.point; shoulderSealShape.direction = "Y"; shoulderSealShape.radius = inputs.shoulderRadius; shoulderSealShape.height = 81.5 mm - inputs.upperArmOffset + 80.1 mm;
    module Geometry.Operations.AssignMaterial shoulderSealPaint; shoulderSealPaint.solid = shoulderSealShape.solid; shoulderSealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty shoulderSeal; shoulderSeal.solid = shoulderSealPaint.solid; shoulderSeal.name = "Mass"; shoulderSeal.value = "1.6265 kg";
    // link 2: the upper arm
    // upperShoulder: cap outwards (-Y), boss towards the elbow
    module Geometry.Operations.PlaceByMatrix upperShoulderHousingAt; upperShoulderHousingAt.solid = housings[0]; upperShoulderHousingAt.m22 = 0; upperShoulderHousingAt.m23 = -1; upperShoulderHousingAt.m32 = 1; upperShoulderHousingAt.m33 = 0;
    upperShoulderHousingAt.dy = 0 mm - inputs.upperArmOffset; upperShoulderHousingAt.dz = inputs.d1;
    module Geometry.Operations.PlaceByMatrix upperShoulderCapAt; upperShoulderCapAt.solid = caps[0]; upperShoulderCapAt.m22 = 0; upperShoulderCapAt.m23 = -1; upperShoulderCapAt.m32 = 1; upperShoulderCapAt.m33 = 0;
    upperShoulderCapAt.dy = 0 mm - inputs.upperArmOffset; upperShoulderCapAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial upperShoulderHousingPaint; upperShoulderHousingPaint.solid = upperShoulderHousingAt.solid; upperShoulderHousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty upperShoulderHousing; upperShoulderHousing.solid = upperShoulderHousingPaint.solid; upperShoulderHousing.name = "Mass"; upperShoulderHousing.value = "7.1743 kg";
    module Geometry.Operations.AssignMaterial upperShoulderCapPaint; upperShoulderCapPaint.solid = upperShoulderCapAt.solid; upperShoulderCapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty upperShoulderCap; upperShoulderCap.solid = upperShoulderCapPaint.solid; upperShoulderCap.name = "Mass"; upperShoulderCap.value = "0.1895 kg";
    module Geometry.Points.PointXYZ upperArmRingRightStart; upperArmRingRightStart.x = -93.3 mm; upperArmRingRightStart.y = 0 mm - inputs.upperArmOffset; upperArmRingRightStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt upperArmRingRightShape; upperArmRingRightShape.base = upperArmRingRightStart.point; upperArmRingRightShape.direction = "X"; upperArmRingRightShape.radius = inputs.shoulderRadius; upperArmRingRightShape.height = 13.2 mm;
    module Geometry.Operations.AssignMaterial upperArmRingRightPaint; upperArmRingRightPaint.solid = upperArmRingRightShape.solid; upperArmRingRightPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty upperArmRingRight; upperArmRingRight.solid = upperArmRingRightPaint.solid; upperArmRingRight.name = "Mass"; upperArmRingRight.value = "0.0793 kg";
    module Geometry.Operations.TranslateSolid upperArmAt; upperArmAt.solid = tubes[0]; upperArmAt.dx = xElbow + 74 mm; upperArmAt.dy = 0 mm - inputs.upperArmOffset; upperArmAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial upperArmPaint; upperArmPaint.solid = upperArmAt.solid; upperArmPaint.material = inputs.tubeColour;
    module Geometry.Operations.SetProperty upperArm; upperArm.solid = upperArmPaint.solid; upperArm.name = "Mass"; upperArm.value = "1.4852 kg";
    module Geometry.Points.PointXYZ upperArmRingLeftStart; upperArmRingLeftStart.x = xElbow + 60.6 mm; upperArmRingLeftStart.y = 0 mm - inputs.upperArmOffset; upperArmRingLeftStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt upperArmRingLeftShape; upperArmRingLeftShape.base = upperArmRingLeftStart.point; upperArmRingLeftShape.direction = "X"; upperArmRingLeftShape.radius = inputs.elbowRadius; upperArmRingLeftShape.height = 13.4 mm;
    module Geometry.Operations.AssignMaterial upperArmRingLeftPaint; upperArmRingLeftPaint.solid = upperArmRingLeftShape.solid; upperArmRingLeftPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty upperArmRingLeft; upperArmRingLeft.solid = upperArmRingLeftPaint.solid; upperArmRingLeft.name = "Mass"; upperArmRingLeft.value = "0.0480 kg";
    // elbow: cap outwards, boss towards the shoulder
    module Geometry.Operations.PlaceByMatrix elbowHousingAt; elbowHousingAt.solid = housings[1]; elbowHousingAt.m11 = -1; elbowHousingAt.m22 = 0; elbowHousingAt.m23 = -1; elbowHousingAt.m32 = -1; elbowHousingAt.m33 = 0;
    elbowHousingAt.dx = xElbow; elbowHousingAt.dy = 0 mm - inputs.upperArmOffset; elbowHousingAt.dz = inputs.d1;
    module Geometry.Operations.PlaceByMatrix elbowCapAt; elbowCapAt.solid = caps[1]; elbowCapAt.m11 = -1; elbowCapAt.m22 = 0; elbowCapAt.m23 = -1; elbowCapAt.m32 = -1; elbowCapAt.m33 = 0;
    elbowCapAt.dx = xElbow; elbowCapAt.dy = 0 mm - inputs.upperArmOffset; elbowCapAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial elbowHousingPaint; elbowHousingPaint.solid = elbowHousingAt.solid; elbowHousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty elbowHousing; elbowHousing.solid = elbowHousingPaint.solid; elbowHousing.name = "Mass"; elbowHousing.value = "3.3630 kg";
    module Geometry.Operations.AssignMaterial elbowCapPaint; elbowCapPaint.solid = elbowCapAt.solid; elbowCapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty elbowCap; elbowCap.solid = elbowCapPaint.solid; elbowCap.name = "Mass"; elbowCap.value = "0.1058 kg";
    module Geometry.Points.PointXYZ elbowSealStart; elbowSealStart.x = xElbow; elbowSealStart.y = 63.4 mm - inputs.upperArmOffset; elbowSealStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt elbowSealShape; elbowSealShape.base = elbowSealStart.point; elbowSealShape.direction = "Y"; elbowSealShape.radius = inputs.elbowRadius; elbowSealShape.height = 14.1 mm;
    module Geometry.Operations.AssignMaterial elbowSealPaint; elbowSealPaint.solid = elbowSealShape.solid; elbowSealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty elbowSeal; elbowSeal.solid = elbowSealPaint.solid; elbowSeal.name = "Mass"; elbowSeal.value = "0.6059 kg";
    // link 3: the forearm
    module Geometry.Operations.TranslateSolid forearmElbowAt; forearmElbowAt.solid = elbowBend.solid; forearmElbowAt.dx = xElbow; forearmElbowAt.dy = -98.7 mm; forearmElbowAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial forearmElbowPaint; forearmElbowPaint.solid = forearmElbowAt.solid; forearmElbowPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty forearmElbow; forearmElbow.solid = forearmElbowPaint.solid; forearmElbow.name = "Mass"; forearmElbow.value = "1.3622 kg";
    module Geometry.Points.PointXYZ forearmRingRightStart; forearmRingRightStart.x = xElbow - 76.05 mm; forearmRingRightStart.y = 0 mm - inputs.forearmOffset; forearmRingRightStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt forearmRingRightShape; forearmRingRightShape.base = forearmRingRightStart.point; forearmRingRightShape.direction = "X"; forearmRingRightShape.radius = inputs.elbowRadius; forearmRingRightShape.height = 13.35 mm;
    module Geometry.Operations.AssignMaterial forearmRingRightPaint; forearmRingRightPaint.solid = forearmRingRightShape.solid; forearmRingRightPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty forearmRingRight; forearmRingRight.solid = forearmRingRightPaint.solid; forearmRingRight.name = "Mass"; forearmRingRight.value = "0.0305 kg";
    module Geometry.Operations.TranslateSolid forearmAt; forearmAt.solid = tubes[1]; forearmAt.dx = xWrist + 63.1 mm; forearmAt.dy = 0 mm - inputs.forearmOffset; forearmAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial forearmPaint; forearmPaint.solid = forearmAt.solid; forearmPaint.material = inputs.tubeColour;
    module Geometry.Operations.SetProperty forearm; forearm.solid = forearmPaint.solid; forearm.name = "Mass"; forearm.value = "0.5741 kg";
    module Geometry.Points.PointXYZ forearmRingLeftStart; forearmRingLeftStart.x = xWrist + 53.6 mm; forearmRingLeftStart.y = 0 mm - inputs.forearmOffset; forearmRingLeftStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt forearmRingLeftShape; forearmRingLeftShape.base = forearmRingLeftStart.point; forearmRingLeftShape.direction = "X"; forearmRingLeftShape.radius = inputs.wristRadius; forearmRingLeftShape.height = 9.5 mm;
    module Geometry.Operations.AssignMaterial forearmRingLeftPaint; forearmRingLeftPaint.solid = forearmRingLeftShape.solid; forearmRingLeftPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty forearmRingLeft; forearmRingLeft.solid = forearmRingLeftPaint.solid; forearmRingLeft.name = "Mass"; forearmRingLeft.value = "0.1572 kg";
    // forearmWrist: cap inwards (+Y), boss towards the elbow
    module Geometry.Operations.PlaceByMatrix forearmWristHousingAt; forearmWristHousingAt.solid = housings[2]; forearmWristHousingAt.m11 = -1; forearmWristHousingAt.m22 = 0; forearmWristHousingAt.m23 = 1; forearmWristHousingAt.m32 = 1; forearmWristHousingAt.m33 = 0;
    forearmWristHousingAt.dx = xWrist; forearmWristHousingAt.dy = 0 mm - inputs.forearmOffset; forearmWristHousingAt.dz = inputs.d1;
    module Geometry.Operations.PlaceByMatrix forearmWristCapAt; forearmWristCapAt.solid = caps[2]; forearmWristCapAt.m11 = -1; forearmWristCapAt.m22 = 0; forearmWristCapAt.m23 = 1; forearmWristCapAt.m32 = 1; forearmWristCapAt.m33 = 0;
    forearmWristCapAt.dx = xWrist; forearmWristCapAt.dy = 0 mm - inputs.forearmOffset; forearmWristCapAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial forearmWristHousingPaint; forearmWristHousingPaint.solid = forearmWristHousingAt.solid; forearmWristHousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty forearmWristHousing; forearmWristHousing.solid = forearmWristHousingPaint.solid; forearmWristHousing.name = "Mass"; forearmWristHousing.value = "1.6672 kg";
    module Geometry.Operations.AssignMaterial forearmWristCapPaint; forearmWristCapPaint.solid = forearmWristCapAt.solid; forearmWristCapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty forearmWristCap; forearmWristCap.solid = forearmWristCapPaint.solid; forearmWristCap.name = "Mass"; forearmWristCap.value = "0.0332 kg";
    module Geometry.Points.PointXYZ forearmSealStart; forearmSealStart.x = xWrist; forearmSealStart.y = -56.9 mm - inputs.forearmOffset; forearmSealStart.z = inputs.d1;
    module Geometry.Solids.CylinderAt forearmSealShape; forearmSealShape.base = forearmSealStart.point; forearmSealShape.direction = "Y"; forearmSealShape.radius = inputs.wristRadius; forearmSealShape.height = 68.2 mm - inputs.d4 + 56.9 mm + inputs.forearmOffset;
    module Geometry.Operations.AssignMaterial forearmSealPaint; forearmSealPaint.solid = forearmSealShape.solid; forearmSealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty forearmSeal; forearmSeal.solid = forearmSealPaint.solid; forearmSeal.name = "Mass"; forearmSeal.value = "0.1646 kg";
    // link 4: wrist 1
    // wrist1: cap up, boss towards the forearm
    module Geometry.Operations.PlaceByMatrix wrist1HousingAt; wrist1HousingAt.solid = housings[3]; wrist1HousingAt.m11 = 0; wrist1HousingAt.m12 = 1; wrist1HousingAt.m21 = -1; wrist1HousingAt.m22 = 0;
    wrist1HousingAt.dx = xWrist; wrist1HousingAt.dy = 0 mm - inputs.d4; wrist1HousingAt.dz = inputs.d1;
    module Geometry.Operations.PlaceByMatrix wrist1CapAt; wrist1CapAt.solid = caps[2]; wrist1CapAt.m11 = 0; wrist1CapAt.m12 = 1; wrist1CapAt.m21 = -1; wrist1CapAt.m22 = 0;
    wrist1CapAt.dx = xWrist; wrist1CapAt.dy = 0 mm - inputs.d4; wrist1CapAt.dz = inputs.d1;
    module Geometry.Operations.AssignMaterial wrist1HousingPaint; wrist1HousingPaint.solid = wrist1HousingAt.solid; wrist1HousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty wrist1Housing; wrist1Housing.solid = wrist1HousingPaint.solid; wrist1Housing.name = "Mass"; wrist1Housing.value = "1.3305 kg";
    module Geometry.Operations.AssignMaterial wrist1CapPaint; wrist1CapPaint.solid = wrist1CapAt.solid; wrist1CapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty wrist1Cap; wrist1Cap.solid = wrist1CapPaint.solid; wrist1Cap.name = "Mass"; wrist1Cap.value = "0.3732 kg";
    module Geometry.Points.PointXYZ wrist1SealStart; wrist1SealStart.x = xWrist; wrist1SealStart.y = 0 mm - inputs.d4; wrist1SealStart.z = inputs.d1 - 56.9 mm;
    module Geometry.Solids.CylinderAt wrist1SealShape; wrist1SealShape.base = wrist1SealStart.point; wrist1SealShape.direction = "Z"; wrist1SealShape.radius = inputs.wristRadius; wrist1SealShape.height = 53.6 mm + 56.9 mm - inputs.d5;
    module Geometry.Operations.AssignMaterial wrist1SealPaint; wrist1SealPaint.solid = wrist1SealShape.solid; wrist1SealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty wrist1Seal; wrist1Seal.solid = wrist1SealPaint.solid; wrist1Seal.name = "Mass"; wrist1Seal.value = "0.3963 kg";
    // link 5: wrist 2
    // wrist2: cap towards +Y, boss up to wrist 1
    module Geometry.Operations.PlaceByMatrix wrist2HousingAt; wrist2HousingAt.solid = housings[2]; wrist2HousingAt.m11 = 0; wrist2HousingAt.m12 = -1; wrist2HousingAt.m22 = 0; wrist2HousingAt.m23 = 1; wrist2HousingAt.m31 = -1; wrist2HousingAt.m33 = 0;
    wrist2HousingAt.dx = xWrist; wrist2HousingAt.dy = 0 mm - inputs.d4; wrist2HousingAt.dz = inputs.d1 - inputs.d5;
    module Geometry.Operations.PlaceByMatrix wrist2CapAt; wrist2CapAt.solid = caps[2]; wrist2CapAt.m11 = 0; wrist2CapAt.m12 = -1; wrist2CapAt.m22 = 0; wrist2CapAt.m23 = 1; wrist2CapAt.m31 = -1; wrist2CapAt.m33 = 0;
    wrist2CapAt.dx = xWrist; wrist2CapAt.dy = 0 mm - inputs.d4; wrist2CapAt.dz = inputs.d1 - inputs.d5;
    module Geometry.Operations.AssignMaterial wrist2HousingPaint; wrist2HousingPaint.solid = wrist2HousingAt.solid; wrist2HousingPaint.material = inputs.housingColour;
    module Geometry.Operations.SetProperty wrist2Housing; wrist2Housing.solid = wrist2HousingPaint.solid; wrist2Housing.name = "Mass"; wrist2Housing.value = "1.5585 kg";
    module Geometry.Operations.AssignMaterial wrist2CapPaint; wrist2CapPaint.solid = wrist2CapAt.solid; wrist2CapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty wrist2Cap; wrist2Cap.solid = wrist2CapPaint.solid; wrist2Cap.name = "Mass"; wrist2Cap.value = "0.0877 kg";
    module Geometry.Points.PointXYZ wrist2SealStart; wrist2SealStart.x = xWrist; wrist2SealStart.y = -56.9 mm - inputs.d4; wrist2SealStart.z = inputs.d1 - inputs.d5;
    module Geometry.Solids.CylinderAt wrist2SealShape; wrist2SealShape.base = wrist2SealStart.point; wrist2SealShape.direction = "Y"; wrist2SealShape.radius = inputs.wristRadius; wrist2SealShape.height = 105.65 mm - inputs.d6;
    module Geometry.Operations.AssignMaterial wrist2SealPaint; wrist2SealPaint.solid = wrist2SealShape.solid; wrist2SealPaint.material = inputs.sealColour;
    module Geometry.Operations.SetProperty wrist2Seal; wrist2Seal.solid = wrist2SealPaint.solid; wrist2Seal.name = "Mass"; wrist2Seal.value = "0.3338 kg";
    // link 6: wrist 3 and the tool flange
    module Geometry.Operations.PlaceByMatrix wrist3At; wrist3At.solid = wrist3Body.solid; wrist3At.m22 = 0; wrist3At.m23 = -1; wrist3At.m32 = 1; wrist3At.m33 = 0;
    wrist3At.dx = xWrist; wrist3At.dy = 0 mm - inputs.d4 - inputs.d6; wrist3At.dz = inputs.d1 - inputs.d5;
    module Geometry.Operations.AssignMaterial wrist3Paint; wrist3Paint.solid = wrist3At.solid; wrist3Paint.material = inputs.tubeColour;
    module Geometry.Operations.SetProperty wrist3; wrist3.solid = wrist3Paint.solid; wrist3.name = "Mass"; wrist3.value = "0.6150 kg";

    // ---- the joint axes where they stand at q = 0: 1 up, 2 to 4 and 6 along -Y, 5 down
    module Geometry.Points.PointXYZ axis1A; module Geometry.Points.PointXYZ axis1B; axis1B.z = 100 mm;
    module Geometry.Curves.TwoPointLine axis_1; axis_1.startPoint = axis1A.point; axis_1.endPoint = axis1B.point;
    module Geometry.Points.PointXYZ axis2A; axis2A.z = inputs.d1; module Geometry.Points.PointXYZ axis2B; axis2B.y = -100 mm; axis2B.z = inputs.d1;
    module Geometry.Curves.TwoPointLine axis_2; axis_2.startPoint = axis2A.point; axis_2.endPoint = axis2B.point;
    module Geometry.Points.PointXYZ axis3A; axis3A.x = xElbow; axis3A.z = inputs.d1; module Geometry.Points.PointXYZ axis3B; axis3B.x = xElbow; axis3B.y = -100 mm; axis3B.z = inputs.d1;
    module Geometry.Curves.TwoPointLine axis_3; axis_3.startPoint = axis3A.point; axis_3.endPoint = axis3B.point;
    module Geometry.Points.PointXYZ axis4A; axis4A.x = xWrist; axis4A.z = inputs.d1; module Geometry.Points.PointXYZ axis4B; axis4B.x = xWrist; axis4B.y = -100 mm; axis4B.z = inputs.d1;
    module Geometry.Curves.TwoPointLine axis_4; axis_4.startPoint = axis4A.point; axis_4.endPoint = axis4B.point;
    module Geometry.Points.PointXYZ axis5A; axis5A.x = xWrist; axis5A.y = 0 mm - inputs.d4; axis5A.z = inputs.d1; module Geometry.Points.PointXYZ axis5B; axis5B.x = xWrist; axis5B.y = 0 mm - inputs.d4; axis5B.z = inputs.d1 - 100 mm;
    module Geometry.Curves.TwoPointLine axis_5; axis_5.startPoint = axis5A.point; axis_5.endPoint = axis5B.point;
    module Geometry.Points.PointXYZ axis6A; axis6A.x = xWrist; axis6A.y = 0 mm - inputs.d4; axis6A.z = inputs.d1 - inputs.d5; module Geometry.Points.PointXYZ axis6B; axis6B.x = xWrist; axis6B.y = 0 mm - inputs.d4 - 100 mm; axis6B.z = inputs.d1 - inputs.d5;
    module Geometry.Curves.TwoPointLine axis_6; axis_6.startPoint = axis6A.point; axis_6.endPoint = axis6B.point;
    // ---- the chain, from the flange back to the base: each joint turns its own link and carries the ones beyond it
    module Geometry.Joints.RotateJoint joint_6;
    joint_6.solids = [wrist3.solid];
    joint_6.axis = axis_6.line; joint_6.angle = inputs.q6;
    module Geometry.Joints.RotateJoint joint_5;
    joint_5.solids = [wrist2Housing.solid, wrist2Cap.solid, wrist2Seal.solid];
    joint_5.carried = joint_6.posed;
    joint_5.axis = axis_5.line; joint_5.angle = inputs.q5;
    module Geometry.Joints.RotateJoint joint_4;
    joint_4.solids = [wrist1Housing.solid, wrist1Cap.solid, wrist1Seal.solid];
    joint_4.carried = joint_5.posed;
    joint_4.axis = axis_4.line; joint_4.angle = inputs.q4;
    module Geometry.Joints.RotateJoint joint_3;
    joint_3.solids = [forearmElbow.solid, forearmRingRight.solid, forearm.solid, forearmRingLeft.solid, forearmWristHousing.solid, forearmWristCap.solid, forearmSeal.solid];
    joint_3.carried = joint_4.posed;
    joint_3.axis = axis_3.line; joint_3.angle = inputs.q3;
    module Geometry.Joints.RotateJoint joint_2;
    joint_2.solids = [upperShoulderHousing.solid, upperShoulderCap.solid, upperArmRingRight.solid, upperArm.solid, upperArmRingLeft.solid, elbowHousing.solid, elbowCap.solid, elbowSeal.solid];
    joint_2.carried = joint_3.posed;
    joint_2.axis = axis_2.line; joint_2.angle = inputs.q2;
    module Geometry.Joints.RotateJoint joint_1;
    joint_1.solids = [shoulderHousing.solid, shoulderCap.solid, shoulderSeal.solid];
    joint_1.carried = joint_2.posed;
    joint_1.axis = axis_1.line; joint_1.angle = inputs.q1;
    let List<Solid> base = [baseFoot.solid, baseSeal.solid];

    // ---- the centre of the flange face, joint by joint from the wrist back
    // Each joint turns about its axis as drawn above: 2, 3, 4 and 6 about -Y, 5 about -Z, 1 about +Z.
    let Length tw = inputs.a2 + inputs.a3;
    let Length t5x = tw - inputs.d6 * sin(inputs.q5);
    let Length t5y = 0 m - inputs.d4 - inputs.d6 * cos(inputs.q5);
    let Length t4x = tw + (t5x - tw) * cos(inputs.q4) + inputs.d5 * sin(inputs.q4);
    let Length t4z = inputs.d1 + (t5x - tw) * sin(inputs.q4) - inputs.d5 * cos(inputs.q4);
    let Length t3x = inputs.a2 + (t4x - inputs.a2) * cos(inputs.q3) - (t4z - inputs.d1) * sin(inputs.q3);
    let Length t3z = inputs.d1 + (t4x - inputs.a2) * sin(inputs.q3) + (t4z - inputs.d1) * cos(inputs.q3);
    let Length t2x = t3x * cos(inputs.q2) - (t3z - inputs.d1) * sin(inputs.q2);
    let Length t2z = inputs.d1 + t3x * sin(inputs.q2) + (t3z - inputs.d1) * cos(inputs.q2);
    module Geometry.Points.PointXYZ toolPoint;
    toolPoint.x = t2x * cos(inputs.q1) - t5y * sin(inputs.q1);
    toolPoint.y = t2x * sin(inputs.q1) + t5y * cos(inputs.q1);
    toolPoint.z = t2z;
  }
}

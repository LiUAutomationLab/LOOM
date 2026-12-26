MT Frame {
  // A part of the RoadBike: a welded frame, drawn with the rear axle on the origin, x forward, y to the drive side, z up.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A TIG-welded aluminium diamond frame built as a weldment: every tube is its own member, coped (mitred) onto the tube it meets, and every joint carries its fillet weld. Head tube bored 41.8 mm for integrated 1-1/8 in bearings, seat tube 27.2 mm, BSA bottom-bracket shell 34.8 mm x 68 mm; bent hollow chainstays and seatstays welded to sketched 6 mm plate dropouts drilled for a 12 mm thru-axle (142 mm) with M5 mudguard eyelets and M4 hanger holes, a seatstay bridge drilled for the rear mudguard, four bottle bosses; the stays turn out beyond the rotor and stand square on the plates, each welded round its end. The geometry is a 56 cm road frame: chainstay 410 mm, BB drop 70 mm, seat 73.5 deg, head 73 deg."; }

  outputs {
    output List<Solid> solids source steps.solids;
    // where each member sits in solids, so an assembly that places the frame picks its members by name (the bottle bosses are four in a row)
    output Integer headTubeIndex source steps.headTubeIndex;
    output Integer seatTubeIndex source steps.seatTubeIndex;
    output Integer bbShellIndex source steps.bbShellIndex;
    output Integer topTubeIndex source steps.topTubeIndex;
    output Integer downTubeIndex source steps.downTubeIndex;
    output Integer leftDropoutIndex source steps.leftDropoutIndex;
    output Integer rightDropoutIndex source steps.rightDropoutIndex;
    output Integer firstBottleBossIndex source steps.firstBottleBossIndex;
    output Integer seatstayBridgeIndex source steps.seatstayBridgeIndex;
  }

  parameters {
    parameter Length chainstay domain [0.38 m,0.46 m] default 0.41 m;
    parameter Length bbDrop domain [0 m,0.1 m] default 0.07 m;
    parameter Length seatLen domain [0.45 m,0.65 m] default 0.56 m;
    parameter Angle seatAngle domain [70 deg,76 deg] default 73.5 deg;
    parameter Length headTopX domain [0.7 m,0.9 m] default 0.795 m;
    parameter Length headTopZ domain [0.4 m,0.65 m] default 0.515 m;
    parameter Angle headAngle domain [69 deg,75 deg] default 73 deg;
    parameter Length headLen domain [0.1 m,0.22 m] default 0.17 m;
    parameter Length rearSpacing domain [0.13 m,0.15 m] default 0.142 m;
    parameter Length weldSize domain [0.002 m,0.006 m] default 0.003 m;
  }

  steps {
    // ---- key points: bottom bracket, seat tube top, head tube top and bottom, the down tube's end
    let Length bbx = inputs.chainstay;
    let Length bbz = 0 m - inputs.bbDrop;
    let Length stx = bbx - inputs.seatLen * cos(inputs.seatAngle);
    let Length stz = bbz + inputs.seatLen * sin(inputs.seatAngle);
    let Length htx = inputs.headTopX;
    let Length htz = inputs.headTopZ;
    let Length hbx = htx + inputs.headLen * cos(inputs.headAngle);
    let Length hbz = htz - inputs.headLen * sin(inputs.headAngle);
    let Length dtx = hbx + (htx - hbx) * 0.28;
    let Length dtz = hbz + (htz - hbz) * 0.28;
    let Length dropY = inputs.rearSpacing * 0.5 + 0.003 m;

    module Geometry.Points.PointXYZ bb;
    bb.x = bbx; bb.y = 0 m; bb.z = bbz;
    module Geometry.Points.PointXYZ seatTop;
    seatTop.x = stx; seatTop.y = 0 m; seatTop.z = stz;
    module Geometry.Points.PointXYZ headTop;
    headTop.x = htx; headTop.y = 0 m; headTop.z = htz;
    module Geometry.Points.PointXYZ headBottom;
    headBottom.x = hbx; headBottom.y = 0 m; headBottom.z = hbz;
    module Geometry.Points.PointXYZ downTubeTop;
    downTubeTop.x = dtx; downTubeTop.y = 0 m; downTubeTop.z = dtz;
    module Geometry.Points.PointXYZ bbLeft;
    bbLeft.x = bbx; bbLeft.y = -0.034 m; bbLeft.z = bbz;
    module Geometry.Points.PointXYZ bbRight;
    bbRight.x = bbx; bbRight.y = 0.034 m; bbRight.z = bbz;

    // ---- the outsides of the main tubes: the shapes the tubes ending on them are coped to
    module Geometry.Curves.TwoPointLine bbAxis;
    bbAxis.startPoint = bbLeft.point; bbAxis.endPoint = bbRight.point;
    module Geometry.Curves.TwoPointLine seatAxis;
    seatAxis.startPoint = bb.point; seatAxis.endPoint = seatTop.point;
    module Geometry.Curves.TwoPointLine headAxis;
    headAxis.startPoint = headBottom.point; headAxis.endPoint = headTop.point;
    module Geometry.Curves.TwoPointLine downAxisLine;
    downAxisLine.startPoint = bb.point; downAxisLine.endPoint = downTubeTop.point;
    module Geometry.Solids.Cylinder bbOutside;
    bbOutside.axis = bbAxis.line; bbOutside.radius = 0.021 m;
    module Geometry.Solids.Cylinder seatOutside;
    seatOutside.axis = seatAxis.line; seatOutside.radius = 0.0165 m;
    module Geometry.Solids.Cylinder headOutside;
    headOutside.axis = headAxis.line; headOutside.radius = 0.0225 m;

    // ---- head tube, seat tube and bottom-bracket shell: bored tubes; the seat tube coped onto the shell
    module Geometry.Solids.Cylinder headBore;
    headBore.axis = headAxis.line; headBore.radius = 0.0209 m;
    module Geometry.Boolean.BooleanDifference headTube;
    headTube.target = headOutside.solid; headTube.tool = headBore.solid;
    module Geometry.Solids.Cylinder bbBore;
    bbBore.axis = bbAxis.line; bbBore.radius = 0.0174 m;
    module Geometry.Boolean.BooleanDifference bbShell;
    bbShell.target = bbOutside.solid; bbShell.tool = bbBore.solid;
    module Geometry.Solids.HollowTube seatTubeRaw;
    seatTubeRaw.x1 = bbx; seatTubeRaw.y1 = 0 m; seatTubeRaw.z1 = bbz;
    seatTubeRaw.x2 = stx; seatTubeRaw.y2 = 0 m; seatTubeRaw.z2 = stz;
    seatTubeRaw.radius = 0.0165 m; seatTubeRaw.wall = 0.0029 m;
    module Geometry.Boolean.BooleanDifference seatTube;
    seatTube.target = seatTubeRaw.solid; seatTube.tool = bbOutside.solid;

    // ---- top tube and down tube: hollow, coped onto the tubes they meet
    module Geometry.Solids.HollowTube topTubeRaw;
    topTubeRaw.x1 = bbx + (stx - bbx) * 0.93; topTubeRaw.y1 = 0 m; topTubeRaw.z1 = bbz + (stz - bbz) * 0.93;
    topTubeRaw.x2 = hbx + (htx - hbx) * 0.72; topTubeRaw.y2 = 0 m; topTubeRaw.z2 = hbz + (htz - hbz) * 0.72;
    topTubeRaw.radius = 0.0145 m; topTubeRaw.wall = 0.0012 m;
    module Geometry.Boolean.BooleanDifference topTube;
    topTube.target = topTubeRaw.solid; topTube.tool = seatOutside.solid; topTube.tools = [headOutside.solid];
    module Geometry.Solids.HollowTube downTubeRaw;
    downTubeRaw.x1 = bbx; downTubeRaw.y1 = 0 m; downTubeRaw.z1 = bbz;
    downTubeRaw.x2 = dtx; downTubeRaw.y2 = 0 m; downTubeRaw.z2 = dtz;
    downTubeRaw.radius = 0.021 m; downTubeRaw.wall = 0.0012 m;
    module Geometry.Boolean.BooleanDifference downTube;
    downTube.target = downTubeRaw.solid; downTube.tool = bbOutside.solid; downTube.tools = [headOutside.solid, seatOutside.solid];

    // ---- dropouts: a sketched 6 mm plate each side, drilled for the 12 mm axle, an M5 mudguard eyelet and the post-mount caliper's two M5 screws, with two round lightening windows (24 and 16 mm); the right one also for the hanger's two M4 screws
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch dropOutline;
    dropOutline.plane = front.plane;
    dropOutline.entities = [
      "point a -14mm -12mm", "point b 108mm -22mm", "point c 114mm -6mm", "point d 90mm 72mm", "point e 60mm 74mm", "point f -14mm 16mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a",
      "fillet f1 a 8mm", "fillet f2 b 5mm", "fillet f3 c 5mm", "fillet f4 d 6mm", "fillet f5 e 6mm", "fillet f6 f 8mm",
      "circle axleHole O 6mm", "point eyelet 52mm 58mm", "circle eyeletHole eyelet 2.75mm",
      "point brakeLow 72.7mm 13.7mm", "circle brakeHoleLow brakeLow 2.75mm", "point brakeHigh 64.5mm 36.2mm", "circle brakeHoleHigh brakeHigh 2.75mm", "point w1 38mm 24mm", "circle window1 w1 12mm", "point w2 88mm 30mm", "circle window2 w2 8mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile leftDropout;
    leftDropout.profile = dropOutline.profile; leftDropout.plane = front.plane;
    leftDropout.startOffset = dropY - 0.003 m; leftDropout.distance = 0.006 m;
    module Geometry.Solids.ExtrudeClosedProfile rightDropoutBlank;
    rightDropoutBlank.profile = dropOutline.profile; rightDropoutBlank.plane = front.plane;
    rightDropoutBlank.startOffset = 0 m - dropY - 0.003 m; rightDropoutBlank.distance = 0.006 m;
    module Geometry.Sketches.Sketch hangerHoles;
    hangerHoles.plane = front.plane;
    hangerHoles.entities = ["point h1 18mm -4mm", "point h2 16mm 7mm", "circle k1 h1 1.65mm", "circle k2 h2 1.65mm"];   // M4 tap drills, on the hanger's two screw holes
    module Geometry.Solids.ExtrudeClosedProfile hangerDrills;
    hangerDrills.profile = hangerHoles.profile; hangerDrills.plane = front.plane;
    hangerDrills.startOffset = 0 m - dropY - 0.004 m; hangerDrills.distance = 0.008 m;
    module Geometry.Boolean.BooleanDifference rightDropout;
    rightDropout.target = rightDropoutBlank.solid; rightDropout.tool = hangerDrills.solid;

    // ---- chainstays and seatstays: bent hollow tubes, coped onto the shell and the seat tube; each turns out beyond the rotor's reach and stands square on its dropout plate's inner face
    let List<Solid> chainStays = [];
    let List<Solid> seatStays = [];
    let List<Solid> seatStayOutsides = [];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ csStart;
      csStart.x = bbx - 0.012 m; csStart.y = s * 0.021 m; csStart.z = bbz;
      module Geometry.Points.PointXYZ csRing;
      csRing.x = bbx - 0.13 m; csRing.y = s * 0.028 m; csRing.z = bbz * 0.7;
      module Geometry.Points.PointXYZ csBend;
      csBend.x = 0.2 m; csBend.y = s * 0.048 m; csBend.z = bbz * 0.2;
      module Geometry.Points.PointXYZ csElbow;
      csElbow.x = 0.1 m; csElbow.y = s * 0.048 m; csElbow.z = -0.01 m;
      module Geometry.Points.PointXYZ csEnd;
      csEnd.x = 0.1 m; csEnd.y = s * (dropY - 0.003 m); csEnd.z = -0.01 m;
      module Geometry.Weldments.BentTube chainStayRaw;
      chainStayRaw.points = [csStart.point, csRing.point, csBend.point, csElbow.point, csEnd.point];
      chainStayRaw.diameter = 0.016 m; chainStayRaw.wall = 0.0012 m; chainStayRaw.radius = 0.02 m; chainStayRaw.material = "Aluminium 6061";
      module Geometry.Boolean.BooleanDifference chainStay;
      chainStay.target = chainStayRaw.solid; chainStay.tool = bbOutside.solid; chainStay.tools = [seatOutside.solid];
      module Geometry.Points.PointXYZ ssStart;
      ssStart.x = stx + (bbx - stx) * 0.15; ssStart.y = s * 0.011 m; ssStart.z = stz + (bbz - stz) * 0.15;
      module Geometry.Points.PointXYZ ssBend;
      ssBend.x = stx * 0.45; ssBend.y = s * 0.06 m; ssBend.z = stz * 0.45;
      module Geometry.Points.PointXYZ ssElbow;
      ssElbow.x = 0.07 m; ssElbow.y = s * 0.048 m; ssElbow.z = 0.06 m;
      module Geometry.Points.PointXYZ ssEnd;
      ssEnd.x = 0.07 m; ssEnd.y = s * (dropY - 0.003 m); ssEnd.z = 0.06 m;
      module Geometry.Weldments.BentTube seatStayRaw;
      seatStayRaw.points = [ssStart.point, ssBend.point, ssElbow.point, ssEnd.point];
      seatStayRaw.diameter = 0.015 m; seatStayRaw.wall = 0.0012 m; seatStayRaw.radius = 0.02 m; seatStayRaw.material = "Aluminium 6061";
      module Geometry.Boolean.BooleanDifference seatStay;
      seatStay.target = seatStayRaw.solid; seatStay.tool = seatOutside.solid;
      append chainStay.solid to chainStays;
      append seatStay.solid to seatStays;
      module Geometry.Weldments.BentTube seatStayOutside;
      seatStayOutside.points = [ssStart.point, ssBend.point, ssElbow.point, ssEnd.point];
      seatStayOutside.diameter = 0.015 m; seatStayOutside.wall = 0 m; seatStayOutside.radius = 0.02 m;
      append seatStayOutside.solid to seatStayOutsides;
    }

    // ---- braze-ons: bottle bosses on the down tube's top and the seat tube's front, 64 mm apart, each a 9 mm boss standing 4 mm proud,
    //      coped to its tube, drilled for M5 (4.2 mm tap drill)
    module Collections.Math.SquareRootReal downLength;
    downLength.value = ((dtx - bbx) / 1 m) * ((dtx - bbx) / 1 m) + ((dtz - bbz) / 1 m) * ((dtz - bbz) / 1 m);
    let Real tdx = ((dtx - bbx) / 1 m) / downLength.root;
    let Real tdz = ((dtz - bbz) / 1 m) / downLength.root;
    let List<Length> bossAlong = [0.3 m, 0.364 m, 0.2075 m, 0.2715 m];   // the seat tube's 2.5 mm higher than first drawn: the cage cleared the front derailleur by -1.4 mm
    let List<Real> bossDx = [tdx, tdx, 0 - cos(inputs.seatAngle), 0 - cos(inputs.seatAngle)];
    let List<Real> bossDz = [tdz, tdz, sin(inputs.seatAngle), sin(inputs.seatAngle)];
    let List<Real> bossNx = [0 - tdz, 0 - tdz, sin(inputs.seatAngle), sin(inputs.seatAngle)];
    let List<Real> bossNz = [tdx, tdx, cos(inputs.seatAngle), cos(inputs.seatAngle)];
    let List<Length> bossReach = [0.025 m, 0.025 m, 0.0205 m, 0.0205 m];
    let List<String> bossNames = ["Bottle boss down tube 1", "Bottle boss down tube 2", "Bottle boss seat tube 1", "Bottle boss seat tube 2"];
    let List<Solid> bosses = [];
    let List<Solid> wallHoles = [];
    for each k in range(4) {
      module Geometry.Points.PointXYZ bossRoot;
      bossRoot.x = bbx + bossAlong[k] * bossDx[k]; bossRoot.y = 0 m; bossRoot.z = bbz + bossAlong[k] * bossDz[k];
      module Geometry.Points.PointXYZ bossTop;
      bossTop.x = bbx + bossAlong[k] * bossDx[k] + bossReach[k] * bossNx[k]; bossTop.y = 0 m;
      bossTop.z = bbz + bossAlong[k] * bossDz[k] + bossReach[k] * bossNz[k];
      module Geometry.Curves.TwoPointLine bossAxis;
      bossAxis.startPoint = bossRoot.point; bossAxis.endPoint = bossTop.point;
      module Geometry.Solids.Cylinder bossBlank;
      bossBlank.axis = bossAxis.line; bossBlank.radius = 0.0045 m;
      module Geometry.Solids.Cylinder bossDrill;
      bossDrill.axis = bossAxis.line; bossDrill.radius = 0.0021 m;
      module Geometry.Solids.Cylinder downOutside;
      downOutside.axis = downAxisLine.line; downOutside.radius = 0.021 m;
      // the tube wall under the boss is drilled 5.5 mm, so the cage screw's tip runs on into the tube instead of into its wall
      module Geometry.Solids.Cylinder wallHole;
      wallHole.axis = bossAxis.line; wallHole.radius = 0.00275 m;
      append wallHole.solid to wallHoles;
      module Geometry.Boolean.BooleanDifference boss;
      boss.target = bossBlank.solid; boss.tool = bossDrill.solid; boss.tools = [if k < 2 then downOutside.solid else seatOutside.solid];
      module Geometry.Operations.SetProperty bossName;
      bossName.solid = boss.solid; bossName.name = "Name"; bossName.value = bossNames[k];
      module Geometry.Operations.SetProperty bossStock;
      bossStock.solid = bossName.solid; bossStock.name = "Stock"; bossStock.value = "RB 9";
      module Geometry.Operations.AssignMaterial bossAlloy;
      bossAlloy.solid = bossStock.solid; bossAlloy.material = "Aluminium 6061"; bossAlloy.colour = "#1f3b73";
      append bossAlloy.solid to bosses;
    }

    // ---- seatstay bridge: a 12 mm rod across the stays where they pass 367.5 mm from the axle (56.6 deg up), just above the rear
    //      mudguard's mount boss, coped to both stays and drilled 5.5 mm along that radius for the guard's bolt
    let Real bridgeAt = 0.45;
    let Length brx = (stx + (bbx - stx) * 0.15) + ((stx * 0.45) - (stx + (bbx - stx) * 0.15)) * bridgeAt;
    let Length brz = (stz + (bbz - stz) * 0.15) + ((stz * 0.45) - (stz + (bbz - stz) * 0.15)) * bridgeAt;
    let Length bry = 0.011 m + (0.06 m - 0.011 m) * bridgeAt;
    module Geometry.Points.PointXYZ bridgeLeft;
    bridgeLeft.x = brx; bridgeLeft.y = 0 m - bry; bridgeLeft.z = brz;
    module Geometry.Points.PointXYZ bridgeRight;
    bridgeRight.x = brx; bridgeRight.y = bry; bridgeRight.z = brz;
    module Geometry.Curves.TwoPointLine bridgeAxis;
    bridgeAxis.startPoint = bridgeLeft.point; bridgeAxis.endPoint = bridgeRight.point;
    module Geometry.Solids.Cylinder bridgeRod;
    bridgeRod.axis = bridgeAxis.line; bridgeRod.radius = 0.006 m;
    module Collections.Math.SquareRootReal bridgeRadius;
    bridgeRadius.value = (brx / 1 m) * (brx / 1 m) + (brz / 1 m) * (brz / 1 m);
    module Geometry.Points.PointXYZ boltIn;
    boltIn.x = brx * (1 - 0.01 / bridgeRadius.root); boltIn.y = 0 m; boltIn.z = brz * (1 - 0.01 / bridgeRadius.root);
    module Geometry.Points.PointXYZ boltOut;
    boltOut.x = brx * (1 + 0.01 / bridgeRadius.root); boltOut.y = 0 m; boltOut.z = brz * (1 + 0.01 / bridgeRadius.root);
    module Geometry.Curves.TwoPointLine guardBoltAxis;
    guardBoltAxis.startPoint = boltIn.point; guardBoltAxis.endPoint = boltOut.point;
    module Geometry.Solids.Cylinder guardBoltHole;
    guardBoltHole.axis = guardBoltAxis.line; guardBoltHole.radius = 0.00275 m;
    module Geometry.Boolean.BooleanDifference bridge;
    bridge.target = bridgeRod.solid; bridge.tool = guardBoltHole.solid; bridge.tools = seatStayOutsides;

    // ---- members: each tube and plate of the weldment, named and given its stock for the cut list
    module Geometry.Boolean.BooleanDifference seatTubeDrilled;
    seatTubeDrilled.target = seatTube.solid; seatTubeDrilled.tool = wallHoles[2]; seatTubeDrilled.tools = [wallHoles[3]];
    module Geometry.Boolean.BooleanDifference downTubeDrilled;
    downTubeDrilled.target = downTube.solid; downTubeDrilled.tool = wallHoles[0]; downTubeDrilled.tools = [wallHoles[1]];
    let List<Solid> raw = [headTube.solid, seatTubeDrilled.solid, bbShell.solid, topTube.solid, downTubeDrilled.solid, leftDropout.solid, rightDropout.solid,
      chainStays[0], chainStays[1], seatStays[0], seatStays[1]];
    let List<String> names = ["Head tube", "Seat tube", "BB shell", "Top tube", "Down tube", "Dropout L", "Dropout R",
      "Chainstay L", "Chainstay R", "Seatstay L", "Seatstay R", "Bottle boss DT1", "Bottle boss DT2", "Bottle boss ST1", "Bottle boss ST2",
      "Seatstay bridge"];
    let List<String> stocks = ["Tube 45 x 1.6", "Tube 33 x 2.9", "Tube 42 x 3.6", "Tube 29 x 1.2", "Tube 42 x 1.2", "PL 6", "PL 6",
      "Tube 16 x 1.2", "Tube 16 x 1.2", "Tube 15 x 1.2", "Tube 15 x 1.2"];
    // the members' places in solids (they come first, in the order of raw, then the four bosses, then the bridge): the outputs above
    let Integer headTubeIndex = 0;
    let Integer seatTubeIndex = 1;
    let Integer bbShellIndex = 2;
    let Integer topTubeIndex = 3;
    let Integer downTubeIndex = 4;
    let Integer leftDropoutIndex = 5;
    let Integer rightDropoutIndex = 6;
    let Integer firstBottleBossIndex = 11;
    let Integer seatstayBridgeIndex = 15;
    let List<Solid> members = [];
    for each i in range(11) {
      module Geometry.Operations.SetProperty named;
      named.solid = raw[i]; named.name = "Name"; named.value = names[i];
      module Geometry.Operations.SetProperty stocked;
      stocked.solid = named.solid; stocked.name = "Stock"; stocked.value = stocks[i];
      module Geometry.Operations.AssignMaterial alloy;
      alloy.solid = stocked.solid; alloy.material = "Aluminium 6061"; alloy.colour = "#1f3b73";
      append alloy.solid to members;
    }
    for each b in bosses { append b to members; }
    module Geometry.Operations.SetProperty bridgeName;
    bridgeName.solid = bridge.solid; bridgeName.name = "Name"; bridgeName.value = "Seatstay bridge";
    module Geometry.Operations.SetProperty bridgeStock;
    bridgeStock.solid = bridgeName.solid; bridgeStock.name = "Stock"; bridgeStock.value = "RB 12";
    module Geometry.Operations.AssignMaterial bridgeAlloy;
    bridgeAlloy.solid = bridgeStock.solid; bridgeAlloy.material = "Aluminium 6061"; bridgeAlloy.colour = "#1f3b73";
    append bridgeAlloy.solid to members;

    // ---- welds: a TIG fillet at every joint, found from where the members touch (indexes into members above)
    let List<Integer> fromMember = [3, 3, 4, 4, 1, 7, 8, 9, 10, 7, 8, 9, 10, 11, 12, 13, 14, 15, 15];
    let List<Integer> toMember = [0, 1, 0, 2, 2, 2, 2, 1, 1, 5, 6, 5, 6, 4, 4, 1, 1, 9, 10];
    let List<Solid> welds = [];
    for each j in range(19) {
      module Geometry.Weldments.WeldAtContact weld;
      weld.solidA = members[fromMember[j]]; weld.solidB = members[toMember[j]];
      weld.size = inputs.weldSize; weld.process = "TIG"; weld.material = "Aluminium 6061"; weld.colour = "#1f3b73";   // painted over with the frame
      for each bead in weld.beads {
        module Geometry.Operations.SetProperty beadName;
        beadName.solid = bead; beadName.name = "Name"; beadName.value = "Weld " + names[fromMember[j]] + " to " + names[toMember[j]];
        append beadName.solid to welds;
      }
    }

    let List<Solid> solids = [];
    for each m in members { append m to solids; }
    for each w in welds { append w to solids; }
  }
}

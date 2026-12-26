MT Wheel {
  // A part of the RoadBike: drawn with the hub centre on the origin and the axle along Y (+Y is the drive side). Used for both wheels.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A 700C disc-brake road wheel without its tyre (Tyre.mt), as its real pieces: a hooked, hollow aluminium rim (21 mm outside, 17.8 mm between the hooks, 30 mm deep) drilled for its nipples and the valve; a hub turned in steps round the 12 mm thru-axle bore (end caps, a six-bolt rotor mount, two spoke flanges drilled on a 50 mm circle, on the rear a 34.6 mm freehub body); 24 stainless spokes of 2 mm laced two-cross, 12 a side, each with its head in the flange, a J-bend and a brass nipple through the rim; a 160 mm rotor with six windows, a drilled braking band and six bolts on the 44 mm circle (ISO six-bolt); a Presta valve; and on the rear an 11-28 ten-speed cassette with its lockring. hubWidth is the over-locknut width (100 mm front, 142 mm rear). Bodies, in order: rim, hub, rotor, valve, the cassette (rear only), then spokes and nipples."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Length radius domain [0.25 m,0.4 m] default 0.34 m;
    parameter Length tyreWidth domain [0.02 m,0.05 m] default 0.028 m;
    parameter Length hubWidth domain [0.09 m,0.15 m] default 0.1 m;
    parameter Length flangeLeft domain [-0.06 m,-0.015 m] default -0.035 m;
    parameter Length flangeRight domain [0.015 m,0.06 m] default 0.035 m;
    parameter Length rotorInset domain [0.005 m,0.025 m] default 0.008 m;
    parameter Integer cogs domain [0,10] default 0;
  }

  steps {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Planes.StandardPlane wheelPlane;
    wheelPlane.orientation = "XZ";
    let Length beadSeat = inputs.radius - inputs.tyreWidth;      // the rim bed, where the tyre's beads sit
    let Length hookTop = beadSeat + 0.006 m;                      // the top of the rim's two hooks: the tyre stands on them
    let Length rimIn = beadSeat - 0.03 m;                         // the rim's face toward the hub
    let Length halfHub = inputs.hubWidth * 0.5;
    let Length rotorFace = inputs.rotorInset - halfHub;           // y of the rotor's inner face (it is 1.8 mm thick, outward of it)
    let Length holeCircle = 0.025 m;                              // the spoke holes' circle in each flange (50 mm across)
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m; centre.y = 0 m; centre.z = 0 m;
    module Geometry.Points.PointXYZ axleEndA;
    axleEndA.x = 0 m; axleEndA.y = -0.1 m; axleEndA.z = 0 m;
    module Geometry.Points.PointXYZ axleEndB;
    axleEndB.x = 0 m; axleEndB.y = 0.1 m; axleEndB.z = 0 m;
    module Geometry.Curves.TwoPointLine axle;
    axle.startPoint = axleEndA.point; axle.endPoint = axleEndB.point;

    // ---- rim: a hollow box 21 mm wide and 30 mm deep under the bed, a hook standing 6 mm either side of the bed (17.8 mm between them),
    //      0.9 mm walls; drilled for 24 nipples and the valve
    module Geometry.Sketches.Sketch rimSection;
    rimSection.plane = side.plane;
    rimSection.entities = [
      "point a -10.5mm 318mm", "point b -10.5mm 302mm", "point c -6mm 282mm", "point d 6mm 282mm", "point e 10.5mm 302mm",
      "point f 10.5mm 318mm", "point g 8.9mm 318mm", "point h 8.9mm 312mm", "point i -8.9mm 312mm", "point j -8.9mm 318mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h i",
      "line l9 i j", "line l10 j a",
      "point p -9.4mm 310.9mm", "point q -9.4mm 302.3mm", "point r -5.3mm 283.1mm", "point s 5.3mm 283.1mm", "point t 9.4mm 302.3mm",
      "point u 9.4mm 310.9mm",
      "line m1 p q", "line m2 q r", "line m3 r s", "line m4 s t", "line m5 t u", "line m6 u p",
      "dim dx O a -10.5mm", "dim dx O b -10.5mm", "dim dx O c -6mm", "dim dx O d 6mm", "dim dx O e 10.5mm", "dim dx O f 10.5mm",
      "dim dx O g 8.9mm", "dim dx O h 8.9mm", "dim dx O i -8.9mm", "dim dx O j -8.9mm",
      "dim dx O p -9.6mm", "dim dx O q -9.6mm", "dim dx O r -5.4mm", "dim dx O s 5.4mm", "dim dx O t 9.6mm", "dim dx O u 9.6mm",
      "dim dy O a #0", "dim dy O f #0", "dim dy O g #0", "dim dy O j #0", "dim dy O h #1", "dim dy O i #1",
      "dim dy O b #2", "dim dy O e #2", "dim dy O c #3", "dim dy O d #3",
      "dim dy O p #4", "dim dy O u #4", "dim dy O q #5", "dim dy O t #5", "dim dy O r #6", "dim dy O s #6"
    ];
    rimSection.dimensions = [hookTop, beadSeat, beadSeat - 0.01 m, rimIn, beadSeat - 0.0009 m, beadSeat - 0.0098 m, rimIn + 0.0009 m];
    module Geometry.Solids.RevolveProfile rimTurned;
    rimTurned.profile = rimSection.profile; rimTurned.axis = axle.line; rimTurned.angle = 360 deg;
    // nipple holes: 4.6 mm, through the inner wall, every 15 degrees; the valve hole 6.6 mm through both walls, half way between two
    module Geometry.Points.PointXYZ nippleHoleBase;
    nippleHoleBase.x = rimIn - 0.002 m; nippleHoleBase.y = 0 m; nippleHoleBase.z = 0 m;
    module Geometry.Solids.CylinderAt nippleHole;
    nippleHole.base = nippleHoleBase.point; nippleHole.direction = "X"; nippleHole.height = 0.005 m; nippleHole.radius = 0.0023 m;
    module Geometry.Operations.CircularPattern nippleHoles;
    nippleHoles.solid = nippleHole.solid; nippleHoles.axis = axle.line; nippleHoles.count = 24;
    let Angle valveAngle = 7.5 deg;
    module Geometry.Points.PointXYZ valveHoleBase;
    valveHoleBase.x = (rimIn - 0.002 m) * cos(valveAngle); valveHoleBase.y = 0 m; valveHoleBase.z = (rimIn - 0.002 m) * sin(valveAngle);
    module Geometry.Solids.CylinderAt valveHole;
    valveHole.base = valveHoleBase.point; valveHole.direction = "vector"; valveHole.dx = cos(valveAngle); valveHole.dy = 0; valveHole.dz = sin(valveAngle);
    valveHole.height = 0.034 m; valveHole.radius = 0.0033 m;
    let List<Solid> rimDrills = [];
    for each drill in nippleHoles.solids { append drill to rimDrills; }
    module Geometry.Boolean.BooleanDifference rimDrilled;
    rimDrilled.target = rimTurned.solid; rimDrilled.tool = valveHole.solid; rimDrilled.tools = rimDrills;
    module Geometry.Operations.AssignMaterial rimAl;
    rimAl.solid = rimDrilled.solid; rimAl.material = "Aluminium 6061"; rimAl.colour = "#1b1c1e"; rimAl.finish = "anodised";
    module Geometry.Operations.SetProperty rim;
    rim.solid = rimAl.solid; rim.name = "Name"; rim.value = "Rim 700C 21 mm";

    // ---- hub: turned steps on a 19 mm core, bored 12 mm for the thru-axle: left end cap, rotor mount (54 mm, its face the rotor's seat),
    //      neck, two 56 mm flanges 3 mm thick, the body between them, and on the right a neck (front) or the freehub body (rear)
    let Length cassetteStart = halfHub - 0.03955 m;
    let Length cassetteEnd = halfHub - 0.03955 m + 9 * 0.00395 m + 0.0018 m;
    let Boolean rear = inputs.cogs > 0;
    let List<Length> stepFrom = [0 m - halfHub, rotorFace, rotorFace + 0.005 m, inputs.flangeLeft - 0.0015 m, inputs.flangeLeft + 0.0015 m,
      inputs.flangeRight - 0.0015 m, inputs.flangeRight + 0.0015 m];
    let List<Length> stepTo = [halfHub, rotorFace + 0.005 m, inputs.flangeLeft - 0.0015 m, inputs.flangeLeft + 0.0015 m,
      inputs.flangeRight - 0.0015 m, inputs.flangeRight + 0.0015 m, (if rear then cassetteEnd else halfHub - 0.006 m)];
    let List<Length> stepRadius = [0.0095 m, 0.027 m, 0.014 m, 0.028 m, 0.015 m, 0.028 m, (if rear then 0.0173 m else 0.012 m)];
    let List<Solid> hubSteps = [];
    for each k in range(7) {
      module Geometry.Points.PointXYZ stepBase;
      stepBase.x = 0 m; stepBase.y = stepFrom[k]; stepBase.z = 0 m;
      module Geometry.Solids.CylinderAt step;
      step.base = stepBase.point; step.direction = "Y"; step.height = stepTo[k] - stepFrom[k]; step.radius = stepRadius[k];
      append step.solid to hubSteps;
    }
    module Geometry.Boolean.BooleanUnion hubTurned;
    hubTurned.target = hubSteps[0]; hubTurned.tool = hubSteps[1];
    hubTurned.tools = [hubSteps[2], hubSteps[3], hubSteps[4], hubSteps[5], hubSteps[6]];
    // the axle bore, and 12 spoke holes of 2.6 mm in each flange (the right flange's half a step round from the left's)
    module Geometry.Points.PointXYZ boreBase;
    boreBase.x = 0 m; boreBase.y = 0 m - halfHub - 0.001 m; boreBase.z = 0 m;
    module Geometry.Solids.CylinderAt axleBore;
    axleBore.base = boreBase.point; axleBore.direction = "Y"; axleBore.height = inputs.hubWidth + 0.002 m; axleBore.radius = 0.006 m;
    module Geometry.Points.PointXYZ leftHoleBase;
    leftHoleBase.x = holeCircle; leftHoleBase.y = inputs.flangeLeft - 0.003 m; leftHoleBase.z = 0 m;
    module Geometry.Solids.CylinderAt leftHole;
    leftHole.base = leftHoleBase.point; leftHole.direction = "Y"; leftHole.height = 0.006 m; leftHole.radius = 0.0013 m;
    module Geometry.Operations.CircularPattern leftHoles;
    leftHoles.solid = leftHole.solid; leftHoles.axis = axle.line; leftHoles.count = 12;
    module Geometry.Points.PointXYZ rightHoleBase;
    rightHoleBase.x = holeCircle * cos(15 deg); rightHoleBase.y = inputs.flangeRight - 0.003 m; rightHoleBase.z = holeCircle * sin(15 deg);
    module Geometry.Solids.CylinderAt rightHole;
    rightHole.base = rightHoleBase.point; rightHole.direction = "Y"; rightHole.height = 0.006 m; rightHole.radius = 0.0013 m;
    module Geometry.Operations.CircularPattern rightHoles;
    rightHoles.solid = rightHole.solid; rightHoles.axis = axle.line; rightHoles.count = 12;
    let List<Solid> hubDrills = [];
    for each drill in leftHoles.solids { append drill to hubDrills; }
    for each drill in rightHoles.solids { append drill to hubDrills; }
    module Geometry.Boolean.BooleanDifference hubBored;
    hubBored.target = hubTurned.solid; hubBored.tool = axleBore.solid; hubBored.tools = hubDrills;
    module Geometry.Operations.AssignMaterial hubAl;
    hubAl.solid = hubBored.solid; hubAl.material = "Aluminium 6061"; hubAl.colour = "#2b2c30"; hubAl.finish = "anodised";
    module Geometry.Operations.SetProperty hub;
    hub.solid = hubAl.solid; hub.name = "Name"; hub.value = if rear then "Rear hub 12x142 six-bolt" else "Front hub 12x100 six-bolt";

    // ---- rotor: 160 mm, 1.8 mm thick, on the hub's mount: six windows, a drilled braking band, six M5 bolts on the 44 mm circle
    module Geometry.Planes.OffsetPlane rotorPlane;
    rotorPlane.plane = wheelPlane.plane; rotorPlane.distance = halfHub - inputs.rotorInset;
    module Geometry.Sketches.Sketch rotorOutline;
    rotorOutline.plane = rotorPlane.plane;
    rotorOutline.entities = [
      "circle disc O 80mm", "circle bore O 10mm",
      "point b1 22mm 0mm", "point b2 11mm 19.053mm", "point b3 -11mm 19.053mm",
      "point b4 -22mm 0mm", "point b5 -11mm -19.053mm", "point b6 11mm -19.053mm",
      "circle n1 b1 2.7mm", "circle n2 b2 2.7mm", "circle n3 b3 2.7mm", "circle n4 b4 2.7mm", "circle n5 b5 2.7mm", "circle n6 b6 2.7mm",
      "point w1 38.971mm 22.5mm", "point w2 0mm 45mm", "point w3 -38.971mm 22.5mm",
      "point w4 -38.971mm -22.5mm", "point w5 0mm -45mm", "point w6 38.971mm -22.5mm",
      "circle k1 w1 17.5mm", "circle k2 w2 17.5mm", "circle k3 w3 17.5mm", "circle k4 w4 17.5mm", "circle k5 w5 17.5mm", "circle k6 w6 17.5mm",
      "point h1 69.547mm 18.635mm", "point h2 50.912mm 50.912mm", "point h3 18.635mm 69.547mm",
      "point h4 -18.635mm 69.547mm", "point h5 -50.912mm 50.912mm", "point h6 -69.547mm 18.635mm",
      "point h7 -69.547mm -18.635mm", "point h8 -50.912mm -50.912mm", "point h9 -18.635mm -69.547mm",
      "point h10 18.635mm -69.547mm", "point h11 50.912mm -50.912mm", "point h12 69.547mm -18.635mm",
      "circle d1 h1 2.5mm", "circle d2 h2 2.5mm", "circle d3 h3 2.5mm", "circle d4 h4 2.5mm", "circle d5 h5 2.5mm", "circle d6 h6 2.5mm",
      "circle d7 h7 2.5mm", "circle d8 h8 2.5mm", "circle d9 h9 2.5mm", "circle d10 h10 2.5mm", "circle d11 h11 2.5mm", "circle d12 h12 2.5mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile rotorDisc;
    rotorDisc.profile = rotorOutline.profile; rotorDisc.plane = rotorPlane.plane; rotorDisc.distance = 0.0018 m;
    // the six bolts: an M5 shank through the rotor into the mount's hole place, a 9 mm button head 2.2 mm proud of the rotor
    module Geometry.Points.PointXYZ boltHeadBase;
    boltHeadBase.x = 0.022 m; boltHeadBase.y = rotorFace - 0.0018 m; boltHeadBase.z = 0 m;
    module Geometry.Solids.CylinderAt boltHead;
    boltHead.base = boltHeadBase.point; boltHead.direction = "Y"; boltHead.height = -0.0022 m; boltHead.radius = 0.0045 m;
    module Geometry.Operations.CircularPattern boltHeads;
    boltHeads.solid = boltHead.solid; boltHeads.axis = axle.line; boltHeads.count = 6;
    let List<Solid> boltHeadList = [];
    for each head in boltHeads.solids { append head to boltHeadList; }
    module Geometry.Boolean.BooleanUnion rotorBolted;
    rotorBolted.target = rotorDisc.solid; rotorBolted.tool = boltHeadList[0];
    rotorBolted.tools = [boltHeadList[1], boltHeadList[2], boltHeadList[3], boltHeadList[4], boltHeadList[5]];
    module Geometry.Operations.AssignMaterial rotorSteel;
    rotorSteel.solid = rotorBolted.solid; rotorSteel.material = "Stainless Steel 410"; rotorSteel.colour = "#b4b8be";
    module Geometry.Operations.SetProperty rotor;
    rotor.solid = rotorSteel.solid; rotor.name = "Name"; rotor.value = "Brake rotor 160 mm six-bolt";

    // ---- valve: a 6 mm Presta stem from under the tyre through the rim, 34 mm proud of it, with its lock nut on the rim and a cap
    module Geometry.Points.PointXYZ valveTop;
    valveTop.x = (beadSeat - 0.0004 m) * cos(valveAngle); valveTop.y = 0 m; valveTop.z = (beadSeat - 0.0004 m) * sin(valveAngle);
    module Geometry.Solids.CylinderAt valveStem;
    valveStem.base = valveTop.point; valveStem.direction = "vector"; valveStem.dx = 0 - cos(valveAngle); valveStem.dy = 0; valveStem.dz = 0 - sin(valveAngle);
    valveStem.height = 0.0636 m; valveStem.radius = 0.003 m;
    module Geometry.Points.PointXYZ nutSeat;
    nutSeat.x = rimIn * cos(valveAngle); nutSeat.y = 0 m; nutSeat.z = rimIn * sin(valveAngle);
    module Geometry.Solids.CylinderAt valveNut;
    valveNut.base = nutSeat.point; valveNut.direction = "vector"; valveNut.dx = 0 - cos(valveAngle); valveNut.dy = 0; valveNut.dz = 0 - sin(valveAngle);
    valveNut.height = 0.003 m; valveNut.radius = 0.005 m;
    module Geometry.Points.PointXYZ capStart;
    capStart.x = (rimIn - 0.024 m) * cos(valveAngle); capStart.y = 0 m; capStart.z = (rimIn - 0.024 m) * sin(valveAngle);
    module Geometry.Solids.CylinderAt valveCap;
    valveCap.base = capStart.point; valveCap.direction = "vector"; valveCap.dx = 0 - cos(valveAngle); valveCap.dy = 0; valveCap.dz = 0 - sin(valveAngle);
    valveCap.height = 0.012 m; valveCap.radius = 0.004 m;
    module Geometry.Boolean.BooleanUnion valveJoined;
    valveJoined.target = valveStem.solid; valveJoined.tool = valveNut.solid; valveJoined.tools = [valveCap.solid];
    module Geometry.Operations.AssignMaterial valveBrass;
    valveBrass.solid = valveJoined.solid; valveBrass.material = "Brass"; valveBrass.colour = "#2a2a2c";
    module Geometry.Operations.SetProperty valve;
    valve.solid = valveBrass.solid; valve.name = "Name"; valve.value = "Presta valve 60 mm";

    let List<Solid> bodies = [rim.solid, hub.solid, rotor.solid, valve.solid];

    // ---- cassette (rear only): 11-28 ten-speed on the freehub, largest cog inboard, 3.95 mm apart (10-speed pitch), the 19-tooth cog
    //      centred on the 44.2 mm chainline; the cogs are joined by their spacers into one body, with the lockring outside the 11
    if rear {
      module Geometry.Points.PointXYZ spacerBase;
      spacerBase.x = 0 m; spacerBase.y = cassetteStart; spacerBase.z = 0 m;
      module Geometry.Solids.CylinderAt spacers;
      spacers.base = spacerBase.point; spacers.direction = "Y"; spacers.height = cassetteEnd - cassetteStart; spacers.radius = 0.0182 m;
      let List<Solid> cogList = [];
      for each c in range(inputs.cogs) {
        module Geometry.Solids.Sprocket cog;
        let Integer cogTeeth = if c == 0 then 28 else (if c == 1 then 24 else (if c == 2 then 21 else (if c == 3 then 19 else (if c == 4 then 17 else (if c == 5 then 15 else (if c == 6 then 14 else (if c == 7 then 13 else (if c == 8 then 12 else 11))))))));
        let Length pitchRadius = cogTeeth * 0.00202 m;
        cog.cy = cassetteStart + c * 0.00395 m;
        cog.teeth = cogTeeth;
        cog.rootRadius = pitchRadius - 0.0039 m; cog.tipRadius = pitchRadius + 0.0024 m; cog.thickness = 0.0016 m;
        cog.boreRadius = 0.0175 m; cog.material = "Steel";
        append cog.solid to cogList;
      }
      module Geometry.Boolean.BooleanUnion cassetteJoined;
      cassetteJoined.target = spacers.solid; cassetteJoined.tool = cogList[0]; cassetteJoined.tools = cogList;
      module Geometry.Points.PointXYZ freehubBase;
      freehubBase.x = 0 m; freehubBase.y = cassetteStart - 0.001 m; freehubBase.z = 0 m;
      module Geometry.Solids.CylinderAt freehubBore;
      freehubBore.base = freehubBase.point; freehubBore.direction = "Y"; freehubBore.height = cassetteEnd - cassetteStart + 0.002 m; freehubBore.radius = 0.0175 m;
        // lightening holes in the five largest cogs, between a 21 mm land round the freehub and 3 mm inside the tooth roots
      let List<Solid> cogHoles = [];
      let List<Integer> holeCount = [6, 7, 9, 10, 12];
      let List<Integer> holeTeeth = [28, 24, 21, 19, 17];
      for each c in range(5) {
        let Length landOut = holeTeeth[c] * 0.00202 m - 0.0039 m - 0.003 m;
        let Length holeR = (landOut - 0.021 m) * 0.5;
        let Length holeAt = (landOut + 0.021 m) * 0.5;
        for each j in range(holeCount[c]) {
          module Geometry.Points.PointXYZ holeBase;
          holeBase.x = holeAt * cos(j * 360 deg / holeCount[c]); holeBase.y = cassetteStart + c * 0.00395 m - 0.0019 m;
          holeBase.z = holeAt * sin(j * 360 deg / holeCount[c]);
          module Geometry.Solids.CylinderAt cogHole;
          cogHole.base = holeBase.point; cogHole.direction = "Y"; cogHole.height = 0.0038 m; cogHole.radius = holeR;
          append cogHole.solid to cogHoles;
        }
      }
    module Geometry.Boolean.BooleanDifference cassetteBored;
      cassetteBored.target = cassetteJoined.solid; cassetteBored.tool = freehubBore.solid; cassetteBored.tools = cogHoles;
      // lockring: 38 mm across, 1.8 mm thick, on the freehub's end round the end cap
      module Geometry.Solids.HollowTube lockring;
      lockring.x1 = 0 m; lockring.y1 = cassetteEnd; lockring.z1 = 0 m; lockring.x2 = 0 m; lockring.y2 = cassetteEnd + 0.0018 m; lockring.z2 = 0 m;
      lockring.radius = 0.019 m; lockring.wall = 0.009 m; lockring.material = "Steel";
      module Geometry.Boolean.BooleanUnion cassetteLocked;
      cassetteLocked.target = cassetteBored.solid; cassetteLocked.tool = lockring.solid;
      module Geometry.Operations.AssignMaterial cassetteSteel;
      cassetteSteel.solid = cassetteLocked.solid; cassetteSteel.material = "Steel"; cassetteSteel.colour = "#a9adb3";
      module Geometry.Operations.SetProperty cassette;
      cassette.solid = cassetteSteel.solid; cassette.name = "Name"; cassette.value = "Cassette 11-28 ten-speed";
      append cassette.solid to bodies;
    }

    // ---- spokes: 12 a side, two-cross. In each flange every other spoke has its head outside and trails (it reaches the rim 60 degrees
    //      on), the ones between have their heads inside and lead (60 degrees back). Each is one bent rod: head, through the flange's hole,
    //      a J-bend 4.5 mm past the flange, then straight to its nipple. The nipple is a 4 mm brass sleeve, 14 mm long, its top 2 mm
    //      inside the rim. One spoke and nipple of each kind is drawn, then copied six times round the axle.
    let List<Length> flangeY = [inputs.flangeLeft, inputs.flangeLeft, inputs.flangeRight, inputs.flangeRight];
    let List<Real> outward = [-1, -1, 1, 1];
    let List<Real> headSide = [1, -1, 1, -1];                 // 1: head outside the flange (trailing); -1: head inside (leading)
    let List<Angle> hubAngle = [0 deg, 30 deg, 15 deg, 45 deg];
    let List<Angle> rimAngle = [60 deg, -30 deg, 75 deg, -15 deg];
    for each k in range(4) {
      let Length hx = holeCircle * cos(hubAngle[k]);
      let Length hz = holeCircle * sin(hubAngle[k]);
      let Length headY = flangeY[k] + outward[k] * headSide[k] * 0.0025 m;
      let Length bendY = flangeY[k] - outward[k] * headSide[k] * 0.0045 m;
      let Length rx = (rimIn + 0.002 m) * cos(rimAngle[k]);
      let Length rz = (rimIn + 0.002 m) * sin(rimAngle[k]);
      let Length run = hypot(hypot(rx - hx, rz - hz), bendY);
      let Real ux = (hx - rx) / run;
      let Real uy = bendY / run;
      let Real uz = (hz - rz) / run;
      module Geometry.Points.PointXYZ headPoint;
      headPoint.x = hx; headPoint.y = headY; headPoint.z = hz;
      module Geometry.Points.PointXYZ bendPoint;
      bendPoint.x = hx; bendPoint.y = bendY; bendPoint.z = hz;
      module Geometry.Points.PointXYZ nippleTop;
      nippleTop.x = rx; nippleTop.y = 0 m; nippleTop.z = rz;
      module Geometry.Points.PointXYZ nippleMouth;
      nippleMouth.x = rx + 0.014 m * ux; nippleMouth.y = 0.014 m * uy; nippleMouth.z = rz + 0.014 m * uz;
      module Geometry.Weldments.BentTube rod;
      rod.points = [headPoint.point, bendPoint.point, nippleMouth.point];
      rod.diameter = 0.002 m; rod.wall = 0 m; rod.radius = 0.0022 m; rod.material = "Stainless Steel 304"; rod.colour = "#c4c7cc";
      module Geometry.Solids.CylinderAt spokeHead;
      spokeHead.base = headPoint.point; spokeHead.direction = "Y"; spokeHead.height = outward[k] * headSide[k] * 0.0008 m; spokeHead.radius = 0.0019 m;
      module Geometry.Boolean.BooleanUnion headed;
      headed.target = rod.solid; headed.tool = spokeHead.solid;
      module Geometry.Operations.SetProperty spoke;
      spoke.solid = headed.solid; spoke.name = "Name"; spoke.value = "Spoke 2.0 mm J-bend";
      module Geometry.Operations.CircularPattern spokeRing;
      spokeRing.solid = spoke.solid; spokeRing.axis = axle.line; spokeRing.count = 6;
      for each piece in spokeRing.solids { append piece to bodies; }
      module Geometry.Solids.CylinderAt nippleSleeve;
      nippleSleeve.base = nippleTop.point; nippleSleeve.direction = "vector"; nippleSleeve.dx = ux; nippleSleeve.dy = uy; nippleSleeve.dz = uz;
      nippleSleeve.height = 0.014 m; nippleSleeve.radius = 0.002 m;
      module Geometry.Operations.AssignMaterial nippleBrass;
      nippleBrass.solid = nippleSleeve.solid; nippleBrass.material = "Brass"; nippleBrass.colour = "#b9bcc2";
      module Geometry.Operations.SetProperty nipple;
      nipple.solid = nippleBrass.solid; nipple.name = "Name"; nipple.value = "Spoke nipple 14 mm";
      module Geometry.Operations.CircularPattern nippleRing;
      nippleRing.solid = nipple.solid; nippleRing.axis = axle.line; nippleRing.count = 6;
      for each piece in nippleRing.solids { append piece to bodies; }
    }
  }
}

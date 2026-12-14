MT Wheel {
  // A part of the RoadBike: drawn with the hub centre on the origin and the axle along Y (+Y is the drive side). Used for both wheels.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 700C disc-brake road wheel without its tyre (Tyre.mt): a revolved rim section, a revolved hub with two spoke flanges bored for a 12 mm thru-axle (ThruAxle.mt), radial spokes from each flange to the rim, a drilled 160 mm rotor on the left, and on the rear an 11-28 ten-speed cassette on the right. hubWidth is the over-locknut width (100 mm front, 142 mm rear)."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.wheel.solid;
  }

  configuration {
    parameter Length radius domain [0.25 m,0.4 m] default 0.34 m;
    parameter Length tyreWidth domain [0.02 m,0.05 m] default 0.028 m;
    parameter Length hubWidth domain [0.09 m,0.15 m] default 0.1 m;
    parameter Length flangeLeft domain [-0.06 m,-0.015 m] default -0.035 m;
    parameter Length flangeRight domain [0.015 m,0.06 m] default 0.035 m;
    parameter Length rotorInset domain [0.005 m,0.025 m] default 0.008 m;
    parameter Integer spokes domain [8,18] default 12;
    parameter Integer cogs domain [0,10] default 0;
  }

  algorithm {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Planes.StandardPlane wheelPlane;
    wheelPlane.orientation = "XZ";
    let Length beadSeat = inputs.radius - inputs.tyreWidth;
    let Length halfHub = inputs.hubWidth * 0.5;

    // rim: a hollow 21 mm wide, 30 mm deep section (1.2 mm walls) revolved round the axle, its bead seat on the inside of the tyre
    module Geometry.Sketches.Sketch rimSection;
    rimSection.plane = side.plane;
    rimSection.entities = [
      "point a -10.5mm 315mm", "point b -10.5mm 305mm", "point c -6mm 285mm",
      "point d 6mm 285mm", "point e 10.5mm 305mm", "point f 10.5mm 315mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a",
      "dim dx O a -10.5mm", "dim dx O b -10.5mm", "dim dx O c -6mm", "dim dx O d 6mm", "dim dx O e 10.5mm", "dim dx O f 10.5mm",
      "dim dy O a #0", "dim dy O f #0", "dim dy O b #1", "dim dy O e #1", "dim dy O c #2", "dim dy O d #2",
      "offset cavity -1.2mm l1 l2 l3 l4 l5 l6"
    ];
    rimSection.dimensions = [beadSeat, beadSeat - 0.01 m, beadSeat - 0.03 m];
    module Geometry.Points.PointXYZ axleEndA;
    axleEndA.x = 0 m; axleEndA.y = -0.1 m; axleEndA.z = 0 m;
    module Geometry.Points.PointXYZ axleEndB;
    axleEndB.x = 0 m; axleEndB.y = 0.1 m; axleEndB.z = 0 m;
    module Geometry.Curves.TwoPointLine axle;
    axle.startPoint = axleEndA.point; axle.endPoint = axleEndB.point;
    module Geometry.Solids.RevolveProfile rimTurned;
    rimTurned.profile = rimSection.profile; rimTurned.axis = axle.line; rimTurned.angle = 360 deg;
    module Geometry.Operations.AssignMaterial rim;
    rim.solid = rimTurned.solid; rim.material = "Aluminium 6061"; rim.colour = "#1b1c1e";

    // hub: end caps, two 28 mm flanges and a 17 mm body, revolved round the 12 mm axle bore
    module Geometry.Sketches.Sketch hubSection;
    hubSection.plane = side.plane;
    hubSection.entities = [
      "point p1 -50mm 6mm", "point p2 -50mm 12mm", "point p3 -36.5mm 12mm", "point p4 -36.5mm 28mm",
      "point p5 -33.5mm 28mm", "point p6 -33.5mm 17mm", "point p7 33.5mm 17mm", "point p8 33.5mm 28mm",
      "point p9 36.5mm 28mm", "point p10 36.5mm 12mm", "point p11 50mm 12mm", "point p12 50mm 6mm",
      "line s1 p1 p2", "line s2 p2 p3", "line s3 p3 p4", "line s4 p4 p5", "line s5 p5 p6", "line s6 p6 p7",
      "line s7 p7 p8", "line s8 p8 p9", "line s9 p9 p10", "line s10 p10 p11", "line s11 p11 p12", "line s12 p12 p1",
      "dim dx O p1 #0", "dim dx O p2 #0", "dim dx O p3 #1", "dim dx O p4 #1", "dim dx O p5 #2", "dim dx O p6 #2",
      "dim dx O p7 #3", "dim dx O p8 #3", "dim dx O p9 #4", "dim dx O p10 #4", "dim dx O p11 #5", "dim dx O p12 #5",
      "dim dy O p1 6mm", "dim dy O p12 6mm", "dim dy O p2 12mm", "dim dy O p3 12mm", "dim dy O p10 12mm", "dim dy O p11 12mm",
      "dim dy O p4 28mm", "dim dy O p5 28mm", "dim dy O p8 28mm", "dim dy O p9 28mm", "dim dy O p6 17mm", "dim dy O p7 17mm"
    ];
    hubSection.dimensions = [0 m - halfHub, inputs.flangeLeft - 0.0015 m, inputs.flangeLeft + 0.0015 m,
      inputs.flangeRight - 0.0015 m, inputs.flangeRight + 0.0015 m, halfHub];
    module Geometry.Solids.RevolveProfile hubTurned;
    hubTurned.profile = hubSection.profile; hubTurned.axis = axle.line; hubTurned.angle = 360 deg;
    module Geometry.Operations.AssignMaterial hub;
    hub.solid = hubTurned.solid; hub.material = "Aluminium 6061"; hub.colour = "#26272a";

    // spokes: one from each flange to the rim bed, patterned round the axle (the right ones half a step on)
    module Geometry.Points.PointXYZ leftHead;
    leftHead.x = 0 m; leftHead.y = inputs.flangeLeft; leftHead.z = 0.025 m;
    module Geometry.Points.PointXYZ rightHead;
    rightHead.x = 0 m; rightHead.y = inputs.flangeRight; rightHead.z = 0.025 m;
    module Geometry.Points.PointXYZ leftNipple;
    leftNipple.x = 0 m; leftNipple.y = -0.003 m; leftNipple.z = beadSeat - 0.027 m;
    module Geometry.Points.PointXYZ rightNipple;
    rightNipple.x = 0 m; rightNipple.y = 0.003 m; rightNipple.z = beadSeat - 0.027 m;
    module Geometry.Curves.TwoPointLine leftSpokeLine;
    leftSpokeLine.startPoint = leftHead.point; leftSpokeLine.endPoint = leftNipple.point;
    module Geometry.Curves.TwoPointLine rightSpokeLine;
    rightSpokeLine.startPoint = rightHead.point; rightSpokeLine.endPoint = rightNipple.point;
    module Geometry.Solids.Cylinder leftSpoke;
    leftSpoke.axis = leftSpokeLine.line; leftSpoke.radius = 0.001 m;
    module Geometry.Solids.Cylinder rightSpokeRaw;
    rightSpokeRaw.axis = rightSpokeLine.line; rightSpokeRaw.radius = 0.001 m;
    module Geometry.Operations.RotateSolid rightSpoke;
    rightSpoke.solid = rightSpokeRaw.solid; rightSpoke.axis = axle.line; rightSpoke.angle = 180 deg / inputs.spokes;
    module Geometry.Operations.CircularPattern leftSpokes;
    leftSpokes.solid = leftSpoke.solid; leftSpokes.axis = axle.line; leftSpokes.count = inputs.spokes;
    module Geometry.Operations.CircularPattern rightSpokes;
    rightSpokes.solid = rightSpoke.solid; rightSpokes.axis = axle.line; rightSpokes.count = inputs.spokes;

    // rotor: a 160 mm disc on the left end cap with six windows and a drilled braking band
    module Geometry.Planes.OffsetPlane rotorPlane;
    rotorPlane.plane = wheelPlane.plane; rotorPlane.distance = halfHub - inputs.rotorInset;
    module Geometry.Sketches.Sketch rotorOutline;
    rotorOutline.plane = rotorPlane.plane;
    rotorOutline.entities = [
      "circle disc O 80mm", "circle bore O 11.5mm",
      "point w1 40mm 0mm", "point w2 20mm 34.641mm", "point w3 -20mm 34.641mm",
      "point w4 -40mm 0mm", "point w5 -20mm -34.641mm", "point w6 20mm -34.641mm",
      "circle k1 w1 13mm", "circle k2 w2 13mm", "circle k3 w3 13mm", "circle k4 w4 13mm", "circle k5 w5 13mm", "circle k6 w6 13mm",
      "point h1 70mm 0mm", "point h2 49.497mm 49.497mm", "point h3 0mm 70mm", "point h4 -49.497mm 49.497mm",
      "point h5 -70mm 0mm", "point h6 -49.497mm -49.497mm", "point h7 0mm -70mm", "point h8 49.497mm -49.497mm",
      "circle d1 h1 3mm", "circle d2 h2 3mm", "circle d3 h3 3mm", "circle d4 h4 3mm",
      "circle d5 h5 3mm", "circle d6 h6 3mm", "circle d7 h7 3mm", "circle d8 h8 3mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile rotorDisc;
    rotorDisc.profile = rotorOutline.profile; rotorDisc.plane = rotorPlane.plane; rotorDisc.distance = 0.0018 m;
    module Geometry.Operations.AssignMaterial rotor;
    rotor.solid = rotorDisc.solid; rotor.material = "Stainless Steel 410";

    // the wheel: rim, hub, rotor and spokes as one part (the tyre and the thru-axle are their own parts)
    let List<Solid> bodies = [rotor.solid];
    for each spoke in leftSpokes.solids { append spoke to bodies; }
    for each spoke in rightSpokes.solids { append spoke to bodies; }

    // cassette (rear only): 11-28 ten-speed, largest cog inboard, 3.95 mm apart (10-speed pitch), the 19-tooth cog centred on the 44.2 mm chainline
    for each c in range(inputs.cogs) {
      module Geometry.Solids.Sprocket cog;
      let Integer cogTeeth = if c == 0 then 28 else (if c == 1 then 24 else (if c == 2 then 21 else (if c == 3 then 19 else (if c == 4 then 17 else (if c == 5 then 15 else (if c == 6 then 14 else (if c == 7 then 13 else (if c == 8 then 12 else 11))))))));
      let Length pitchRadius = cogTeeth * 0.00202 m;
      cog.cy = halfHub - 0.03955 m + c * 0.00395 m;
      cog.teeth = cogTeeth;
      cog.rootRadius = pitchRadius - 0.0039 m; cog.tipRadius = pitchRadius + 0.0024 m; cog.thickness = 0.0018 m;
      cog.boreRadius = 0.0115 m; cog.material = "Steel";
      append cog.solid to bodies;
    }
    module Geometry.Boolean.BooleanUnion wheel;
    wheel.target = rim.solid; wheel.tool = hub.solid; wheel.tools = bodies;
  }
}

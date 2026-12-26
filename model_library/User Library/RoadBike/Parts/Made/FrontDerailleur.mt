MT FrontDerailleur {
  // A part of the RoadBike: drawn with the bottom bracket (the crank axis) on the origin, x forward, y to the drive side, z up, like Cranks.
  // Its mount sits on the front of the seat tube (seatAngle, 33 mm) between 128 and 158 mm up the tube's axis on a 50 tooth ring.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A braze-on front derailleur sized from the bike: a mount block whose back is tangent to the front of the 33 mm seat tube at seatAngle (30 mm along the tube, 128 mm up its axis on a 50 tooth ring), an arm reaching out over the big ring, and a steel cage of two sketched plates (arcs round the bottom bracket) either side of the chain, 2 mm above the bigRing's teeth, joined by a top bridge and a tail bridge over the chain's top run (1 mm above it). On a bigger or smaller ring the derailleur rides up or down the tube by the change in the ring's radius. An M5 cable anchor bolt on the arm, and a cable port (PortAt) under it where the inner cable leaves down toward the bottom bracket. Bodies: the mount and arm (aluminium, carrying the port), the cage (steel), the anchor bolt (stainless)."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Angle seatAngle domain [70 deg,76 deg] default 73.5 deg;
    parameter Integer bigRing domain [44,56] default 50;
  }

  steps {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    // up the seat tube's axis and square to it (forward), from the bottom bracket
    let Real upX = 0 - cos(inputs.seatAngle);
    let Real upZ = sin(inputs.seatAngle);
    let Real fwdX = sin(inputs.seatAngle);
    let Real fwdZ = cos(inputs.seatAngle);
    // the big ring's tooth tips (pitch radius teeth x 2.02 mm, as Cranks draws it, tips 2.4 mm out); the derailleur rides up by the change
    // from a 50 tooth ring
    let Length ringTip = inputs.bigRing * 0.00202 m + 0.0024 m;
    let Length lift = (inputs.bigRing - 50) * 0.00202 m;

    // ---- mount: 30 mm along the seat tube (from 128 mm up its axis), 9 mm deep from its front (the tube's radius 16.5 mm), 24 mm wide;
    //      the arm reaches from it out over the ring (y 10 to 52 mm)
    let List<Length> mountAlong = [0.128 m, 0.158 m, 0.158 m, 0.128 m];
    let List<Length> mountOut = [0.0165 m, 0.0165 m, 0.0255 m, 0.0255 m];
    let List<Length> mountAt = [];
    for each k in range(4) {
      append (mountAlong[k] + lift) * upX + mountOut[k] * fwdX to mountAt;
      append (mountAlong[k] + lift) * upZ + mountOut[k] * fwdZ to mountAt;
    }
    module Geometry.Sketches.Sketch mountOutline;
    mountOutline.plane = front.plane;
    mountOutline.entities = [
      "point p1 -20.53mm 127.42mm", "point p2 -29.05mm 156.18mm", "point p3 -20.42mm 158.74mm", "point p4 -11.9mm 129.97mm",
      "dim dx O p1 #0", "dim dy O p1 #1", "dim dx O p2 #2", "dim dy O p2 #3", "dim dx O p3 #4", "dim dy O p3 #5", "dim dx O p4 #6", "dim dy O p4 #7",
      "line l1 p1 p2", "line l2 p2 p3", "line l3 p3 p4", "line l4 p4 p1"
    ];
    mountOutline.dimensions = mountAt;
    module Geometry.Solids.ExtrudeClosedProfile mount;
    mount.profile = mountOutline.profile; mount.plane = front.plane;
    mount.startOffset = -0.016 m; mount.distance = 0.024 m;
    // ---- arm: from the mount's front face forward over the cage
    module Geometry.Sketches.Sketch armOutline;
    armOutline.plane = front.plane;
    armOutline.entities = [
      "point q1 -18mm 127mm", "point q2 2mm 127mm", "point q3 2mm 134mm", "point q4 -14mm 138mm",
      "dim dx O q1 #0", "dim dy O q1 #1", "dim dx O q2 2mm", "dim dy O q2 #2", "dim dx O q3 2mm", "dim dy O q3 #3", "dim dx O q4 #4", "dim dy O q4 #5",
      "line a1 q1 q2", "line a2 q2 q3", "line a3 q3 q4", "line a4 q4 q1",
      "fillet f1 q3 3mm"
    ];
    // its back corners in the mount (126.88 and 136.29 mm up the tube), its front over the cage's top bridge
    armOutline.dimensions = [(0.12688 m + lift) * upX + 0.01881 m * fwdX, (0.12688 m + lift) * upZ + 0.01881 m * fwdZ, 0.127 m + lift, 0.134 m + lift,
      (0.13629 m + lift) * upX + 0.02577 m * fwdX, (0.13629 m + lift) * upZ + 0.02577 m * fwdZ];
    module Geometry.Solids.ExtrudeClosedProfile arm;
    arm.profile = armOutline.profile; arm.plane = front.plane;
    arm.startOffset = -0.052 m; arm.distance = 0.042 m;
    module Geometry.Boolean.BooleanUnion bodyJoined;
    bodyJoined.target = mount.solid; bodyJoined.tool = arm.solid;
    module Geometry.Operations.AssignMaterial bodyAl;
    bodyAl.solid = bodyJoined.solid; bodyAl.material = "Aluminium 6061"; bodyAl.colour = "#3a3b40"; bodyAl.finish = "anodised";
    // the inner cable's port: under the anchor bolt on the arm's front face, the cable leaving down toward the guide under the bottom bracket
    module Geometry.Points.DirectedPoint cableExit;
    cableExit.x = 0.005 m; cableExit.y = 0.03 m; cableExit.z = 0.127 m + lift; cableExit.dx = -0.013; cableExit.dy = -0.192; cableExit.dz = -0.981;
    module Geometry.Pipes.PortAt body;
    body.solid = bodyAl.solid; body.at = cableExit.point; body.name = "cable"; body.kind = "cable"; body.size = 0.004 m;

    // ---- cable anchor bolt: M5, on the arm's front face, the inner cable pinched under its head
    module Geometry.Points.PointXYZ anchorIn;
    anchorIn.x = 0.002 m; anchorIn.y = 0.03 m; anchorIn.z = 0.1305 m + lift;
    module Geometry.Points.PointXYZ anchorHead;
    anchorHead.x = 0.008 m; anchorHead.y = 0.03 m; anchorHead.z = 0.1305 m + lift;
    module Geometry.Points.PointXYZ anchorTop;
    anchorTop.x = 0.011 m; anchorTop.y = 0.03 m; anchorTop.z = 0.1305 m + lift;
    module Geometry.Curves.TwoPointLine anchorShankAxis;
    anchorShankAxis.startPoint = anchorIn.point; anchorShankAxis.endPoint = anchorHead.point;
    module Geometry.Curves.TwoPointLine anchorHeadAxis;
    anchorHeadAxis.startPoint = anchorHead.point; anchorHeadAxis.endPoint = anchorTop.point;
    module Geometry.Solids.Cylinder anchorShank;
    anchorShank.axis = anchorShankAxis.line; anchorShank.radius = 0.0025 m;
    module Geometry.Solids.Cylinder anchorHeadDisc;
    anchorHeadDisc.axis = anchorHeadAxis.line; anchorHeadDisc.radius = 0.004 m;
    module Geometry.Boolean.BooleanUnion anchorJoined;
    anchorJoined.target = anchorShank.solid; anchorJoined.tool = anchorHeadDisc.solid;
    module Geometry.Operations.AssignMaterial anchorBolt;
    anchorBolt.solid = anchorJoined.solid; anchorBolt.material = "Stainless Steel 304";

    // ---- cage: plates from 2 mm above the teeth (105.4 mm on 50 teeth) to 19.6 mm further out round the crank axis, 78 to 122 deg, 1.5 mm thick,
    //      the inner one at y 38 to 39.5 mm and the outer at 50.5 to 52 mm (the chain on the big ring runs at 41.3 to 47.1 mm)
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = front.plane;
    plateOutline.entities = [
      "point i1 21.91mm 103.1mm", "point i2 -55.85mm 89.38mm", "point o1 25.99mm 122.27mm", "point o2 -66.24mm 106.01mm",
      "dim dx O i1 #0", "dim dy O i1 #1", "dim dx O i2 #2", "dim dx O o1 #3", "dim dy O o1 #4", "dim dx O o2 #5",
      "arc innerEdge O i1 i2", "arc outerEdge O o1 o2", "line tail i2 o2", "line nose o1 i1"
    ];
    let Length cageIn = ringTip + 0.002 m;
    let Length cageOut = cageIn + 0.0196 m;
    // the nose corners at 78 deg, the tail corners at 122 deg (each arc's centre on the crank axis fixes the other coordinate)
    plateOutline.dimensions = [cageIn * cos(78 deg), cageIn * sin(78 deg), cageIn * cos(122 deg), cageOut * cos(78 deg), cageOut * sin(78 deg), cageOut * cos(122 deg)];
    module Geometry.Solids.ExtrudeClosedProfile innerPlate;
    innerPlate.profile = plateOutline.profile; innerPlate.plane = front.plane;
    innerPlate.startOffset = -0.0395 m; innerPlate.distance = 0.0015 m;
    module Geometry.Solids.ExtrudeClosedProfile outerPlate;
    outerPlate.profile = plateOutline.profile; outerPlate.plane = front.plane;
    outerPlate.startOffset = -0.052 m; outerPlate.distance = 0.0015 m;
    module Geometry.Sketches.Sketch bridgeOutline;
    bridgeOutline.plane = front.plane;
    bridgeOutline.entities = [
      "point t1 -16mm 118mm", "dim dx O t1 -16mm", "dim dy O t1 #0", "rectangle top t1 14mm 9mm",
      "point k1 -60mm 106.5mm", "dim dx O k1 -60mm", "dim dy O k1 #1", "rectangle tailBridge k1 6mm 2.5mm"
    ];
    bridgeOutline.dimensions = [0.118 m + lift, 0.1065 m + lift];
    module Geometry.Solids.ExtrudeClosedProfile bridges;
    bridges.profile = bridgeOutline.profile; bridges.plane = front.plane;
    bridges.startOffset = -0.052 m; bridges.distance = 0.014 m;
    module Geometry.Boolean.BooleanUnion cageJoined;
    cageJoined.target = innerPlate.solid; cageJoined.tool = bridges.solid; cageJoined.tools = [outerPlate.solid];
    module Geometry.Operations.AssignMaterial cage;
    cage.solid = cageJoined.solid; cage.material = "Steel";

    let List<Solid> bodies = [body.solid, cage.solid, anchorBolt.solid];
  }
}

MT FrontDerailleur {
  // A part of the RoadBike: drawn with the bottom bracket (the crank axis) on the origin, x forward, y to the drive side, z up, like Cranks.
  // Its mount sits on the front of the seat tube (73.5 deg, 33 mm) between 128 and 158 mm up the tube's axis.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A braze-on front derailleur: a mount block whose back is tangent to the front of the seat tube, an arm reaching out over the big ring, and a steel cage of two sketched plates (arcs round the bottom bracket) either side of the chain, 2 mm above the 50 tooth ring's teeth, joined by a top bridge and a tail bridge over the chain's top run (1 mm above it). An M5 cable anchor bolt on the arm, and a cable port (PortAt) under it where the inner cable leaves down toward the bottom bracket. Bodies: the mount and arm (aluminium, carrying the port), the cage (steel), the anchor bolt (stainless)."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.bodies;
  }

  configuration { }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";

    // ---- mount: 30 mm along the seat tube, 9 mm deep from its front, 24 mm wide; the arm reaches from it out over the ring (y 10 to 52 mm)
    module Geometry.Sketches.Sketch mountOutline;
    mountOutline.plane = front.plane;
    mountOutline.entities = [
      "point p1 -20.53mm 127.42mm", "point p2 -29.05mm 156.18mm", "point p3 -20.42mm 158.74mm", "point p4 -11.9mm 129.97mm",
      "line l1 p1 p2", "line l2 p2 p3", "line l3 p3 p4", "line l4 p4 p1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile mount;
    mount.profile = mountOutline.profile; mount.plane = front.plane;
    mount.startOffset = -0.016 m; mount.distance = 0.024 m;
    module Geometry.Sketches.Sketch armOutline;
    armOutline.plane = front.plane;
    armOutline.entities = [
      "point q1 -18mm 127mm", "point q2 2mm 127mm", "point q3 2mm 134mm", "point q4 -14mm 138mm",
      "line a1 q1 q2", "line a2 q2 q3", "line a3 q3 q4", "line a4 q4 q1",
      "fillet f1 q3 3mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile arm;
    arm.profile = armOutline.profile; arm.plane = front.plane;
    arm.startOffset = -0.052 m; arm.distance = 0.042 m;
    module Geometry.Boolean.BooleanUnion bodyJoined;
    bodyJoined.target = mount.solid; bodyJoined.tool = arm.solid;
    module Geometry.Operations.AssignMaterial bodyAl;
    bodyAl.solid = bodyJoined.solid; bodyAl.material = "Aluminium 6061";
    // the inner cable's port: under the anchor bolt on the arm's front face, the cable leaving down toward the guide under the bottom bracket
    module Geometry.Points.DirectedPoint cableExit;
    cableExit.x = 0.005 m; cableExit.y = 0.03 m; cableExit.z = 0.127 m; cableExit.dx = -0.013; cableExit.dy = -0.192; cableExit.dz = -0.981;
    module Geometry.Pipes.PortAt body;
    body.solid = bodyAl.solid; body.at = cableExit.point; body.name = "cable"; body.kind = "cable"; body.size = 0.004 m;

    // ---- cable anchor bolt: M5, on the arm's front face, the inner cable pinched under its head
    module Geometry.Points.PointXYZ anchorIn;
    anchorIn.x = 0.002 m; anchorIn.y = 0.03 m; anchorIn.z = 0.1305 m;
    module Geometry.Points.PointXYZ anchorHead;
    anchorHead.x = 0.008 m; anchorHead.y = 0.03 m; anchorHead.z = 0.1305 m;
    module Geometry.Points.PointXYZ anchorTop;
    anchorTop.x = 0.011 m; anchorTop.y = 0.03 m; anchorTop.z = 0.1305 m;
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

    // ---- cage: plates from 105.4 mm (2 mm above the teeth) to 125 mm round the crank axis, 78 to 122 deg, 1.5 mm thick,
    //      the inner one at y 38 to 39.5 mm and the outer at 50.5 to 52 mm (the chain on the big ring runs at 41.3 to 47.1 mm)
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = front.plane;
    plateOutline.entities = [
      "point i1 21.91mm 103.1mm", "point i2 -55.85mm 89.38mm", "point o1 25.99mm 122.27mm", "point o2 -66.24mm 106.01mm",
      "arc innerEdge O i1 i2", "arc outerEdge O o1 o2", "line tail i2 o2", "line nose o1 i1",
      "dim radius innerEdge 105.4mm", "dim radius outerEdge 125mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile innerPlate;
    innerPlate.profile = plateOutline.profile; innerPlate.plane = front.plane;
    innerPlate.startOffset = -0.0395 m; innerPlate.distance = 0.0015 m;
    module Geometry.Solids.ExtrudeClosedProfile outerPlate;
    outerPlate.profile = plateOutline.profile; outerPlate.plane = front.plane;
    outerPlate.startOffset = -0.052 m; outerPlate.distance = 0.0015 m;
    module Geometry.Sketches.Sketch bridgeOutline;
    bridgeOutline.plane = front.plane;
    bridgeOutline.entities = [
      "point t1 -16mm 118mm", "rectangle top t1 14mm 9mm",
      "point k1 -60mm 106.5mm", "rectangle tailBridge k1 6mm 2.5mm"
    ];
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

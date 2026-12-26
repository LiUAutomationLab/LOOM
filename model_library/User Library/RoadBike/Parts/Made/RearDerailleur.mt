MT RearDerailleur {
  // A part of the RoadBike: drawn with its mounting bolt's axis on the origin at the hanger's outer face, the bolt along +y (outward),
  // x forward, z up. On the bike the origin is 12 mm behind and 30 mm below the rear axle, 81 mm out (the hanger's M10x1 thread).
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A road rear derailleur on its hanger: a B-knuckle bored for the M10x1 mounting bolt, a parallelogram body sketched from the side down to the P-knuckle with a cable stop on top (a cable port, PortAt, at its mouth), a cable pinch bolt on the link, a cage of two plates (a 14 mm web between a 26 mm disc round each jockey bolt, so the jockey teeth and the chain show) pivoting on the P-knuckle, and two 11 tooth jockey wheels on steel bolts across the cage. The upper jockey is the cage pivot, below and behind the 19 tooth cog, so the chain drops off the cog to it; the lower one takes up the slack. Bodies, in order: the body (aluminium), the mounting bolt (steel), the cage with its jockey bolts (steel), the two jockey wheels (acetal), the pinch bolt."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters { }

  steps {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";

    // ---- the body: B-knuckle on the hanger, a sketched link down to the P-knuckle (the cage pivot, the upper jockey's axis), a cable stop
    module Geometry.Points.PointXYZ boltFace;
    boltFace.x = 0 m; boltFace.y = 0 m; boltFace.z = 0 m;
    module Geometry.Points.PointXYZ boltOut;
    boltOut.x = 0 m; boltOut.y = 0.014 m; boltOut.z = 0 m;
    module Geometry.Curves.TwoPointLine bAxis;
    bAxis.startPoint = boltFace.point; bAxis.endPoint = boltOut.point;
    module Geometry.Solids.Cylinder bKnuckle;
    bKnuckle.axis = bAxis.line; bKnuckle.radius = 0.009 m;
    module Geometry.Sketches.Sketch linkOutline;
    linkOutline.plane = front.plane;
    linkOutline.entities = ["point b 0mm 0mm", "point p -3mm -42mm", "slot link b p 18mm"];
    module Geometry.Solids.ExtrudeClosedProfile link;
    link.profile = linkOutline.profile; link.plane = front.plane;
    link.startOffset = -0.014 m; link.distance = 0.012 m;
    module Geometry.Points.PointXYZ pivotIn;
    pivotIn.x = -0.003 m; pivotIn.y = -0.029 m; pivotIn.z = -0.042 m;
    module Geometry.Points.PointXYZ pivotOut;
    pivotOut.x = -0.003 m; pivotOut.y = 0.014 m; pivotOut.z = -0.042 m;
    module Geometry.Curves.TwoPointLine pAxis;
    pAxis.startPoint = pivotIn.point; pAxis.endPoint = pivotOut.point;
    module Geometry.Solids.Cylinder pKnuckle;
    pKnuckle.axis = pAxis.line; pKnuckle.radius = 0.008 m;
    module Geometry.Points.PointXYZ stopBack;
    stopBack.x = 0.004 m; stopBack.y = 0.008 m; stopBack.z = 0.002 m;
    module Geometry.Points.PointXYZ stopFront;
    stopFront.x = 0.022 m; stopFront.y = 0.008 m; stopFront.z = 0.01 m;
    module Geometry.Curves.TwoPointLine stopAxis;
    stopAxis.startPoint = stopBack.point; stopAxis.endPoint = stopFront.point;
    module Geometry.Solids.Cylinder cableStop;
    cableStop.axis = stopAxis.line; cableStop.radius = 0.003 m;
    module Geometry.Points.PointXYZ capBase;       // a 19 mm cap on the P-knuckle's outer end
    capBase.x = -0.003 m; capBase.y = 0.014 m; capBase.z = -0.042 m;
    module Geometry.Solids.CylinderAt pCap;
    pCap.base = capBase.point; pCap.direction = "Y"; pCap.height = 0.002 m; pCap.radius = 0.0095 m;
    module Geometry.Boolean.BooleanUnion bodyJoined;
    bodyJoined.target = bKnuckle.solid; bodyJoined.tool = link.solid; bodyJoined.tools = [pKnuckle.solid, cableStop.solid, pCap.solid];
    // the bolt runs through the B-knuckle; the cable housing seats 8 mm deep in the stop (a 2.5 mm bore for the inner wire runs on through)
    module Geometry.Points.PointXYZ boreIn;
    boreIn.x = 0 m; boreIn.y = -0.01 m; boreIn.z = 0 m;
    module Geometry.Points.PointXYZ boreOut;
    boreOut.x = 0 m; boreOut.y = 0.03 m; boreOut.z = 0 m;
    module Geometry.Curves.TwoPointLine boreAxis;
    boreAxis.startPoint = boreIn.point; boreAxis.endPoint = boreOut.point;
    module Geometry.Solids.Cylinder boltBore;
    boltBore.axis = boreAxis.line; boltBore.radius = 0.00445 m;
    module Geometry.Points.PointXYZ socketBottom;
    socketBottom.x = 0.0148 m; socketBottom.y = 0.008 m; socketBottom.z = 0.0069 m;
    module Geometry.Points.PointXYZ socketMouth;
    socketMouth.x = 0.024 m; socketMouth.y = 0.008 m; socketMouth.z = 0.0109 m;
    module Geometry.Curves.TwoPointLine socketAxis;
    socketAxis.startPoint = socketBottom.point; socketAxis.endPoint = socketMouth.point;
    module Geometry.Solids.Cylinder housingSocket;
    housingSocket.axis = socketAxis.line; housingSocket.radius = 0.0025 m;
    module Geometry.Boolean.BooleanDifference bodyBored;
    bodyBored.target = bodyJoined.solid; bodyBored.tool = boltBore.solid; bodyBored.tools = [housingSocket.solid];
    module Geometry.Operations.AssignMaterial bodyAl;
    bodyAl.solid = bodyBored.solid; bodyAl.material = "Aluminium 6061"; bodyAl.colour = "#3a3b40"; bodyAl.finish = "anodised";
    // the gear housing's port: the mouth of the cable stop, the housing leaving forward and up along it toward the chainstay
    module Geometry.Points.DirectedPoint housingMouth;
    housingMouth.x = 0.024 m; housingMouth.y = 0.008 m; housingMouth.z = 0.0109 m; housingMouth.dx = 0.9138; housingMouth.dy = 0; housingMouth.dz = 0.4061;
    module Geometry.Pipes.PortAt body;
    body.solid = bodyAl.solid; body.at = housingMouth.point; body.name = "cable"; body.kind = "cable"; body.size = 0.004 m;

    // ---- mounting bolt: M10 (its thread modelled at the tapped hole's minor diameter), through the hanger, head on the B-knuckle
    module Geometry.Points.PointXYZ threadEnd;
    threadEnd.x = 0 m; threadEnd.y = -0.004 m; threadEnd.z = 0 m;
    module Geometry.Points.PointXYZ shankEnd;
    shankEnd.x = 0 m; shankEnd.y = 0.014 m; shankEnd.z = 0 m;
    module Geometry.Curves.TwoPointLine shankAxis;
    shankAxis.startPoint = threadEnd.point; shankAxis.endPoint = shankEnd.point;
    module Geometry.Solids.Cylinder shank;
    shank.axis = shankAxis.line; shank.radius = 0.00445 m;
    module Geometry.Points.PointXYZ headTop;
    headTop.x = 0 m; headTop.y = 0.019 m; headTop.z = 0 m;
    module Geometry.Curves.TwoPointLine headAxis;
    headAxis.startPoint = shankEnd.point; headAxis.endPoint = headTop.point;
    module Geometry.Solids.Cylinder head;
    head.axis = headAxis.line; head.radius = 0.0075 m;
    module Geometry.Boolean.BooleanUnion boltJoined;
    boltJoined.target = shank.solid; boltJoined.tool = head.solid;
    module Geometry.Operations.AssignMaterial mountBolt;
    mountBolt.solid = boltJoined.solid; mountBolt.material = "Steel 4140";

    // ---- cage: two plates, one slot outline from the upper to the lower jockey, either side of the chain (y = -36.8 mm, the chainline);
    //      a steel bolt through each jockey wheel holds them together. The outer plate seats on the P-knuckle.
    module Geometry.Sketches.Sketch cageOutline;
    cageOutline.plane = front.plane;
    cageOutline.entities = ["point upper -3mm -42mm", "point lower 12mm -111.96mm", "slot plate upper lower 14mm"];
    module Geometry.Solids.ExtrudeClosedProfile innerPlate;
    innerPlate.profile = cageOutline.profile; innerPlate.plane = front.plane;
    innerPlate.startOffset = 0.042 m; innerPlate.distance = 0.002 m;
    module Geometry.Solids.ExtrudeClosedProfile outerPlate;
    outerPlate.profile = cageOutline.profile; outerPlate.plane = front.plane;
    outerPlate.startOffset = 0.029 m; outerPlate.distance = 0.002 m;
    module Geometry.Points.PointXYZ upperIn;
    upperIn.x = -0.003 m; upperIn.y = -0.044 m; upperIn.z = -0.042 m;
    module Geometry.Points.PointXYZ upperOut;
    upperOut.x = -0.003 m; upperOut.y = -0.029 m; upperOut.z = -0.042 m;
    module Geometry.Curves.TwoPointLine upperBoltAxis;
    upperBoltAxis.startPoint = upperIn.point; upperBoltAxis.endPoint = upperOut.point;
    module Geometry.Solids.Cylinder upperBolt;
    upperBolt.axis = upperBoltAxis.line; upperBolt.radius = 0.0025 m;
    module Geometry.Points.PointXYZ lowerIn;
    lowerIn.x = 0.012 m; lowerIn.y = -0.044 m; lowerIn.z = -0.11196 m;
    module Geometry.Points.PointXYZ lowerOut;
    lowerOut.x = 0.012 m; lowerOut.y = -0.029 m; lowerOut.z = -0.11196 m;
    module Geometry.Curves.TwoPointLine lowerBoltAxis;
    lowerBoltAxis.startPoint = lowerIn.point; lowerBoltAxis.endPoint = lowerOut.point;
    module Geometry.Solids.Cylinder lowerBolt;
    lowerBolt.axis = lowerBoltAxis.line; lowerBolt.radius = 0.0025 m;
    let List<Solid> cageTools = [lowerBolt.solid, outerPlate.solid];
    for each y0 in [-0.044 m, -0.031 m] {
      for each k in range(2) {
        module Geometry.Points.PointXYZ discBase;
        discBase.x = if k == 0 then -0.003 m else 0.012 m; discBase.y = y0; discBase.z = if k == 0 then -0.042 m else -0.11196 m;
        module Geometry.Solids.CylinderAt disc;
        disc.base = discBase.point; disc.direction = "Y"; disc.height = 0.002 m; disc.radius = 0.013 m;
        append disc.solid to cageTools;
      }
    }
    module Geometry.Boolean.BooleanUnion cageJoined;
    cageJoined.target = innerPlate.solid; cageJoined.tool = upperBolt.solid; cageJoined.tools = cageTools;
    module Geometry.Operations.AssignMaterial cage;
    cage.solid = cageJoined.solid; cage.material = "Steel"; cage.colour = "#2a2b2e";

    // ---- jockey wheels: 11 teeth on the 12.7 mm pitch (pitch radius 22.2 mm), 2.5 mm thick, centred on the chainline
    module Geometry.Solids.Sprocket upperJockeyWheel;
    upperJockeyWheel.cx = -0.003 m; upperJockeyWheel.cy = -0.03805 m; upperJockeyWheel.cz = -0.042 m;
    upperJockeyWheel.teeth = 11; upperJockeyWheel.rootRadius = 0.01832 m; upperJockeyWheel.tipRadius = 0.02462 m;
    upperJockeyWheel.thickness = 0.0025 m; upperJockeyWheel.boreRadius = 0.0025 m; upperJockeyWheel.material = "POM Acetal";
    module Geometry.Solids.Sprocket lowerJockeyWheel;
    lowerJockeyWheel.cx = 0.012 m; lowerJockeyWheel.cy = -0.03805 m; lowerJockeyWheel.cz = -0.11196 m;
    lowerJockeyWheel.teeth = 11; lowerJockeyWheel.rootRadius = 0.01832 m; lowerJockeyWheel.tipRadius = 0.02462 m;
    lowerJockeyWheel.thickness = 0.0025 m; lowerJockeyWheel.boreRadius = 0.0025 m; lowerJockeyWheel.material = "POM Acetal";

    let List<Solid> jockeys = [];
    for each wheel in [upperJockeyWheel.solid, lowerJockeyWheel.solid] {
      module Geometry.Operations.AssignMaterial jockeyBlack;
      jockeyBlack.solid = wheel; jockeyBlack.material = "POM Acetal"; jockeyBlack.colour = "#161617";
      module Geometry.Operations.SetProperty jockey;
      jockey.solid = jockeyBlack.solid; jockey.name = "Name"; jockey.value = "Jockey wheel 11T";
      append jockey.solid to jockeys;
    }
    // ---- cable pinch bolt: M5 head on the link's outer face, the inner wire clamped under it
    module Geometry.Points.PointXYZ pinchBase;
    pinchBase.x = -0.0015 m; pinchBase.y = 0.014 m; pinchBase.z = -0.021 m;
    module Geometry.Solids.CylinderAt pinchHead;
    pinchHead.base = pinchBase.point; pinchHead.direction = "Y"; pinchHead.height = 0.003 m; pinchHead.radius = 0.004 m;
    module Geometry.Operations.AssignMaterial pinchSteel;
    pinchSteel.solid = pinchHead.solid; pinchSteel.material = "Stainless Steel 304";
    module Geometry.Operations.SetProperty pinchBolt;
    pinchBolt.solid = pinchSteel.solid; pinchBolt.name = "Name"; pinchBolt.value = "Cable pinch bolt M5";

    let List<Solid> bodies = [body.solid, mountBolt.solid, cage.solid, jockeys[0], jockeys[1], pinchBolt.solid];
  }
}

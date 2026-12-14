MT SeatClamp {
  // A part of the RoadBike: drawn with the top of the seat tube on the origin, z up the seat tube's axis, x toward the front of the bike.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A seat clamp collar for a 33 mm seat tube: a 12 mm ring split at the back, two ears either side of the split drilled 5.5 mm, and an ISO 4762 M5 x 20 cap screw pulling them together. Bought as one item: the collar (aluminium) and its screw (steel) are two bodies."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.solids;
  }

  configuration {
    parameter Length tubeDiameter domain [0.028 m,0.036 m] default 0.033 m;
  }

  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";

    // the collar seen from above: a ring round the tube, and the ears as a rounded block out at the back
    module Geometry.Sketches.Sketch ring;
    ring.plane = top.plane;
    ring.entities = [
      "circle outside O 20.5mm", "circle bore O 16.5mm", "dim diameter bore #0"
    ];
    ring.dimensions = [inputs.tubeDiameter];
    module Geometry.Solids.ExtrudeClosedProfile collarRing;
    collarRing.profile = ring.profile; collarRing.plane = top.plane; collarRing.startOffset = -0.006 m; collarRing.distance = 0.012 m;
    module Geometry.Sketches.Sketch earOutline;
    earOutline.plane = top.plane;
    earOutline.entities = ["point p -27mm -9mm", "rectangle ear p 12mm 18mm round 2mm"];
    module Geometry.Solids.ExtrudeClosedProfile ears;
    ears.profile = earOutline.profile; ears.plane = top.plane; ears.startOffset = -0.006 m; ears.distance = 0.012 m;
    module Geometry.Solids.Cylinder boreTool;
    module Geometry.Points.PointXYZ below;
    below.x = 0 m; below.y = 0 m; below.z = -0.01 m;
    module Geometry.Points.PointXYZ above;
    above.x = 0 m; above.y = 0 m; above.z = 0.01 m;
    module Geometry.Curves.TwoPointLine tubeAxis;
    tubeAxis.startPoint = below.point; tubeAxis.endPoint = above.point;
    boreTool.axis = tubeAxis.line; boreTool.radius = inputs.tubeDiameter * 0.5;
    module Geometry.Boolean.BooleanUnion collarBlank;
    collarBlank.target = collarRing.solid; collarBlank.tool = ears.solid;

    // the split at the back and the bolt hole across the ears
    module Geometry.Sketches.Sketch splitOutline;
    splitOutline.plane = top.plane;
    splitOutline.entities = ["point s -30mm -1mm", "rectangle split s 16mm 2mm"];
    module Geometry.Solids.ExtrudeClosedProfile splitCut;
    splitCut.profile = splitOutline.profile; splitCut.plane = top.plane; splitCut.startOffset = -0.007 m; splitCut.distance = 0.014 m;
    module Geometry.Points.PointXYZ boltHead;
    boltHead.x = -0.021 m; boltHead.y = -0.009 m; boltHead.z = 0 m;
    module Geometry.Points.PointXYZ boltTip;
    boltTip.x = -0.021 m; boltTip.y = 0.011 m; boltTip.z = 0 m;
    module Geometry.Curves.TwoPointLine boltAxis;
    boltAxis.startPoint = boltHead.point; boltAxis.endPoint = boltTip.point;
    module Geometry.Solids.Cylinder boltHole;
    boltHole.axis = boltAxis.line; boltHole.radius = 0.00275 m;
    module Geometry.Boolean.BooleanDifference cut;
    cut.target = collarBlank.solid; cut.tool = boreTool.solid; cut.tools = [splitCut.solid, boltHole.solid];
    module Geometry.Operations.SetProperty collarName;
    collarName.solid = cut.solid; collarName.name = "Name"; collarName.value = "Seat clamp collar";
    module Geometry.Operations.AssignMaterial collar;
    collar.solid = collarName.solid; collar.material = "Aluminium 6061"; collar.colour = "#26272a";

    // the pinch screw: its head on the left ear, through both
    module Geometry.Hardware.IsoScrew screw;
    screw.size = "M5"; screw.length = 0.02 m; screw.axis = boltAxis.line;
    module Geometry.Operations.SetProperty screwName;
    screwName.solid = screw.solid; screwName.name = "Name"; screwName.value = "Seat clamp screw M5x20";
    module Geometry.Operations.SetProperty screwTorque;
    screwTorque.solid = screwName.solid; screwTorque.name = "Torque"; screwTorque.value = "5 Nm";

    let List<Solid> solids = [collar.solid, screwTorque.solid];
  }
}

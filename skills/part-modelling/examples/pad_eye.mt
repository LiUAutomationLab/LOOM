// expected volume: 2964.3 mm3
// Design intent: a pad eye that takes a shackle and bolts down with four M4 countersunk screws. Process: a 2.5 mm plate with a
// 5 mm round bar bent into a U and welded on top. Origin at the centre of the plate's underside, so the part is symmetric about
// the XZ and YZ planes and the holes are made once and mirrored twice.
// Tree: plate outline (one sketch: rectangle + 4 corner fillets) -> extrude -> one M4 countersunk hole -> mirror across YZ ->
// mirror across XZ -> U bar (BentTube on 4 points) -> weld (union). 8 features where a primitives-and-booleans build takes 37.
MT PadEye {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (part-modelling): a pad eye built as an engineer would: one plate sketch extruded, one hole mirrored twice, a bent bar, and driving parameters."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.padEye.solid;
  }
  configuration {
    parameter Length length domain [0.01 m,1 m] default 35 mm;
    parameter Length width domain [0.01 m,1 m] default 30 mm;
    parameter Length thickness domain [0.001 m,0.05 m] default 2.5 mm;
    parameter Length cornerRadius domain [0 m,0.1 m] default 4 mm;
    parameter Length holeSpacingX domain [0.005 m,1 m] default 25 mm;
    parameter Length holeSpacingY domain [0.005 m,1 m] default 20 mm;
    parameter Length barDiameter domain [0.002 m,0.05 m] default 5 mm;
    parameter Length barSpan domain [0.005 m,0.5 m] default 14 mm;
    parameter Length bendRadius domain [0.002 m,0.25 m] default 6 mm;
    parameter Length height domain [0.005 m,0.5 m] default 19 mm;
  }
  algorithm {
    // Base feature: the plate outline, sketched once and extruded
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = [
      "rectangle edge centre O #0 #1",
      "fillet f1 edge.p1 #2",
      "fillet f2 edge.p2 #2",
      "fillet f3 edge.p3 #2",
      "fillet f4 edge.p4 #2"
    ];
    plateOutline.dimensions = [inputs.length, inputs.width, inputs.cornerRadius];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plateOutline.profile;
    plate.plane = plateOutline.plane;
    plate.distance = inputs.thickness;

    // Holes: one M4 countersunk hole, mirrored across both symmetry planes
    module Geometry.Points.PointXYZ holeAt;
    holeAt.x = inputs.holeSpacingX / 2; holeAt.y = inputs.holeSpacingY / 2; holeAt.z = inputs.thickness;
    module Geometry.Hardware.HoleWizard hole;
    hole.solid = plate.solid; hole.at = holeAt.point; hole.size = "M4"; hole.kind = "countersink";
    module Geometry.Planes.StandardPlane sideways;
    sideways.orientation = "YZ";
    module Geometry.Operations.MirrorFeature holesLeftRight;
    holesLeftRight.feature = hole.solid; holesLeftRight.plane = sideways.plane;
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Operations.MirrorFeature holesFrontBack;
    holesFrontBack.feature = holesLeftRight.solid; holesFrontBack.plane = front.plane;

    // U bar: a round bar bent on four points, standing on the plate
    module Geometry.Points.PointXYZ legLeftFoot;
    legLeftFoot.x = -inputs.barSpan / 2; legLeftFoot.y = 0 m; legLeftFoot.z = inputs.thickness;
    module Geometry.Points.PointXYZ topLeft;
    topLeft.x = -inputs.barSpan / 2; topLeft.y = 0 m; topLeft.z = inputs.height - inputs.barDiameter / 2;
    module Geometry.Points.PointXYZ topRight;
    topRight.x = inputs.barSpan / 2; topRight.y = 0 m; topRight.z = inputs.height - inputs.barDiameter / 2;
    module Geometry.Points.PointXYZ legRightFoot;
    legRightFoot.x = inputs.barSpan / 2; legRightFoot.y = 0 m; legRightFoot.z = inputs.thickness;
    module Geometry.Weldments.BentTube bar;
    bar.points = [legLeftFoot.point, topLeft.point, topRight.point, legRightFoot.point];
    bar.diameter = inputs.barDiameter; bar.wall = 0 m; bar.radius = inputs.bendRadius;

    // Weld the bar to the plate
    module Geometry.Boolean.BooleanUnion padEye;
    padEye.target = holesFrontBack.solid; padEye.tool = bar.solid;
  }
}

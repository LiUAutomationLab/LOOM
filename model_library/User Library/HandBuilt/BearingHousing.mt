MT BearingHousing {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A pillow-block bearing housing: a 140 x 45 x 15 mm base plate with an M10 clearance bolt hole near each end, a 50 mm wide pedestal rising from its middle to a round boss whose 25 mm bore runs through it front to back at 55 mm above the floor. The upright edges are rounded 3 mm. Sizes, bore, axis height and bolt size are parameters."; }
  outputs {
    output Solid housing source steps.rounded.solid;
  }
  parameters {
    parameter Length length domain [0.06 m,0.5 m] default 0.14 m;
    parameter Length width domain [0.02 m,0.2 m] default 0.045 m;
    parameter Length baseThickness domain [0.005 m,0.05 m] default 0.015 m;
    parameter Length axisHeight domain [0.02 m,0.3 m] default 0.055 m;
    parameter Length bossDiameter domain [0.02 m,0.3 m] default 0.05 m;
    parameter Length boreDiameter domain [0.005 m,0.25 m] default 0.025 m;
    parameter Length boltSpacing domain [0.03 m,0.45 m] default 0.105 m;
    parameter String boltSize domain ["M6", "M8", "M10", "M12", "M16"] default "M10";
  }
  steps {
    check inputs.boreDiameter < inputs.bossDiameter;
    check inputs.bossDiameter < inputs.boltSpacing;
    check inputs.boltSpacing < inputs.length;
    check inputs.baseThickness < inputs.axisHeight;

    // Base plate: a rectangle centred on the origin, extruded up by the base thickness.
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch baseOutline;
    baseOutline.plane = plane_xy.plane;
    baseOutline.entities = [
      "point p1 -70mm -22.5mm",
      "point p2 70mm -22.5mm",
      "point p3 70mm 22.5mm",
      "point p4 -70mm 22.5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 0mm -22.5mm",
      "point p6 -70mm 0mm",
      "midpoint p5 l1",
      "vertical O p5",
      "midpoint p6 l4",
      "horizontal O p6",
      "dim dx p4 p3 #0",
      "dim dy p2 p3 #1"
    ];
    baseOutline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = baseOutline.profile;
    base.plane = baseOutline.plane;
    base.distance = inputs.baseThickness;

    // Pedestal: a block as wide as the boss, from the top of the base up to the bore axis.
    module Geometry.Points.PointXYZ pedestalCorner;
    pedestalCorner.x = 0 m - inputs.bossDiameter / 2; pedestalCorner.y = 0 m - inputs.width / 2; pedestalCorner.z = inputs.baseThickness;
    module Geometry.Solids.Box pedestal;
    pedestal.corner = pedestalCorner.point;
    pedestal.sizeX = inputs.bossDiameter;
    pedestal.sizeY = inputs.width;
    pedestal.sizeZ = inputs.axisHeight - inputs.baseThickness;

    // Boss: a circle on the XZ plane round the bore axis, extruded both ways to the full width.
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch bossOutline;
    bossOutline.plane = plane_xz.plane;
    bossOutline.entities = [
      "point p1 0mm 55mm",
      "circle c1 p1 25mm",
      "vertical O p1",
      "dim radius c1 #0",
      "dim dy O p1 #1"
    ];
    bossOutline.dimensions = [inputs.bossDiameter / 2, inputs.axisHeight];
    module Geometry.Solids.ExtrudeSymmetric boss;
    boss.profile = bossOutline.profile;
    boss.plane = bossOutline.plane;
    boss.distance = inputs.width;

    // Join base, pedestal and boss into one body.
    module Geometry.Boolean.BooleanUnion body;
    body.target = pedestal.solid;
    body.tool = boss.solid;
    body.tools = [base.solid];

    // Bore: a circle on the same axis, cut through all.
    module Geometry.Sketches.Sketch boreOutline;
    boreOutline.plane = plane_xz.plane;
    boreOutline.entities = [
      "point p1 0mm 55mm",
      "circle c1 p1 12.5mm",
      "vertical O p1",
      "dim radius c1 #0",
      "dim dy O p1 #1"
    ];
    boreOutline.dimensions = [inputs.boreDiameter / 2, inputs.axisHeight];
    module Geometry.Operations.ExtrudeCutThroughAll bored;
    bored.solid = body.solid;
    bored.profile = boreOutline.profile;
    bored.plane = boreOutline.plane;

    // Bolt holes: a clearance hole for boltSize through the base, one each side of the pedestal.
    module Geometry.Points.DirectedPoint rightBoltAt;
    rightBoltAt.x = inputs.boltSpacing / 2; rightBoltAt.y = 0 m; rightBoltAt.z = inputs.baseThickness;
    rightBoltAt.dx = 0; rightBoltAt.dy = 0; rightBoltAt.dz = 1;
    module Geometry.Hardware.HoleWizard rightBoltHole;
    rightBoltHole.solid = bored.solid;
    rightBoltHole.at = rightBoltAt.point;
    rightBoltHole.size = inputs.boltSize;
    rightBoltHole.kind = "simple";
    module Geometry.Points.DirectedPoint leftBoltAt;
    leftBoltAt.x = 0 m - inputs.boltSpacing / 2; leftBoltAt.y = 0 m; leftBoltAt.z = inputs.baseThickness;
    leftBoltAt.dx = 0; leftBoltAt.dy = 0; leftBoltAt.dz = 1;
    module Geometry.Hardware.HoleWizard leftBoltHole;
    leftBoltHole.solid = rightBoltHole.solid;
    leftBoltHole.at = leftBoltAt.point;
    leftBoltHole.size = inputs.boltSize;
    leftBoltHole.kind = "simple";

    // Round the upright edges.
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = leftBoltHole.solid;
    rounded.radius = 3 mm;
    rounded.selector = "parallel-z";
  }
}

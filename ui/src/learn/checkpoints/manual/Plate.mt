MT Plate {
  descriptor { usage Template; }
  naturalLanguage { summary "A plate drawn by hand: a sketch, named dimensions, an extrusion, rounded corners and holes."; }
  methodSignature {
    value Length width source configuration.width;
    value Length depth source configuration.depth;
    value Length thickness source configuration.thickness;
    value Length corner source configuration.corner;
    value Length inset source configuration.inset;
    value Length hole source configuration.hole;
    output Point origin source algorithm.origin.point;
    output Solid plate source algorithm.plate.solid;
    output Solid rounded source algorithm.rounded.solid;
    output Solid drilled source algorithm.drilled.solid;
  }
  configuration {
    parameter Length width default 100 mm;
    parameter Length depth default 60 mm;
    parameter Length thickness default 10 mm;
    parameter Length corner default 8 mm;
    parameter Length inset default 15 mm;
    parameter Length hole default 6 mm; }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_xy.plane;
    sketch1.entities = [
      "point p2 0.1 0",
      "point p3 0.1 0.06",
      "point p4 0 0.06",
      "line l1 O p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 O",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "dim dx p4 p3 #0",
      "dim dy p2 p3 #1"
    ];
    sketch1.dimensions = [
      inputs.width,
      inputs.depth
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = sketch1.profile;
    plate.plane = sketch1.plane;
    plate.distance = inputs.thickness;
    module Geometry.Operations.FilletEdges rounded;
    rounded.solid = plate.solid;
    rounded.radius = inputs.corner;
    rounded.selector = "parallel-z";
    module Geometry.Operations.HoleSolid drilled;
    drilled.solid = rounded.solid;
    drilled.x = inputs.inset;
    drilled.y = inputs.inset;
    drilled.z = inputs.thickness;
    drilled.diameter = inputs.hole;
    drilled.depth = 2 * inputs.thickness;
  }
}

MT FrameLoft {
  descriptor { usage Template; }
  naturalLanguage { summary "A body lofted through two drawn frames: a rectangle at the nose end and a smaller one at the tail end."; }
  methodSignature {
    value Length width source configuration.width;
    value Length height source configuration.height;
    value Length length source configuration.length;
    value Length tipWidth source configuration.tipWidth;
    value Length tipHeight source configuration.tipHeight;
    output Point origin source algorithm.origin.point;
    output Solid body source algorithm.body.solid;
  }
  configuration {
    parameter Length width default 400 mm;
    parameter Length height default 300 mm;
    parameter Length length default 3 m;
    parameter Length tipWidth default 200 mm;
    parameter Length tipHeight default 150 mm; }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch sketch1;
    sketch1.plane = plane_yz.plane;
    sketch1.entities = [
      "point p1 -0.2 0",
      "point p2 0.2 0",
      "point p3 0.2 0.3",
      "point p4 -0.2 0.3",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "midpoint O l1",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1"
    ];
    sketch1.dimensions = [
      inputs.width,
      inputs.height
    ];
    module Geometry.Planes.OffsetPlane far_plane;
    far_plane.plane = sketch1.plane;
    far_plane.distance = inputs.length;
    module Geometry.Sketches.Sketch sketch2;
    sketch2.plane = far_plane.plane;
    sketch2.entities = [
      "point p1 -0.1 0",
      "point p2 0.1 0",
      "point p3 0.1 0.15",
      "point p4 -0.1 0.15",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "midpoint O l1",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1"
    ];
    sketch2.dimensions = [
      inputs.tipWidth,
      inputs.tipHeight
    ];
    module Geometry.Solids.LoftSketches body;
    body.profiles = [sketch1.profile, sketch2.profile];
  }
}
// expected volume: 100312.7 mm3
// An outline of four tangent arcs that run smoothly into each other: a big end, a small end and two long sides.
MT SoftKnob {
  descriptor { version "0.2"; usage Template; }
  about { summary "An egg-shaped knob 115 mm long and 18 mm thick: four tangent arcs whose radii are parameters, extruded once, its top edge rounded at 4 mm by one FilletEdges."; }
  outputs { output Solid body source steps.softRim.solid; }
  parameters {
    parameter Length bigRadius domain [20 mm,40 mm] default 30 mm;
    parameter Length smallRadius domain [10 mm,20 mm] default 15 mm;
    parameter Length sideRadius domain [90 mm,1000 mm] default 120 mm;
    parameter Length length domain [95 mm,135 mm] default 115 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    // The points are placed roughly; the tangent rules and the sizes move them to where they belong, so no meeting point is worked out:
    // - the end centres on the axis, reach = the whole length less both end radii (115 - 30 - 15 = 70)
    // - the points where the arcs meet straight above and below an end centre, at that end's radius (t1 at 70, 15; t2 at 0, 30)
    // - each side's centre between the ends, across the axis from its arc, about sideR - bigR away (120 - 30 = 90)
    // Arcs run counter-clockwise: the right end from low to high, the top side from right to left.
    module Geometry.Sketches.Sketch outline;
    outline.plane = ground.plane;
    outline.sizes = [bigR = inputs.bigRadius, smallR = inputs.smallRadius, sideR = inputs.sideRadius, reach = inputs.length - inputs.bigRadius - inputs.smallRadius];
    outline.entities = [
      "point small 70mm 0mm",
      "point low 35mm -90mm",
      "point high 35mm 90mm",
      "point t1 70mm 15mm",
      "point t2 0mm 30mm",
      "point t3 0mm -30mm",
      "point t4 70mm -15mm",
      "arc right small t4 t1",
      "arc top low t1 t2",
      "arc left O t2 t3",
      "arc bottom high t3 t4",
      "tangent right top",
      "tangent top left",
      "tangent left bottom",
      "tangent bottom right",
      "online small H",
      "equal top bottom",
      "dim dx O small reach",
      "dim radius left bigR",
      "dim radius right smallR",
      "dim radius top sideR"
    ];
    module Geometry.Solids.ExtrudeClosedProfile knob;
    knob.profile = outline.profile;
    knob.plane = outline.plane;
    knob.distance = 18 mm;
    module Geometry.Operations.FilletEdges softRim;
    softRim.solid = knob.solid;
    softRim.radius = 4 mm;
    softRim.selector = "top";
  }
}

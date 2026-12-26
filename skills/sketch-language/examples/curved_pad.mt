// expected volume: 165595.2 mm3
MT CurvedPad {
  descriptor { version "0.2"; usage Template; }
  about { summary "An oval pad 150 mm long and 20 mm thick: four tangent arcs whose radii are parameters, extruded once, its top rim rounded at 5 mm."; }
  outputs { output Solid body source steps.softRim.solid; }
  parameters {
    parameter Length padLength domain [80 mm,300 mm] default 150 mm;
    parameter Length endRadius domain [10 mm,28 mm] default 25 mm;
    parameter Length sideRadius domain [70 mm,1000 mm] default 160 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane ground;
    ground.orientation = "XY";
    // a smooth outline of a few radii: arcs tangent to each other, each radius a size, nothing left free
    module Geometry.Sketches.Sketch outline;
    outline.plane = ground.plane;
    outline.sizes = [endR = inputs.endRadius, sideR = inputs.sideRadius, endSpan = inputs.padLength - inputs.endRadius * 2];
    outline.entities = [
      "point e1 50mm 0mm",
      "point e2 -50mm 0mm",
      "point s1 0mm -125.4mm",
      "point s2 0mm 125.4mm",
      "point t1 59.3mm 23.2mm",
      "point t2 -59.3mm 23.2mm",
      "point t3 -59.3mm -23.2mm",
      "point t4 59.3mm -23.2mm",
      "arc right e1 t4 t1",
      "arc top s1 t1 t2",
      "arc left e2 t2 t3",
      "arc bottom s2 t3 t4",
      "online e1 H",
      "symmetric e1 e2 V",
      "equal right left",
      "equal top bottom",
      "tangent right top",
      "tangent right bottom",
      "tangent left top",
      "tangent left bottom",
      "dim dx e2 e1 endSpan",
      "dim radius right endR",
      "dim radius top sideR"
    ];
    module Geometry.Solids.ExtrudeClosedProfile pad;
    pad.profile = outline.profile;
    pad.plane = outline.plane;
    pad.distance = 20 mm;
    module Geometry.Operations.FilletEdges softRim;
    softRim.solid = pad.solid;
    softRim.radius = 5 mm;
    softRim.selector = "top";
  }
}

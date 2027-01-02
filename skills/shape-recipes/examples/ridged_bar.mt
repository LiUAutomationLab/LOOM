// expected volume: 41.00 mm3
MT RidgedBar {
  descriptor { usage Template; }
  about { summary "Skill example (shape-recipes): a tapered pointer with a ridge along its middle (a hand, a marker, a trim strip): a flat blank and a roof-shaped prism, keeping what both share, so two faces catch the light differently."; }
  outputs {
    output Solid solid source steps.ridged.solid;
  }
  parameters {
    parameter Length length default 30 mm;
    parameter Length root_w default 3 mm;
    parameter Length tip_w default 1 mm;
    parameter Length height default 0.9 mm;   // at the ridge
    parameter Length edge_h default 0.3 mm;   // at the widest edge
  }
  steps {
    module Geometry.Planes.StandardPlane level;
    level.orientation = "XY";
    module Geometry.Sketches.Sketch plan;
    plan.plane = level.plane;
    plan.entities = ["point p1 0mm -1.5mm", "point p2 30mm -0.5mm", "point p3 30mm 0.5mm", "point p4 0mm 1.5mm", "line e1 p1 p2", "line e2 p2 p3", "line e3 p3 p4", "line e4 p4 p1", "dim dx O p1 u1", "dim dy O p1 w1", "dim dx O p2 u2", "dim dy O p2 w2", "dim dx O p3 u3", "dim dy O p3 w3", "dim dx O p4 u4", "dim dy O p4 w4"];
    plan.sizes = [u1 = 0 mm, w1 = 0 mm - inputs.root_w / 2, u2 = inputs.length, w2 = 0 mm - inputs.tip_w / 2, u3 = inputs.length, w3 = inputs.tip_w / 2, u4 = 0 mm, w4 = inputs.root_w / 2];
    module Geometry.Solids.ExtrudeClosedProfile blank;
    blank.profile = plan.profile;
    blank.plane = plan.plane;
    blank.distance = inputs.height;

    // Seen from the end: a roof, its ridge along the middle
    module Geometry.Planes.StandardPlane across;
    across.orientation = "YZ";
    module Geometry.Sketches.Sketch roof;
    roof.plane = across.plane;
    roof.entities = ["point p1 -1.5mm 0mm", "point p2 1.5mm 0mm", "point p3 1.5mm 0.3mm", "point p4 0mm 0.9mm", "point p5 -1.5mm 0.3mm", "line e1 p1 p2", "line e2 p2 p3", "line e3 p3 p4", "line e4 p4 p5", "line e5 p5 p1", "dim dx O p1 u1", "dim dy O p1 w1", "dim dx O p2 u2", "dim dy O p2 w2", "dim dx O p3 u3", "dim dy O p3 w3", "dim dx O p4 u4", "dim dy O p4 w4", "dim dx O p5 u5", "dim dy O p5 w5"];
    roof.sizes = [u1 = 0 mm - inputs.root_w / 2, w1 = 0 mm, u2 = inputs.root_w / 2, w2 = 0 mm, u3 = inputs.root_w / 2, w3 = inputs.edge_h, u4 = 0 mm, w4 = inputs.height, u5 = 0 mm - inputs.root_w / 2, w5 = inputs.edge_h];
    module Geometry.Solids.ExtrudeClosedProfile facets;
    facets.profile = roof.profile;
    facets.plane = roof.plane;
    facets.distance = inputs.length;
    module Geometry.Boolean.BooleanIntersection ridged;
    ridged.target = blank.solid;
    ridged.tool = facets.solid;
  }
}

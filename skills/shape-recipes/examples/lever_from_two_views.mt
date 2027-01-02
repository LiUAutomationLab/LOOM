// expected volume: 16153.21 mm3
MT LeverFromTwoViews {
  descriptor { usage Template; }
  about { summary "Skill example (shape-recipes): a lever whose outline is drawn from above and from the side; the body is what both share. One bevel along the sloping edges is made before the bore."; }
  outputs {
    output Solid solid source steps.bored.solid;
  }
  parameters {
    parameter Length length default 80 mm;
    parameter Length hub_w default 24 mm;
    parameter Length tip_w default 12 mm;
    parameter Length hub_h default 14 mm;
    parameter Length tip_h default 6 mm;
    parameter Length flat default 25 mm;   // level part at the hub
    parameter Length bevel default 1 mm;
    parameter Length bore_at default 12 mm;
    parameter Length bore_d default 8 mm;
  }
  steps {
    // From above: wide at the hub, narrow at the tip
    module Geometry.Planes.StandardPlane level;
    level.orientation = "XY";
    module Geometry.Sketches.Sketch above;
    above.plane = level.plane;
    above.entities = ["point p1 0mm -12mm", "point p2 80mm -6mm", "point p3 80mm 6mm", "point p4 0mm 12mm", "line e1 p1 p2", "line e2 p2 p3", "line e3 p3 p4", "line e4 p4 p1", "dim dx O p1 u1", "dim dy O p1 w1", "dim dx O p2 u2", "dim dy O p2 w2", "dim dx O p3 u3", "dim dy O p3 w3", "dim dx O p4 u4", "dim dy O p4 w4"];
    above.sizes = [u1 = 0 mm, w1 = 0 mm - inputs.hub_w / 2, u2 = inputs.length, w2 = 0 mm - inputs.tip_w / 2, u3 = inputs.length, w3 = inputs.tip_w / 2, u4 = 0 mm, w4 = inputs.hub_w / 2];
    module Geometry.Solids.ExtrudeClosedProfile blank;
    blank.profile = above.profile;
    blank.plane = above.plane;
    blank.distance = inputs.hub_h;

    // From the side: it gets thinner towards the tip
    module Geometry.Planes.StandardPlane upright;
    upright.orientation = "XZ";
    module Geometry.Planes.OffsetPlane beside;
    beside.plane = upright.plane;
    beside.distance = 0 mm - inputs.hub_w;
    module Geometry.Sketches.Sketch seen;
    seen.plane = beside.plane;
    seen.entities = ["point p1 0mm 0mm", "point p2 80mm 0mm", "point p3 80mm 6mm", "point p4 25mm 14mm", "point p5 0mm 14mm", "line e1 p1 p2", "line e2 p2 p3", "line e3 p3 p4", "line e4 p4 p5", "line e5 p5 p1", "dim dx O p1 u1", "dim dy O p1 w1", "dim dx O p2 u2", "dim dy O p2 w2", "dim dx O p3 u3", "dim dy O p3 w3", "dim dx O p4 u4", "dim dy O p4 w4", "dim dx O p5 u5", "dim dy O p5 w5"];
    seen.sizes = [u1 = 0 mm, w1 = 0 mm, u2 = inputs.length, w2 = 0 mm, u3 = inputs.length, w3 = inputs.tip_h, u4 = inputs.flat, w4 = inputs.hub_h, u5 = 0 mm, w5 = inputs.hub_h];
    module Geometry.Solids.ExtrudeClosedProfile side;
    side.profile = seen.profile;
    side.plane = seen.plane;
    side.distance = 2 * inputs.hub_w;

    // Keep what both views share
    module Geometry.Boolean.BooleanIntersection body;
    body.target = blank.solid;
    body.tool = side.solid;

    // The bevel that catches the light: now, before anything is joined or cut
    module Geometry.Points.PointXYZ edge_low;
    edge_low.x = (inputs.flat + inputs.length) / 2;
    edge_low.y = 0 mm - (inputs.hub_w + (inputs.tip_w - inputs.hub_w) * ((inputs.flat + inputs.length) / 2 / inputs.length)) / 2;
    edge_low.z = (inputs.hub_h + inputs.tip_h) / 2;
    module Geometry.Points.PointXYZ edge_high;
    edge_high.x = (inputs.flat + inputs.length) / 2;
    edge_high.y = (inputs.hub_w + (inputs.tip_w - inputs.hub_w) * ((inputs.flat + inputs.length) / 2 / inputs.length)) / 2;
    edge_high.z = (inputs.hub_h + inputs.tip_h) / 2;
    module Geometry.Operations.ChamferEdges bevelled;
    bevelled.solid = body.solid;
    bevelled.distance = inputs.bevel;
    bevelled.at = [edge_low.point, edge_high.point];

    // Holes last
    module Geometry.Sketches.Sketch bore_sketch;
    bore_sketch.plane = level.plane;
    bore_sketch.entities = ["point c 12mm 0mm", "dim dx O c along", "horizontal O c", "circle k c 4mm", "dim diameter k wide"];
    bore_sketch.sizes = [along = inputs.bore_at, wide = inputs.bore_d];
    module Geometry.Solids.ExtrudeClosedProfile bored;
    bored.profile = bore_sketch.profile;
    bored.plane = bore_sketch.plane;
    bored.distance = inputs.hub_h + 1 mm;
    bored.operation = "cut";
    bored.targets = [bevelled.solid];
  }
}

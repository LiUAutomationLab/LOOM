# A row of stitches

Read with `skill_read shape-recipes` and `reference=stitched-seam`. One stitch lies on the curve of the strip and is repeated about the bend
axis by the pitch (stitch and gap). On a flat part use a linear pattern. Eight separate bodies in one part: that is right for thread, so a
check that counts bodies may say so. `bend_r` is the radius of the face the thread lies on.

```mt
// expected volume: 4.83 mm3
MT StitchedSeam {
  descriptor { usage Template; }
  about { summary "Skill example (shape-recipes): a row of stitches on a curved strip, one part of separate bodies: a stitch lying on the curve, repeated about the bend axis by the pitch. A flat seam uses a linear pattern."; }
  outputs {
    output List<Solid> solids source steps.row.solids;
  }
  parameters {
    parameter Length bend_r default 40 mm;   // of the face it lies on
    parameter Length stitch default 2.5 mm;
    parameter Length pitch default 3.6 mm;   // stitch and gap
    parameter Length thread_w default 0.6 mm;
    parameter Length thread_h default 0.4 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane upright;
    upright.orientation = "XZ";
    module Geometry.Planes.OffsetPlane beside;
    beside.plane = upright.plane;
    beside.distance = 0 mm - inputs.thread_w / 2;

    // One stitch, lying on the curve: the first of a row about the bend axis
    module Geometry.Sketches.Sketch stitch_side;
    stitch_side.plane = beside.plane;
    stitch_side.entities = ["point m 0mm -40mm", "vertical O m", "dim dy O m down", "point a 0mm 0mm fixed", "point b 0mm 0.4mm", "vertical a b", "dim dy a b high", "point c 2.5mm -0.08mm", "point d 2.52mm 0.32mm", "arc upper m d b", "arc lower m c a", "line near a b", "line far c d", "line ray m c", "construction ray", "parallel ray far", "dim dx O c long"];
    stitch_side.sizes = [down = 0 mm - inputs.bend_r, high = inputs.thread_h, long = inputs.stitch];
    module Geometry.Solids.ExtrudeClosedProfile stitch;
    stitch.profile = stitch_side.profile;
    stitch.plane = stitch_side.plane;
    stitch.distance = inputs.thread_w;
    module Geometry.Points.PointXYZ axis_near;
    axis_near.x = 0 mm;
    axis_near.y = 0 mm;
    axis_near.z = 0 mm - inputs.bend_r;
    module Geometry.Points.PointXYZ axis_far;
    axis_far.x = 0 mm;
    axis_far.y = 10 mm;
    axis_far.z = 0 mm - inputs.bend_r;
    module Geometry.Curves.TwoPointLine bend_axis;
    bend_axis.startPoint = axis_near.point;
    bend_axis.endPoint = axis_far.point;
    module Geometry.Operations.CircularPattern row;
    row.solid = stitch.solid;
    row.axis = bend_axis.line;
    row.count = 8;
    row.angle = 57.29578 deg * (inputs.pitch / inputs.bend_r);
    row.spacing = "step";
  }
}
```

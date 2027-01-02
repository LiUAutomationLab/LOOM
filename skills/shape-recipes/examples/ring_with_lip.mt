// expected volume: 3144.73 mm3
MT RingWithLip {
  descriptor { usage Template; }
  about { summary "Skill example (shape-recipes): a turned cover ring (a bezel, a trim ring, a retaining ring). Its lip reaches in over the part below and hides the joint and the seal; the slope outside is one light line."; }
  outputs {
    output Solid solid source steps.ring.solid;
  }
  parameters {
    parameter Length outer_d default 48 mm;
    parameter Length seat_d default 40 mm;   // fits over the part below
    parameter Length lip_d default 36 mm;   // 0.1 mm or so round the glass
    parameter Length height default 6 mm;
    parameter Length lip_t default 2 mm;
    parameter Length side_h default 3 mm;   // upright part outside
    parameter Length slope default 3 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane upright;
    upright.orientation = "XZ";
    module Geometry.Sketches.Sketch section;
    section.plane = upright.plane;
    section.entities = ["point p1 20mm 0mm", "point p2 24mm 0mm", "point p3 24mm 3mm", "point p4 21mm 6mm", "point p5 18mm 6mm", "point p6 18mm 4mm", "point p7 20mm 4mm", "line e1 p1 p2", "line e2 p2 p3", "line e3 p3 p4", "line e4 p4 p5", "line e5 p5 p6", "line e6 p6 p7", "line e7 p7 p1", "dim dx O p1 u1", "dim dy O p1 w1", "dim dx O p2 u2", "dim dy O p2 w2", "dim dx O p3 u3", "dim dy O p3 w3", "dim dx O p4 u4", "dim dy O p4 w4", "dim dx O p5 u5", "dim dy O p5 w5", "dim dx O p6 u6", "dim dy O p6 w6", "dim dx O p7 u7", "dim dy O p7 w7", "point up 0 10mm fixed", "axis spin O up"];
    section.sizes = [u1 = inputs.seat_d / 2, w1 = 0 mm, u2 = inputs.outer_d / 2, w2 = 0 mm, u3 = inputs.outer_d / 2, w3 = inputs.side_h, u4 = inputs.outer_d / 2 - inputs.slope, w4 = inputs.height, u5 = inputs.lip_d / 2, w5 = inputs.height, u6 = inputs.lip_d / 2, w6 = inputs.height - inputs.lip_t, u7 = inputs.seat_d / 2, w7 = inputs.height - inputs.lip_t];
    module Geometry.Solids.RevolveProfile ring;
    ring.profile = section.profile;
    ring.axis = section.axis;
  }
}

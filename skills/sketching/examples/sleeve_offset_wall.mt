// expected volume: 32160 mm3
// A rectangular sleeve 80 x 60 mm outside, 40 mm tall, with a constant 3 mm wall. The wall is ONE outline and its offset: the inner
// loop is `offset` of the rectangle's four sides by the wall thickness, inward, so it follows the outside whatever its size, and a
// change of wall is one value. Not two rectangles dimensioned apart (four numbers that must agree), and not a box with a box cut out.
// Volume = (80*60 - 74*54) * 40 = (4800 - 3996) * 40 = 32160 mm3.
MT OffsetWallSleeve {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): a constant wall drawn as an outline and its offset, extruded once."; }
  outputs {
    output Solid solid source steps.sleeve.solid;
  }
  parameters {
    parameter Length length domain [0.02 m,1 m] default 80 mm;
    parameter Length width domain [0.02 m,1 m] default 60 mm;
    parameter Length wall domain [0.0005 m,0.02 m] default 3 mm;
    parameter Length height domain [0.002 m,1 m] default 40 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane base;
    base.orientation = "XY";
    module Geometry.Sketches.Sketch wallSection;
    wallSection.plane = base.plane;
    wallSection.entities = [
      "rectangle r centre O #0 #1",
      "offset inner -#2 r.s1 r.s2 r.s3 r.s4"
    ];
    wallSection.dimensions = [inputs.length, inputs.width, inputs.wall];
    module Geometry.Solids.ExtrudeClosedProfile sleeve;
    sleeve.profile = wallSection.profile;
    sleeve.plane = wallSection.plane;
    sleeve.distance = inputs.height;
  }
}

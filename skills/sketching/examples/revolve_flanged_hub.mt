// expected volume: 16571.9 mm3
// A flanged hub turned about the X axis: a 40 mm flange 10 mm thick, a 20 mm hub 15 mm long, a 6 mm bore right through.
// The revolve profile is HALF the section, drawn on one side of the axis (v >= 0) as one closed loop; the axis is its own centre line
// (`axis`), and the bore is the loop's lower edge 3 mm above the axis, so the loop never crosses it. Relations first (horizontal,
// vertical, the corner on the axis line), then one dimension per size from the datum faces, every one a parameter.
// Volume = pi*(20^2 - 3^2)*10 + pi*(10^2 - 3^2)*15 = 12283.6 + 4288.3 = 16571.9 mm3 (a cylinder each, less the bore).
MT FlangedHubRevolve {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): a revolve profile, half the section on one side of a centre-line axis, fully defined."; }
  outputs {
    output Solid solid source steps.hub.solid;
  }
  parameters {
    parameter Length flangeDiameter domain [0.01 m,0.5 m] default 40 mm;
    parameter Length flangeThickness domain [0.002 m,0.1 m] default 10 mm;
    parameter Length hubDiameter domain [0.005 m,0.5 m] default 20 mm;
    parameter Length hubLength domain [0.002 m,0.2 m] default 15 mm;
    parameter Length bore domain [0.001 m,0.2 m] default 6 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "XY";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point o 0 0", "point x1 30mm 0",
      "point a 0 3mm", "point b 25mm 3mm", "point c 25mm 10mm", "point d 10mm 10mm", "point e 10mm 20mm", "point f 0 20mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f a",
      "axis centre o x1",
      "coincident O o", "horizontal o x1", "dim dx o x1 30mm",
      "horizontal l1", "vertical l2", "horizontal l3", "vertical l4", "horizontal l5", "vertical l6",
      "vertical o a",
      "dim dy o a #4*0.5", "dim dy o f #0*0.5", "dim dy o c #2*0.5", "dim dx a d #1", "dim dx d b #3"
    ];
    section.dimensions = [inputs.flangeDiameter, inputs.flangeThickness, inputs.hubDiameter, inputs.hubLength, inputs.bore];
    module Geometry.Solids.RevolveProfile hub;
    hub.profile = section.profile;
    hub.axis = section.axis;
  }
}

// expected volume: 13952.6 mm3
MT GripHalf {
  descriptor { usage Template; }
  about { summary "Skill example (curved-product): the upper half of a hand grip. The whole outside is one smooth loft through three oval sections; it is cut at the parting plane, then given a wall from the open side. Change a section and the skin, the cut and the wall follow."; }
  outputs { output Solid solid source steps.shell.solid; }
  parameters {
    parameter Length length domain [0.06 m,0.3 m] default 120 mm;
    parameter Length palm domain [0.03 m,0.08 m] default 44 mm;
    parameter Length neck domain [0.02 m,0.06 m] default 32 mm;
    parameter Length thick domain [0.02 m,0.06 m] default 34 mm;
    parameter Length wall domain [0.001 m,0.004 m] default 2 mm;
  }
  steps {
    // The form: three ovals drawn alike, one at each end and one where the hand is thickest
    module Geometry.Planes.StandardPlane back; back.orientation = "XZ";
    module Geometry.Planes.OffsetPlane middle; middle.plane = back.plane; middle.distance = 0.45 * inputs.length;
    module Geometry.Planes.OffsetPlane front; front.plane = back.plane; front.distance = inputs.length;
    module Geometry.Sketches.Sketch heel; heel.plane = back.plane;
    heel.entities = ["ellipse o O #0 #1"]; heel.dimensions = [0.8 * inputs.palm / 2, 0.8 * inputs.thick / 2];
    module Geometry.Sketches.Sketch hand; hand.plane = middle.plane;
    hand.entities = ["ellipse o O #0 #1"]; hand.dimensions = [inputs.palm / 2, inputs.thick / 2];
    module Geometry.Sketches.Sketch tip; tip.plane = front.plane;
    tip.entities = ["ellipse o O #0 #1"]; tip.dimensions = [inputs.neck / 2, 0.75 * inputs.thick / 2];
    module Geometry.Solids.GuidedLoft form; form.profiles = [heel.profile, hand.profile, tip.profile];

    // Cut late, on the parting plane, then the wall: the open rim lies on the cut
    module Geometry.Planes.StandardPlane parting; parting.orientation = "XY";
    module Geometry.Operations.TrimByPlane half; half.solid = form.solid; half.plane = parting.plane;
    module Geometry.Operations.ShellSolid shell; shell.solid = half.solid; shell.thickness = inputs.wall; shell.open = "bottom";
  }
}

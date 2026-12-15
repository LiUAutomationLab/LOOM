MT CylindersAlongLines {
  descriptor { usage Template; }
  about { summary "One actual native Cylinder MT call per ordered straight axis, with an explicitly shared physical radius. Members are separate solids, not a fused structural joint."; useWhen "Use it to create multiple cylinders sharing one radius along a list of straight axes."; }
  outputs {
    output List<Solid> solids source steps.solids;
  }
  parameters {
    parameter List<Line> axes required;
    parameter Length radius domain [0.000001 m,10 m] default 0.08 m;
  }
  steps {
    let List<Solid> solids = [];
    for each axis in inputs.axes {
      module Geometry.Solids.Cylinder member;
      member.axis = axis;
      member.radius = inputs.radius;
      append member.solid to solids;
    }
  }
}

MT CylindersAlongLines {
  descriptor { usage Template; }
  naturalLanguage { summary "One actual native Cylinder MT call per ordered straight axis, with an explicitly shared physical radius. Members are separate solids, not a fused structural joint."; }
  methodSignature {
    implements Geometry.Interfaces.AxisMembersConstructor {
      axes source configuration.axes;
      radius source configuration.radius;
      solids source algorithm.solids;
    }
  }
  configuration {
    parameter List<Line> axes required;
    parameter Length radius domain [0.000001 m,10 m] default 0.08 m;
  }
  algorithm {
    let List<Solid> solids = [];
    for each axis in inputs.axes {
      module Geometry.Solids.Cylinder member;
      member.axis = axis;
      member.radius = inputs.radius;
      append member.solid to solids;
    }
  }
}

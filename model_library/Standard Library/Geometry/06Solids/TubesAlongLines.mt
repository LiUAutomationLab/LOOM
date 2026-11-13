MT TubesAlongLines extends Geometry.Solids.CylindersAlongLines {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Inherits each outer cylinder and removes a concentric core to form an open-ended tube with a closed solid wall.";
    concepts { Language.Inheritance; Geometry.Solid; Engineering.StructuralMember; }
  }
  methodSignature {
    implements Geometry.Interfaces.AxisMembersConstructor {
      axes source configuration.axes;
      radius source configuration.radius;
      solids source algorithm.tubes;
    }
    input Ratio wallRatio source configuration.wallRatio;
  }
  configuration {
    parameter Ratio wallRatio domain [0.01, 0.99] default 0.2;
  }
  algorithm {
    let List<Solid> tubes = [];
    for each index in range(count(inputs.axes)) {
      module Geometry.Solids.Cylinder core;
      core.axis = inputs.axes[index];
      core.radius = inputs.radius * (1 - inputs.wallRatio);
      module Geometry.Boolean.BooleanDifference tube;
      tube.target = solids[index];
      tube.tool = core.solid;
      append tube.solid to tubes;
    }
  }
}

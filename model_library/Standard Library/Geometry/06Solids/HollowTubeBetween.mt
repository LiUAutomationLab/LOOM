MT HollowTubeBetween {
  descriptor { usage Template; }
  naturalLanguage { summary "Select a round or rectangular hollow structural tube; both constructions are reusable MTs."; }
  methodSignature {
    input Point first source configuration.first;
    input Point last source configuration.last;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length wall source configuration.wall;
    input Boolean circular source configuration.circular;
    output Solid solid source algorithm.solid;
  }
  configuration {
    parameter Point first required;
    parameter Point last required;
    parameter Length width default 0.05 m;
    parameter Length height default 0.04 m;
    parameter Length wall default 0.006 m;
    parameter Boolean circular default false;
  }
  algorithm {
    let List<Solid> variants = [];
    if inputs.circular {
      module Geometry.Solids.HollowCylinderBetween tube;
      tube.first = inputs.first; tube.last = inputs.last; tube.radius = inputs.width / 2; tube.wall = inputs.wall;
      append tube.solid to variants;
    } else {
      module Geometry.Solids.HollowRectangularTubeBetween tube;
      tube.first = inputs.first; tube.last = inputs.last; tube.width = inputs.width; tube.height = inputs.height; tube.wall = inputs.wall;
      append tube.solid to variants;
    }
    let Solid solid = variants[0];
  }
}

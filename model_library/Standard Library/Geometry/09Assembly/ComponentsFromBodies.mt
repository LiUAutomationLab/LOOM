MT ComponentsFromBodies {
  descriptor { version "0.1"; usage Template; }
  about { summary "Create components from bodies: every separate body of a part becomes a part of its own (a component), named name 1, name 2 and so on in the property Component, so each can be jointed, listed in the bill of materials and given its own material."; useWhen "Use it to split a multi-body solid into separate components, one per body, for individual jointing."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter Solid solid required;
    parameter String name default "Component";
  }
  steps {
    module Geometry.Assembly.BodyCount bodies;
    bodies.solid = inputs.solid;
    let List<Solid> parts = [];
    for each index in range(steps.bodies.count) {
      module Geometry.Assembly.BodyOfSolid body;
      body.solid = inputs.solid; body.index = index; body.name = inputs.name;
      append body.solid to parts;
    }
  }
}

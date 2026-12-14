MT ComponentsFromBodies {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Create components from bodies: every separate body of a part becomes a part of its own (a component), named name 1, name 2 and so on in the property Component, so each can be jointed, listed in the bill of materials and given its own material."; useWhen "Use it to split a multi-body solid into separate components, one per body, for individual jointing."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Solid solid required;
    parameter String name default "Component";
  }
  algorithm {
    module Geometry.Assembly.BodyCount bodies;
    bodies.solid = inputs.solid;
    let List<Solid> parts = [];
    for each index in range(algorithm.bodies.count) {
      module Geometry.Assembly.BodyOfSolid body;
      body.solid = inputs.solid; body.index = index; body.name = inputs.name;
      append body.solid to parts;
    }
  }
}

MT BodyOfSolid {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One body of a multi-body part as a component of its own: body index (counted from 0) of solid, keeping its material and properties, with the property Component = name and the body number."; useWhen "Use it to extract one specific body from a multi-body solid by its index, keeping its material and properties."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Integer index default 0;
    parameter String name default "Component";
  }
  algorithm {
    operation bodyOfSolid;
  }
}

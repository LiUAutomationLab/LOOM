MT SolidGroup {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Group parts into a named assembly: each part in the list gets the property Assembly = name (listed in the bill of materials), and the list comes out as it went in. Use it on the output lists of frames, fasteners or mated parts."; useWhen "Use it to assign a shared assembly name to a list of solids for the bill of materials."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter String name default "Assembly";
  }
  algorithm {
    let List<Solid> parts = [];
    for each item in inputs.solids {
      module Geometry.Operations.SetProperty tagged;
      tagged.solid = item; tagged.name = "Assembly"; tagged.value = inputs.name;
      append tagged.solid to parts;
    }
  }
}

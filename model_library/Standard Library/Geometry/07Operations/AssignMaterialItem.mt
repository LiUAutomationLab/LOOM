MT AssignMaterialItem {
  descriptor { version "0.7"; usage Template; }
  naturalLanguage { summary "Typed adapter for Collections.Maps.Map<Solid, Solid>: attaches a material to one solid, so a whole list (the legs of a table) can be given one with a map. The material is this class's own setting; copy the class to use a different one. Built-in names are listed in AssignMaterial."; useWhen "Use it to attach a material to one solid within a list, such as the legs of a table."; }
  methodSignature {
    value Solid item source configuration.item;
    output Solid result source algorithm.tagged.solid;
  }
  configuration {
    parameter Solid item required;
    parameter String material default "Steel";
  }
  algorithm {
    module Geometry.Operations.AssignMaterial tagged;
    tagged.solid = inputs.item;
    tagged.material = configuration.material;
  }
}

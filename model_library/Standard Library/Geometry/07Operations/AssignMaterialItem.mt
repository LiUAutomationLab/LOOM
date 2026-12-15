MT AssignMaterialItem {
  descriptor { version "0.7"; usage Template; }
  about { summary "Typed adapter for Collections.Maps.Map<Solid, Solid>: attaches a material to one solid, so a whole list (the legs of a table) can be given one with a map. The map uses the default of material; copy the class to use a different one. Built-in names are listed in AssignMaterial."; useWhen "Use it to attach a material to one solid within a list, such as the legs of a table."; }
  outputs {
    output Solid result source steps.tagged.solid;
  }
  parameters {
    parameter Solid item required;
    parameter String material default "Steel";
  }
  steps {
    module Geometry.Operations.AssignMaterial tagged;
    tagged.solid = inputs.item;
    tagged.material = parameters.material;
  }
}

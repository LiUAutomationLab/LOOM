MT Component {
  descriptor { version "0.1"; usage Template; }
  about { summary "New component: parts built in their own coordinates, named as one component with its own origin and units. origin is the component's origin in its own coordinates and its axis nx, ny, nz; at is where that origin goes in the assembly, with the axis atNx, atNy, atNz and a turn angle about it. Each part gets the properties Component = name and Units = units (the unit the component was drawn in) and is placed rigidly (origin and at both default to the world origin: the parts stay where they are drawn), so the component can be built at its own origin and moved as one. parent names the component this one sits in (a sub-assembly), kept on each part as the property Parent component and listed in the bill of materials; empty (the default) is a top-level component. grounded marks it as fixed (property Grounded = yes): the assembly mate solver holds all grounded parts at their placed positions. material and colour dress every solid of the component at once (a material name such as Oak or ABS Plastic, a colour as #rrggbb or a name); empty keeps what each solid has."; useWhen "Use it to combine separate solids into one named component with its own origin and units."; }
  outputs {
    output List<Solid> parts source steps.parts;
  }
  parameters {
    parameter List<Solid> solids required;
    parameter String name default "Component";
    parameter String units domain ["mm", "cm", "m", "in", "ft"] default "mm";
    parameter Point origin default {coordinates:[0 m,0 m,0 m]};
    parameter Real nx default 0; parameter Real ny default 0; parameter Real nz default 1;
    parameter Point at default {coordinates:[0 m,0 m,0 m]};
    parameter Real atNx default 0; parameter Real atNy default 0; parameter Real atNz default 1;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
    parameter String parent default "";
    parameter Boolean grounded default false;
    parameter String material default "";
    parameter String colour default "";
  }
  steps {
    let List<Solid> parts = [];
    for each item in inputs.solids {
      module Geometry.Operations.SetProperty named;
      named.solid = item; named.name = "Component"; named.value = inputs.name;
      module Geometry.Operations.SetProperty drawn;
      drawn.solid = named.solid; drawn.name = "Units"; drawn.value = inputs.units;
      module Geometry.Assembly.MateSolid placed;
      placed.solid = drawn.solid;
      placed.fromPoint = inputs.origin;
      placed.fromNx = inputs.nx;
      placed.fromNy = inputs.ny;
      placed.fromNz = inputs.nz;
      placed.toPoint = inputs.at;
      placed.toNx = inputs.atNx;
      placed.toNy = inputs.atNy;
      placed.toNz = inputs.atNz;
      placed.angle = inputs.angle;
      placed.offset = 0 m;
      module Geometry.Operations.SetProperty nested;
      nested.solid = placed.solid;
      nested.name = "Parent component";
      nested.value = inputs.parent;
      nested.skipEmpty = true;
      module Geometry.Operations.SetProperty fixed;
      fixed.solid = nested.solid;
      fixed.name = "Grounded";
      fixed.value = "yes";
      fixed.when = inputs.grounded;
      if inputs.material != "" or inputs.colour != "" {
        module Geometry.Operations.AssignMaterial dressed;
        dressed.solid = fixed.solid;
        dressed.material = inputs.material;
        dressed.colour = inputs.colour;
        append dressed.solid to parts;
      } else {
        append fixed.solid to parts;
      }
    }
  }
}

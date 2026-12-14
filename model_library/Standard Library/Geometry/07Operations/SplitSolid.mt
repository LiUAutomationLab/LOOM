MT SplitSolid {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Split a solid with a plane into two solids: the part above the plane (the side its normal points to) first, then the part below, built from two TrimByPlane. The plane must cut the solid, or one of the parts is empty and an error says so."; useWhen "Use it to cut a solid into two separate pieces with a plane; for keeping only one side use TrimByPlane."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
  }
  algorithm {
    let List<Solid> parts = [];
    module Geometry.Operations.TrimByPlane above;
    above.solid = inputs.solid;
    above.plane = inputs.plane;
    above.keep = "above";
    append above.solid to parts;
    module Geometry.Operations.TrimByPlane below;
    below.solid = inputs.solid;
    below.plane = inputs.plane;
    below.keep = "below";
    append below.solid to parts;
  }
}

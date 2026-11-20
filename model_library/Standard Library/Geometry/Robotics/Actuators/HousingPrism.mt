MT HousingPrism {
  descriptor { classId "d214b2b5ca42aaa87aa557db6c9442947409878bf5a57b16fe4f4bccd758f42e"; usage Template; }
  naturalLanguage { summary "Extrude an explicitly selected round or circle-clipped square envelope. This geometric form is supplied by MT data, not a product-name dispatch."; }
  methodSignature {
    input String form source configuration.form;
    input Length radius source configuration.radius;
    input Length halfWidth source configuration.halfWidth;
    input Length start source configuration.start;
    input Length end source configuration.end;
    output Solid solid source algorithm.solid;
  }
  configuration {
    parameter String form default "round";
    parameter Length radius required;
    parameter Length halfWidth required;
    parameter Length start default 0 m;
    parameter Length end default 0.05 m;
  }
  algorithm {
    check inputs.form == "round" or inputs.form == "clippedSquare";
    module Geometry.Solids.CylinderAlongZ cylinder;
    cylinder.radius = inputs.radius; cylinder.start = inputs.start; cylinder.end = inputs.end;
    let List<Solid> variants = [cylinder.solid];
    if inputs.form == "clippedSquare" {
      module Geometry.Solids.BoxSolid box;
      box.minimum = {coordinates: [-inputs.halfWidth,-inputs.halfWidth,inputs.start]};
      box.maximum = {coordinates: [inputs.halfWidth,inputs.halfWidth,inputs.end]};
      module Geometry.Boolean.BooleanIntersection clipped;
      clipped.target = box.solid; clipped.tool = cylinder.solid;
      append clipped.solid to variants;
    }
    let Solid solid = variants[count(variants) - 1];
  }
}

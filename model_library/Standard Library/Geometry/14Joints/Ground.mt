MT Ground {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Ground: fix one part of an assembly so the joints move the others instead. grounded is that part as the joints posed it; every part of the list (the grounded one too) gets the inverse of the moves the grounded part was given, so it stands where it was drawn and the rest keep their places relative to it. Drive a joint and the other side moves."; useWhen "Use it to fix one part in place so joints move the others, for a part that should not move use GroundSolid."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter List<Solid> solids required;
    parameter Solid grounded required;
  }
  algorithm {
    let List<Solid> parts = [];
    for each item in inputs.solids {
      module Geometry.Joints.GroundSolid fixed;
      fixed.solid = item; fixed.grounded = inputs.grounded;
      append fixed.solid to parts;
    }
  }
}

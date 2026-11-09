MT SolidBetweenPlanes {
  descriptor { usage Template; }
  naturalLanguage { summary "Keep the part of a supplied solid on the positive side of both supplied planes. Opposing parallel normals define a slab; intersecting planes define a wedge. Plane placement and direction belong to the caller."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input Plane firstPlane source configuration.firstPlane;
    input Plane secondPlane source configuration.secondPlane;
    output Solid solid source algorithm.second.result;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane firstPlane required;
    parameter Plane secondPlane required;
  }
  algorithm {
    module Geometry.Solids.ClipSolidByPlane first;
    first.solid = inputs.solid;
    first.plane = inputs.firstPlane;
    first.keepPositive = true;
    module Geometry.Solids.ClipSolidByPlane second;
    second.solid = first.result;
    second.plane = inputs.secondPlane;
    second.keepPositive = true;
  }
}

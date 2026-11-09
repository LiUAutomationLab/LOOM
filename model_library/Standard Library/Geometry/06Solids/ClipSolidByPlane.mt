MT ClipSolidByPlane {
  descriptor { usage Template; implementation Primitive; }
  naturalLanguage { summary "Intersect a native solid with one directed infinite plane half-space. keepPositive selects the normal side; the intersection creates a planar closing face. Requires exactly one retained solid."; }
  methodSignature {
    input Solid solid source configuration.solid;
    input Plane plane source configuration.plane;
    input Boolean keepPositive source configuration.keepPositive;
    output Solid result;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter Boolean keepPositive default true;
  }
  algorithm {
    operation clipSolidByPlane;
    arguments { solid = inputs.solid; plane = inputs.plane; keepPositive = inputs.keepPositive; }
  }
}

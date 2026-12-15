MT RectangleProfile {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a rectangular closed profile anchored at an input point on an input plane."; useWhen "Use it to create a standard rectangular profile anchored at a specific point on a plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  outputs {
    input Point anchorPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    output Profile profile;
  }

  parameters {
    parameter Length width domain [0.001 m, 1000 m] default 1 m;
    parameter Length height domain [0.001 m, 1000 m] default 1 m;
  }

  steps {
    operation rectangleProfile;
    arguments {
      anchorPoint = inputs.anchorPoint;
      plane = inputs.plane;
      width = inputs.width;
      height = inputs.height;
    }
  }

}

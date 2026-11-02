MT RectangleProfile {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a rectangular closed profile anchored at an input point on an input plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Point anchorPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length width source configuration.width;
    value Length height source configuration.height;
    output Profile profile;
  }

  configuration {
    parameter Length width domain [0.001 m, 1000 m] default 1 m;
    parameter Length height domain [0.001 m, 1000 m] default 1 m;
  }

  algorithm {
    operation rectangleProfile;
    arguments {
      anchorPoint = inputs.anchorPoint;
      plane = inputs.plane;
      width = inputs.width;
      height = inputs.height;
    }
  }

}

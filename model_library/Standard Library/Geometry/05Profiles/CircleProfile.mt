MT CircleProfile {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a circular closed profile centered at an input point on an input plane."; useWhen "Use it to create a simple circular closed profile centered at a point on a plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Point centerPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length radius source configuration.radius;
    output Profile profile;
  }

  configuration {
    parameter Length radius domain [0.001 m, 500 m] default 0.5 m;
  }

  algorithm {
    operation circleProfile;
    arguments {
      center = inputs.centerPoint;
      plane = inputs.plane;
      radius = inputs.radius;
    }
  }

}

MT CircleProfile {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a circular closed profile centered at an input point on an input plane."; useWhen "Use it to create a simple circular closed profile centered at a point on a plane.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  outputs {
    input Point centerPoint cardinality [1, 1];
    input Plane plane cardinality [1, 1];
    value Length radius source parameters.radius;
    output Profile profile;
  }

  parameters {
    parameter Length radius domain [0.001 m, 500 m] default 0.5 m;
  }

  steps {
    operation circleProfile;
    arguments {
      center = inputs.centerPoint;
      plane = inputs.plane;
      radius = inputs.radius;
    }
  }

}

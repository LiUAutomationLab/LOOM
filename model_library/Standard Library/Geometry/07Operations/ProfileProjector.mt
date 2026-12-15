MT ProfileProjector {
  descriptor { implementation Primitive; }
  about {
    summary "Projects a closed profile onto a supplied target surface."; useWhen "Use it to project a closed profile onto a target surface, for example to create a sketch on a curved face.";
    concepts {
      Geometry.ClosedProfile;
      Geometry.Surface;
    }
  }

  outputs {
    input Profile profile cardinality [1, 1];
    input Plane sourcePlane cardinality [1, 1];
    input Surface targetSurface cardinality [1, 1];
    value ProjectionDirection direction source parameters.direction;
    output Profile projectedProfile;
  }

  parameters {
    parameter ProjectionDirection direction default NormalToProfile;
  }

  steps {
    operation projectProfile;
    arguments {
      profile = inputs.profile;
      sourcePlane = inputs.sourcePlane;
      targetSurface = inputs.targetSurface;
      direction = inputs.direction;
    }
  }

}


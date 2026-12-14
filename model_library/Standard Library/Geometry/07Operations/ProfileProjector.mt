MT ProfileProjector {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Projects a closed profile onto a supplied target surface."; useWhen "Use it to project a closed profile onto a target surface, for example to create a sketch on a curved face.";
    concepts {
      Geometry.ClosedProfile;
      Geometry.Surface;
    }
  }

  methodSignature {
    input Profile profile cardinality [1, 1];
    input Plane sourcePlane cardinality [1, 1];
    input Surface targetSurface cardinality [1, 1];
    value ProjectionDirection direction source configuration.direction;
    output Profile projectedProfile;
  }

  configuration {
    parameter ProjectionDirection direction default NormalToProfile;
  }

  algorithm {
    operation projectProfile;
    arguments {
      profile = inputs.profile;
      sourcePlane = inputs.sourcePlane;
      targetSurface = inputs.targetSurface;
      direction = inputs.direction;
    }
  }

}


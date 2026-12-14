MT MultiSectionSurface {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a surface between two section profiles, controlled by two guide curves."; useWhen "Use it to create a surface between two profiles, controlled by two guide curves.";
    aliases {
      "multi-section surface";
      "guided surface";
    }
    concepts {
      Geometry.Surface;
    }
  }

  methodSignature {
    input Profile startProfile cardinality [1, 1];
    input Profile endProfile cardinality [1, 1];
    input Curve guideA cardinality [1, 1];
    input Curve guideB cardinality [1, 1];
    output Surface surface;
  }

  algorithm {
    operation multiSectionSurface;
    arguments {
      startProfile = inputs.startProfile;
      endProfile = inputs.endProfile;
      guideA = inputs.guideA;
      guideB = inputs.guideB;
    }
  }

}

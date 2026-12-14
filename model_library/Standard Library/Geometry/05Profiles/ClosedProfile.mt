MT ClosedProfile {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Builds a closed profile from a variable-length ordered collection of connected boundary curves."; useWhen "Use it to build a closed profile from a variable-length ordered collection of connected boundary curves.";
    concepts {
      Geometry.ClosedProfile;
    }
  }

  methodSignature {
    input Curve boundaryCurves cardinality [1, *];
    output Profile profile;
  }

  algorithm {
    operation createClosedProfile;
    arguments {
      curves = inputs.boundaryCurves;
    }
  }

}

MT GuidedLoft {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a lofted solid through an ordered set of profile planes and along optional guide curves.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Profile profiles cardinality [2, *];
    input Curve guideCurves cardinality [0, *];
    output Solid solid;
  }

  algorithm {
    operation guidedLoft;
    arguments {
      profiles = inputs.profiles;
      guides = inputs.guideCurves;
    }
  }

}

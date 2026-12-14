MT GeometryAssembly {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Groups a supplied collection of solids into one named geometric assembly without changing member geometry."; useWhen "Group a supplied collection of solids into one named geometric assembly without changing member geometry.";
    concepts {
      Geometry.GeometryCollection;
    }
  }

  methodSignature {
    input Solid members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  algorithm {
    operation collectGeometry;
    arguments {
      solids = inputs.members;
    }
  }

}

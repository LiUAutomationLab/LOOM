MT GeometryAssembly {
  descriptor { implementation Primitive; }
  about {
    summary "Groups a supplied collection of solids into one named geometric assembly without changing member geometry."; useWhen "Group a supplied collection of solids into one named geometric assembly without changing member geometry.";
    concepts {
      Geometry.GeometryCollection;
    }
  }

  outputs {
    input Solid members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  steps {
    operation collectGeometry;
    arguments {
      solids = inputs.members;
    }
  }

}

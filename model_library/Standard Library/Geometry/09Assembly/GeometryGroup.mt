MT GeometryGroup {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Groups an ordered set of existing geometry objects without changing their geometry."; useWhen "Group an ordered set of existing geometry objects into a geometric assembly without changing their geometry.";
    concepts { Geometry.GeometryCollection; }
  }

  methodSignature {
    input GeometryMember members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  algorithm {
    operation groupGeometry;
    arguments {
      members = inputs.members;
    }
  }
}

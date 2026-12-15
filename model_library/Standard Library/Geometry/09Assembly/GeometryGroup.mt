MT GeometryGroup {
  descriptor { implementation Primitive; }
  about {
    summary "Groups an ordered set of existing geometry objects without changing their geometry."; useWhen "Group an ordered set of existing geometry objects into a geometric assembly without changing their geometry.";
    concepts { Geometry.GeometryCollection; }
  }

  outputs {
    input GeometryMember members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  steps {
    operation groupGeometry;
    arguments {
      members = inputs.members;
    }
  }
}

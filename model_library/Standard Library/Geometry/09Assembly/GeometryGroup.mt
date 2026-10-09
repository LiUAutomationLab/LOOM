MT GeometryGroup {
  naturalLanguage {
    summary "Groups an ordered set of existing geometry objects without changing their geometry.";
    concepts { Geometry.GeometryCollection; }
  }

  methodSignature {
    input GeometryMember members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  geometry {
    frame CoordinateFrame localFrame {
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    module Geometry.Interfaces.GeometrySetInterface source;
    require interface source.contract as membersPort cardinality [1, 1];
    output GeometryCollection assembly {
      requires { membersPort; }
      realization auto;
    }
    operation groupGeometry;
    arguments { members = source.contract.members; }
  }
}

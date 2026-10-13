MT GeometryAssembly {
  naturalLanguage {
    summary "Groups a supplied collection of solids into one named geometric assembly without changing member geometry.";
    concepts {
      Geometry.GeometryCollection;
    }
  }

  methodSignature {
    input Solid members cardinality [1, *];
    output GeometricAssembly assembly;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.SolidSetInterface members;
    module Geometry.Interfaces.GeometrySetInterface resultInterface;
    require interface members.contract as memberPort cardinality [1, 1];
    expose interface resultInterface.contract as assemblyPort cardinality [0, 64];
    output GeometryCollection assembly {
      requires {
        memberPort;
      }
      realization auto;
    }


    operation collectGeometry;
    arguments {
      solids = collect(
        members.contract.solids[i],
        i = 1..count(members.contract.solids)
      );
    }
    bindings {
      resultInterface.contract.members = assembly;
    }

  }

}

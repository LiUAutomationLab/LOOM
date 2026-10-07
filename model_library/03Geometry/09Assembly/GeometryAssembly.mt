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

  geometryObjects {
    module Geometry.Interfaces.SolidSetInterface members;
    require interface members.contract as memberPort cardinality [1, 1];
    output GeometryCollection assembly {
      requires {
        memberPort;
      }
      realization auto;
    }
  }
  geometryMethods {
    operation collectGeometry;
    arguments {
      solids = collect(
        members.contract.solids[i],
        i = 1..count(members.contract.solids)
      );
    }
  }
}

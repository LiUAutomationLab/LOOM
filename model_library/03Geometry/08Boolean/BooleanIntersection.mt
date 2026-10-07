MT BooleanIntersection {
  naturalLanguage {
    summary "Returns the shared volume of two input solids.";
    concepts {
      Geometry.Solid;
    }
  }

  geometryObjects {
    module Geometry.Interfaces.SolidPairInterface operands;
    module Geometry.Interfaces.SolidInterface resultInterface;
    require interface operands.contract as operandsPort cardinality [1, 1];
    expose interface resultInterface.contract as solidPort cardinality [0, 64];
    output Solid solid {
      requires {
        operandsPort;
      }
      realization auto;
    }
  }
  geometryMethods {
    operation booleanIntersection;
    arguments {
      target = operands.contract.target;
      tool = operands.contract.tool;
    }
    bindings {
      resultInterface.contract.solid = solid;
    }
  }
}


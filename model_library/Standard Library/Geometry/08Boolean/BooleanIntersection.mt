MT BooleanIntersection {
  naturalLanguage {
    summary "Returns the shared volume of two input solids.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Solid target cardinality [1, 1];
    input Solid tool cardinality [1, 1];
    output Solid solid;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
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


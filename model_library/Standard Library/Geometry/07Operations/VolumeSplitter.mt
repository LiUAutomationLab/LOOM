MT VolumeSplitter {
  naturalLanguage {
    summary "Splits a target solid with a second solid and returns the resulting solid collection.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Solid target cardinality [1, 1];
    input Solid tool cardinality [1, 1];
    output SolidCollection parts;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.SolidPairInterface operands;
    module Geometry.Interfaces.SolidSetInterface resultInterface;
    require interface operands.contract as operandsPort cardinality [1, 1];
    expose interface resultInterface.contract as partsPort cardinality [0, 64];
    output SolidCollection parts {
      requires {
        operandsPort;
      }
      realization auto;
    }


    operation splitVolume;
    arguments {
      target = operands.contract.target;
      tool = operands.contract.tool;
    }
    bindings {
      resultInterface.contract.solids = parts;
    }

  }

}


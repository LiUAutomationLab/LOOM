MT VolumeSplitter {
  naturalLanguage {
    summary "Splits a target solid with a second solid and returns the resulting solid collection.";
    concepts {
      Geometry.Solid;
    }
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.SolidPairInterface operands;
    require interface operands.contract as operandsPort cardinality [1, 1];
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

  }

}


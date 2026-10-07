MT VolumeSplitter {
  naturalLanguage {
    summary "Splits a target solid with a second solid and returns the resulting solid collection.";
    concepts {
      Geometry.Solid;
    }
  }

  geometryObjects {
    module Geometry.Interfaces.SolidPairInterface operands;
    require interface operands.contract as operandsPort cardinality [1, 1];
    output SolidCollection parts {
      requires {
        operandsPort;
      }
      realization auto;
    }
  }
  geometryMethods {
    operation splitVolume;
    arguments {
      target = operands.contract.target;
      tool = operands.contract.tool;
    }
  }
}


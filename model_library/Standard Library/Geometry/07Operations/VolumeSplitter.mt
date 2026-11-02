MT VolumeSplitter {
  descriptor { implementation Primitive; }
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

  algorithm {
    operation splitVolume;
    arguments {
      target = inputs.target;
      tool = inputs.tool;
    }
  }

}


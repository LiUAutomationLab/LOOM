MT BooleanUnion {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Combines two input solids and returns their Boolean union.";
    concepts {
      Geometry.Solid;
    }
  }

  methodSignature {
    input Solid target cardinality [1, 1];
    input Solid tool cardinality [1, 1];
    output Solid solid;
  }

  algorithm {
    operation booleanUnion;
    arguments {
      target = inputs.target;
      tool = inputs.tool;
    }
  }

}


MT BooleanDifference {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Subtracts a tool solid from a target solid.";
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
    operation booleanDifference;
    arguments {
      target = inputs.target;
      tool = inputs.tool;
    }
  }

}


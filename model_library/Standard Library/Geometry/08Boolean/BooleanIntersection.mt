MT BooleanIntersection {
  descriptor { implementation Primitive; }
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

  algorithm {
    operation booleanIntersection;
    arguments {
      target = inputs.target;
      tool = inputs.tool;
    }
  }

}


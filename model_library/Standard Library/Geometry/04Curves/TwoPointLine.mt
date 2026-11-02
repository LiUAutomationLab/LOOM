MT TwoPointLine {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a straight line between two supplied three-dimensional points.";
    concepts {
      Geometry.Line3D;
    }
  }

  methodSignature {
    input Point startPoint cardinality [1, 1];
    input Point endPoint cardinality [1, 1];
    output Line line;
    objectMapping {
      startPoint = startPoint;
      endPoint = endPoint;
    }
  }

  algorithm {
    operation lineBetweenPoints;
    arguments {
      start = inputs.startPoint;
      end = inputs.endPoint;
    }
  }

}

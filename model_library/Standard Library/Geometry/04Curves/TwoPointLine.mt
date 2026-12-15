MT TwoPointLine {
  descriptor { implementation Primitive; }
  about {
    summary "Creates a straight line between two supplied three-dimensional points."; useWhen "Use it to create a straight line between two specific 3D points, for example to define an axis.";
    concepts {
      Geometry.Line3D;
    }
  }

  outputs {
    input Point startPoint cardinality [1, 1];
    input Point endPoint cardinality [1, 1];
    output Line line;
    objectMapping {
      startPoint = startPoint;
      endPoint = endPoint;
    }
  }

  steps {
    operation lineBetweenPoints;
    arguments {
      start = inputs.startPoint;
      end = inputs.endPoint;
    }
  }

}

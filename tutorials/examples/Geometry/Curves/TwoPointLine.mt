MT TwoPointLine {
  methodSignature {
    input Point startPoint cardinality [1, 1];
    input Point endPoint cardinality [1, 1];
    output Line line;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation lineBetweenPoints;
  }
}

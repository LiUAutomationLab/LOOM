MT GeometryGroup {
  methodSignature {
    input GeometryMember members cardinality [1, *];
    output GeometryCollection collection;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation groupGeometry;
  }
}

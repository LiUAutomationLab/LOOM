MT PointOffset {
  methodSignature {
    input Point referencePoint cardinality [1, 1];
    value Length dx;
    value Length dy;
    value Length dz;
    output Point point;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation pointOffset;
  }
}

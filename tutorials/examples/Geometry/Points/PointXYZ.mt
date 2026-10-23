MT PointXYZ {
  methodSignature {
    value Length x;
    value Length y;
    value Length z;
    output Point point;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    operation pointXYZ;
  }
}

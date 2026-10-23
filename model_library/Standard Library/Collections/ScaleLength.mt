MT ScaleLength {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Multiply one length by a dimensionless scalar."; }
  methodSignature {
    value Length length;
    value Real factor;
    output Length scaled;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output GeometryCollection result { realization auto; }
    operation scaleLength;
  }
}

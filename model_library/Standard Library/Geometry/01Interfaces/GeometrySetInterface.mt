MT GeometrySetInterface {
  naturalLanguage {
    summary "Carries an ordered set of geometry objects as one assembly input.";
    concepts { Interfaces.GeometryInterface; Geometry.GeometryCollection; }
  }

  geometry {
    frame CoordinateFrame localFrame {
      translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1];
    }
    interface GeometrySet contract {
      field GeometryCollection members placeholder [];
    }
  }
}

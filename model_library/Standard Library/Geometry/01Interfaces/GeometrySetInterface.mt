MT GeometrySetInterface {
  descriptor { role Interface; }
  naturalLanguage {
    summary "Carries an ordered set of geometry objects as one assembly input.";
    concepts { Interfaces.GeometryInterface; Geometry.GeometryCollection; }
  }

  contract {
    interface GeometrySet contract {
      field GeometryCollection members placeholder [];
    }
  }
}

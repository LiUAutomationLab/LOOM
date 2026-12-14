MT PanelConstructor {
  descriptor { role Interface; }
  contract {
    interface Method build {
      input Length width;
      input Length height;
      input Length thickness;
      input Integer windowRows;
      input Boolean fullGlazing;
      input Boolean wicket;
      input Length windowHeight;
      input Length windowSill;
      input Length wicketWidth;
      input Length wicketHeight;
      input Boolean ribbed;
      input Boolean wicketRightHinged;
      input Angle wicketAngle;
      output List<Solid> outside;
      output List<Solid> inside;
      output List<Solid> cores;
      output List<Solid> trims;
      output List<Solid> glazing;
      output List<Solid> wickets;
    }
  }
}

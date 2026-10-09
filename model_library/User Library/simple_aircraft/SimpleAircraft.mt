MT SimpleAircraft {
  descriptor { designId "simple_aircraft"; }
  naturalLanguage { summary "Aircraft imported from external geometry source."; }
  engineering {
    module simple_aircraft.Components.Wing wing;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

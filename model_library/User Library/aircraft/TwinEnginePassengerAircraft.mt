MT TwinEnginePassengerAircraft {
  descriptor { designId "aircraft"; }
  naturalLanguage { summary "Primary product"; }
  engineering {
    module aircraft.Components.Fuselage fuselage;
    module aircraft.Components.Wing wing;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

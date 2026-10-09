MT AircraftModel {
  descriptor { designId "threesectionwing"; }
  naturalLanguage { summary "Three placed cross-sections with a shared sampled profile and a derived straight-line skeleton."; }
  engineering {
    module threesectionwing.Components.Wing wing;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

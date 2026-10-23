MT LoftSurface {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Open CASCADE open ruled shell through strictly ordered coaxial circular profiles; not a solid."; }
  methodSignature {
    value List<Profile> profiles;
    output Surface surface;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    output Surface surface { realization auto; }
    operation loftSurface;
  }
}

MT Building {
  descriptor { designId "straightwall"; }
  naturalLanguage { summary "One placed rectangular region, its supplied reference line, and a derived twelve-edge skeleton."; }
  engineering {
    module straightwall.Components.Wall wall;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

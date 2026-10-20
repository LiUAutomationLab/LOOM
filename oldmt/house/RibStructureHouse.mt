MT RibStructureHouse {
  descriptor { designId "house"; }
  naturalLanguage { summary "Residential shelter with a ribbed structural system and ribbed roof"; }
  engineering {
    module house.Components.RibFrame rib_frame;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

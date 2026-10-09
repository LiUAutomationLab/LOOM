MT KiloClassSubmarine {
  descriptor { designId "submarine"; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  engineering {
    module submarine.Components.MainHull main_hull;
    module submarine.Components.Sail sail;
    module submarine.Components.SailPlanes sail_planes;
    module submarine.Components.Rudder rudder;
    module submarine.Components.Propeller propeller;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

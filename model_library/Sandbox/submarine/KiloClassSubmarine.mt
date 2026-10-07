MT KiloClassSubmarine {
  descriptor { designId "submarine"; }
  naturalLanguage { summary "Underwater vessel for maritime operations"; }
  engineering {
    module Sandbox.submarine.Components.MainHull main_hull;
    module Sandbox.submarine.Components.Sail sail;
    module Sandbox.submarine.Components.SailPlanes sail_planes;
    module Sandbox.submarine.Components.Rudder rudder;
    module Sandbox.submarine.Components.Propeller propeller;
  }
}

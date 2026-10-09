MT VerticalStabilizer {
  naturalLanguage {
    summary "Represents the vertical tail surface providing directional stability and yaw control.";
    concepts {
      PhysicalArchitecture.SteeringSurface;
    }
  }

  configuration {
    parameter Length height domain [0.5 m, 20 m] default 4 m;
    parameter Length rootChord domain [0.2 m, 15 m] default 3 m;
    parameter Angle sweep domain [-10 deg, 70 deg] default 35 deg;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface rootAttachment;
    require interface rootAttachment.contract as rootPort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

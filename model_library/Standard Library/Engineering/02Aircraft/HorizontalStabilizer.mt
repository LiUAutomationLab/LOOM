MT HorizontalStabilizer {
  naturalLanguage {
    summary "Represents one horizontal tail surface providing pitch stability and trim authority.";
    concepts {
      PhysicalArchitecture.LiftingSurface;
      PhysicalArchitecture.SteeringSurface;
    }
  }

  configuration {
    parameter Length span domain [0.5 m, 30 m] default 5 m;
    parameter Length rootChord domain [0.2 m, 10 m] default 1.5 m;
    parameter Angle sweep domain [-10 deg, 60 deg] default 30 deg;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface rootAttachment;
    require interface rootAttachment.contract as rootPort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

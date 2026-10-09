MT Wing {
  naturalLanguage {
    summary "Represents one aircraft lifting surface with a fuselage root attachment and an engine attachment location.";
    concepts {
      PhysicalArchitecture.LiftingSurface;
    }
  }

  configuration {
    parameter Length span domain [1 m, 80 m] default 12 m;
    parameter Length rootChord domain [0.2 m, 20 m] default 2.5 m;
    parameter Real taperRatio domain [0.05, 1] default 0.48;
    parameter Angle sweep domain [-10 deg, 60 deg] default 25 deg;
    parameter Angle dihedral domain [-10 deg, 20 deg] default 5 deg;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface rootAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface engineAttachment;
    require interface rootAttachment.contract as rootPort cardinality [1, 1];
    expose interface engineAttachment.contract as enginePort cardinality [0, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

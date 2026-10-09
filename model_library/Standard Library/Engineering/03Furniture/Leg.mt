MT Leg {
  naturalLanguage {
    summary "Represents one load-bearing furniture leg attached to a supported body.";
    concepts {
      PhysicalArchitecture.SupportMember;
    }
  }

  configuration {
    parameter Length height domain [0.05 m, 3 m] default 0.75 m;
    parameter Length width domain [0.005 m, 0.5 m] default 0.05 m;
    parameter Length depth domain [0.005 m, 0.5 m] default 0.05 m;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface rootAttachment;
    require interface rootAttachment.contract as rootPort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

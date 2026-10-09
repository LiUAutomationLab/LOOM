MT LandingGear {
  naturalLanguage {
    summary "Represents the complete aircraft ground-support assembly as one bounded first-level component.";
    aliases {
      "undercarriage";
    }
    concepts {
      PhysicalArchitecture.SupportMember;
    }
  }

  configuration {
    parameter Length track domain [0.5 m, 20 m] default 6 m;
    parameter Length wheelbase domain [1 m, 40 m] default 14 m;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface bodyAttachment;
    require interface bodyAttachment.contract as bodyPort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

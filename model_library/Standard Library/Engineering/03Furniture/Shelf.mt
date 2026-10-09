MT Shelf {
  naturalLanguage {
    summary "Represents one horizontal load-bearing shelf with four support attachment locations.";
    concepts {
      PhysicalArchitecture.LoadBearingPlate;
    }
  }

  configuration {
    parameter Length width domain [0.1 m, 5 m] default 1 m;
    parameter Length depth domain [0.1 m, 2 m] default 0.3 m;
    parameter Length thickness domain [0.005 m, 0.2 m] default 0.025 m;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface frontLeftAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface frontRightAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rearLeftAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rearRightAttachment;
    expose interface frontLeftAttachment.contract as frontLeftSupportPort cardinality [0, 1];
    expose interface frontRightAttachment.contract as frontRightSupportPort cardinality [0, 1];
    expose interface rearLeftAttachment.contract as rearLeftSupportPort cardinality [0, 1];
    expose interface rearRightAttachment.contract as rearRightSupportPort cardinality [0, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

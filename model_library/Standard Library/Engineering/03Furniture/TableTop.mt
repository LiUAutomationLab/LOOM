MT TableTop {
  naturalLanguage {
    summary "Represents the load-bearing horizontal top of a table and exposes four leg attachment locations.";
    concepts {
      PhysicalArchitecture.LoadBearingPlate;
    }
  }

  configuration {
    parameter Length width domain [0.2 m, 5 m] default 1.4 m;
    parameter Length depth domain [0.2 m, 3 m] default 0.8 m;
    parameter Length thickness domain [0.005 m, 0.2 m] default 0.04 m;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface frontLeftAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface frontRightAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rearLeftAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rearRightAttachment;
    expose interface frontLeftAttachment.contract as frontLeftLegPort cardinality [0, 1];
    expose interface frontRightAttachment.contract as frontRightLegPort cardinality [0, 1];
    expose interface rearLeftAttachment.contract as rearLeftLegPort cardinality [0, 1];
    expose interface rearRightAttachment.contract as rearRightLegPort cardinality [0, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

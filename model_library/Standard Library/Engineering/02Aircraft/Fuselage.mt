MT Fuselage {
  naturalLanguage {
    summary "Represents the primary aircraft body and exposes structural attachment locations for major first-level assemblies.";
    aliases {
      "aircraft body";
      "pressure body";
    }
    concepts {
      PhysicalArchitecture.PressureContainingBody;
      PhysicalArchitecture.StructuralShell;
    }
  }

  configuration {
    parameter Length length domain [2 m, 100 m] default 25 m;
    parameter Length diameter domain [0.5 m, 15 m] default 3 m;
    derived Real finenessRatio domain [2, 30];
    relations {
      finenessRatio = length / diameter;
    }
    constraints {
      length > diameter;
    }
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface leftWingAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rightWingAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface leftTailAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface rightTailAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface verticalTailAttachment;
    module Engineering.Interfaces.StructuralAttachmentInterface landingGearAttachment;
    expose interface leftWingAttachment.contract as leftWingPort cardinality [0, 1];
    expose interface rightWingAttachment.contract as rightWingPort cardinality [0, 1];
    expose interface leftTailAttachment.contract as leftTailPort cardinality [0, 1];
    expose interface rightTailAttachment.contract as rightTailPort cardinality [0, 1];
    expose interface verticalTailAttachment.contract as verticalTailPort cardinality [0, 1];
    expose interface landingGearAttachment.contract as landingGearPort cardinality [0, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

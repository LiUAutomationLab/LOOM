MT Robot {
  naturalLanguage {
    summary "Represents a configurable industrial robot as one production-system assembly.";
    concepts {
      PhysicalArchitecture.Assembly;
    }
  }

  configuration {
    parameter Integer axisCount domain [1, 12] default 6;
    parameter Length reach domain [0.1 m, 10 m] default 1.5 m;
    parameter Mass payloadCapacity domain [0 kg, 5000 kg] default 20 kg;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface baseAttachment;
    require interface baseAttachment.contract as basePort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

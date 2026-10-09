MT Conveyor {
  naturalLanguage {
    summary "Represents a bounded material-handling conveyor assembly.";
    concepts {
      PhysicalArchitecture.Assembly;
    }
  }

  configuration {
    parameter Length length domain [0.2 m, 500 m] default 5 m;
    parameter Length width domain [0.1 m, 10 m] default 0.8 m;
    parameter Real beltSpeed domain [0, 20] default 1;
    parameter Mass payloadCapacity domain [0 kg, 100000 kg] default 100 kg;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface supportAttachment;
    require interface supportAttachment.contract as supportPort cardinality [1, 16];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

MT Engine {
  naturalLanguage {
    summary "Represents one aircraft propulsion assembly attached through a structural mount.";
    aliases {
      "turbofan";
      "powerplant";
    }
    concepts {
      PhysicalArchitecture.Propulsor;
    }
  }

  configuration {
    parameter Length diameter domain [0.2 m, 8 m] default 2.8 m;
    parameter Length length domain [0.5 m, 15 m] default 5 m;
    parameter Force ratedThrust domain [1000 N, 1000000 N] default 300000 N;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface mountAttachment;
    require interface mountAttachment.contract as mountPort cardinality [1, 1];
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

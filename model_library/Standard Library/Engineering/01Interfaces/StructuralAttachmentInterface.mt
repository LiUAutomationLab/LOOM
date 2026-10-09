MT StructuralAttachmentInterface {
  naturalLanguage {
    summary "Carries a functional structural attachment contract without prescribing its geometric realization.";
    aliases {
      "structural mount";
      "load-bearing attachment";
    }
    concepts {
      Interfaces.EngineeringInterface;
    }
  }

  engineering {
    interface StructuralAttachment contract {
      field ReferenceFrame frame placeholder referenceFrame(0 m, 0 m, 0 m);
      field AttachmentRegion region placeholder attachmentRegion("unspecified");
      field LoadPath loadPath optional;
    }
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
  }
}

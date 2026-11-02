MT StructuralAttachmentInterface {
  descriptor { role Interface; }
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

  contract {
    interface StructuralAttachment contract {
      field ReferenceFrame frame placeholder referenceFrame(0 m, 0 m, 0 m);
      field AttachmentRegion region placeholder attachmentRegion("unspecified");
      field LoadPath loadPath optional;
    }
  }

}

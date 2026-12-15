MT Leg {
  descriptor { role Declaration; }
  about {
    summary "Represents one load-bearing furniture leg attached to a supported body.";
    concepts {
      PhysicalArchitecture.SupportMember;
    }
  }

  parameters {
    parameter Length height domain [0.05 m, 3 m] default 0.75 m;
    parameter Length width domain [0.005 m, 0.5 m] default 0.05 m;
    parameter Length depth domain [0.005 m, 0.5 m] default 0.05 m;
  }

  engineering {
    module Engineering.Interfaces.StructuralAttachmentInterface rootAttachment;
    require interface rootAttachment.contract as rootPort cardinality [1, 1];
  }

}

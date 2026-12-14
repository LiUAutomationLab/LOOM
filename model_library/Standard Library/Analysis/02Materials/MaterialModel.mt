MT MaterialModel {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "How a material behaves in an analysis: the constitutive model and the values it reads.";
    concepts {
      Analysis.MaterialModel;
    }
  }

  configuration {
    parameter String behaviour domain ["linear elastic", "elastoplastic", "orthotropic", "hyperelastic"] default "linear elastic";
  }

  engineering {
    module Materials.Interfaces.MaterialInterface material;
    require interface material.contract as materialPort cardinality [1, 1];
  }

}

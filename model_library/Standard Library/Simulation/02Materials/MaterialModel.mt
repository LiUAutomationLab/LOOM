MT MaterialModel {
  descriptor { role Declaration; }
  about {
    summary "How a material behaves in an analysis: the constitutive model and the values it reads.";
    concepts {
      Simulation.MaterialModel;
    }
  }

  parameters {
    parameter String behaviour domain ["linear elastic", "elastoplastic", "orthotropic", "hyperelastic"] default "linear elastic";
  }

  engineering {
    module Materials.Interfaces.MaterialInterface material;
    require interface material.contract as materialPort cardinality [1, 1];
  }

}

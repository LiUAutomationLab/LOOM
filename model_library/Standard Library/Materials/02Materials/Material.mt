MT Material {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "One material that means the same thing in every domain: its family, grade and properties.";
    concepts {
      Materials.Material;
    }
  }

  configuration {
    parameter String family domain ["metal", "polymer", "ceramic", "composite", "wood", "other"] default "metal";
    parameter String name default "Steel";
    parameter Real density domain [0, 100000] default 7850;
  }

  engineering {
    module Materials.Interfaces.MaterialInterface material;
    expose interface material.contract as materialPort cardinality [1, 1];
  }

}

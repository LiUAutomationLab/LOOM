MT MaterialGrade {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A material grade as a standard defines it, such as EN 10025 S355 or ASTM A36.";
    concepts {
      Materials.MaterialGrade;
    }
  }

  configuration {
    parameter String standard default "EN 10025-2";
    parameter String designation default "S355JR";
  }

  engineering {
    module Materials.Interfaces.MaterialInterface material;
    expose interface material.contract as materialPort cardinality [1, 1];
  }

}

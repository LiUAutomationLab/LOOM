MT SystemElement {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "A part of a system that does one or more functions: a product, a person or software.";
    concepts {
      Systems.Element;
    }
  }

  engineering {
    module Systems.Interfaces.AspectInterface aspect;
    expose interface aspect.contract as aspectPort cardinality [1, 1];
  }

}

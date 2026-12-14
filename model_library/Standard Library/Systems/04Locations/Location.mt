MT Location {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "Where something is: a site, a building, a room or a position in a product.";
    concepts {
      Systems.Location;
    }
  }

  engineering {
    module Systems.Interfaces.AspectInterface aspect;
    expose interface aspect.contract as aspectPort cardinality [1, 1];
  }

}

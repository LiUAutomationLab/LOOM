MT DispatchPattern<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Explicit pattern expansion followed by strict Dispatch. Matching order and original indices are retained."; }
  methodSignature {
    value List<T> items source configuration.items;
    value List<Boolean> pattern source configuration.pattern;
    output List<T> matched source algorithm.partitioned.matched;
    output List<T> unmatched source algorithm.partitioned.unmatched;
    output List<Integer> matchedIndices source algorithm.partitioned.matchedIndices;
    output List<Integer> unmatchedIndices source algorithm.partitioned.unmatchedIndices;
  }
  configuration {
    parameter List<T> items required;
    parameter List<Boolean> pattern default [true,false];
  }

  algorithm {
    module Collections.CountItems<T> size;
    module Collections.Lists.PatternMask expanded;
    module Collections.Lists.Dispatch<T> partitioned;

    size.items = inputs.items;
    expanded.count = algorithm.size.count;
    expanded.pattern = inputs.pattern;
    partitioned.items = inputs.items;
    partitioned.mask = algorithm.expanded.mask;
  }

}


MT DispatchPattern<T> {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Explicit pattern expansion followed by strict Dispatch. Matching order and original indices are retained."; useWhen "Use it when you need to split a list by a pattern that repeats to match the item count, unlike Dispatch which requires an exact-length mask."; }
  methodSignature {
    values configuration;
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
    module Collections.Lists.CountItems<T> size;
    module Collections.Lists.PatternMask expanded;
    module Collections.Lists.Dispatch<T> partitioned;

    size.items = inputs.items;
    expanded.count = algorithm.size.count;
    expanded.pattern = inputs.pattern;
    partitioned.items = inputs.items;
    partitioned.mask = algorithm.expanded.mask;
  }

}


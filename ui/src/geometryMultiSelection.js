export function nextGeometrySelection(current, id, additive) {
  if (!additive) return id ? [id] : [];
  if (!id) return current;
  return current.includes(id) ? current.filter(item => item !== id) : [...current, id];
}

export function highlightedGeometryIds(selected, selectionInfo, segments) {
  const ids = new Set(selected.flatMap(id => selectionInfo[id]?.hoverObjectIds || [id]));
  const highlighted = segments.filter(segment => ids.has(segment.id));
  highlighted.forEach(segment => {
    ids.add(segment.source);
    ids.add(segment.target);
  });
  return { ids, highlighted };
}

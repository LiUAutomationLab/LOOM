import React from 'react';

// Placeholders for the Nodes and Graph of a document (2026-12-13): the views have their place in the top bar, but what they show is still
// to be decided for each kind of document. The pictures are templates, not the open document, and say so. The open questions are in
// docs/proposals/ui/documents-split/README.md.
const CARDS = [[20, 100, 'Document'], [210, 100, 'Section'], [400, 20, 'Paragraph'], [400, 100, 'Table'], [400, 180, 'Figure']];
const DOTS = [[280, 120, 34, 'Document'], [130, 60, 24, 'Section'], [130, 180, 24, 'Section'], [430, 50, 24, 'Table'], [450, 130, 24, 'Figure'], [400, 205, 24, 'Paragraph']];
const SKETCHES = {
  nodes: { title: 'Nodes', text: 'The parts of one document as cards: sections, paragraphs, tables and figures, and what each is linked to.',
    picture: <><path d="M150 122H210M340 122C370 122 370 42 400 42M340 122H400M340 122C370 122 370 202 400 202" />
      {CARDS.map(([x, y, name]) => <g key={name}><rect x={x} y={y} width="130" height="44" rx="8" /><text x={x + 65} y={y + 27}>{name}</text></g>)}</> },
  graph: { title: 'Graph', text: 'The document as a map: its parts, or the documents and models around it.',
    picture: <>{DOTS.slice(1).map(([x, y]) => <path key={`${x}${y}`} d={`M280 120L${x} ${y}`} />)}
      {DOTS.map(([x, y, r, name]) => <g key={`${x}${y}`}><circle cx={x} cy={y} r={r} /><text x={x} y={y + r + 15}>{name}</text></g>)}</> },
};
export const isSketch = view => Object.hasOwn(SKETCHES, view);

export default function ViewSketch({ view }) {
  const { title, text, picture } = SKETCHES[view];
  return <section className="dc-sketch" aria-label={`${title}: placeholder`}>
    <svg viewBox="0 0 550 250" aria-hidden="true">{picture}</svg>
    <h3>{title} <span>Placeholder</span></h3>
    <p>{text} What it shows for each kind of document is still to be decided.</p></section>;
}
